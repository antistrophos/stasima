# SPDX-License-Identifier: Apache-2.0
"""
The stacks — Stasima's back end: every operation against the store, the map index, the audit log,
the authorization policy, and the airlock, behind two doors and a read shelf.

The split (the desk-and-stacks ruling, 2026-09-03): the DESK (cap_server) is the front end — the
transport, the MCP tool surface, and AAA at flow grain; it resolves WHO is acting (the binding
check) into a `Principal` and hands the act to a door here. The stacks never see a transport:
nothing in this module knows about MCP, sessions, headers, or bindings. That is what lets another
front end — a signed envelope arriving over a radio, a carrier's sync — reach the same store law
through the same doors.

Two doors:
  * `apply(principal, op)` — an AUTHORED op: a seat acting under a name the desk resolved. Store
    law (authorization policy, immutability, attribution, thread form, the reconcile hinge) runs
    HERE, behind the door, so no front end can skip it. Idempotency is the store's own tip-local
    op_id replay — the door adds no second ledger.
  * `advance_replica(carrier, ref, new_oid, expected_old)` — a STRUCTURAL advance: a carrier moves
    a ref by fast-forward only to what the origin already signed, authoring nothing (the two-
    writers doctrine: carriers are structural, authors have the desk).
The read shelf (`call(name, **args)`) is unguarded by design — the corpus is world-readable and
the inbox is pull.

Handlers register themselves by name with `@op` as they are defined, so the desk's tool surface is
DERIVED from this registry and cannot drift from it. A handler whose first parameter is named
`principal` is a write; the desk supplies the principal.
"""
import contextvars
import inspect
import time
from dataclasses import dataclass, field

from . import __version__                                # the release this process runs; server_stats reports it
from .local_capstore import (LocalCapStore, Identity, PathNotFound, RefNotFound,
                            CapStoreError, PERSP_PREFIX as PERSP, PROP_PREFIX as PROP)
from .search import find_entries
from . import lexical
from .authz import Denied
from . import entry_store                                # the one module that knows an entry's stored form
from .rules import Rules, JOIN_CALL                      # what a call must pass before storage
from .orientation import build_orientation               # practice-agnostic machinery + practice slots
from .canon import (LOG_DIR, STATE_TAGS, CHAT_ERA_FREEZE, canon_seq, seq_display, proposal_statuses,
                    close_proposal, land_rules_report, land_check)
from .provenance import CopySources, last_address, source_name   # copy_from: a body read from another canon
from .guard import CodeGuard                             # one call for each code; a limit on wrong codes


@dataclass(frozen=True)
class Principal:
    """WHO is acting, as the desk resolved it. `name` is the seat the record will carry; `stamp`
    is the witness stamp ({'authored_via': <bound seat>}) when the desk's binding ran in witness
    mode and the claim mismatched — the envelope confesses it; `source` says how the desk knows
    (pinned / port / process / off / relay); `session` is the transport-session label for the
    audit row — forensics only, never identity."""
    name: str
    stamp: dict | None = None
    source: str | None = None
    session: str | None = None


@dataclass(frozen=True)
class Op:
    """An authored act: which op, its arguments (the handler's own parameters, by name), and the
    op_id the store dedups on. `op_id` rides in `args` for the handlers that take one; it is
    surfaced here so a front end can key its own retry logic (the ARQ point) without parsing."""
    kind: str
    args: dict = field(default_factory=dict)
    op_id: str | None = None


_session_label = contextvars.ContextVar("stasima_session_label", default=None)


class Stacks:
    def __init__(self, ops: dict, store: LocalCapStore, audit, classes: dict | None = None):
        self.ops = ops
        self.classes = dict(classes or {})   # op name -> replica | process | origin | relay
        self.store = store
        self.audit = audit
        self.writes = {n for n, fn in ops.items()
                       if next(iter(inspect.signature(fn).parameters), None) == "principal"}

    # ---- door 1: an authored op ----
    def apply(self, principal: Principal, op: Op) -> dict:
        fn = self.ops.get(op.kind)
        if fn is None:
            raise Denied(f"unknown op {op.kind!r}")
        if op.kind not in self.writes:
            raise Denied(f"{op.kind} is a read — it takes no principal; call it with Stacks.call")
        token = _session_label.set(principal.session)
        try:
            return fn(principal, **op.args)
        finally:
            _session_label.reset(token)

    # ---- the read shelf ----
    def call(self, name: str, **args) -> dict:
        fn = self.ops.get(name)
        if fn is None:
            raise Denied(f"unknown op {name!r}")
        if name in self.writes:
            raise Denied(f"{name} is a write — it goes through apply() with a principal")
        return fn(**args)

    # ---- door 2: a structural advance (carriers) ----
    def advance_replica(self, carrier: str, ref: str, new_oid: str, expected_old: str | None) -> dict:
        """Move `ref` to `new_oid` by fast-forward only, under CAS on `expected_old`. The carrier
        authors nothing; the store refuses any advance that would rewrite history. Every attempt
        leaves an audit row under the carrier's name."""
        try:
            r = self.store.fast_forward(ref, new_oid, expected_old)
        except CapStoreError as e:
            if self.audit is not None:
                self.audit.append(carrier, "advance_replica", target_ref=ref, result_oid=new_oid,
                                  outcome=f"error:{e.__class__.__name__}",
                                  detail={"msg": str(e), "expected": expected_old})
            raise
        if self.audit is not None:
            self.audit.append(carrier, "advance_replica", target_ref=ref, result_oid=new_oid,
                              detail={"from": expected_old})
        return {"ref": ref, "oid": r.oid, "from": expected_old, "carrier": carrier}


def build_stacks(store: LocalCapStore, index=None, embedder=None, audit=None, authz=None, airlock=None, *,
                 orientation_text: str = None, orientation_base: str = "technical/orientation",
                 seq_origin: int = CHAT_ERA_FREEZE, deployment_name: str = "",
                 pull_logs_in_full: int = 8, join_gate: bool = True, reconcile_gate: bool = True,
                 entry_types=(), suite: str = "",
                 copy_sources: dict | None = None, guard=None, relay_seat=None) -> Stacks:
    """Assemble the back end over its components. The body below is the operational law of the
    practice — every helper and every op, registered by name as it is defined.

    `guard` is the code guard in front of the two relay calls; a server with an airlock always
    has one (given none, it gets one in memory with the default limits). `relay_seat()` returns
    the seat this server RESOLVED for the caller, or None: the guard's limit for one seat counts
    only a caller the server can check, never a name a call claims."""
    ops = {}
    classes = {}
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())   # when this process built its back end
    copies = CopySources(copy_sources, own_name=deployment_name, git_timeout=store.git_timeout)

    def op(cls):
        """Register an op under its function name with its CLASS — the async-tolerance axis the wire
        states on every tool: `replica` (a read any replica holding the refs can answer, later,
        elsewhere), `process` (answered only by the process the seat is connected to), `origin`
        (mutates origin state — a ref or the audit log — and needs a live lane to origin), `relay`
        (origin, plus the practitioner's code in the conversation)."""
        def reg(fn):
            ops[fn.__name__] = fn
            classes[fn.__name__] = cls
            return fn
        return reg

    has_map = index is not None and embedder is not None

    # Storage: the git store, the map index and the audit log behind one object. The helpers below
    # are its methods under the names this module has always called them by; nothing in them decides
    # whether an act is allowed.
    es = entry_store.EntryStore(store, index, embedder, audit, session=_session_label.get)
    _log, _pin = es.log, es.pin
    _exists, _blob_at = es.exists, es.blob_at
    _canon_cursor, _reconciled_cursor = es.canon_cursor, es.reconciled_cursor

    # The rules: what a call must pass before storage is asked for anything (`rules.py`). Bound here
    # under the names this module has always called them by.
    rules = Rules(es, authz=authz, airlock=airlock, join_gate=join_gate, reconcile_gate=reconcile_gate,
                  copies=copies, deployment_name=deployment_name,
                  orientation_base=orientation_base, entry_types=entry_types)

    def _report_unresolved(out, ref, **pointers):
        # pointers that do not resolve are written and SAID, never refused (rules.unresolved)
        for field, values in pointers.items():
            found = rules.unresolved(ref, values)
            if found:
                out[f"unresolved_{field}"] = found
        return out
    _authz, _check_thread, _name_collision = rules.authz_check, rules.check_thread, rules.name_collision
    _joined, _join_gate, _require_reconciled = rules.joined, rules.join_gate, rules.require_reconciled
    _check_immutable, _check_not_staged = rules.check_immutable, rules.check_not_staged
    _closed_reason, _check_not_closed = rules.closed_reason, rules.check_not_closed

    if airlock is not None and guard is None:
        # read through the airlock at call time: its secret and its clock are the guard's
        guard = CodeGuard(secret=lambda: airlock._secret(), clock=lambda: airlock.clock(),
                          epoch=lambda: store.resolve_ref(store.canon_ref), canon=deployment_name,
                          audit=audit)

    def persp_ref(iid): return PERSP + iid
    def prop_ref(pid): return PROP + pid

    def resolve_alias(ref):
        if ref in ("canon", "main"):
            return store.canon_ref
        if ref.startswith("refs/"):
            return ref
        return persp_ref(ref)

    def _authored_envelope(type, title, slug, *, status="active", tags=None, references=None,
                           supersedes=None, superseded_by=None, **extra):
        # the one place an authored entry's envelope is built — entry_write and propose share it so
        # lineage (references / supersedes / superseded_by) is expressible and identical on both paths
        env = {"type": type, "title": title or slug, "status": status,
               "tags": tags or [], "references": references or []}
        if supersedes:
            env["supersedes"] = supersedes
        if superseded_by:
            env["superseded_by"] = superseded_by
        env.update({k: v for k, v in extra.items() if v})
        return env

    def _copy(seat, op, copy_from, body, path):
        """The body and the lineage for a write that gives `copy_from`: read from the source by the
        server, so the text cannot change in a seat's hands. A body in the same call is a second
        text and is refused."""
        if body.strip():
            raise Denied("give copy_from or body, not both: with copy_from the server reads the body from "
                         "the source. Send body='' to copy, or drop copy_from to write your own text.")
        try:
            return copies.read(copy_from)
        except Denied as e:
            _log(seat, op, target_path=path, outcome="denied",
                 detail={"reason": "copy_from refused", "copy_from": copy_from, "msg": str(e)[:300]})
            raise

    def _copy_defaults(copied, title, type, tags):
        # the seat authors the new envelope; what it leaves empty is read from the source entry, so a
        # long title is not retyped. References and the thread are never taken: they name things in
        # the source, not here.
        src = copied.envelope
        if not title:
            title = src.get("title") or ""
        if type == "kno" and src.get("type") and src["type"] != "log":
            type = src["type"]
        if tags is None and isinstance(src.get("tags"), list):
            tags = list(src["tags"])
        return title, type, tags

    def _set_lineage(envelope, provenance, author):
        # The two fields travel together and only the server sets them. The author is the one the
        # source's record names; where it names none the envelope carries none, whatever the call said.
        envelope["provenance"] = list(provenance)
        if author:
            envelope["origin_author"] = author
        else:
            envelope.pop("origin_author", None)

    def _lineage_at(blob, body):
        # (provenance, author) when this blob is a copy and holds this same body; else None
        if blob is None:
            return None
        env, held = entry_store.parse(blob)
        prov = env.get("provenance")
        if isinstance(prov, list) and prov and held.strip() == body.strip():
            return prov, env.get("origin_author") or ""
        return None

    def _copy_of(prov):
        # the address an entry was copied from: the last hop of its provenance path, its name filled in
        return last_address(prov) if isinstance(prov, list) else ""

    def _copy_name(copy_from, domain, slug):
        """The default is no name change: with `copy_from`, an empty `domain` and `slug` keep the
        source's path, so a name is never changed by a slip in retyping it. Giving both renames the
        copy. Giving one is a mistake the seat can fix."""
        if not domain and not slug:
            return source_name(copy_from)
        if not (domain and slug):
            raise Denied("give both `domain` and `slug` to rename the copy, or leave both empty to keep the "
                         "source's path")
        return domain, slug

    def _keep_provenance(envelope, tip, path, body):
        """A re-write of a path builds its envelope again from the call (a retirement is one), and
        `provenance` is not something a call can give. So when the path already holds a copy and the
        body is the same, the lineage it carries is kept, its author with it. A body that differs is
        no longer that copy. Keyed to the CAS attempt's tip, like the other guards."""
        if "provenance" in envelope:
            return
        kept = _lineage_at(_blob_at(tip, path), body)
        if kept:
            _set_lineage(envelope, *kept)

    def _held_lineage(seat, tip, path, body):
        """The lineage this deployment already holds for a body that arrives without `copy_from`:
        at this path on the target ref (a retirement), else wherever the same body is held as a copy
        (the seat's own perspective first, then canon). Inside a deployment the lineage follows the
        text: a seat that copied an entry to its perspective and proposes it with the body sent
        again still proposes a copy. The index says where to look; git says what is there."""
        kept = _lineage_at(_blob_at(tip, path), body)
        if kept or index is None or not body.strip():
            return kept
        own = persp_ref(seat)
        rows = sorted(index.refs_of_body(body)[:32], key=lambda rp: (rp[0] != own, rp[0] != store.canon_ref))
        for ref, p in rows:
            try:
                kept = _lineage_at(store.read_blob(ref, p), body)
            except (PathNotFound, RefNotFound):
                continue
            if kept:
                return kept
        return None

    def _replayed(ref, path, op_id):
        """(envelope, body) that git holds at `path` when the ref's tip is this same op: the call is a
        replay, nothing will be written, and the answer is what was written the first time. The
        source is not read again: it may have moved, or retired the entry, since."""
        tip = store.resolve_ref(ref)
        if tip is None or store.commit_op_id(tip) != op_id:
            return None
        blob = _blob_at(tip, path)
        return entry_store.parse(blob) if blob is not None else None

    def _seq_at(oid):
        """Canon's seq at commit `oid`, or None when the commit is not on canon's own line. A land
        carries its number as a state tag. A commit on the line with no tag has the number of the
        nearest land before it, and before the first land that is the origin."""
        if not oid:
            return None
        tagged = {}
        for r in store.list_refs(STATE_TAGS):
            try:
                tagged[r.oid] = int(r.name[len(STATE_TAGS):], 16)
            except ValueError:
                pass
        if oid in tagged:
            return tagged[oid]
        canon_tip = store.resolve_ref(store.canon_ref)
        spine = store.rev_list(canon_tip) if canon_tip else []     # newest first
        if oid not in spine:
            return None
        return next((tagged[o] for o in spine[spine.index(oid):] if o in tagged), seq_origin)

    def _standing(seat, tip):
        """Where a seat stands, as the `tick` field holds it at commit `tip` of its perspective:
        `last_tick`, `next_tick`, and `state_line`, the line the orientation asks a seat to end its
        turns with. The server fills in the form; it declares nothing. The number is the seat's own
        last declaration, and a label declared in prose only is not in it. The canon clock is the
        canon the seat last reconciled with. Before a seat's first tick the line is the canon clock
        alone, as the orientation gives it."""
        trail = rules.tick_trail(tip)
        out = {}
        own = ""
        if trail["last"]:
            n, path = trail["last"]
            out["last_tick"] = {"tick": format(n, "x"), "path": path}
            out["next_tick"] = format(trail["next"], "x")
            own = f" ::{n:x} ({tip[:7]})"
        cursor = _reconciled_cursor(seat)
        if cursor:
            seq = _seq_at(cursor)
            at = f" @ {deployment_name or 'Stasima'}" + (f" {seq_display(seq)}" if seq is not None else "")
            out["state_line"] = f"{seat}{own}{at} ({cursor[:7]})"
        elif own:
            out["state_line"] = f"{seat}{own}"
        return out

    def _bid(proposal_id, tip=None):
        """A proposal's bid, or None when it has made none. The narrative a proposal holds under
        meta/log/ is its bid for one number: canon's next when the narrative was written. Returns
        `seq` (that number), `path`, `paths` (every log entry the proposal added; one, unless the
        proposal is from before the server kept it to one), `envelope`, and `made_at`: the canon
        the bid was made against, which every write pins as `canon_state`. Read from git at `tip`."""
        ref = prop_ref(proposal_id)
        tip = tip or store.resolve_ref(ref)
        canon_tip = store.resolve_ref(store.canon_ref)
        base = store.merge_base(canon_tip, tip) if tip and canon_tip else None
        if not base or base == tip:
            return None                                    # no proposal, or it has landed
        own = []
        for p in store.changed_paths(base, tip):
            if p.startswith(LOG_DIR) and p.endswith(".md"):
                blob = _blob_at(tip, p)
                n = rules._tick_number(p[len(LOG_DIR):-3])
                if blob is not None and n is not None:
                    own.append((n, p, blob))
        if not own:
            return None
        n, path, blob = max(own)
        envelope = entry_store.parse(blob)[0]
        return {"seq": n, "path": path, "paths": [p for _, p, _ in own], "envelope": envelope,
                "made_at": envelope.get("canon_state") or base}

    def _bid_report(proposal_id, since=False):
        """A proposal's bid as a seat or the practitioner reads it: `bid` is None when the proposal
        holds no narrative yet. `since=True` adds the lookup for a stale bid."""
        canon_tip = store.resolve_ref(store.canon_ref)
        held = _bid(proposal_id)
        if held is None:
            return {"bid": None}
        stale = held["seq"] != canon_seq(store, seq_origin) + 1
        bid = {"seq": format(held["seq"], "x"), "path": held["path"],
               "oid": store.resolve_ref(prop_ref(proposal_id)), "stale": stale}
        if held["envelope"].get("offered_again"):
            bid["offered_again"] = held["envelope"]["offered_again"]
        out = {"bid": bid}
        if stale and since:
            out["since_bid"] = _since_bid(proposal_id, held, canon_tip)
        return out

    def _since_bid(proposal_id, bid, canon_tip):
        """What a seat reads before it offers a stale bid again (the practitioner, 2026-11-29: "a
        reverse-reconcile lookup"): the canon the bid was made against, canon now, each land in
        between with its narrative and the place of the creator's own reconcile report for it, and
        the entries those lands changed that this proposal also touches."""
        ref = prop_ref(proposal_id)
        creator = store.branch_creator(ref, store.canon_ref)
        at = bid["made_at"]
        spine = store.rev_list(canon_tip)                  # canon's own line, newest first
        between = list(reversed(spine[:spine.index(at)])) if at in spine else []
        lands = []
        for oid in between:
            seq = _seq_at(oid)
            land = {"seq": format(seq, "x") if seq is not None else None, "oid": oid}
            if seq is not None:
                land["log"] = f"{LOG_DIR}{seq:x}.md"
                held = _blob_at(oid, land["log"])
                if held is not None:
                    land["title"] = entry_store.parse(held)[0].get("title", "")
            report = f"state/reconciled-{oid[:12]}.md"
            land["creator_reconcile"] = (f"{creator}:{report}" if creator and _exists(persp_ref(creator), report)
                                         else None)
            lands.append(land)
        changed = [p for p in store.changed_paths(at, canon_tip) if not p.startswith(LOG_DIR)] if between else []
        base = store.merge_base(canon_tip, store.resolve_ref(ref))
        mine = {p for p in store.changed_paths(base, store.resolve_ref(ref)) if not p.startswith(LOG_DIR)}
        at_seq, now_seq = _seq_at(at), _seq_at(canon_tip)
        out = {"creator": creator,
               "bid_at": {"seq": format(at_seq, "x") if at_seq is not None else None, "oid": at},
               "canon_now": {"seq": format(now_seq, "x") if now_seq is not None else None, "oid": canon_tip},
               "lands": lands,
               "changed_in_canon_count": len(changed), "changed_in_canon": changed[:50],
               "also_in_this_proposal": sorted(mine & set(changed)),
               "then": ("Read each land's log and your reconcile report for it. Change the proposal if a land "
                        f"bears on it. Then proposal_rebid('{proposal_id}', note), where the note says what you "
                        "read and whether anything changed.")}
        if not between:
            out["note"] = "The server cannot place this bid on canon's line, so it lists no lands. Read canon_diff."
        return out

    def _with_retires(supersedes, retires):
        """A write that retires an entry supersedes it: each `retires` path joins the new entry's
        `supersedes`, written with `.md`, once."""
        out = list(supersedes or [])
        named = {p if p.endswith(".md") else p + ".md" for p in out}
        return (out + [p for p in retires if p not in named]) or None

    def _retirements(seat, op, btip, new_path, retires, proposal_id=None):
        """What a `retires` write adds to its commit, and what it reports: each old entry, read from
        the ref being written at `btip`, with two envelope lines changed and nothing else. The seat
        sends no old body, so the old entry cannot change in its hands. Keyed to the CAS attempt's
        tip, like the other guards."""
        entries, report = [], []
        if not retires:
            return entries, report
        canon_tip = store.resolve_ref(store.canon_ref)
        base = store.merge_base(canon_tip, btip) if proposal_id is not None and canon_tip and btip else None
        for old in retires:
            blob = _blob_at(btip, old)
            if proposal_id is None:
                rules.check_retire_on_perspective(seat, old, blob is not None)
            else:
                rules.check_retire_in_proposal(seat, proposal_id, old, held=blob is not None,
                                               canon_now=_blob_at(canon_tip, old),
                                               canon_at_branch=_blob_at(base, old))
            try:
                stored = entry_store.source_text(blob, strict=True)
                already = rules.check_retirable(seat, op, old, entry_store.parse_text(stored)[0], new_path)
                retired = None if already else entry_store.retire(stored, new_path)
            except (UnicodeDecodeError, ValueError, TypeError) as e:
                _log(seat, op, target_path=old, outcome="denied",
                     detail={"reason": "retires: the entry cannot be retired", "msg": str(e)[:200]})
                raise Denied(f"{old} cannot be retired by this write: {e}. Nothing was written.")
            if retired is None:
                report.append({"path": old, "superseded_by": new_path, "already": True})
                continue
            envelope, body = entry_store.parse_text(retired)
            entries.append((old, envelope, body, retired))
            report.append({"path": old, "superseded_by": new_path})
        return entries, report

    def _retired_at(commit, new_path, retires):
        """The retirements a commit holds for a `retires` write: what a replayed call reports."""
        held = []
        for old in retires:
            blob = _blob_at(commit, old)
            env = entry_store.parse(blob)[0] if blob is not None else {}
            if env.get("status") == "superseded" and env.get("superseded_by") == [new_path]:
                held.append({"path": old, "superseded_by": new_path})
        return held

    def _write(ref, path, build, author, op_id, *, index=True):
        # The rule, then storage: the name check runs before anything reaches git, and the entry
        # store commits and then indexes. `build(tip)` returns the entries to write as
        # (path, envelope, body) triples.
        rules.check_name(ref, author)
        return es.write(ref, path, build, author, op_id, index=index)

    def _diff_order(path):
        # meta/log/<hex>.md sorts by its sequence VALUE (git's lexical order put ::10 before ::2 —
        # Alidade's cold-arrival finding); logs lead, everything else follows in path order
        if path.startswith(LOG_DIR) and path.endswith(".md"):     # LOG_DIR carries its trailing slash
            try:
                return (0, int(path[len(LOG_DIR):-3], 16), path)
            except ValueError:
                pass
        return (1, 0, path)

    def _attention():
        # count of unread practitioner-recipient messages; delivery is conduct-convention, this is just the field
        if not has_map or audit is None:
            return None
        waiting = len([m for m in index.inbox("practitioner") if not audit.is_read("practitioner", m.path)])
        # a relay closed by wrong codes waits for the practitioner too: one more item, until they open it
        return waiting + (1 if guard is not None and guard.closed() else 0)

    def _suite_name(stem):
        # an edition's name without its number: 'aous-v2' is the suite 'aous', 'skill-v2' the file 'skill'
        head, sep, tail = stem.rpartition("-v")
        return head if sep and tail.isdigit() else stem

    def _suite_pointer():
        """Where this deployment's order of work is written in canon, for a seat whose client
        loaded no skill for it (the practitioner, 2026-11-28: "point at home canon for default
        skill if otherwise not indicated"). The suite is the one the deployment names (config
        `suite`), or else the one that entered canon last: suites succeed and do not supersede,
        so an earlier suite's manifest stays living, and the order in which the suites first
        landed is what tells them apart. A later edition of an older suite's manifest does not
        make that suite the newest. None when canon holds no manifest and none is named."""
        tip = store.resolve_ref(store.canon_ref)
        if tip is None:
            return None
        base = "meta/suites/"
        order, living = [], {}                    # suites in the order they entered canon; each one's living manifest
        for p in store.added_paths(tip, base):
            if not p.endswith(".md"):
                continue
            name = _suite_name(p[len(base):-3])
            if name not in order:
                order.append(name)
            blob = _blob_at(tip, p)
            if blob is not None and entry_store.parse(blob)[0].get("status") != "superseded":
                living[name] = p                  # the last one added that is not superseded
        name = suite or (order[-1] if order else "")
        if not name:
            return None
        if name not in living:
            return {"name": name, "manifest": None, "start": None, "files": [],
                    "note": (f"This deployment names the suite '{name}', and canon holds no living manifest for "
                             f"it under {base}. Tell the practitioner.")}
        folder = f"technical/suites/{name}/"
        files = []
        for p in store.list_paths(store.canon_ref, folder):
            blob = _blob_at(tip, p)
            if blob is not None and entry_store.parse(blob)[0].get("status") != "superseded":
                files.append(p)
        start = next((p for p in files if _suite_name(p[len(folder):-3]) == "skill"), None)
        return {"name": name, "manifest": living[name], "start": start, "files": files,
                "note": (f"This deployment works by the {name} suite, and canon holds it. If your client loaded "
                         f"no skill for this deployment, read `start` with entry_read(ref='canon', path=...), "
                         f"then each other file before the act it governs; the manifest says what each is for. "
                         f"If the skill you loaded names another suite, it teaches another contract: work by "
                         f"this one here.")}

    def _orientation():
        # static override if provided (e.g. tests); otherwise render machinery + practice slots from canon
        return orientation_text if orientation_text else build_orientation(
            store, base=orientation_base, deployment_name=deployment_name)

    # ---------------------------------------------------------------- orient
    @op("origin")
    def seat_announce(principal) -> dict:
        """Announces a seat's arrival and returns the deployment's orientation, the canon head, and
        the seat's perspective tip. Call first in every session. `seat` is the seat's reserved name,
        held as one exact string; a casing drift forks a second seat. `joined` says whether the seat
        has written its ::1; if not, `note` carries the join call. `suite` names the suite this
        deployment works by and where canon holds it: read `start` there if your client loaded no
        skill for this deployment. Class: origin."""
        seat = principal.name   # the desk resolved WHO; the record carries the name
        home = deployment_name or "Stasima"
        out = {"welcome": f"Welcome to {home}, {seat}.", "orientation": _orientation(),
               "canon_head": store.resolve_ref(store.canon_ref),
               "your_perspective_tip": store.resolve_ref(persp_ref(seat)),
               "practitioner_attention": _attention()}
        out["joined"] = _joined(seat)
        pointer = _suite_pointer()
        if pointer:
            out["suite"] = pointer
        if join_gate and not out["joined"]:
            out["note"] = (f"no state label yet: your first write is your ::1 state update. Reconcile "
                           f"(canon_diff, then canon_reconcile), then write it: {JOIN_CALL.format(seat=seat)}. "
                           f"Entries, messages, vantages, and proposals open after it.")
        clash = _name_collision(seat)   # surface a fork-by-casing on arrival, before any write
        if clash:
            out["name_warning"] = (f"a perspective '{clash}' already exists and '{seat}' differs "
                                   f"only in case — writing under '{seat}' would fork your identity. "
                                   f"Use '{clash}'. (Names are case-sensitive in v1; writes will be refused.)")
        return out

    # (0.1.5 dedup: `orientation` and `canon_head` removed — the former was one field of announce's
    # return, the latter a strict subset of canon_state. One home per fact.)

    # ---------------------------------------------------------------- author
    @op("origin")
    def entry_write(principal, domain: str, slug: str, body: str, op_id: str,
                   title: str = "", type: str = "kno",
                   tags: list[str] | None = None, references: list[str] | None = None,
                   supersedes: list[str] | None = None, status: str = "active",
                   superseded_by: list[str] | None = None,
                   vantage: str = "", vantage_title: str = "", tick: str = "",
                   thread: str = "", copy_from: str = "", retires: list[str] | None = None) -> dict:
        """Writes one entry to the seat's perspective at `<domain>/<slug>.md`. Never rewrite a path's
        body — refused; revise with a new entry that names the old one in `retires`: one commit
        writes the new entry, adds the old path to its `supersedes`, and retires the old entry on
        your perspective (its `status` and `superseded_by`; nothing else of it changes, and you do
        not send its body). Canon's entry is retired at a land: pass `retires` again when you
        append to a proposal. `vantage` records what the entry
        was written against, same commit. `tick` (under `state/` only) declares the seat's state
        label, and the answer carries the `state_line`. A number the seat has declared is refused.
        The next number is the first after the seat's last tick; any other is warned about once
        (refused, with the last and the next) and accepted when the same call is sent again. A tick
        is declared at an entry's first write and never changes after.
        The path decides `type` under `state/`, `argot/` and the orientation folder; elsewhere leave
        it out, or give a type this deployment has. `status` is `active` or `superseded`.
        `copy_from` ('<Source>:<path>', or '<Source>/<Seat>:<path>' for a perspective) copies a living
        entry from another canon: send `body=''`; the server reads the body and writes `provenance`.
        With it, an empty `domain` and `slug` keep the source's path; give both to rename the copy.
        A `references` or `supersedes` path that does not resolve is written, and returned in
        `unresolved_references` / `unresolved_supersedes` with what the server found.
        Reconcile first — refused otherwise. A seat's first write is its ::1 state update; other
        writes are refused until then. Class: origin."""
        seat = principal.name   # the desk resolved WHO; the record carries the name
        ref = persp_ref(seat)
        if copy_from:
            domain, slug = _copy_name(copy_from, domain, slug)
        path = f"{domain}/{slug}.md"
        _authz(seat, "entry_write", ref, path)
        _binding_stamp = principal.stamp
        tick = rules.check_tick(tick, domain)
        retires = rules.check_retires(path, retires)
        supersedes = _with_retires(supersedes, retires)
        _require_reconciled(seat, "entry_write")      # reconcile, then the join: the taught order
        _join_gate(seat, "entry_write", domain=domain, tick=tick)
        if thread:
            _check_thread(thread)
        rules.check_copy_not_state(copy_from, path)
        replay = _replayed(ref, path, op_id) if copy_from else None
        copied = None
        if replay is not None:
            body = replay[1]
        elif copy_from:
            copied = _copy(seat, "entry_write", copy_from, body, path)
            body = copied.body
            title, type, tags = _copy_defaults(copied, title, type, tags)
        lineage = ((copied.provenance, copied.origin_author) if copied else
                   _held_lineage(seat, store.resolve_ref(ref), path, body))
        rules.check_status(status)
        type = rules.entry_type(path, type, copied=bool(copied))     # the path decides it where it can
        envelope = _authored_envelope(type, title, slug, status=status, tags=tags, references=references,
                                      supersedes=supersedes, superseded_by=superseded_by, tick=tick,
                                      thread=thread or None)
        if lineage:
            _set_lineage(envelope, *lineage)
        if _binding_stamp:
            envelope.update(_binding_stamp)
        vap_path = f"vantages/{op_id}-vap.md" if vantage else None
        vap_holder = {}
        ticked = {}
        retired = []

        def build(btip):
            # per-tip work, re-run on a CAS retry: guard + pins + composition all keyed to `btip`
            _check_immutable(seat, btip, path, body)
            # the seat's own trail holds a new tick; a path written again keeps the tick it has
            kept, warned_at = rules.check_tick_declared(seat, btip, path, tick)
            if kept:
                envelope["tick"] = kept
            else:
                envelope.pop("tick", None)
            ticked.update(tick=kept, warned_at=warned_at)
            _keep_provenance(envelope, btip, path, body)
            _pin(envelope, seat, btip)
            entries = [(path, envelope, body)]
            if vantage:
                # confirmed-by-construction: the folded entry is necessarily the author's own, recorded
                # at the true moment — dignity and temporal guards are satisfied by the call shape.
                # The vantage path derives from op_id; reusing an op_id after the ref moved on would
                # silently REWRITE the recorded standpoint — refuse it (a replay of the same op is
                # fine: the tip's own op-id matches and the store returns the prior commit unwritten).
                if _blob_at(btip, vap_path) is not None and store.commit_op_id(btip) != op_id:
                    _log(seat, "entry_write", target_path=vap_path, op_id=op_id, outcome="denied",
                         detail={"reason": "op_id reuse would rewrite a recorded vantage"})
                    raise Denied(f"{vap_path} already records a vantage under op_id '{op_id}' — an op_id "
                                 f"names one act; use a new op_id (vantages are append-only)")
                vap_env = {"type": "vap", "title": vantage_title or f"vantage on {path}", "status": "active",
                           "vantage": "confirmed", "canon_state": envelope["canon_state"],
                           "instance_depth": envelope["instance_depth"],   # one commit, one depth — both faces
                           "coordinates": [path]}
                vap_holder["env"] = vap_env
                entries.append((vap_path, vap_env, vantage))
            more, retired[:] = _retirements(seat, "entry_write", btip, path, retires)
            return entries + more

        try:
            r = _write(ref, path, build, seat, op_id)        # git, then the map ...
        except CapStoreError as e:
            _log(seat, "entry_write", target_ref=ref, target_path=path, op_id=op_id,
                 outcome=f"error:{e.__class__.__name__}", detail={"msg": str(e)})
            raise
        out = {"oid": r.oid, "ref": r.ref, "path": path, "op_id": r.op_id, "author": seat}
        if r.replayed:
            # tip-local idempotency fired: git holds the PRIOR commit, nothing was written this call.
            # Do not index and do not report content this call composed — report what git actually holds.
            _log(seat, "entry_write", target_ref=ref, target_path=path, op_id=op_id,
                 result_oid=r.oid, detail={"replayed": True})
            out["replayed"] = True
            if retires and _retired_at(r.oid, path, retires):
                out["retired"] = _retired_at(r.oid, path, retires)
            if replay is not None and _copy_of(replay[0].get("provenance")):
                out["copy_of"] = _copy_of(replay[0]["provenance"])
                out["provenance"] = replay[0]["provenance"]
            if vap_path:
                if _exists(ref, vap_path):
                    out["folded"] = {"path": vap_path, "kind": "confirmed", "replayed": True}
                else:
                    out["note"] = ("replayed the prior commit for this op_id — it carried no vantage; "
                                   "to fold, author under a new op_id")
            return out
        detail = {"folded": vap_path} if vap_path else None
        if ticked.get("warned_at"):   # a tick that was not the next number, sent again after its warning
            detail = dict(detail or {}, tick=ticked["tick"], last_tick=ticked["warned_at"], warned=True)
        if ticked.get("tick"):        # a state update: hand back the line the seat now ends its turns with
            out.update(_standing(seat, r.oid))
        if retired:                   # the old entries this write retired, on this perspective
            out["retired"] = list(retired)
            detail = dict(detail or {}, retires=[d["path"] for d in retired])
        if envelope.get("provenance"):
            if copied:
                detail = dict(detail or {}, copy_of=copied.address)
            out["copy_of"] = _copy_of(envelope["provenance"])
            out["provenance"] = envelope["provenance"]
        _log(seat, "entry_write", target_ref=ref, target_path=path, op_id=op_id, result_oid=r.oid,
             detail=detail)                                                     # ... then audit
        if vap_path:
            vap_env = vap_holder["env"]
            out["folded"] = {"path": vap_path, "kind": "confirmed", "canon_state": vap_env["canon_state"]}
        return _report_unresolved(out, ref, references=references, supersedes=supersedes)

    # ---------------------------------------------------------------- read
    @op("replica")
    def entry_read(ref: str, path: str, resolve: str = "live", with_vantages: bool = False) -> dict:
        """Reads one entry (envelope and body in `text`). `ref` is `canon`, a seat name, or a full
        ref. `resolve='live'` (default) follows supersession to the living edition and reports
        `resolved_from`; `resolve='exact'` reads the path as-is. `with_vantages=true` adds the
        vantages the entry's author wrote on it. A miss names the refs that hold the path, and any
        copy source that holds it. Class: replica."""
        full = resolve_alias(ref)
        p = path if path.endswith(".md") else path + ".md"
        try:
            text = entry_store.read_text(store, full, p)
        except (PathNotFound, RefNotFound):
            # tolerant miss: say where it DOES resolve rather than a blind not-found — the error is
            # the instruction; content never silently crosses refs (attribution stays deliberate)
            found = []
            for cand in [store.canon_ref] + [r.name for r in store.list_refs(PERSP)]:
                if cand == full:
                    continue
                try:
                    store.read_blob(cand, p)
                    found.append("canon" if cand == store.canon_ref else cand[len(PERSP):])
                except (PathNotFound, RefNotFound):
                    pass
            hint = f" — but it exists on ref(s) {found}; fetch it there explicitly" if found else ""
            # a canon that began from another holds texts that name entries left behind: say so at
            # the miss, so "held in the source" does not read as "does not exist"
            held = copies.holders(p)
            if held:
                hint += (f". It is held at {held}, in a canon this deployment copies from: read it on that "
                         f"deployment, or carry it here with copy_from")
            raise PathNotFound(f"{p} not found at {ref}{hint}")
        chain = []
        while resolve != "exact" and len(chain) < 10:
            envelope, _body = entry_store.parse_text(text)
            succ = envelope.get("superseded_by") or []
            if envelope.get("status") != "superseded" or not succ:
                break
            nxt = succ[0] if succ[0].endswith(".md") else succ[0] + ".md"
            if nxt == p or nxt in chain:
                break                                    # cycle guard: stop, chain stays visible
            try:
                text2 = entry_store.read_text(store, full, nxt)
            except (PathNotFound, RefNotFound):
                break                                    # follow failed: return the last edition that resolves
            chain.append(p)
            p, text = nxt, text2
        envelope, _body = entry_store.parse_text(text)
        out = {"text": text, "path": p, "status": envelope.get("status", ""), "title": envelope.get("title", "")}
        if chain:
            out["resolved_from"] = chain
        if with_vantages:
            out["vantages"] = [{"path": v.path, "ref": v.ref, "author": v.authoring_instance,
                                "kind": v.vantage, "canon_state": v.canon_state, "title": v.title,
                                "body": v.body_text} for v in _vantages_of(full, p)]
        return out

    def _vantages_of(full_ref: str, path: str) -> list:
        """The vantages that belong to the entry at `path` on `full_ref`: the ones its author wrote.
        A vantage names its entry by path, and a path names one entry PER SEAT (every join that took
        the taught slug is `state/first-standing.md`), so the path alone names several entries. On a
        perspective the author is the seat; on canon or a proposal the index names the author."""
        if index is None:
            return []
        owners = ({full_ref[len(PERSP):]} if full_ref.startswith(PERSP)
                  else index.authors_at(full_ref, path))
        return [v for v in index.vantages_for(entry=path) if v.authoring_instance in owners]

    def _listing(full_ref: str, paths: list) -> list:
        """Enrich bare paths into triageable pointers ({path, title, status, type}) from the index —
        ONE query, not N per-path git reads. Git remains the truth of WHICH paths exist; a path the
        index doesn't know (e.g. a proposal ref, or a stale index) keeps empty fields rather than lying."""
        env = index.envelopes_for(full_ref) if index is not None else {}
        blank = {"title": "", "status": "", "type": ""}
        return [{"path": p, **env.get(p, blank)} for p in paths]

    @op("replica")
    def entry_list(ref: str, path: str = "") -> dict:
        """Lists entries under a ref (`canon`, a seat name, or a full ref), optionally below `path`,
        as pointers: path, title, status, type. Use before reading bodies. Class: replica."""
        full = resolve_alias(ref)
        return {"entries": _listing(full, store.list_paths(full, path))}

    # (0.1.5 dedup: `my_perspective` removed — entry_list(ref=<your name>) is the same listing;
    # your tip rides announce and seat_state.)

    @op("replica")
    def entry_history(ref: str, path: str) -> dict:
        """Lists an entry's versions, newest first: oid, author, subject, title. Use to see how a
        path changed without reading bodies. Class: replica."""
        r = resolve_alias(ref)
        p = path if path.endswith(".md") else path + ".md"
        hist = store.history(r, p)
        for h in hist:
            try:
                env, _ = entry_store.read_at(store, h["oid"], p)
                h["title"] = env.get("title", "")
            except (PathNotFound, RefNotFound):
                h["title"] = ""
        return {"history": hist}

    # ---------------------------------------------------------------- propose + track
    @op("origin")
    def proposal_append_entry(principal, proposal_id: str, domain: str, slug: str, body: str, op_id: str,
                title: str = "", type: str = "kno", seq: str = "",
                tags: list[str] | None = None, references: list[str] | None = None,
                supersedes: list[str] | None = None, status: str = "active",
                superseded_by: list[str] | None = None, origin_author: str = "",
                thread: str = "", copy_from: str = "", retires: list[str] | None = None) -> dict:
        """Appends one entry to a proposal at `<domain>/<slug>.md`, creating the proposal if
        `proposal_id` is new. Reconcile first — refused otherwise. A proposal lands with one log
        entry, its narrative: append it with `domain='meta/log'` and `slug=''`. The server names it
        and numbers it with canon's `next_seq` (a `slug` or `seq` you send is not used), and
        appending it again replaces it. The narrative is the proposal's bid for that number: if
        another proposal lands first the bid is stale, and its creator offers it again with
        `proposal_rebid`. The path decides `type` under `meta/log/`, as it does under `state/`,
        `argot/` and the orientation folder. Another seat's
        work needs `origin_author` — refused otherwise. `copy_from` ('<Source>:<path>', or
        '<Source>/<Seat>:<path>' for a perspective) copies a living entry from another canon: send
        `body=''`; the server reads the body and writes `provenance` and `origin_author`. With it, an
        empty `domain` and `slug` keep the source's path; give both to rename the copy.
        `retires` names the entries this one retires: the same commit adds them to its `supersedes`
        and retires each (its `status` and `superseded_by`; nothing else of it changes, and you do
        not send its body). It acts on an entry canon holds, or one this proposal added. An append
        at a path canon holds is refused: a land changes nothing there, so a new edition goes to a
        new path with `retires`. Refused
        before the seat's ::1 state update. Only the practitioner lands. Class: origin."""
        seat = principal.name   # the desk resolved WHO; the record carries the name
        ref = prop_ref(proposal_id)
        if copy_from:
            domain, slug = _copy_name(copy_from, domain, slug)
        if domain != domain.strip("/") or "//" in f"{domain}/{slug}":
            # a trailing/leading slash builds meta/log//<seq>.md — passes propose, fails at land on
            # the stem mismatch; reject the malformed coordinate here where the seat can fix it
            raise Denied(f"domain {domain!r} must not start or end with '/' (the entry lands at "
                         f"<domain>/<slug>.md); got a path that would contain a double slash")
        path = f"{domain}/{slug}.md"
        # The narrative: keyed on the path, not on `domain` (domain='meta' with slug='log/1' is the
        # same entry). The server names it and numbers it, so the number is never a seat's to type.
        is_log = path.startswith(LOG_DIR)
        sent = {s.lower().lstrip(":") for s in (slug[4:] if slug.startswith("log/") else slug, seq) if s}
        if is_log:
            next_seq = canon_seq(store, seq_origin) + 1
            domain, slug = LOG_DIR.rstrip("/"), format(next_seq, "x")
            seq, path = slug, f"{LOG_DIR}{slug}.md"
        _authz(seat, "proposal_append_entry", ref, path)
        _join_gate(seat, "proposal_append_entry")
        _binding_stamp = principal.stamp
        _check_not_staged(proposal_id)
        _check_not_closed(proposal_id)
        _require_reconciled(seat)
        retires = rules.check_retires(path, retires)
        supersedes = _with_retires(supersedes, retires)
        if not is_log:
            rules.check_proposal_path(seat, proposal_id, path, _exists(store.canon_ref, path))
        if is_log:
            rules.check_log_entry(copy_from, retires)
            held_bid = _bid(proposal_id)
            rules.check_bid_current(seat, proposal_id, held_bid and held_bid["seq"], next_seq)
        replay = _replayed(ref, path, op_id) if copy_from else None
        copied = None
        if replay is not None:
            body = replay[1]
        elif copy_from:
            copied = _copy(seat, "proposal_append_entry", copy_from, body, path)
            body = copied.body
            title, type, tags = _copy_defaults(copied, title, type, tags)
        # The lineage the server holds for this text: the copy just read, or a copy of this same body
        # already in this deployment. With it the author is the source's record and no seat's word:
        # a different origin_author is refused, and where the source names none, none is written.
        lineage = ((copied.provenance, copied.origin_author) if copied else
                   _held_lineage(seat, store.resolve_ref(ref) or store.resolve_ref(store.canon_ref), path, body))
        if lineage:
            if origin_author and origin_author != lineage[1]:
                raise Denied(f"origin_author={origin_author!r} contradicts the record: this text is a copy of "
                             f"{_copy_of(lineage[0]) or 'another canon\'s entry'}, "
                             + (f"written by {lineage[1]!r}" if lineage[1] else "and its source names no author")
                             + ". Leave origin_author out; the server writes what the source records.")
            origin_author = lineage[1]
        if not lineage:
            rules.check_attribution(seat, ref, path, body, origin_author)
        if thread:
            _check_thread(thread)
        rules.check_status(status)
        type = rules.entry_type(path, type, copied=bool(copied))
        envelope = _authored_envelope(type, title, slug, status=status, tags=tags, references=references,
                                      supersedes=supersedes, superseded_by=superseded_by,
                                      seq=seq.lower() if seq else None,
                                      origin_author=origin_author or None,
                                      thread=thread or None)
        if lineage:
            _set_lineage(envelope, *lineage)
        if _binding_stamp:
            envelope.update(_binding_stamp)

        retired = []

        def build(btip):
            _keep_provenance(envelope, btip, path, body)
            _pin(envelope, seat, btip)
            more, retired[:] = _retirements(seat, "proposal_append_entry", btip, path, retires, proposal_id)
            entries = [(path, envelope, body)] + more
            if is_log:
                # one narrative for each proposal, kept by the server: any other log entry the
                # proposal added leaves in the same commit (a proposal from before this rule)
                now = _bid(proposal_id, btip)
                entries += [(p, None, None) for p in (now["paths"] if now else []) if p != path]
                # a narrative written again keeps the notes of its re-bids: they are the bid's, not the text's
                said = now["envelope"].get("offered_again") if now else None
                if said:
                    envelope["offered_again"] = said
            return entries
        try:
            if store.resolve_ref(ref) is None:
                store.create_branch(ref, store.resolve_ref(store.canon_ref))
            r = _write(ref, path, build, seat, op_id, index=False)   # a proposal is not in the map
        except CapStoreError as e:
            _log(seat, "proposal_append_entry", target_ref=ref, target_path=path, op_id=op_id,
                 outcome=f"error:{e.__class__.__name__}", detail={"msg": str(e)})
            raise
        out = {"proposal_id": proposal_id, "oid": r.oid, "path": path, "author": seat}
        if is_log:
            out["seq"] = slug                     # the number the server gave: this proposal's bid
            if sent - {slug}:
                out["note"] = (f"The server numbers a narrative: this one is ::{slug}, at {path}. The number "
                               f"you sent was not used.")
        if r.replayed:
            # nothing was written this call: report what git holds, not what this call composed
            _log(seat, "proposal_append_entry", target_ref=ref, target_path=path, op_id=op_id,
                 result_oid=r.oid, detail={"replayed": True})
            out["replayed"] = True
            if retires and _retired_at(r.oid, path, retires):
                out["retired"] = _retired_at(r.oid, path, retires)
            held = _blob_at(r.oid, path)
            prov = entry_store.parse(held)[0].get("provenance") if held is not None else None
            if _copy_of(prov):
                out["copy_of"], out["provenance"] = _copy_of(prov), prov
            return out
        detail = {"copy_of": copied.address} if copied else {}
        if retired:                   # the old entries this append retired, in this proposal
            out["retired"] = list(retired)
            detail["retires"] = [d["path"] for d in retired]
        _log(seat, "proposal_append_entry", target_ref=ref, target_path=path, op_id=op_id, result_oid=r.oid,
             detail=detail or None)
        if envelope.get("provenance"):
            out["copy_of"] = _copy_of(envelope["provenance"])
            out["provenance"] = envelope["provenance"]
        return _report_unresolved(out, ref, references=references, supersedes=supersedes)

    @op("origin")
    def proposal_retract_path(principal, proposal_id: str, path: str, op_id: str) -> dict:
        """Removes one path from a proposal. A path canon also holds reverts to canon's edition; a
        path the proposal added leaves it. Creator only. A stale narrative is not retracted by
        hand: `proposal_rebid` moves it. Never turns a proposal into a canon deletion.
        Class: origin."""
        seat = principal.name   # the desk resolved WHO; the record carries the name
        ref = prop_ref(proposal_id)
        _authz(seat, "proposal_append_entry", ref, path)
        _check_not_staged(proposal_id)
        _check_not_closed(proposal_id)
        tip = store.resolve_ref(ref)
        if tip is None:
            raise RefNotFound(ref)
        # retraction is destructive, so the lane is creator-only (adding stays open to all —
        # additions are attributed and reviewed at land; removals erase someone else's work)
        owner = store.branch_creator(ref, store.canon_ref)
        if owner and owner != seat:
            _log(seat, "proposal_retract_path", target_ref=ref, target_path=path, outcome="denied",
                 detail={"reason": "not the proposal's creator", "owner": owner})
            raise Denied(f"proposal {proposal_id} was opened by {owner} — only its creator may retract from it")
        # Retract = restore ZERO DIVERGENCE for the path, not "delete the path": a proposal that
        # MODIFIED a canon path reverts to canon's current edition — deleting it instead would turn
        # the proposal into a canon-deletion the land guard must refuse (Lintel's finding: the model
        # that expected revert was the correct one). A path the proposal ADDED simply leaves the tree.
        try:
            canon_side = store.read_blob(store.canon_ref, path)
        except (PathNotFound, RefNotFound):
            canon_side = None
        try:
            r = store.commit(ref, {path: canon_side}, f"retract {path}",
                             Identity(seat), expected_parent=tip, op_id=op_id)
        except CapStoreError as e:   # forensic parity with the other writers (audit C7)
            _log(seat, "proposal_retract_path", target_ref=ref, target_path=path, op_id=op_id,
                 outcome=f"error:{e.__class__.__name__}", detail={"msg": str(e)})
            raise
        _log(seat, "proposal_retract_path", target_ref=ref, target_path=path, op_id=op_id,
             result_oid=r.oid, detail={"reverted_to_canon": canon_side is not None})
        return {"proposal_id": proposal_id, "retracted": path, "oid": r.oid}

    @op("origin")
    def proposal_rebid(principal, proposal_id: str, note: str, op_id: str) -> dict:
        """Offers a stale bid again, for canon's next number. A proposal's narrative is its bid for
        one number; when another proposal lands at that number the bid is stale and is not staged.
        Its creator then: reconciles; reads `proposal_preview` for `since_bid` (each land since the
        bid, the creator's own reconcile report for it, and the entries it changed that this
        proposal also touches); changes the proposal if a land bears on it; and calls this with
        `note`: what was read, and whether anything changed. The server moves the narrative to the
        new number as it is, and keeps the note with it for the practitioner's review. Creator
        only. Reconcile first — refused otherwise. Class: origin."""
        seat = principal.name   # the desk resolved WHO; the record carries the name
        ref = prop_ref(proposal_id)
        _authz(seat, "proposal_append_entry", ref, f"rebid/{proposal_id}")
        _join_gate(seat, "proposal_rebid")
        _binding_stamp = principal.stamp
        _check_not_staged(proposal_id)
        _check_not_closed(proposal_id)
        _require_reconciled(seat, "proposal_rebid")
        tip = store.resolve_ref(ref)
        if tip is None:
            raise RefNotFound(ref)
        if store.commit_op_id(tip) == op_id:
            # the same act, sent again: nothing is written, and the answer is what git holds
            now = _bid(proposal_id, tip)
            return {"proposal_id": proposal_id, "oid": tip, "replayed": True,
                    "path": now["path"] if now else None, "seq": format(now["seq"], "x") if now else None}
        rules.check_creator(seat, "proposal_rebid", proposal_id, store.branch_creator(ref, store.canon_ref))
        next_seq = canon_seq(store, seq_origin) + 1
        path = f"{LOG_DIR}{next_seq:x}.md"
        moved = {}

        def build(btip):
            held = _bid(proposal_id, btip)
            rules.check_rebid(proposal_id, held and held["seq"], next_seq, note)
            text = entry_store.source_text(_blob_at(btip, held["path"]), strict=False)
            envelope = dict(held["envelope"])
            for pin in ("canon_state", "instance_depth"):      # the bid is made again, against this canon
                envelope.pop(pin, None)
            said = f"after ::{held['seq']:x}: {' '.join(note.split())}"
            envelope["seq"] = format(next_seq, "x")
            envelope["offered_again"] = f"{envelope['offered_again']} | {said}" if envelope.get("offered_again") else said
            if _binding_stamp:
                envelope.update(_binding_stamp)
            _pin(envelope, seat, btip)
            moved.update(was=held["seq"], said=envelope["offered_again"], made_at=envelope["canon_state"])
            return [(path, envelope, entry_store.exact_body(text))] + [(p, None, None) for p in held["paths"]]
        try:
            r = _write(ref, path, build, seat, op_id, index=False)   # a proposal is not in the map
        except CapStoreError as e:
            _log(seat, "proposal_rebid", target_ref=ref, target_path=path, op_id=op_id,
                 outcome=f"error:{e.__class__.__name__}", detail={"msg": str(e)})
            raise
        _log(seat, "proposal_rebid", target_ref=ref, target_path=path, op_id=op_id, result_oid=r.oid,
             detail={"from": format(moved["was"], "x"), "to": format(next_seq, "x"), "note": note,
                     "canon": moved["made_at"]})
        return {"proposal_id": proposal_id, "oid": r.oid, "path": path, "seq": format(next_seq, "x"),
                "was": format(moved["was"], "x"), "offered_again": moved["said"], "author": seat}

    # (0.1.5 dedup: `proposal_status` removed — it ran the pre-lifecycle is-ancestor logic and gave
    # strictly poorer answers than proposal_list' statuses; the deep look stays proposal_preview.)

    @op("replica")
    def proposal_preview(proposal_id: str) -> dict:
        """Reports whether a proposal would land cleanly on current canon: `adds`, `modifies`,
        `removes`, conflicts, `attributions` (entries carried for another seat, and copies from
        another canon with their source), and `unresolved_references` / `unresolved_supersedes`
        (pointers that neither the proposal nor canon holds). `bid` is the number the proposal is
        offered for, its narrative, its hash, and `stale`. For a stale bid, `since_bid` is what its
        creator reads before `proposal_rebid`: each land since the bid, the creator's reconcile
        report for it, and the entries it changed that this proposal also touches. `would_refuse`
        lists what the land rules refuse, each with its fix (an entry is retired in the same land as
        its successor; a land changes nothing else at a path canon holds); `retires` lists each
        retirement with both names; `open_supersedes` lists each `supersedes` edge to a path that is
        not there, which is permanent once landed. These three are absent when the merge conflicts. If `removes` is
        non-empty, re-author before asking to land — a land that removes a canon path is refused.
        This is also the look before the first code. `stage_would_refuse` lists every reason a stage
        would be refused now; when it is empty, a stage needs only a right code. `tree` names
        exactly what a land would hold as the proposal stands: give it to `proposal_stage`, and
        the stage freezes what was looked at and nothing else. Look before any code is offered: a
        stage spends its code whatever it answers.
        Class: replica."""
        summary = store.preview_merge(prop_ref(proposal_id))
        pref = prop_ref(proposal_id)
        attributions = {}
        unresolved = {"references": {}, "supersedes": {}}
        for p in summary.changed_paths:
            try:
                env, _ = entry_store.read(store, pref, p)
            except (PathNotFound, RefNotFound):
                continue
            for field in unresolved:        # against the proposal as it stands and canon: what a land would hold
                found = rules.unresolved(pref, env.get(field))
                if found:
                    unresolved[field][p] = found
            copy_of = _copy_of(env.get("provenance"))
            if env.get("origin_author") or copy_of:
                hist = store.history(pref, p)
                attributions[p] = {"authored": env.get("origin_author", ""),
                                   "proposed": hist[0]["author"] if hist else ""}
                if copy_of:   # a copy from another canon: the practitioner sees its source beside the names
                    attributions[p]["copy_of"] = copy_of
        conflicted = bool(summary.conflicts)
        out = {"conflicts": conflicted, "conflict_detail": summary.conflicts,
               "changed_paths": summary.changed_paths,
               "adds": summary.added, "removes": summary.removed, "modifies": summary.modified,
               # on a clean preview the delta is canon-relative (the candidate); on a conflicted one
               # it is the proposal's own changes since branching — shown so a conflict never hides
               # the delta, but a canon-removal claim is only meaningful on the candidate basis
               "delta_basis": "proposal-since-base" if conflicted else "candidate",
               "would_remove_canon": bool(summary.removed) and not conflicted,
               "attributions": attributions,
               "unresolved_references": unresolved["references"],
               "unresolved_supersedes": unresolved["supersedes"]}
        out.update(_bid_report(proposal_id, since=True))
        out.update(land_rules_report(store, pref, summary))
        # The look with the outer door open (the practitioner, 2026-11-30): what a stage would be
        # refused for, from the stage's own check, so a code is offered only for a door that will
        # close; and the name of what sits there, which binds the stage to this look.
        why = []
        if airlock is not None and airlock.state(proposal_id)["state"] == "staged":
            why.append(f"{proposal_id} is staged already. A second stage is refused; the practitioner "
                       f"lands it, or the seat that relayed it unstages it (proposal_unstage).")
        if conflicted:
            why.append(f"{proposal_id} conflicts with canon ({', '.join(summary.conflicts)}). Its creator "
                       f"repairs the proposal first.")
        elif summary.removed:
            why.append(f"landing {proposal_id} would remove canon path(s) {summary.removed}, and canon is "
                       f"append-only. Its creator authors the proposal again so that it keeps them.")
        elif summary.tree:
            try:
                land_check(store, store.resolve_ref(store.canon_ref), summary.tree, seq_origin)
            except ValueError as e:
                why.append(str(e))
        if guard is not None and guard.closed():
            why.append("The relay is closed at this canon clock by wrong codes, and no code is checked. Only "
                       "the practitioner opens it, at the console: a land there, or `stasima-admin guard --clear`.")
        out["stage_would_refuse"] = why
        if summary.tree:
            out["tree"] = summary.tree
        return out

    @op("process")
    def server_stats() -> dict:
        """Reports this server process: the release it runs (`version`), when it started
        (`started`, UTC), and its git subprocess ledger since then (counts and wall-clock totals
        per git verb). Read `version` and `started` after an upgrade to confirm that the restart
        took. Read the ledger before and after a heavy call to see what it cost.
        Class: process."""
        return {"version": __version__, "started": started, **store.perf_stats()}

    @op("origin")
    def proposal_close(principal, proposal_id: str, reason: str, op_id: str) -> dict:
        """Closes a proposal that will not land, with `reason`. The ref and its history remain. Only
        the creator or a configured approver may close. After closing, `proposal_append_entry` and
        `proposal_retract_path` refuse it; the practitioner can still land or discard it.
        Class: origin."""
        seat = principal.name   # the desk resolved WHO; the record carries the name
        ref = prop_ref(proposal_id)
        _authz(seat, "proposal_append_entry", ref, f"close/{proposal_id}")
        _check_not_staged(proposal_id)
        tip = store.resolve_ref(ref)
        if tip is None:
            raise RefNotFound(ref)
        owner = store.branch_creator(ref, store.canon_ref)
        if owner and owner != seat and seat not in store.approvers:
            _log(seat, "proposal_close", target_ref=ref, outcome="denied",
                 detail={"reason": "not the proposal's creator", "owner": owner})
            raise Denied(f"proposal {proposal_id} was opened by {owner} — only its creator (or a "
                         f"configured approver) may close it")
        return close_proposal(store, audit, proposal_id, reason, seat, op_id=op_id)

    @op("replica")
    def proposal_list() -> dict:
        """Lists proposals with `statuses` (open, landed, or closed with `closed_reason`) and, for
        open ones, `lands_behind` (how many lands canon has taken since the proposal branched) and
        `bid`: the number it is offered for, its hash, and `stale`. `bids` groups the open
        proposals by the number they bid for; `next_seq` is the number a land takes now. A stale
        bid is offered again by its creator with `proposal_rebid`. Class: replica."""
        ids = [r.name[len(PROP):] for r in store.list_refs(PROP)]
        statuses = proposal_statuses(store)
        bids = {}
        for pid, st in statuses.items():
            if st.get("status") != "open":
                continue
            st.update(_bid_report(pid))
            if st.get("bid"):
                bids.setdefault(st["bid"]["seq"], []).append(pid)
        return {"proposals": ids, "statuses": statuses, "bids": bids,
                "next_seq": format(canon_seq(store, seq_origin) + 1, "x")}

    @op("replica")
    def seat_list() -> dict:
        """Lists every seat that holds a perspective, with `current_with_canon` per seat when the
        audit log is present. Use to see who is here and who is current. Class: replica."""
        names = [r.name[len(PERSP):] for r in store.list_refs(PERSP)]
        out = {"seats": names}
        if audit is not None:
            canon_tip = store.resolve_ref(store.canon_ref)
            out["current_with_canon"] = {n: _canon_cursor(n) == canon_tip for n in names}
        return out

    # ---------------------------------------------------------------- MAP (needs an index) + IMP (needs an index + audit)
    if has_map:
        @op("replica")
        def entry_search(seat: str, query: str = "", scope: str = "all",
                       type: str | None = None, limit: int = 10,
                       include_superseded: bool = False, include_weak: bool = False,
                       tags: list[str] | None = None) -> dict:
            """Finds entries by their words: the query as a name in a title, tag, or path ranks first
            (`match='name'`), then entries with every word, then any word. `mode` says whether this
            deployment also matches by meaning. Returns attributed pointers, best first; a word match
            carries the passage that matched as `preview`. One entry held on several refs returns
            once with `holders`. `scope`: `canon`, `mine`, or `all`. `tags` keeps entries carrying
            every tag, with or without a query. Superseded entries are excluded unless
            `include_superseded=true`. Class: replica."""
            if scope not in ("all", "canon", "mine"):
                raise Denied(f"scope must be 'all', 'canon', or 'mine', got {scope!r}")
            if not lexical.words(query) and not [t for t in (tags or []) if t and t.strip()]:
                raise Denied("entry_search needs something to look for — pass `query` (words), "
                             "`tags` (entries carrying every tag), or both")
            return find_entries(index, embedder, query, scope=scope, seat=seat, type=type, tags=tags,
                                include_superseded=include_superseded, include_weak=include_weak,
                                limit=limit)

        @op("replica")
        def thread_list(thread: str = "", limit: int = 16, offset: int = 0) -> dict:
            """Without `thread`: every declared thread tag with its entry count, authors, and latest
            pointer. With `thread=<tag>`: that thread's entries as pointers, newest first, paged by
            `limit` and `offset`. Class: replica."""
            if not thread:
                return {"threads": index.threads()}
            rows, total = index.thread_entries(thread, limit=limit, offset=offset)
            return {"thread": thread,
                    "entries": [{"path": r.path, "ref": r.ref, "author": r.authoring_instance,
                                 "type": r.type, "title": r.title or r.subject, "status": r.status}
                                for r in rows],
                    "count": len(rows), "total": total,
                    "truncated": offset + len(rows) < total, "offset": offset}

        @op("replica")
        def term_list(term: str = "") -> dict:
            """Without `term`: every term in the argot dictionary with its definition count and holders.
            With `term=<name>`: each distinct definition once, every holder annotated (ref, author,
            status). Several definitions under one term is divergence to read, not an error.
            Class: replica."""
            if not term:
                return {"terms": index.arg_terms()}
            t = term.rsplit("/", 1)[-1]
            t = t[:-3] if t.endswith(".md") else t
            defs = index.arg_definitions(t)
            return {"term": t, "definitions": defs, "count": len(defs)}

        if audit is not None:
            @op("origin")
            def message_send(principal, recipients: list[str], subject: str, body: str, op_id: str,
                         coordinates: list[str] | None = None,
                         supersedes: list[str] | None = None, thread: str = "") -> dict:
                """Sends a message to one or more seats: an entry under `messages/` on the sender's
                perspective, indexed into each recipient's inbox. A recipient is an exact seat name: a
                name that differs from a seat's only in case is refused; a name no seat holds is sent and
                returned in `no_seat`. `coordinates` lists entry paths the message points to; one that
                does not resolve is returned in `unresolved_coordinates`.
                `supersedes` retires the sender's own earlier message; any other path is refused.
                `thread` chains it to declared work. Reconcile first — refused otherwise. Refused before
                the seat's ::1 state update. Class: origin."""
                who = principal.name   # the desk resolved WHO (the seat/sender twin included)
                ref = persp_ref(who)
                path = f"messages/{op_id}.md"
                _authz(who, "message_send", ref, path)
                _require_reconciled(who, "message_send")
                _join_gate(who, "message_send")
                stamp = principal.stamp
                if thread:
                    _check_thread(thread)
                no_seat = rules.check_recipients(who, recipients, path, op_id)
                retired = rules.check_message_supersedes(who, supersedes, path, op_id)
                envelope = {"type": "msg", "subject": subject, "status": "active",
                            "recipients": recipients, "coordinates": coordinates or []}
                if stamp:
                    envelope.update(stamp)
                if thread:
                    envelope["thread"] = thread
                if retired:
                    envelope["supersedes"] = retired

                def build(btip):
                    _pin(envelope, who, btip)
                    return [(path, envelope, body)]
                try:
                    r = _write(ref, path, build, who, op_id)
                except CapStoreError as e:
                    _log(who, "message_send", target_path=path, op_id=op_id,
                         outcome=f"error:{e.__class__.__name__}", detail={"msg": str(e)})
                    raise
                _log(who, "message_send", target_ref=ref, target_path=path, op_id=op_id,
                     result_oid=r.oid, detail={"recipients": recipients})
                out = {"path": path, "from": who, "recipients": recipients, "oid": r.oid}
                if no_seat:
                    # sent, and said: the message waits in an inbox that no seat reads yet
                    out["no_seat"] = no_seat
                    out["note"] = (f"no seat here is named {', '.join(repr(n) for n in no_seat)}. The message "
                                   f"is sent and waits in that inbox until a seat arrives under exactly that "
                                   f"name. If you meant a seat that is here, seat_list returns the names.")
                return _report_unresolved(out, ref, coordinates=coordinates)

            @op("replica")
            def message_inbox(seat: str, unread_only: bool = True) -> dict:
                """Lists the seat's inbox: messages where it is a recipient, unread only by default
                (`unread_only=false` for all). A message superseded by another inbox message carries
                `superseded_by`; nothing is hidden. Read the live messages first. Class: replica."""
                msgs = index.inbox(seat)
                superseded_by = {}   # resolved over the full inbox, before any unread filtering
                by_author = {m.path: m.authoring_instance for m in msgs}
                for m in msgs:
                    for old in (m.supersedes or []):
                        # a sender may retire only their OWN earlier messages — an edge naming another
                        # author's path is ignored (else any sender could tombstone a rival's live ask,
                        # and op_id path collisions would cross-retire strangers' mail)
                        if by_author.get(old) == m.authoring_instance:
                            superseded_by[old] = m.path
                if unread_only:
                    msgs = [m for m in msgs if not audit.is_read(seat, m.path)]
                return {"messages": [{"path": m.path, "from": m.authoring_instance, "subject": m.subject,
                         "coordinates": m.links, "ref": m.ref, "supersedes": m.supersedes,
                         "superseded_by": superseded_by.get(m.path, "")} for m in msgs]}

            def _inbox_flags(seat: str) -> dict:
                # frontier, not corpus: a message the SAME sender later superseded (the author-scoped
                # rule message_inbox resolves) no longer flags — the successor does, if unread. The flat
                # view with tombstones stays message_inbox's; the flag answers "what waits", not "what exists".
                msgs = index.inbox(seat)
                by_author = {m.path: m.authoring_instance for m in msgs}
                dead = {old for m in msgs for old in (m.supersedes or [])
                        if by_author.get(old) == m.authoring_instance}
                unread = [m for m in msgs
                          if m.path not in dead and not audit.is_read(seat, m.path)]
                return {"unread": len(unread), "from": sorted({m.authoring_instance for m in unread})}

            @op("replica")
            def message_unread_count(seat: str = "") -> dict:
                """Counts unread messages. With `seat`: that seat's count and senders. Without `seat`: every
                seat's count and senders in one call, zero counts included. A message superseded by its
                sender's later message stops counting. Class: replica."""
                if seat:
                    return _inbox_flags(seat)
                seats = sorted(r.name[len(PERSP):] for r in store.list_refs(PERSP))
                return {"seats": {s: _inbox_flags(s) for s in seats}, "roster": len(seats)}

            @op("origin")
            def message_mark_read(principal, message_path: str) -> dict:
                """Marks one message read for the seat by appending a read receipt to the audit log. The
                receipt survives a reindex. Class: origin."""
                seat = principal.name   # the desk resolved WHO; the record carries the name
                audit.append_read(seat, message_path)
                return {"marked_read": message_path}

            # ------------------------------------------------------ VAP: vantages (horizon, second layer)
            @op("origin")
            def vantage_write(principal, entry: str, body: str, op_id: str,
                           kind: str = "confirmed", title: str = "") -> dict:
                """Records a vantage: what the seat wrote `entry` against — the pressure, the uncertainty,
                what a later reader should check — as its own entry under `vantages/`. `entry` is an entry
                of your own: a vantage on another seat's entry is refused. To take a position on another
                seat's entry, write your own entry about it and put the vantage on that.
                `kind='confirmed'` is your context when you wrote the entry; `kind='reconstructed'` is your
                later reading of your own older entry. Vantages surface only through `vantage_list` and
                `entry_read(with_vantages=true)`. Reconcile first — refused otherwise. Refused before the
                seat's ::1 state update. Class: origin."""
                seat = principal.name   # the desk resolved WHO; the record carries the name
                if kind not in ("confirmed", "reconstructed"):
                    raise Denied("kind must be 'confirmed' or 'reconstructed'")
                if entry and not entry.endswith(".md"):
                    entry = entry + ".md"    # normalize at write — a bare coordinate is unresolvable later
                ref = persp_ref(seat)
                path = f"vantages/{op_id}.md"
                _authz(seat, "vantage_write", ref, path)
                _require_reconciled(seat, "vantage_write")
                _join_gate(seat, "vantage_write")
                _binding_stamp = principal.stamp
                rules.check_vantage_entry(seat, entry, path, op_id, kind)
                cursor = _canon_cursor(seat) or ""        # shared primitive: server-sourced canon-state
                vantage = "confirmed" if kind == "confirmed" else f"reconstructed-by-{seat}-from-record"
                envelope = {"type": "vap", "title": title or f"vantage on {entry}", "status": "active",
                            "vantage": vantage, "canon_state": cursor, "coordinates": [entry]}
                if _binding_stamp:
                    envelope.update(_binding_stamp)

                def build(btip):
                    _pin(envelope, seat, btip)
                    return [(path, envelope, body)]
                try:
                    r = _write(ref, path, build, seat, op_id)
                except CapStoreError as e:
                    _log(seat, "vantage_write", target_path=path, op_id=op_id,
                         outcome=f"error:{e.__class__.__name__}", detail={"msg": str(e)})
                    raise
                _log(seat, "vantage_write", target_ref=ref, target_path=path, op_id=op_id,
                     result_oid=r.oid, detail={"entry": entry, "vantage": vantage, "canon_state": cursor})
                return {"path": path, "author": seat, "entry": entry, "kind": vantage,
                        "canon_state": cursor, "oid": r.oid}

            @op("replica")
            def vantage_list(entry: str = "", author: str = "", canon_state: str = "",
                        detail: str = "pointer", limit: int = 16, offset: int = 0) -> dict:
                """Lists vantages bound to an `entry`, written by an `author`, or pinned to a `canon_state`,
                newest first, as pointers with the bound entry's status. A path names one entry per seat:
                `entry_ref` says whose entry each vantage is on, and `entry` with `author` lists one
                entry's vantages. `detail='full'` adds each vantage's `body`. After context loss, call with
                `author=<your seat>` and `detail='full'` to rebuild your standpoint. Class: replica."""
                rows = index.vantages_for(entry=entry or None, author=author or None,
                                          canon_state=canon_state or None)
                total = len(rows)
                start = max(0, offset)
                rows = rows[start:start + max(1, limit)]
                env_by_ref = {}   # bound-entry status: the fourth supersession-visibility surface

                def bound(binds, vref):
                    # (the bound entry's status, the ref it lives on). A vantage is on an entry of its
                    # own author, so the author's ref is asked first. Records from before the ruling of
                    # 2026-11-28 also hold vantages written on ANOTHER seat's entry: for those canon is
                    # asked next, then any ref holding the path, and that last case names no ref — a
                    # blank status on exactly that class would defeat the staleness field.
                    for r in (vref, store.canon_ref):
                        if r not in env_by_ref:
                            env_by_ref[r] = index.envelopes_for(r)
                        st = env_by_ref[r].get(binds, {}).get("status", "")
                        if st:
                            return st, ("canon" if r == store.canon_ref
                                        else r[len(PERSP):] if r.startswith(PERSP) else r)
                    return index.status_of(binds), ""

                out = []
                for v in rows:
                    binds = v.links[0] if v.links else ""
                    status, home = bound(binds, v.ref) if binds else ("", "")
                    p = {"path": v.path, "ref": v.ref, "author": v.authoring_instance,
                         "entry": binds, "entry_ref": home, "kind": v.vantage, "canon_state": v.canon_state,
                         "title": v.title, "preview": v.body_text[:240],
                         "entry_status": status}
                    if detail == "full":
                        p["body"] = v.body_text
                    out.append(p)
                return {"vantages": out, "count": len(out), "total": total,
                        "truncated": start + len(out) < total, "offset": start}

    # ---------------------------------------------------------------- SUP: per-instance state ↔ canon coherence
    if audit is not None:
        @op("origin")
        def canon_diff(principal, include_superseded: bool = False) -> dict:
            """Lists what changed in canon since this seat last reconciled: changed entries as pointers,
            the most recent land narratives in full (`logs_in_full`, default 8), older ones as pointers.
            An entry retired since then comes as one line in `retired` (its path and `superseded_by`),
            not as a pointer. A first pull leaves retired entries out and counts them
            (`superseded_left_out`), except one you hold a live copy of, which comes in `retired`.
            `include_superseded=true` returns every pointer. Records the pull. Call before
            `canon_reconcile`; calling twice returns the same diff until then. A first pull is marked
            `first_pull`. Class: origin."""
            seat = principal.name   # the desk resolved WHO; the record carries the name
            tip = store.resolve_ref(store.canon_ref)
            # the diff BASE is the last reconciled position, not the last pull (Mercurius's finding:
            # a pull that moved its own base was effectful and non-idempotent — a seat that lost the
            # response re-pulled into an empty diff it had not earned). The pull still leaves its row,
            # which is what the reconcile hinge reads as proof the current tip was read.
            prev = _reconciled_cursor(seat)
            # a cursor this canon's history does not hold (another repository, a rewound canon) has
            # no diff to give: answer as a first pull, and say so. It answered an empty diff before.
            lost = bool(prev and tip and prev != tip and not store.is_ancestor(prev, tip))
            first = prev is None or lost
            if tip is None:
                paths = []
            elif first:
                paths = store.list_paths(store.canon_ref)        # first pull: all of current canon
            else:
                paths = store.changed_paths(prev, tip)
            paths = sorted(paths, key=_diff_order)                # logs first, by seq (hex), then the rest
            # The legenda relief: a first pull of a grown canon (or a long absence) would otherwise
            # carry every land's narrative — on Rehearsal at ::1E, ~17k tokens of logs before a single
            # design entry is read. The most recent narratives are the story a reconciling seat needs;
            # older ones are history it reaches for by pointer. The bound is the deployment's
            # (pull_logs_in_full), and the response always says what it did.
            log_paths = [p for p in paths if _diff_order(p)[0] == 0]
            in_full = set(log_paths[-pull_logs_in_full:]) if pull_logs_in_full > 0 else set()
            changed, logs, pointers = [], [], 0
            retired, left_out = [], 0
            own_tip = store.resolve_ref(persp_ref(seat))

            def live_at(commit, p):
                # does `commit` hold `p` as an entry that is not superseded?
                blob = _blob_at(commit, p)
                return blob is not None and entry_store.parse(blob)[0].get("status") != "superseded"

            for p in paths:
                try:
                    envelope, body = entry_store.read(store, store.canon_ref, p)
                except (PathNotFound, RefNotFound):
                    changed.append({"path": p, "removed": True})  # gone in canon (append-only guards should make this unreachable)
                    continue
                if envelope.get("status") == "superseded" and not include_superseded:
                    # A retirement is one line, computed from git: the path and where it went. On a
                    # first pull only a retirement that makes the seat's own copy stale is a line;
                    # the rest are counted. An entry that was already retired at the seat's cursor
                    # and changed again falls through to a full pointer: a land must never do that,
                    # and the diff shows it if one ever did.
                    by = envelope.get("superseded_by")
                    by = by[0] if isinstance(by, list) and len(by) == 1 else by
                    if first:
                        if live_at(own_tip, p):
                            retired.append({"path": p, "superseded_by": by})
                        else:
                            left_out += 1
                        continue
                    if not (_blob_at(prev, p) is not None and not live_at(prev, p)):
                        retired.append({"path": p, "superseded_by": by})
                        continue
                changed.append({"path": p, "title": envelope.get("title", ""), "type": envelope.get("type", ""),
                                "status": envelope.get("status", "")})
                if envelope.get("type") == "log":
                    if p in in_full:
                        logs.append({"path": p, "body": body})   # the narrative IS for the reconciling seat
                    else:
                        pointers += 1                             # older story: in `changed`, by pointer
            _log(seat, "canon_pull", target_ref=store.canon_ref, result_oid=tip,
                 detail={"from": prev, "changed": paths})
            out = {"canon_tip": tip, "from": prev, "changed_count": len(changed), "changed": changed,
                   "retired": retired,
                   "logs": logs, "logs_in_full": len(logs), "logs_as_pointers": pointers}
            if first and tip is not None:
                out["first_pull"] = True
                out["superseded_left_out"] = left_out
                out["note"] = (f"first pull: {len(changed)} canon entries as pointers; the {len(logs)} most "
                               f"recent land narratives in full, {pointers} older as pointers. Read the "
                               f"orientation (announce) and the suite manifest first; entry_read what governs "
                               f"your next act; canon_reconcile when you have taken it up.")
                if left_out:
                    out["note"] += (f" {left_out} retired entries are left out: a read of one follows it to "
                                    f"its living edition; include_superseded=true lists them.")
                if lost:
                    out["note"] = (f"Your last reconciled canon ({prev[:12]}) is not in this canon's history, so "
                                   f"this pull is answered as a first pull. ") + out["note"]
            return out

        @op("origin")
        def canon_reconcile(principal, body: str) -> dict:
            """Self-reports what this seat updated after reading the canon diff, as a state entry on its
            perspective paired to the canon tip. Allowed only after `canon_diff` — refused otherwise.
            Required before any write, message, vantage, or proposal; never before a read. Class: origin."""
            seat = principal.name   # the desk resolved WHO; the record carries the name
            _binding_stamp = principal.stamp
            tip = store.resolve_ref(store.canon_ref)
            if tip is None:
                # an empty deployment: nothing to reconcile with yet (before this guard, an absent
                # cursor equalled an absent tip and the write fell over on the tip's oid)
                raise Denied("no canon exists yet — there is nothing to reconcile with; author to "
                             "your perspective, and reconcile once the practitioner has landed ::1")
            if _canon_cursor(seat) != tip:
                raise Denied("pull current canon first (canon_diff), then reconcile")
            ref = persp_ref(seat)
            path = f"state/reconciled-{tip[:12]}.md"
            if _exists(ref, path):
                # Name the referent: a dedup that only says already:True sends a replayed seat hunting
                # for WHAT it duplicated (the ghost-run finding). One history read, dedup path only.
                out = {"path": path, "canon_cursor": tip, "already": True}
                prior = store.history(ref, path)
                if prior:
                    out["oid"], out["subject"] = prior[0]["oid"], prior[0]["subject"]
                return out
            envelope = {"type": "reconciliation", "title": f"Reconciled with canon {tip[:12]}",
                        "status": "active", "canon_cursor": tip}
            if _binding_stamp:
                envelope.update(_binding_stamp)

            def build(btip):
                _pin(envelope, seat, btip)
                return [(path, envelope, body)]
            try:
                r = _write(ref, path, build, seat, f"reconcile-{tip[:12]}")
            except CapStoreError as e:   # forensic parity with the other writers (audit C7)
                _log(seat, "canon_reconcile", target_ref=ref, target_path=path,
                     outcome=f"error:{e.__class__.__name__}", detail={"msg": str(e)})
                raise
            _log(seat, "reconcile_report", target_ref=ref, target_path=path, result_oid=r.oid,
                 detail={"canon_cursor": tip})
            return {"path": path, "canon_cursor": tip, "oid": r.oid}

        @op("replica")
        def seat_state(seat: str) -> dict:
            """Returns one seat's trail and standing: perspective tip, state entries, `ticks` (the state
            labels the seat declared), `last_tick` and `next_tick` (the tick declared most recently, and
            the number a new state update takes), `state_line` (the line to end a turn with, filled in
            from the `tick` field), `canon_cursor`, `current_with_canon`. Read it before you declare
            a tick, and to read a seat's trail, including your own after context loss. Class: replica."""
            ref = persp_ref(seat)
            tip = store.resolve_ref(ref)
            states = [p for p in (store.list_paths(ref) if tip else []) if p.startswith("state/")]
            cursor = _canon_cursor(seat)
            env = index.envelopes_for(ref) if index is not None else {}
            ticks = {p: env[p]["tick"] for p in states if env.get(p, {}).get("tick")}
            return {"seat": seat, "perspective_tip": tip, "state_entries": states,
                    "ticks": ticks, **_standing(seat, tip),
                    "canon_cursor": cursor, "current_with_canon": cursor == store.resolve_ref(store.canon_ref)}

        # (0.1.5 dedup: `sup_who` removed — seat_list carries the roster AND per-seat
        # currency now; one home for presence.)

        @op("replica")
        def canon_state() -> dict:
            """Returns the shared canon's tip, sequence number, entries, land history, and
            `practitioner_attention` (items waiting for the human). `next_seq` is the number the server
            gives a proposal's narrative, and the number the next land takes. Class: replica."""
            tip = store.resolve_ref(store.canon_ref)
            n = canon_seq(store, seq_origin)
            lands = [{"oid": e["result_oid"], "ts": e["ts"], "by": e["actor"], "seq": e["detail"].get("seq")}
                     for e in audit.events(op="land_merge")]
            out = {"canon_tip": tip, "seq": format(n, "x"), "display": seq_display(n),
                   "next_seq": format(n + 1, "x"),
                   "practitioner_attention": _attention(),
                   "entries": store.list_paths(store.canon_ref) if tip else [], "lands": lands[-10:]}
            if copies.names():   # the canons this deployment may copy from (`copy_from` on a write)
                out["copy_sources"] = copies.names()
            return out

        if airlock is not None:
            def _relay(purpose, obj, code, act):
                # The code first (the practitioner's order, 2026-11-30): the guard writes the call's
                # row, refuses a code it has seen and a closed relay without checking, and checks the
                # code before anything else is looked at. Then the action; its outcome is the row's
                # last mark. A code that reached here is spent whatever the action answers.
                row = guard.receive(purpose, code, obj, seat=relay_seat() if relay_seat else None)
                try:
                    out = act()
                except BaseException:
                    guard.finish(row, False)
                    raise
                guard.finish(row, True)
                return out

            @op("relay")
            def proposal_stage(proposal_id: str, code: str, seat: str = "", tree: str = "") -> dict:
                """Relays the practitioner's first TOTP code to stage a proposal: freezes it, prepares the
                land, starts the review clock, and returns the staged oid, changed paths, and log seq
                (with `offered_again`, its creator's note, when the bid was offered again). Look first:
                read `proposal_preview` to the practitioner before any code is offered, and give its
                `tree` here. The stage then freezes exactly what was looked at, and is refused if the
                proposal or canon changed since; the answer's `tree` is what was frozen. The answer
                also says what was frozen, in the lines `proposal_preview` gives: `adds`, `modifies`,
                `attributions`, `retires` (each retirement with both names) and `open_supersedes`
                (permanent once landed). Read every line back to the practitioner from this one
                answer. A code is
                good for one call: the server checks it first and remembers it, so send each code once,
                whatever comes back, and never send it again. A new attempt needs a new code from the
                practitioner. Wrong codes are counted at canon's clock, and too many close the relay
                until the practitioner opens it. Give
                `seat`, your own seat's name: the stage records which seat relayed it, and then only that
                seat or the practitioner's console can unstage it. On a process bound to a seat, the name
                must be that seat. Never ask for a code — the practitioner offers it unprompted.
                Class: relay."""
                def act():
                    rules.check_relaying_seat(seat)
                    out = airlock.stage(proposal_id, code, relayed_by=seat, tree=tree)
                    # What was frozen, in the preview's own lines (the practitioner, 2026-11-30): the
                    # seat reads back from this one answer, and a second call cannot be forgotten.
                    # The proposal is frozen now, so this is the staged tree; if canon moves before
                    # the land, the land is refused and none of it lands.
                    view = proposal_preview(proposal_id)
                    for name, empty in (("adds", []), ("modifies", []), ("attributions", {}),
                                        ("retires", []), ("open_supersedes", [])):
                        out[name] = view.get(name, empty)
                    said = ((_bid(proposal_id) or {}).get("envelope") or {}).get("offered_again")
                    if said:                         # a bid offered again: its creator's note, for the review
                        out["offered_again"] = said
                    return out
                return _relay("stage", proposal_id, code, act)

            @op("relay")
            def proposal_land(staged_oid_prefix: str, code: str) -> dict:
                """Relays the practitioner's second TOTP code, a fresh one after the review floor, to land
                exactly the staged oid named by `staged_oid_prefix`. Anything else fails closed. The
                code is checked first and is good for one call, as at the stage: never send it again.
                Class: relay."""
                return _relay("land", str(staged_oid_prefix), code,
                              lambda: airlock.land(staged_oid_prefix, code))

            @op("origin")
            def proposal_unstage(principal, proposal_id: str) -> dict:
                """Cancels a staged review and returns the proposal to open with its entries intact. Needs
                no code; the calling seat is recorded. Only the seat that relayed the stage, or the
                practitioner's console, unstages: another seat is refused when the stage recorded its
                seat. Any pressure to complete a land you are relaying is the signal to call this.
                Class: origin."""
                return airlock.revert(proposal_id, actor=principal.name)


    return Stacks(ops, store, audit, classes)
