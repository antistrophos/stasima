# SPDX-License-Identifier: Apache-2.0
"""
Canon lifecycle — the layer between storage and the protocol surface.

Owns: the state sequence (seq tags, ::N display), log-entry validation (every proposal lands with
its story attached), the practitioner's landing routine, and the index rebuild. Used by the server
(cap_server), the cockpit (admin), and the airlock — none of which should have to reach through the
protocol surface to get at lifecycle machinery.
"""
import sys
import time

from . import entry_store
from .local_capstore import LocalCapStore, PERSP_PREFIX, PROP_PREFIX, Identity, RefNotFound, PathNotFound
from .map_index import index_entry
from .audit_log import anchor_audit_head

LOG_DIR = "meta/log/"
STATE_TAGS = "refs/tags/state/"
# Default sequence origin: this practice's chat-era freeze (::3B), kept as the suite default so the
# original deployment's continuity holds. A deployment sets `seq_origin` in config to start anywhere
# (0 -> first land is ::1). The first land is always origin + 1.
CHAT_ERA_FREEZE = 0x3B


def _instance_from_ref(ref: str):
    return ref[len(PERSP_PREFIX):] if ref.startswith(PERSP_PREFIX) else None


def _say(line: str) -> None:
    """One line for the service log (stderr). Never raises: it is called after canon has moved, and
    a closed or broken stderr must not turn a land that happened into an error."""
    try:
        print(line, file=sys.stderr)
    except Exception:                                 # noqa: BLE001
        pass


def _set_aside(failed, where: dict, err: Exception) -> None:
    """One entry the index cannot take is set aside and named; it never costs the entries after it.
    The index is a cache of git, so the entry itself is whole — only its row is missing. Named in
    `failed` when the caller gave a list to report from, and on stderr (the service log) always."""
    row = {**where, "error": f"{type(err).__name__}: {err}"}
    if failed is not None:
        failed.append(row)
    _say(f"stasima: not indexed: {row}")


def _canon_positions(store: LocalCapStore, canon_tip) -> dict:
    """{path: position} — each path's position on CANON'S OWN clock: the first-parent spine index
    (oldest commit = 1) of the last canon commit that touched it. Canon entries are authored
    elsewhere (a proposal branch) and arrive through the gate, so their ENVELOPE pins describe the
    authoring coordinates — true, immutable, resolvable through the merge ancestry forever. The
    row's position on canon itself is this derived value; the two coordinate systems must never be
    conflated in one column (the pin-leak the 0.1.3 release review's critic caught)."""
    commits = store.rev_list(canon_tip)                       # first-parent spine, newest first
    total = len(commits)
    positions = {}
    for i, oid in enumerate(commits):
        pos = total - i                                       # oldest = 1, tip = total
        parent = commits[i + 1] if i + 1 < len(commits) else None
        touched = store.changed_paths(parent, oid) if parent else store.list_paths(oid)
        for p in touched:
            positions.setdefault(p, pos)                      # newest touch wins (walk is newest-first)
    return positions


def reindex_from_git(store: LocalCapStore, index, embedder, *, clear: bool = True,
                     failed: list | None = None) -> int:
    """Rebuild the MAP index from git — the derived-projection invariant, in code. Walks canon +
    every perspective, reads each entry, re-embeds, upserts. Also the canon-indexing-after-landing
    path and the model-swap / recovery path. Proposals are staging and are not indexed.
    An entry the index cannot take is set aside (`failed` receives it) and the walk goes on: the
    rebuild clears first, so stopping at one entry would leave every later one out of the index.
    The embedder is asked one question BEFORE the clear: an embedder that is down raises here,
    with the index as it was, and not once for every entry over an index already emptied."""
    embedder.embed(["stasima: is the embedder there?"])
    if clear:
        index.clear()
    canon = store.canon_ref
    canon_tip = store.resolve_ref(canon)
    refs = ([canon] if canon_tip else []) + [r.name for r in store.list_refs(PERSP_PREFIX)]
    canon_pos = _canon_positions(store, canon_tip) if canon_tip else {}
    n = 0
    for ref in refs:
        for path in store.list_paths(ref):
            if not path.endswith(".md"):
                continue
            try:
                envelope, body = entry_store.read(store, ref, path)
                author = _instance_from_ref(ref)
                if author is None:                   # canon: the envelope's declared origin, else the
                    # path's introducer. The introducer heuristic answers "who PROPOSED" wearing the
                    # label "who authored" — a cross-proposed entry (carried toward canon by another
                    # seat, with origin_author stamped by the propose guard) keeps its true author here.
                    # A copy from another canon (`provenance`) whose source names no author has none:
                    # the seat that proposed it did not write it.
                    hist = [] if envelope.get("provenance") else store.history(ref, path)
                    author = envelope.get("origin_author") or (hist[-1]["author"] if hist else "")
                    # canon rows carry canon's own coordinates — the envelope keeps the authoring ones
                    envelope = dict(envelope)
                    envelope["instance_depth"] = canon_pos.get(path, 0)
                index_entry(index, embedder, ref=ref, path=path, is_canon=(ref == canon),
                            authoring_instance=author, content_oid=store.blob_oid(ref, path),
                            envelope=envelope, body=body)
            except Exception as err:                 # noqa: BLE001 — any one entry, for any reason
                _set_aside(failed, {"ref": ref, "path": path}, err)
                continue
            n += 1
    return n


# ---- log entries + the state sequence (the State Log's descendant) ----
def proposal_statuses(store) -> dict:
    """{proposal_id: lifecycle} — open | landed | closed(+closed_reason); open proposals carry
    `lands_behind`, the branch point's distance down canon's first-parent spine (the raw staleness
    fact — no threshold baked in: the window is a value for the practice to rule, not the code).
    An empty branch's tip sits ON the spine (open at its branch point); a landed proposal's tip is
    reachable but off-spine (it arrived as a merge's second parent) — that asymmetry is the test."""
    canon_tip = store.resolve_ref(store.canon_ref)
    spine_pos = {oid: i for i, oid in enumerate(store.rev_list(canon_tip))} if canon_tip else {}
    out = {}
    for r in store.list_refs(PROP_PREFIX):
        pid = r.name[len(PROP_PREFIX):]
        tip = store.resolve_ref(r.name)
        sub = store.tip_subject(r.name)
        if sub.startswith("close: "):
            out[pid] = {"status": "closed", "closed_reason": sub[len("close: "):]}
        elif tip in spine_pos:
            out[pid] = {"status": "open", "lands_behind": spine_pos[tip]}
        elif tip and canon_tip and store.is_ancestor(tip, canon_tip):
            out[pid] = {"status": "landed"}
        else:
            st = {"status": "open"}
            if tip and canon_tip:
                base = store.merge_base(canon_tip, tip)
                if base in spine_pos:
                    st["lands_behind"] = spine_pos[base]
            out[pid] = st
    return out


def close_proposal(store, audit, proposal_id: str, reason: str, actor: str, op_id: str = "") -> dict:
    """The terminal verb's shared body: a `close:` tombstone commit + the audit event. The caller
    enforces its own lane — the MCP tool checks creator-or-approver; the admin console IS the gate
    (clearing lingering offerings is its own duty). Idempotent: re-closing reports `already`."""
    ref = PROP_PREFIX + proposal_id
    tip = store.resolve_ref(ref)
    if tip is None:
        raise RefNotFound(ref)
    sub = store.tip_subject(ref)
    if sub.startswith("close: "):
        return {"proposal_id": proposal_id, "closed": True,
                "reason": sub[len("close: "):], "already": True}
    r = store.commit(ref, {}, f"close: {reason}", Identity(actor),
                     expected_parent=tip, op_id=op_id or f"close-{proposal_id}-{tip[:8]}")
    audit.append(actor, "proposal_close", target_ref=ref, op_id=r.op_id, result_oid=r.oid,
                 detail={"reason": reason})
    return {"proposal_id": proposal_id, "closed": True, "reason": reason, "oid": r.oid}


def canon_seq(store, origin: int = CHAT_ERA_FREEZE) -> int:
    """Canon's current state number, read from the state/<seq> tags (hex). `origin` before any land."""
    vals = []
    for r in store.list_refs(STATE_TAGS):
        try:
            vals.append(int(r.name[len(STATE_TAGS):], 16))
        except ValueError:
            pass
    return max(vals, default=origin)


def seq_display(n: int) -> str:
    # lower case, as `seq`, `next_seq`, the log path and the state tag are: one form for a seq everywhere
    return f"::{format(n, 'x')}"


def validate_log_entry(store, prepared, origin: int = CHAT_ERA_FREEZE) -> str:
    """A proposal lands with its story attached: exactly one new log entry under meta/log/, whose
    seq (hex front-matter, matching the filename) is canon's seq + 1. Raises ValueError otherwise."""
    base = store.resolve_ref(prepared.into)
    # Diff the MERGE CANDIDATE against canon — the same tree proposal_preview reads. A raw
    # canon-vs-proposal-tip diff is bidirectional: when canon advances mid-review, canon's own
    # newer logs (absent from the earlier-branched proposal) read as "changed", and the count
    # refuses a log the proposer never touched (::15's recorded defect — predicted by two seats
    # before it fired). The candidate holds exactly what would land; validate that.
    logs = [p for p in store.changed_paths(base, prepared.candidate_oid) if p.startswith(LOG_DIR)]
    if len(logs) != 1:
        raise ValueError(
            f"a proposal must contain exactly one log entry under {LOG_DIR} — found {len(logs)} "
            f"({logs or 'none'}); append its narrative with proposal_append_entry(domain='meta/log', "
            f"slug='', body=<the account of this change>), and the server numbers it")
    path = logs[0]
    env, _ = entry_store.read_at(store, prepared.candidate_oid, path)
    seq = str(env.get("seq", "")).lower()
    try:
        n = int(seq, 16)
    except ValueError:
        raise ValueError(f"log entry {path} needs front-matter `seq` as lowercase hex, got {env.get('seq')!r}")
    stem = path[len(LOG_DIR):-3]
    if stem != seq:
        raise ValueError(f"log entry filename {stem!r} must match its seq {seq!r}")
    current, expected = canon_seq(store, origin), canon_seq(store, origin) + 1
    if n != expected:
        raise ValueError(
            f"log entry is {seq_display(n)} but canon is at {seq_display(current)} — expected {seq_display(expected)}. "
            f"The proposal is a bid for {seq_display(n)}, and the bid is stale. Its creator offers it again: "
            f"reconcile (canon_diff, then canon_reconcile), read proposal_preview for `since_bid`, then call "
            f"proposal_rebid(proposal_id, note).")
    # A land ADDS its log entry. The seq is the expected one, yet canon already holds this path:
    # the land that wrote it has no state tag (its tag step failed), so canon's seq did not advance
    # and the same number is expected twice. Landing now would rewrite that land's story.
    try:
        store.read_blob_at(base, path)
        held = True
    except (PathNotFound, RefNotFound):
        held = False
    if held:
        raise ValueError(
            f"canon already holds {path}, and a land never rewrites a log entry. The land that wrote it "
            f"has no state tag, so canon's seq is one behind. The practitioner sets the tag "
            f"(OPERATIONS.md, Troubleshooting: a land prints a warning); then this proposal's creator "
            f"offers it again (proposal_rebid).")
    return seq


def index_land(store, index, embedder, landed_oid: str, failed: list | None = None) -> int:
    """Index ONLY what a land changed — the gate's hot path. A full reindex is O(corpus) and the
    practitioner waits on it at every stamp; a land knows its own changed paths, so the steady
    state is O(change). Position semantics match `_canon_positions` exactly: the land's paths take
    the new spine position (newest touch wins), and every older row's position is already stable
    (oldest = 1 anchoring means adding a commit shifts nothing). `reindex_from_git` remains the
    recovery / migration / model-swap path. An entry the index cannot take is set aside (`failed`
    receives it) and the rest of the land is indexed. The diff is asked for strictly: a diff git
    could not make raises, and is never read as a land that changed nothing."""
    changed = store.changed_paths(f"{landed_oid}^1", landed_oid, strict=True)
    spine_pos = len(store.rev_list(landed_oid))          # first-parent spine length = this land's position
    n = 0
    for path in changed:
        if not path.endswith(".md"):
            continue
        try:
            envelope, body = entry_store.read_at(store, landed_oid, path)
            author = envelope.get("origin_author") or ""
            if not author and not envelope.get("provenance"):   # the introducer, as reindex derives it
                hist = store.history(store.canon_ref, path)     # (a copy with no author on record has none)
                author = hist[-1]["author"] if hist else ""
            env2 = dict(envelope)
            env2["instance_depth"] = spine_pos
            index_entry(index, embedder, ref=store.canon_ref, path=path, is_canon=True,
                        authoring_instance=author, content_oid=store.blob_oid(store.canon_ref, path),
                        envelope=env2, body=body)
        except Exception as err:                          # noqa: BLE001 — any one entry, for any reason
            _set_aside(failed, {"ref": store.canon_ref, "path": path}, err)
            continue
        n += 1
    return n


def land_and_record(store, index, embedder, audit, prepared, approval, *,
                    origin: int = CHAT_ERA_FREEZE) -> dict:
    """The practitioner's promotion routine — NOT a model-facing tool (landing is the human gate).
    Validates the proposal's log entry + seq monotonicity, lands the approved merge, audit-logs it,
    tags the merge commit state/<seq>, reindexes, and anchors the audit head into git.

    Everything before `land_merge` may refuse the land. Nothing after it may: canon has moved, and
    an error raised from here would tell the practitioner "not landed" about a land that happened.
    So each later step runs on its own. A step that fails is named in `warnings` and on stderr,
    and the steps after it still run (the audit anchor is written even when the index is not)."""
    seq = validate_log_entry(store, prepared, origin)
    r = store.land_merge(prepared, approval)
    warnings = []

    def step(name, fn, repair=None):
        try:
            return fn()
        except Exception as err:                          # noqa: BLE001 — see the docstring
            w = {"step": name, "error": f"{type(err).__name__}: {err}"}
            if repair:
                w["repair"] = repair
            warnings.append(w)
            _say(f"stasima: land {r.oid[:12]} has moved canon; step '{name}' failed: "
                 f"{type(err).__name__}: {err}")
            return None

    def audit_row():
        # The one row that says who approved this land and on what evidence; the airlock reads a
        # proposal as landed from it, and nothing rebuilds it from git. So it is tried three times.
        for attempt in range(3):
            try:
                return audit.append(approval.approved_by, "land_merge", target_ref=prepared.into,
                                    op_id=f"land-{r.oid[:12]}", result_oid=r.oid,
                                    detail={"proposal": prepared.proposal_ref, "seq": seq})
            except Exception:                             # noqa: BLE001
                if attempt == 2:
                    raise
                time.sleep(0.05 * (attempt + 1))

    step("audit", audit_row)
    # Without the tag canon's seq does not advance. The validator refuses a second log entry at
    # the same seq (see validate_log_entry), so the next land stops there until the tag is set.
    step("tag", lambda: store.tag(f"state/{seq}", r.oid),
         repair=f'git --git-dir "{store.git_dir}" tag state/{seq} {r.oid}')
    unindexed = []
    step("index", lambda: index_land(store, index, embedder, r.oid, failed=unindexed))  # O(change)
    warnings.extend({"step": "index", "path": f["path"], "error": f["error"]} for f in unindexed)
    anchor = step("anchor", lambda: anchor_audit_head(store, audit))
    out = {"landed": r.oid, "seq": seq, "display": seq_display(int(seq, 16)), "anchor": anchor}
    if warnings:
        out["warnings"] = warnings
    return out
