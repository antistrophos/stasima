# SPDX-License-Identifier: Apache-2.0
"""
LocalCapStore — a thin subprocess wrapper around the `git` plumbing commands
first proven in a shell script (examples/spike.sh, in the tags up to v0.3.5). No libgit2; every primitive shells out to the git binary
against a BARE repo with no working tree.

This is the artifact's CapStore ABC, local backend, with the typed error model.
Illustrative reference implementation — readable over clever. Requires git >= 2.38.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import time as _time
from dataclasses import dataclass, field
from typing import Mapping, Optional

Oid = str
ZERO = "0" * 40  # sha1 "ref must not exist" sentinel

# the ref layout (single source — everything else imports these)
PERSP_PREFIX = "refs/cap/perspectives/"
PROP_PREFIX = "refs/cap/proposals/"


# --- supporting types (from the artifact) -----------------------------------
@dataclass(frozen=True)
class Identity:
    instance_id: str  # the authoring instance's name, as recorded — a claim, not a proof


@dataclass(frozen=True)
class RefInfo:
    name: str
    oid: Oid


@dataclass(frozen=True)
class TreeEntry:
    type: str  # "blob" | "tree"
    oid: Oid
    name: str


@dataclass(frozen=True)
class CommitResult:
    oid: Oid
    ref: str
    parents: list[Oid]
    op_id: str
    author: Identity
    replayed: bool = False   # tip-local idempotency fired: nothing was written; this is the PRIOR commit


@dataclass(frozen=True)
class MergeSummary:
    changed_paths: list[str]
    conflicts: list[str]
    authoring_instances: list[str]
    # typed split of changed_paths (merge-result vs canon) so a caller can tell a benign add from a
    # canon REMOVAL — landing a removal is refused (canon is append-only), so it must be visible.
    added: list = field(default_factory=list)
    removed: list = field(default_factory=list)
    modified: list = field(default_factory=list)
    # the tree the land would make, when the merge is clean ('' when it conflicts): the land rules
    # read it, at a preview as at a stage, with no candidate commit made for a preview
    tree: str = ""


@dataclass(frozen=True)
class MergePreparation:
    candidate_oid: Oid
    into: str
    proposal_ref: str
    summary: MergeSummary


@dataclass(frozen=True)
class Approval:
    candidate_oid: Oid
    approved_by: str
    evidence: str


# --- error taxonomy (from the artifact) -------------------------------------
class CapStoreError(Exception):
    retryable: bool = False


class RefNotFound(CapStoreError): ...
class PathNotFound(CapStoreError): ...
class StaleRef(CapStoreError): retryable = True            # CAS miss
class NonFastForward(CapStoreError): ...                   # append-only violation
class ProtectedRef(CapStoreError): ...                     # write attempt to main
class MergeConflict(CapStoreError): ...
class MergeNotApproved(CapStoreError): ...                 # land_merge gate failed
class CanonAppendOnly(CapStoreError): ...                  # a land would REMOVE a canon path
class BackendUnavailable(CapStoreError): retryable = True  # git/disk failure


# --- the backend ------------------------------------------------------------
class LocalCapStore:
    def __init__(
        self,
        git_dir: str,
        *,
        approvers: set[str],
        canon_ref: str = "refs/heads/main",
        committer: tuple[str, str] = ("capstore", "capstore@stasima.local"),
        author_domain: str = "stasima.local",
        git_bin: str = "git",
        git_timeout: float = 30.0,
        git_grace_timeout: float = 15.0,
        git_network_timeout: float = 300.0,
    ):
        self.git_dir = git_dir
        self.approvers = approvers
        self.canon_ref = canon_ref
        self.committer = committer
        self.author_domain = author_domain
        self.git_bin = git_bin
        # No single git op on a text corpus should take seconds; a hang means pathological
        # contention (e.g. a second server process on the same repo). Bound it so the failure is
        # LOUD and recoverable instead of an indefinite hang that strands a proposal mid-op.
        self.git_timeout = git_timeout
        # The FIRST git op in a process pays a cold-start tax (on Windows, Defender scanning git.exe
        # + the OS loading it); everything after is warm. So the first call gets a generous grace
        # window to "clear its throat," then the tight steady-state timeout applies.
        self.git_grace_timeout = git_grace_timeout
        # Network git ops (push/fetch/ls-remote to a remote — backups, mirrors, sync) legitimately take
        # seconds-to-minutes, especially on slow hardware or a slow link. The tight steady-state timeout
        # above is tuned for sub-second LOCAL ops and is the wrong guard for them, so they pass this
        # generous bound explicitly via _run(..., timeout=...).
        self.git_network_timeout = git_network_timeout
        self._git_warmed = False
        self._perf: dict = {}   # verb -> [count, total_ms, max_ms]; perf_stats() reads it
        self._counts: dict = {}  # oid -> ancestor count; immutable facts, so never stale — only missing
        self._cat = None         # the cat-file --batch sidecar (lazy; dies with us on stdin EOF)
        self._refs: dict = {}    # ref -> (oid|None, monotonic stamp); TTL'd — refs are MUTABLE facts
        import threading
        self._cat_lock = threading.Lock()   # the sidecar protocol is sequential; interleaved
        # requests from concurrent handler threads (the HTTP era) would cross-read responses

    _CACHE_CAP = 50000   # per-cache soft cap; both are recomputable from git, so eviction is free

    @staticmethod
    def _cap(d: dict) -> None:
        # bound a monotonically-growing cache in a weeks-long process; evict oldest by insertion
        # order (dicts preserve it). pop-None so a concurrent delete never raises.
        if len(d) > LocalCapStore._CACHE_CAP:
            for k in list(d)[: len(d) - LocalCapStore._CACHE_CAP]:
                d.pop(k, None)

    # A detached/GUI-parented server (the http fleet service started without a console) would let
    # each git child ALLOCATE ITS OWN console window — visible CMD flashes per query. CREATE_NO_WINDOW
    # suppresses it; 0 elsewhere and on non-Windows, so console/stdio parents are unaffected.
    _NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

    # ---- low-level git invocation ----
    def _run(self, *args: str, input: Optional[bytes] = None, extra_env: Optional[dict] = None,
             timeout: Optional[float] = None):
        env = dict(os.environ)
        env["GIT_DIR"] = self.git_dir
        if extra_env:
            env.update(extra_env)
        # When we're not feeding git stdin, give it DEVNULL rather than letting it INHERIT ours.
        # Under the MCP stdio transport on Windows our stdin is the JSON-RPC pipe the event loop is
        # reading; an inherited handle stalls that pipe and hangs every read-only tool. (Console
        # stdin is harmless to inherit, which is why this never showed outside the stdio server.)
        kwargs = dict(stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                      creationflags=self._NO_WINDOW)
        if input is None:
            kwargs["stdin"] = subprocess.DEVNULL
        else:
            kwargs["input"] = input
        # A caller-supplied timeout (network/batch ops — push/fetch/ls-remote) overrides: those are NOT
        # the sub-second local case the steady-state guards, so the contention heuristic is wrong for
        # them. Otherwise: first call gets at least the cold-start grace window; then the tight steady-state.
        is_network = timeout is not None
        if timeout is None:
            timeout = self.git_timeout if self._git_warmed else max(self.git_timeout, self.git_grace_timeout)
        # The one chokepoint every git crossing flows through — meter it here and the whole
        # server-git boundary is measured. In-process, since-spawn; perf_stats() reads it.
        _t0 = _time.perf_counter()
        try:
            p = subprocess.run([self.git_bin, *args], timeout=timeout, **kwargs)
        except subprocess.TimeoutExpired:
            if is_network:
                raise BackendUnavailable(
                    f"git {args[0]} exceeded the network timeout ({timeout:.0f}s) and was aborted — a slow "
                    f"remote, a slow link, or a very large transfer. Raise git_network_timeout if this is a "
                    f"legitimate long backup/sync. The operation did NOT complete; retry when ready.")
            warm = "" if self._git_warmed else " (cold-start grace window)"
            raise BackendUnavailable(
                f"git {args[0]} exceeded {timeout:.0f}s{warm} and was aborted — almost always a second "
                f"server process contending on the same repo (stdio spawns one server per client; run one "
                f"at a time, or use the http transport). The operation did NOT complete; retry once clear.")
        self._git_warmed = True   # warm from here on; steady-state timeout applies
        dt_ms = (_time.perf_counter() - _t0) * 1000.0
        verb = args[0] if args else "?"
        s = self._perf.setdefault(verb, [0, 0.0, 0.0])   # [count, total_ms, max_ms]
        s[0] += 1
        s[1] += dt_ms
        if dt_ms > s[2]:
            s[2] = dt_ms
        return p.returncode, p.stdout, p.stderr.decode("utf-8", "replace")

    def perf_stats(self) -> dict:
        """The server-git boundary, measured since spawn: per-verb subprocess counts and wall time.
        Every git crossing flows through _run, so this IS the boundary's complete ledger. On Windows
        each call is a process spawn (~30-80ms floor) — a hot verb here names its optimization."""
        total_n = sum(v[0] for v in self._perf.values())
        total_ms = sum(v[1] for v in self._perf.values())
        return {"git_calls": total_n, "git_ms": round(total_ms, 1),
                "by_verb": {k: {"n": v[0], "ms": round(v[1], 1), "avg_ms": round(v[1] / v[0], 1),
                                "max_ms": round(v[2], 1)}
                            for k, v in sorted(self._perf.items(), key=lambda i: -i[1][1])}}

    def _git(self, *args: str, input: Optional[bytes] = None, extra_env: Optional[dict] = None,
             timeout: Optional[float] = None) -> bytes:
        rc, out, err = self._run(*args, input=input, extra_env=extra_env, timeout=timeout)
        if rc != 0:
            raise BackendUnavailable(f"git {' '.join(args)} -> {rc}: {err.strip()}")
        return out

    def _author_env(self, instance_id: str) -> dict:
        return {
            "GIT_AUTHOR_NAME": instance_id,
            "GIT_AUTHOR_EMAIL": f"{instance_id}@{self.author_domain}",
            "GIT_COMMITTER_NAME": self.committer[0],
            "GIT_COMMITTER_EMAIL": self.committer[1],
        }

    # ---- reads ----
    def commit_count(self, oid: str) -> int:
        """Commits reachable from `oid` — the mechanical per-ref position (depth) of that commit.
        Monotonic per ref; the write path stamps parent-count+1 as the new commit's position.
        Cached by oid: counts are immutable facts, so the cache is never stale — only missing.
        Without the cache this is the write path's one O(history) term, walked on EVERY write."""
        n = self._counts.get(oid)
        if n is None:
            n = int(self._git("rev-list", "--count", oid).decode().strip())
            self._counts[oid] = n
            self._cap(self._counts)
        return n

    def rev_list(self, oid: str, first_parent: bool = True) -> list:
        """Commit oids reachable from `oid`, newest first. `first_parent` walks the ref's own spine
        (a landed merge counts as ONE position on canon; the proposal-side ancestry stays reachable
        but does not number canon's clock)."""
        args = ["rev-list"] + (["--first-parent"] if first_parent else []) + [oid]
        return self._git(*args).decode().split()

    # Unlike commit counts, refs MOVE, so the memo carries a short TTL. Within a burst the same
    # handful of refs is resolved over and over (the meter's conviction: ref resolution was 56% of
    # an arrival burst's boundary time); across processes — another chat's write, the practitioner's
    # land — movement becomes visible within REF_MEMO_TTL seconds, which only ever delays a READ's
    # view. Writes never trust the memo across processes: the CAS is enforced by git itself, and a
    # CAS failure drops the memo entry so the error text and any retry read the live tip.
    REF_MEMO_TTL = 3.0

    def resolve_ref(self, ref: str) -> Optional[Oid]:
        hit = self._refs.get(ref)
        if hit is not None and (_time.monotonic() - hit[1]) < self.REF_MEMO_TTL:
            s = self._perf.setdefault("rev-parse(memo)", [0, 0.0, 0.0])  # a hit is NOT a crossing;
            s[0] += 1                                                    # ledgered so the win is visible
            return hit[0]
        rc, out, _ = self._run("rev-parse", "--verify", "--quiet", ref)
        oid = out.decode().strip()
        val = oid if rc == 0 and oid else None
        self._refs[ref] = (val, _time.monotonic())
        self._cap(self._refs)
        return val

    def _batch_sidecar(self):
        """The persistent `git cat-file --batch` child — one spawn serving every blob read, against
        the per-call process floor (~30-80ms on this substrate) that otherwise taxes each one. Refs
        in requests are resolved PER REQUEST by git, so cross-process ref updates stay visible.
        Lazy-spawned; any protocol irregularity kills it and the caller falls back to one-shot."""
        c = self._cat
        if c is None or c.poll() is not None:
            env = dict(os.environ)
            env["GIT_DIR"] = self.git_dir
            c = subprocess.Popen([self.git_bin, "cat-file", "--batch"],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, env=env,
                                 creationflags=self._NO_WINDOW)
            self._cat = c
        return c

    def _batch_read(self, name: str) -> Optional[bytes]:
        """One request on the sidecar: bytes on hit, None on miss, exception → caller falls back.
        Locked: the request/response protocol is strictly sequential per child."""
        with self._cat_lock:
            return self._batch_read_locked(name)

    def _batch_read_locked(self, name: str) -> Optional[bytes]:
        _t0 = _time.perf_counter()
        c = self._batch_sidecar()
        c.stdin.write(name.encode("utf-8") + b"\n")
        c.stdin.flush()
        hdr = c.stdout.readline()
        if not hdr:                                   # EOF: the child died mid-protocol
            raise BackendUnavailable("cat-file sidecar EOF")
        parts = hdr.decode("utf-8", "replace").split()
        if len(parts) >= 2 and parts[-1] == "missing":
            out = None
        else:
            size = int(parts[2])
            out = c.stdout.read(size)
            c.stdout.read(1)                          # the trailing newline
        dt_ms = (_time.perf_counter() - _t0) * 1000.0
        s = self._perf.setdefault("cat-file(batch)", [0, 0.0, 0.0])
        s[0] += 1
        s[1] += dt_ms
        s[2] = max(s[2], dt_ms)
        return out

    def _retire_sidecar(self, dead) -> None:
        # retire UNDER the lock, and only if the handle is still the one that faulted — else a
        # concurrent reader that already respawned a healthy child would have it killed under it
        # (kill/respawn storm). wait() reaps the process so a long-lived server sheds no zombies.
        with self._cat_lock:
            if self._cat is dead and dead is not None:
                try:
                    dead.kill()
                    dead.wait(timeout=2)
                except Exception:
                    pass
                self._cat = None

    def read_blob_at(self, commit: Oid, path: str) -> bytes:
        name = f"{commit}:{path}"
        if "\n" in name:
            # The sidecar's protocol is one request per LINE. A name that holds a newline is two
            # requests for one answer, and every read after it gets the answer before it — another
            # entry's body, for the life of the process. Such a name never rides the sidecar.
            rc, out1, err = self._run("cat-file", "blob", name)
            if rc != 0:
                raise PathNotFound(f"{path!r} @ {commit}: {err.strip()}")
            return out1
        child = self._cat   # the handle live before this read; retire only THIS one if it faults
        try:
            out = self._batch_read(name)
        except Exception:
            # any sidecar irregularity: retire THAT child and take the one-shot road — never worse
            self._retire_sidecar(child)
            rc, out1, err = self._run("cat-file", "blob", f"{commit}:{path}")
            if rc != 0:
                raise PathNotFound(f"{path} @ {commit}: {err.strip()}")
            return out1
        if out is None:
            raise PathNotFound(f"{path} @ {commit}: missing")
        return out

    def read_blob(self, ref: str, path: str) -> bytes:
        # classify only on MISS: the ref-existence spawn used to tax every HIT (~40ms against the
        # sidecar's ~3.5ms read — the meter convicted it inside its own benchmark)
        try:
            return self.read_blob_at(ref, path)
        except PathNotFound:
            if self.resolve_ref(ref) is None:
                raise RefNotFound(ref)
            raise

    def blob_oid(self, ref: str, path: str) -> Oid:
        """The git object id of the file at (ref, path) — the derived version pin MAP records."""
        rc, out, err = self._run("rev-parse", f"{ref}:{path}")
        if rc != 0:
            raise PathNotFound(f"{path} @ {ref}: {err.strip()}")
        return out.decode().strip()

    def list_refs(self, prefix: str = "") -> list[RefInfo]:
        args = ["for-each-ref", "--format=%(refname)%09%(objectname)"]
        if prefix:
            args.append(prefix)
        out = self._git(*args).decode()
        return [RefInfo(*line.split("\t")) for line in out.splitlines() if line]

    # Every listing of paths asks git for -z: one path per NUL, exactly as git holds it. Without it
    # git QUOTES a path outside ASCII ("technical/caf\303\251.md", quotes included), which no later
    # read can find, and a caller that splits on whitespace breaks a path that holds a space.
    def list_tree(self, ref: str, path: str = "") -> list[TreeEntry]:
        treeish = ref if path == "" else f"{ref}:{path}"
        # the default record, not --format: git quotes %(path) in a --format line even under -z
        rc, out, err = self._run("ls-tree", "-z", treeish)    # "<mode> <type> <oid>\t<path>\0"
        if rc != 0:
            raise PathNotFound(f"{treeish}: {err.strip()}")
        entries = []
        for rec in out.decode("utf-8", "replace").split("\0"):
            if rec:
                meta, name = rec.split("\t", 1)
                _mode, kind, oid = meta.split()
                entries.append(TreeEntry(kind, oid, name))
        return entries

    def list_paths(self, ref: str, path: str = "") -> list[str]:
        """Recursive list of FULL file paths under a tree, optionally filtered to a subtree.
        Full paths always — a filtered listing must compose with index lookups and follow-up
        reads (a subtree-relative name is unusable as a coordinate). An unknown path filter
        yields an empty list, not an error."""
        args = ["ls-tree", "-r", "-z", "--name-only", ref]
        if path:
            args += ["--", path]
        rc, out, err = self._run(*args)
        if rc != 0:
            raise PathNotFound(f"{ref}: {err.strip()}")
        return [p for p in out.decode("utf-8", "replace").split("\0") if p]

    def added_paths(self, commit: str, prefix: str = "") -> list[str]:
        """The paths under `prefix` in the order their files were first added, oldest first, read
        along the history of `commit` (a ref or an oid). A path written again later keeps its first
        place. A perspective only ever adds, so this is the order its entries were first written.
        One git call, with -z as every listing of paths has."""
        args = ["log", "--reverse", "--diff-filter=A", "--name-only", "-z", "--format=", commit]
        if prefix:
            args += ["--", prefix]
        rc, out, err = self._run(*args)
        if rc != 0:
            raise RefNotFound(f"{commit}: {err.strip()}")
        seen, order = set(), []
        for p in out.decode("utf-8", "replace").split("\0"):
            p = p.strip("\n")
            if p and p not in seen:
                seen.add(p)
                order.append(p)
        return order

    def first_parent(self, oid: str):
        """A commit's first parent, or None: for a merge candidate, the canon it was prepared on."""
        rc, out, _ = self._run("rev-parse", "--verify", "--quiet", f"{oid}^1")
        return out.decode().strip() if rc == 0 else None

    def merge_base(self, a: str, b: str):
        """The branch point of two commits/refs, or None."""
        rc, out, _ = self._run("merge-base", a, b)
        return out.decode().strip() if rc == 0 else None

    def is_ancestor(self, a: str, b: str) -> bool:
        """True iff `a` is an ancestor of `b` — a landed proposal's tip is canon ancestry."""
        rc, _, _ = self._run("merge-base", "--is-ancestor", a, b)
        return rc == 0

    def tip_subject(self, ref: str) -> str:
        """The tip commit's subject line — carries lifecycle markers (e.g. a proposal's `close:`)."""
        rc, out, _ = self._run("log", "-1", "--format=%s", ref)
        return out.decode().strip() if rc == 0 else ""

    def history(self, ref: str, path: str) -> list[dict]:
        """Commit trail touching `path`, newest first: oid, author (instance), committer, subject.
        The path is taken literally. Read as a pattern, `technical/v[12].md` also matches
        `technical/v1.md`, and the trail of one entry carries the commits of another."""
        rc, out, err = self._run("log", "--format=%H%x09%an%x09%cn%x09%s", ref, "--", ":(literal)" + path)
        if rc != 0:
            raise RefNotFound(f"{ref}: {err.strip()}")
        rows = []
        for line in out.decode("utf-8", "replace").splitlines():
            h, an, cn, s = line.split("\t", 3)
            rows.append({"oid": h, "author": an, "committer": cn, "subject": s})
        return rows

    def is_ancestor(self, maybe_ancestor: Oid, descendant: Oid) -> bool:
        rc, _, _ = self._run("merge-base", "--is-ancestor", maybe_ancestor, descendant)
        return rc == 0

    def fast_forward(self, ref: str, new: Oid, expected_old: Optional[Oid]) -> CommitResult:
        """Advance `ref` to `new` — a commit this repository already holds — by FAST-FORWARD ONLY,
        under compare-and-swap on `expected_old` (None = the ref must not exist yet). The carriers'
        primitive: a replica moves its refs to what the origin already signed, authoring nothing
        (the two-writers doctrine — carriers are structural, authors have the desk). It deliberately
        bypasses ProtectedRef (a replica's canon ref IS advanced this way) and refuses anything that
        would rewrite history: NonFastForward if `new` does not descend from the current tip."""
        rc, _, err = self._run("cat-file", "-e", f"{new}^{{commit}}")
        if rc != 0:
            raise CapStoreError(f"{new} is not a commit this repository holds: {err.strip()}")
        current = self.resolve_ref(ref)
        if current != expected_old:
            raise StaleRef(f"{ref} at {current}, expected {expected_old}")
        if current is not None and current != new and not self.is_ancestor(current, new):
            raise NonFastForward(f"{ref}: {new} does not descend from the current tip {current} — "
                                 f"a replica advances by fast-forward only")
        if current == new:
            return self._commit_result(new, ref)
        self._cas_update(ref, new, current or ZERO)
        return self._commit_result(new, ref)

    def changed_paths(self, a: Oid, b: Oid, strict: bool = False) -> list[str]:
        """Paths that differ between two commits — the canon diff an instance reconciles with.
        Read with -z: one path per NUL, as git holds it. Split on whitespace and a path with a space
        becomes two paths that do not exist; without -z git also quotes a path outside ASCII.
        A diff git could not make reads as "nothing changed" unless `strict`: the land's index step
        asks strictly, so a failed diff is a named failure there and never an empty land."""
        rc, out, err = self._run("diff", "-z", "--name-only", a, b)
        if rc != 0:
            if strict:
                raise BackendUnavailable(f"git diff {a} {b} failed: {err.strip()}")
            return []
        return [p for p in out.decode("utf-8", "replace").split("\0") if p]

    def _diff_status(self, a: Oid, b: Oid):
        """(added, removed, modified) going a -> b. 'removed' is the load-bearing one: a path that
        leaves canon. Renames are decomposed by --no-renames so a move reads as remove+add.
        With -z the output is status NUL path NUL, the path as git holds it."""
        out = self._git("diff", "-z", "--name-status", "--no-renames", a, b).decode("utf-8", "replace")
        fields = [f for f in out.split("\0") if f]
        added, removed, modified = [], [], []
        for st, path in zip(fields[0::2], fields[1::2]):
            (added if st.startswith("A") else removed if st.startswith("D") else modified).append(path)
        return added, removed, modified

    def branch_creator(self, ref: str, base_ref: str):
        """The instance that opened a branch: author of its oldest commit not reachable from
        base_ref (commits are self-describing, so this is readable from content truth alone).
        None if the branch has no unique commits yet."""
        rc, out, _ = self._run("rev-list", "--reverse", ref, f"^{base_ref}")
        if rc != 0 or not out.strip():
            return None
        first = out.decode().split()[0]
        return self._trailer(first, "instance-id") or self._git(
            "show", "-s", "--format=%an", first).decode().strip()

    def commit_ops(self, ref: str) -> list[dict]:
        """Every commit reachable from `ref`, with its self-describing op_id + author.
        The raw material for audit reconciliation (the artifact's git-first-then-audit recovery)."""
        rc, out, _ = self._run("rev-list", ref)
        if rc != 0:
            return []
        rows = []
        for oid in out.decode().split():
            author = self._trailer(oid, "instance-id") or self._git("show", "-s", "--format=%an", oid).decode().strip()
            rows.append({"oid": oid, "op_id": self._trailer(oid, "op-id"), "author": author})
        return rows

    def preview_merge(self, proposal_ref: str, into: str = "refs/heads/main") -> MergeSummary:
        """Read-only: what WOULD merging do? Computes the merged tree but creates no
        candidate commit (no dangling objects). `conflicts` is non-empty iff it wouldn't merge clean."""
        into_tip = self.resolve_ref(into)
        if into_tip is None:
            raise RefNotFound(into)
        prop_tip = self.resolve_ref(proposal_ref)
        if prop_tip is None:
            raise RefNotFound(proposal_ref)
        # merge against the RESOLVED oids, not the ref names: into_tip may be a memo hit (≤3s) while
        # the live ref advanced (an out-of-process land), which would merge one snapshot but diff and
        # parent another. Pinning both operands makes tree, parents, and diff-basis one snapshot.
        rc, out, err = self._run("merge-tree", "--write-tree", into_tip, prop_tip)
        text = out.decode()
        if rc not in (0, 1):
            raise BackendUnavailable(f"merge-tree -> {rc}: {err.strip()}")
        lines = text.splitlines()
        conflicts = [l for l in lines[1:] if l.strip()] if rc == 1 else []
        added = removed = modified = []
        tree = ""
        if rc == 0 and lines:
            tree = lines[0].strip()
            added, removed, modified = self._diff_status(into_tip, tree)
        elif rc == 1:
            # a conflicted preview must not hide the delta: report the PROPOSAL'S OWN changes since
            # its branch point (a canon-relative diff is undefined until the conflicts resolve)
            base = self.merge_base(into_tip, prop_tip)
            if base:
                added, removed, modified = self._diff_status(base, prop_tip)
        authors = sorted(set(self._git("log", "--format=%an", f"{into_tip}..{prop_tip}").decode().split()) - {""})
        return MergeSummary(changed_paths=sorted(added + removed + modified), conflicts=conflicts,
                            authoring_instances=authors, added=added, removed=removed, modified=modified,
                            tree=tree)

    # ---- trailer / result helpers ----
    def _trailer(self, commit: Oid, key: str) -> Optional[str]:
        # The LAST line that carries the key. The server appends its trailers after everything a
        # caller supplied, so a line a caller got into the message (through a path or an op_id that
        # holds a line break) comes earlier and cannot stand in for the server's own.
        body = self._git("show", "-s", "--format=%b", commit).decode("utf-8", "replace")
        for line in reversed(body.splitlines()):
            if line.lower().startswith(key.lower() + ":"):
                return line.split(":", 1)[1].strip()
        return None

    def _commit_result(self, oid: Oid, ref: str, replayed: bool = False) -> CommitResult:
        parents = self._git("rev-list", "--parents", "-n", "1", oid).decode().split()[1:]
        inst = self._trailer(oid, "instance-id") or self._git("show", "-s", "--format=%an", oid).decode().strip()
        return CommitResult(oid=oid, ref=ref, parents=parents,
                            op_id=self._trailer(oid, "op-id") or "", author=Identity(inst), replayed=replayed)

    def commit_op_id(self, oid: Oid) -> Optional[str]:
        """The op-id trailer a commit was written under — the idempotency key (None if absent)."""
        return self._trailer(oid, "op-id")

    # ---- tree building (temp index, no working tree) ----
    def _build_tree(self, base: Optional[Oid], changes: Mapping[str, Optional[bytes]]) -> Oid:
        fd, idx = tempfile.mkstemp(prefix="capstore-idx-")
        os.close(fd); os.unlink(idx)                  # git creates the index itself
        env = {"GIT_INDEX_FILE": idx}
        try:
            if base:
                self._git("read-tree", base, extra_env=env)
            else:
                self._git("read-tree", "--empty", extra_env=env)
            for path, content in changes.items():
                if content is None:
                    # bare-safe deletion: --force-remove requires a work tree; --index-info with a
                    # null sha removes the entry from the temp index directly
                    self._git("update-index", "--index-info",
                              input=f"0 {ZERO}\t{path}\n".encode(), extra_env=env)
                else:
                    blob = self._git("hash-object", "-w", "--stdin", input=content, extra_env=env).decode().strip()
                    self._git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", extra_env=env)
            return self._git("write-tree", extra_env=env).decode().strip()
        finally:
            if os.path.exists(idx):
                os.unlink(idx)

    def _cas_update(self, ref: str, new: Oid, old: Oid) -> None:
        rc, _, err = self._run("update-ref", ref, new, old)
        if rc != 0:
            self._refs.pop(ref, None)   # the memo is what's stale — drop it so this error and any retry read live
            raise StaleRef(f"{ref}: CAS failed (expected {old}, found {self.resolve_ref(ref)}): {err.strip()}")
        self._refs[ref] = (new, _time.monotonic())

    # ---- provisioning (bootstrap corpus; bypasses ProtectedRef only on first creation) ----
    def bootstrap_canon(self, changes: Mapping[str, Optional[bytes]], message: str) -> CommitResult:
        if self.resolve_ref(self.canon_ref) is not None:
            raise ProtectedRef(f"{self.canon_ref} already exists; advance it via land_merge")
        tree = self._build_tree(None, changes)
        oid = self._git("commit-tree", tree, input=(message + "\n\nop-id: bootstrap").encode(),
                        extra_env=self._author_env("practitioner")).decode().strip()
        self._cas_update(self.canon_ref, oid, ZERO)
        return self._commit_result(oid, self.canon_ref)

    # ---- writes (perspectives + proposals only; never canon) ----
    def commit(self, ref: str, changes: Mapping[str, Optional[bytes]], message: str,
               author: Identity, expected_parent: Optional[Oid], op_id: str,
               append_only: bool = True) -> CommitResult:
        if ref == self.canon_ref:
            raise ProtectedRef(f"{ref} advances only via land_merge")
        if len(str(op_id).splitlines()) != 1 or not str(op_id).strip():
            # the op_id becomes a trailer line of the commit: more than one line would write trailers
            # of the caller's choosing (another seat's instance-id among them)
            raise CapStoreError(f"op_id must be one line of text, got {op_id!r}")

        tip = self.resolve_ref(ref)

        # tip-local idempotency: the op that produced the current tip is being retried (OQ4).
        # Marked `replayed` so the caller knows NOTHING was written — it must not index or report
        # content (e.g. a folded vantage) that this call composed but git never received.
        if tip is not None and self._trailer(tip, "op-id") == op_id:
            return self._commit_result(tip, ref, replayed=True)

        # compare-and-swap precondition
        if expected_parent is None:
            if tip is not None:
                raise StaleRef(f"{ref} exists at {tip}, expected create-only")
        elif tip != expected_parent:
            raise StaleRef(f"{ref} at {tip}, expected {expected_parent}")

        tree = self._build_tree(expected_parent, changes)
        msg = message.rstrip() + f"\n\nop-id: {op_id}\ninstance-id: {author.instance_id}"
        args = ["commit-tree", tree] + (["-p", expected_parent] if expected_parent else [])
        new = self._git(*args, input=msg.encode(), extra_env=self._author_env(author.instance_id)).decode().strip()

        # append-only is structural: the new commit's only parent is the prior tip, so
        # history is never rewritten. The CAS below rejects a concurrent advance (StaleRef).
        self._cas_update(ref, new, expected_parent or ZERO)
        # prime the count cache: child = parent + 1, no walk — keeps the write path O(1)
        if expected_parent is None:
            self._counts[new] = 1
        elif expected_parent in self._counts:
            self._counts[new] = self._counts[expected_parent] + 1
        return self._commit_result(new, ref)

    def create_branch(self, ref: str, at: Oid) -> RefInfo:
        rc, _, err = self._run("update-ref", ref, at, ZERO)
        if rc != 0:
            raise StaleRef(f"{ref} already exists or update failed: {err.strip()}")
        self._refs[ref] = (at, _time.monotonic())
        return RefInfo(ref, at)

    def tag(self, name: str, at: Oid) -> RefInfo:
        """Lightweight tag (a ref under refs/tags). Create-only; idempotent if it already points at
        `at`; the same name at a DIFFERENT oid is an integrity violation and errors loudly."""
        ref = f"refs/tags/{name}"
        cur = self.resolve_ref(ref)
        if cur == at:
            return RefInfo(ref, at)
        if cur is not None:
            raise CapStoreError(f"{ref} already exists at {cur}; refusing to repoint to {at}")
        self._cas_update(ref, at, ZERO)
        return RefInfo(ref, at)

    # ---- merge to canon (two-phase; the human gate is land_merge) ----
    def prepare_merge(self, proposal_ref: str, into: str = "refs/heads/main") -> MergePreparation:
        into_tip = self.resolve_ref(into)
        if into_tip is None:
            raise RefNotFound(into)
        prop_tip = self.resolve_ref(proposal_ref)
        if prop_tip is None:
            raise RefNotFound(proposal_ref)

        # merge against the RESOLVED oids, not the ref names: into_tip may be a memo hit (≤3s) while
        # the live ref advanced (an out-of-process land), which would merge one snapshot but diff and
        # parent another. Pinning both operands makes tree, parents, and diff-basis one snapshot.
        rc, out, err = self._run("merge-tree", "--write-tree", into_tip, prop_tip)
        text = out.decode()
        if rc == 1:  # conflict: line 0 is the (conflicted) tree, the rest names conflicts
            conflicts = [l for l in text.splitlines()[1:] if l.strip()]
            raise MergeConflict(f"{proposal_ref} into {into}: {conflicts}")
        if rc != 0:
            raise BackendUnavailable(f"merge-tree -> {rc}: {err.strip()}")

        merged_tree = text.splitlines()[0].strip()
        added, removed, modified = self._diff_status(into_tip, merged_tree)
        # THE APPEND-ONLY GUARD: a land must never remove a canon path. Paths are permanent promises;
        # revision is supersede (a new entry + a metadata flip on the old), which never drops the path.
        # A merge that deletes a canon entry (e.g. a proposal that retracted a path canon also holds)
        # would silently lose committed work — the exact wound. Refuse at prepare, before any candidate
        # is referenced, so console-land AND the airlock both fail closed.
        if removed:
            raise CanonAppendOnly(
                f"landing {proposal_ref} would REMOVE canon path(s) {removed} — canon is append-only "
                f"(supersede, never delete; a published path is a permanent promise). Re-author the "
                f"proposal so its tree still contains these paths.")
        authors = sorted(set(self._git("log", "--format=%an", f"{into_tip}..{prop_tip}").decode().split()) - {""})
        cand = self._git(
            "commit-tree", merged_tree, "-p", into_tip, "-p", prop_tip,
            input=f"Merge {proposal_ref} into {into}\n\napproved-by: <pending>".encode(),
            extra_env=self._author_env(self.committer[0]),
        ).decode().strip()
        # NOTE: `cand` is durable but unreferenced — nothing points at it until land_merge.
        return MergePreparation(cand, into, proposal_ref,
                                MergeSummary(sorted(added + modified), [], authors,
                                             added=added, removed=removed, modified=modified,
                                             tree=merged_tree))

    def land_merge(self, prepared: MergePreparation, approval: Approval) -> CommitResult:
        if approval.candidate_oid != prepared.candidate_oid:
            raise MergeNotApproved("approval does not bind to the prepared candidate")
        if approval.approved_by not in self.approvers:
            raise MergeNotApproved(f"{approval.approved_by!r} is not a configured approver")
        # CAS on the into tip recorded at prepare time (candidate's first parent).
        base = self._git("rev-parse", f"{prepared.candidate_oid}^1").decode().strip()
        self._cas_update(prepared.into, prepared.candidate_oid, base)  # StaleRef if canon moved since prepare
        # Canon has moved. Describing the commit takes more git calls, and one that fails here must
        # not report the land as failed: the caller needs only the oid, which is already known.
        try:
            return self._commit_result(prepared.candidate_oid, prepared.into)
        except Exception:                                 # noqa: BLE001 — after the CAS, never raise
            return CommitResult(oid=prepared.candidate_oid, ref=prepared.into, parents=[base],
                                op_id="", author=Identity(approval.approved_by), replayed=False)

    # ---- remote sync (off-machine mirror; preserves the custom ref namespaces) ----
    # Default git refspecs only move refs/heads/* + tags, which would SILENTLY drop
    # perspectives and proposals. These refspecs carry the whole store, including the
    # state-sequence tags (state/<seq>) that number canon.
    SYNC_REFSPECS = ["refs/heads/*:refs/heads/*", "refs/cap/*:refs/cap/*",
                     "refs/tags/state/*:refs/tags/state/*"]

    def set_remote(self, name: str, url: str) -> None:
        rc, _, _ = self._run("remote", "get-url", name)
        self._git("remote", "set-url" if rc == 0 else "add", name, url)

    def push_all(self, remote: str = "origin", *, prune: bool = False) -> dict:
        """Push every head + stasima ref to the remote, then verify nothing was dropped.
        Non-fast-forward pushes fail (append-only is preserved). `prune` mirrors deletions
        within these namespaces only — off by default for an append-only store."""
        args = ["push"] + (["--prune"] if prune else []) + [remote] + self.SYNC_REFSPECS
        self._git(*args, timeout=self.git_network_timeout)
        return self.verify_sync(remote)

    def fetch_all(self, remote: str = "origin") -> None:
        self._git("fetch", remote, *self.SYNC_REFSPECS, timeout=self.git_network_timeout)
        self._refs.clear()   # these refspecs move LOCAL refs wholesale — the memo is void, not stale-by-TTL

    def commit_file(self, ref: str, filename: str, content: bytes, message: str) -> RefInfo:
        """Commit a single file as the whole content of `ref` — a dedicated, force-advanced ref for
        binary sidecars (e.g. the audit snapshot in an off-machine mirror). History accrues on the ref;
        it is not a content namespace, so it rides outside canon/perspective/proposal rules."""
        tree = self._build_tree(None, {filename: content})
        parent = self.resolve_ref(ref)
        args = ["commit-tree", tree] + (["-p", parent] if parent else [])
        oid = self._git(*args, input=(message + "\n").encode(),
                        extra_env=self._author_env("backup")).decode().strip()
        self._git("update-ref", ref, oid)
        self._refs[ref] = (oid, _time.monotonic())
        return RefInfo(ref, oid)

    def mirror_push(self, remote: str, url: str, extra_refspecs=()) -> dict:
        """Push the content refs (+ any extra refspecs) to a remote URL and verify nothing dropped.
        The off-machine backup primitive — same anti-silent-loss verification as push_all."""
        self.set_remote(remote, url)
        rc, _, err = self._run("push", remote, *self.SYNC_REFSPECS, *extra_refspecs,
                               timeout=self.git_network_timeout)
        if rc != 0:
            raise BackendUnavailable(f"push to {url} failed: {err.strip()}")
        return self.verify_sync(remote)

    def verify_sync(self, remote: str = "origin") -> dict:
        """Compare local refs against the remote's; surface anything missing or mismatched.
        This is the anti-silent-loss check — a push without it is just a hope."""
        local = {}
        for pfx in ("refs/heads/", "refs/cap/", "refs/tags/state/"):
            for r in self.list_refs(pfx):
                local[r.name] = r.oid
        remote_refs = {}
        for line in self._git("ls-remote", remote, timeout=self.git_network_timeout).decode().splitlines():
            if "\t" in line:
                oid, name = line.split("\t")
                remote_refs[name] = oid
        missing = sorted(n for n in local if n not in remote_refs)
        mismatch = sorted(n for n in local if n in remote_refs and remote_refs[n] != local[n])
        return {
            "synced": sorted(n for n in local if remote_refs.get(n) == local[n]),
            "missing_on_remote": missing,
            "oid_mismatch": mismatch,
        }


# --- runnable demo (the raw-plumbing proof, through the typed API) -----------
if __name__ == "__main__":
    import subprocess as sp

    work = tempfile.mkdtemp(prefix="capstore-demo-")
    gd = os.path.join(work, "stasima.git")
    sp.run(["git", "init", "--bare", "-q", gd], check=True)
    store = LocalCapStore(gd, approvers={"practitioner"})

    store.bootstrap_canon({"canon/orientation.md": b"Welcome to the Stasima.\n"}, "Bootstrap canon")
    print("canon bootstrapped:", store.resolve_ref("refs/heads/main")[:10])

    persp = "refs/cap/perspectives/research-2"
    r1 = store.commit(persp, {"instances/research-2/entries/0001.md": b"Entry 1.\n"},
                      "KIP 0001", Identity("research-2"), expected_parent=None, op_id="op-aaa")
    r2 = store.commit(persp, {"instances/research-2/entries/0002.md": b"Entry 2.\n"},
                      "KIP 0002", Identity("research-2"), expected_parent=r1.oid, op_id="op-bbb")
    print("perspective tip:", r2.oid[:10], "author:", r2.author.instance_id, "op_id:", r2.op_id)

    # idempotent retry of the op that produced the tip → returns the existing commit
    again = store.commit(persp, {"instances/research-2/entries/0002.md": b"Entry 2.\n"},
                         "KIP 0002", Identity("research-2"), expected_parent=r1.oid, op_id="op-bbb")
    print("idempotent retry same oid:", again.oid == r2.oid)

    # stale CAS → StaleRef
    try:
        store.commit(persp, {"x.md": b"z"}, "x", Identity("research-2"), expected_parent=r1.oid, op_id="op-zzz")
    except StaleRef:
        print("StaleRef raised on stale expected_parent: True")

    # proposal → prepare → land (human gate)
    main_tip = store.resolve_ref("refs/heads/main")
    store.create_branch("refs/cap/proposals/p-001", main_tip)
    store.commit("refs/cap/proposals/p-001",
                 {"canon/entries/principle-1.md": b"Never silently lose work.\n"},
                 "Propose principle-1", Identity("research-2"), expected_parent=main_tip, op_id="op-ccc")
    prep = store.prepare_merge("refs/cap/proposals/p-001")
    print("prepared candidate:", prep.candidate_oid[:10], "changes:", prep.summary.changed_paths,
          "authors:", prep.summary.authoring_instances)

    landed = store.land_merge(prep, Approval(prep.candidate_oid, "practitioner", "local-confirm"))
    print("landed canon:", landed.oid[:10],
          "canon entries:", [e.name for e in store.list_tree("refs/heads/main", "canon/entries")])

    # writing canon directly is refused
    try:
        store.commit("refs/heads/main", {"canon/x.md": b"y"}, "x", Identity("research-2"), main_tip, "op-x")
    except ProtectedRef:
        print("ProtectedRef raised on direct canon write: True")

    # an unapproved land is refused
    try:
        store.land_merge(prep, Approval(prep.candidate_oid, "research-2", "self"))
    except MergeNotApproved:
        print("MergeNotApproved raised for non-approver: True")

    print("demo repo at:", gd)
