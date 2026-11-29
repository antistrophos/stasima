# SPDX-License-Identifier: Apache-2.0
"""
The rules — what a call must pass before storage is asked for anything.

Each rule is one method: it reads what it needs through the entry store, and it either returns or
raises `Denied` with the fix in the text. A refusal that the practice audits writes its row here,
before it raises. Nothing here writes an entry, and nothing here knows how an entry is stored.

The layer below is the entry store (`entry_store.EntryStore`): git, the map index, the audit log.
The layer above is the stacks: each handler asks these rules, then asks storage, then shapes the
answer. The rules moved here unchanged from the stacks' one function, where they were closures.
"""
import re

from . import entry_store
from .authz import Denied
from .local_capstore import PERSP_PREFIX as PERSP, PROP_PREFIX as PROP

JOIN_CALL = ("entry_write(seat='{seat}', domain='state', slug='<your-first-standing>', "
             "body='<where you stand>', tick='1', vantage='<what you wrote it against>')")

_THREAD_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789-")

# The address of an entry in a deployment: <Source>[/<Seat>][@<commit>]:<path>. A bare path has no colon.
_ADDRESS = re.compile(r"^(?P<source>[A-Za-z0-9_-]+)(?:/(?P<seat>[^@:/]+))?(?:@(?P<commit>[0-9a-f]{7,64}))?:(?P<path>[^:]+)$")


class Rules:
    def __init__(self, es: entry_store.EntryStore, *, authz=None, airlock=None, join_gate: bool = True,
                 reconcile_gate: bool = True, copies=None, deployment_name: str = "",
                 orientation_base: str = "technical/orientation", entry_types=()):
        self.es = es
        self.store = es.store
        self.authz = authz
        self.airlock = airlock
        self.join_gate_on = join_gate
        self.reconcile_gate_on = reconcile_gate
        self.copies = copies                    # the canons this deployment copies from, to check an address
        self.deployment_name = deployment_name
        # where the path decides an entry's type (see `entry_type`)
        self.path_types = (("state/", "state"), ("argot/", "arg"), ("meta/log/", "log"),
                           (orientation_base.rstrip("/") + "/", "ori"))
        self.entry_types = tuple(entry_types or ())    # types the practitioner added (config `entry_types`)
        self._joined_cache = set()   # seats known to have joined — a join is never undone

    # ---------------------------------------------------------------- who may do what
    def authz_check(self, actor, op, ref=None, path=None):
        if self.authz is None:
            return
        try:
            self.authz.check(actor, op, ref, path)
        except Denied as e:
            self.es.log(actor, op, target_ref=ref, target_path=path, outcome="denied", detail={"msg": str(e)})
            raise

    # ---------------------------------------------------------------- names
    def name_collision(self, name):
        """An existing perspective whose name case-insensitively equals `name` but differs in exact
        casing — a drift that would FORK identity, since names are case-sensitive everywhere in v1
        (perspective ref, inbox recipient, cursor). Returns the existing canonical name, or None.
        (Full case-normalization lands with identity-binding in 1.1; this is the v1 loud-not-silent guard.)"""
        low = name.casefold()
        for r in self.store.list_refs(PERSP):
            existing = r.name[len(PERSP):]
            if existing != name and existing.casefold() == low:
                return existing
        return None

    def check_name(self, ref, author):
        """Before a write to a perspective: a name that differs from a seat's only in case would
        fork an identity, so it never reaches git."""
        if not ref.startswith(PERSP):
            return
        clash = self.name_collision(author)
        if clash:
            self.es.log(author, "name_collision", target_ref=ref, outcome="denied", detail={"existing": clash})
            raise Denied(f"a perspective '{clash}' already exists; '{author}' differs only in case "
                         f"and would FORK your identity (names are case-sensitive). "
                         f"Call seat_announce again as '{clash}' and use that exact string — one name, forever.")

    # ---------------------------------------------------------------- the thread tag
    @staticmethod
    def check_thread(tag):
        # Ref-safe by construction: a reserved tag must never mint a name the future thread-ref
        # registry (first-open-wins via ref creation, scry via the ref namespace) cannot hold.
        # Lowercase alnum + hyphens, starts alphanumeric, max 64. The VALUE semantics stay unruled
        # (reserve-the-field-rule-the-values); only the form is structure.
        if not tag or len(tag) > 64 or tag[0] == "-" or not set(tag) <= _THREAD_CHARS:
            raise Denied(f"thread= must be a ref-safe tag (lowercase a-z, 0-9, hyphens; starts "
                         f"alphanumeric; max 64), got {tag!r} — the tag becomes a ref name when the "
                         f"thread registry lands, and a form it cannot hold would poison the reservation")

    # ---------------------------------------------------------------- the join
    def joined(self, seat):
        """A seat has joined once its perspective holds any entry other than a reconcile report.
        For a seat arriving after the join gate, that first entry is its ::1 state update; a seat
        from before the gate has entries already and is never gated."""
        if seat in self._joined_cache:
            return True
        ref = PERSP + seat
        if not self.store.resolve_ref(ref):
            return False
        for p in self.store.list_paths(ref):
            if not p.startswith("state/reconciled-"):
                self._joined_cache.add(seat)
                return True
        return False

    def join_gate(self, seat, op, *, domain=None, tick=""):
        """The join. A seat's first write to its perspective is its ::1 state update; until it is
        written, every other write is refused with the join call in the refusal. Reads, canon_diff,
        and canon_reconcile stay open — the new ability first, then the rest (the practitioner's
        rule, 2026-09-06)."""
        if not self.join_gate_on or self.joined(seat):
            return
        if op == "entry_write" and domain == "state":
            try:
                if int(tick, 16) == 1:
                    return
            except ValueError:
                pass
        raise Denied(f"{seat} has no state label yet — a seat's first write is its ::1 state update, "
                     f"and {op} opens after it. Write it: {JOIN_CALL.format(seat=seat)}. Reads, "
                     f"canon_diff, and canon_reconcile are open now.")

    # ---------------------------------------------------------------- reconcile before authoring
    def require_reconciled(self, actor, op="proposal_append_entry"):
        """Before a seat authors anything, it must have reconciled with canon's CURRENT tip: a
        write, a message, a vantage, a proposal (the practitioner's ruling, 2026-11-28). A read is
        never refused for it, and neither are canon_diff and canon_reconcile themselves. One
        reconcile covers every act until canon lands again. A proposal has always required it;
        `reconcile_gate` switches the requirement off for the other writes, for a scratch server."""
        if op != "proposal_append_entry" and not self.reconcile_gate_on:
            return
        if self.es.audit is None:
            return
        tip = self.store.resolve_ref(self.store.canon_ref)
        if tip is None:
            return
        if not self.es.exists(PERSP + actor, f"state/reconciled-{tip[:12]}.md"):
            self.es.log(actor, op, target_ref=self.store.canon_ref, outcome="denied",
                        detail={"reason": "not reconciled with current canon", "canon_tip": tip})
            raise Denied(f"reconcile with current canon {tip[:12]} first (canon_diff, then canon_reconcile); "
                         f"{op} is refused until then. Reads are open.")

    # ---------------------------------------------------------------- a body never changes
    def check_immutable(self, actor, tip, path, new_body):
        # bodies are immutable; a same-path write with a different body must supersede to a new slug.
        # Keyed to the CAS attempt's tip (not the live ref): the guard's conclusion and the commit's
        # precondition hold on the SAME oid, so a concurrent commit cannot slip a body change between
        # the check and the write — the CAS fails instead, and the retry re-runs this guard.
        old = self.es.blob_at(tip, path)
        if old is not None:
            old_body = entry_store.parse(old)[1]
            if old_body.strip() != new_body.strip():
                self.es.log(actor, "entry_write", target_path=path, outcome="denied",
                            detail={"reason": "body immutable; supersede to a new slug"})
                raise Denied(f"{path} exists and an entry's body never changes — write a new slug that "
                         f"carries supersedes=['{path}'], then re-write {path} unchanged with "
                         f"status='superseded' and superseded_by=[<the new path>]")

    # ---------------------------------------------------------------- a proposal's state
    def check_not_staged(self, proposal_id):
        # a staged proposal is frozen for review — the airlock's chamber must hold exactly what was staged
        if self.airlock is not None and self.airlock.state(proposal_id)["state"] == "staged":
            raise Denied(f"proposal {proposal_id} is staged for review and frozen — the practitioner lands it, "
                         f"or call proposal_unstage, or let the stage expire")

    def closed_reason(self, proposal_id):
        # a proposal's closure is its tip commit's `close:` subject — terminal for SEAT operations
        # only (the gate stays sovereign: the practitioner may still land or discard anything)
        sub = self.store.tip_subject(PROP + proposal_id)
        return sub[len("close: "):] if sub.startswith("close: ") else None

    def check_not_closed(self, proposal_id):
        reason = self.closed_reason(proposal_id)
        if reason is not None:
            raise Denied(f"proposal {proposal_id} is closed ({reason}) — closed is final for seats; "
                         f"open a new proposal (the practitioner may still land or discard the closed one)")

    # ---------------------------------------------------------------- the declared tick
    @staticmethod
    def check_tick(tick, domain):
        """The form and the place of a declared tick; returns it in its stored form. Form and scope
        are structure (the shapes accepted at write); the VALUE is the seat's — never compared to
        prose or counted against history (declarations govern)."""
        if not tick:
            return tick
        tick = tick.lower().lstrip(":")
        if domain != "state":
            raise Denied("tick is allowed on state/ entries only (two-clock conventions v3, clause 5) — "
                         "declare the tick on a state/ entry, or drop the field")
        try:
            int(tick, 16)
        except ValueError:
            raise Denied(f"tick= must be a hex seq (e.g. '1a' — lowercase, no '::'), got {tick!r}")
        return tick

    # ---------------------------------------------------------------- where a copy may go
    @staticmethod
    def check_copy_not_state(copy_from, path):
        if copy_from and path.startswith("state/"):
            raise Denied("a state update is your own statement of where you stand; copy_from is refused "
                         "under state/. Write it yourself, and name the old one in its body if it matters.")

    # ---------------------------------------------------------------- a proposal's log entry
    @staticmethod
    def check_log_entry(slug, seq, copy_from):
        """A proposal's entry under meta/log/: its `seq` and its name. Keyed on the path by the
        caller, not on `domain`: domain='meta' with slug='log/1' is the same entry. Fail-fast at the
        seat that can fix it: without this, a malformed log entry sails through propose and the
        guard fires at LAND — making the practitioner the error-relay for a defect only the
        proposer can repair (Lintel's soak finding)."""
        s = (seq or "").lower()
        try:
            int(s, 16)
        except ValueError:
            raise Denied(f"a meta/log entry needs `seq` as lowercase hex (got {seq!r}) — canon_state "
                         f"shows next_seq; the land would refuse this later, so it is refused here")
        if slug != s:
            # case-sensitive: the land validator compares the filename stem to the (lowercased)
            # envelope seq, so 'meta/log/2F' with seq '2f' passes propose but fails at land —
            # exactly the practitioner-as-error-relay the fail-fast exists to prevent
            raise Denied(f"log slug {slug!r} must equal its lowercase-hex seq {s!r} (the entry "
                         f"lands at meta/log/{s}.md; uppercase or display '::' forms fail at land)")
        if copy_from:
            raise Denied("a proposal's log entry is the account of THIS land and is written for it; "
                         "copy_from is refused on meta/log. Copy an old narrative to another path.")

    # ---------------------------------------------------------------- another seat's work, carried
    def check_attribution(self, seat, ref, path, body, origin_author):
        """The cross-propose attribution guard: carrying another seat's work toward canon is a
        legitimate flow (curation) — carrying it SILENTLY is not. Two axes, both facts: the path
        already under another name, or the verbatim body anywhere. Refusing silence is structure;
        judging paraphrase-credit stays usage (meta/machinery-structure-instance-usage)."""
        index = self.es.index_db
        if index is None:
            return
        matched = {}                                     # author -> exemplar path
        for a in index.authors_of(path):
            if a and a != seat:
                matched.setdefault(a, path)
        for a, p in index.authors_of_body(body).items():
            if a and a != seat:
                matched.setdefault(a, p)
        if matched and not origin_author:
            who = "; ".join(f"{a} ({p})" for a, p in sorted(matched.items()))
            self.es.log(seat, "proposal_append_entry", target_ref=ref, target_path=path, outcome="denied",
                        detail={"reason": "cross-propose without origin_author", "matched": sorted(matched)})
            raise Denied(f"this content already exists under another seat's name — {who}. Carrying "
                         f"another seat's work toward canon requires origin_author=<seat> (attribution "
                         f"rides the envelope; the practitioner sees both names when landing). "
                         f"Silent reattribution is refused.")
        if origin_author and matched and origin_author not in matched:
            raise Denied(f"origin_author={origin_author!r} contradicts the record that triggered the "
                         f"guard — the matched author(s): {sorted(matched)}. Name the seat the content "
                         f"actually belongs to.")

    # ---------------------------------------------------------------- whose entry a vantage is on
    def check_vantage_entry(self, seat, entry, path, op_id, kind):
        """A vantage is the writer's own look inward, joined to the entry the writer sent: it is
        worth something only beside the entry it was written after. A seat has authority over its
        own branch, and that includes the vantages on its entries; a position on another seat's
        entry is an entry on the writer's own branch (the practitioner's ruling, 2026-11-28). So
        both kinds are refused on an entry the writer did not author. A path no seat holds is let
        through as before: nobody's entry is spoken for."""
        if entry and self.es.has_map:
            authors = self.es.index_db.authors_of(entry)
            if authors and seat not in authors:
                self.es.log(seat, "vantage_write", target_path=path, op_id=op_id, outcome="denied",
                            detail={"reason": "vantage on another's entry", "entry": entry, "kind": kind,
                                    "authors": sorted(authors)})
                raise Denied(f"{entry} is not your entry: its author is {', '.join(sorted(authors))}. "
                             f"A vantage is your own context on your own entry. To take a position "
                             f"on this one, write an entry of your own that references it and give "
                             f"that entry its vantage (entry_write with vantage=). To change its "
                             f"author's mind, send a message.")

    # ---------------------------------------------------------------- a message's header
    PRACTITIONER = "practitioner"   # the practitioner's inbox: a known name that has no perspective

    def check_recipients(self, sender, recipients, path, op_id):
        """A recipient is an exact seat name: the name is the inbox address, matched as one string.
        A name that differs from a seat's only in case (or by spaces around it) reaches an inbox
        nobody reads, so it is refused, and the refusal gives the name as the seat holds it. A name
        no seat holds is allowed, because a message may wait for a seat that has not arrived here;
        those names are returned so the sender is told. The check ran nowhere before: every name
        was accepted in silence."""
        if not recipients or any(not isinstance(r, str) or not r.strip() for r in recipients):
            self.es.log(sender, "message_send", target_path=path, op_id=op_id, outcome="denied",
                        detail={"reason": "no recipient, or a blank one"})
            raise Denied("a message has recipients, and only they see it: give `recipients` as a list of "
                         "one or more exact seat names (seat_list returns them)")
        seats = {r.name[len(PERSP):] for r in self.store.list_refs(PERSP)} | {self.PRACTITIONER}
        no_seat = []
        for name in recipients:
            if name in seats:
                continue
            near = sorted(s for s in seats if s.casefold() == name.strip().casefold())
            if near:
                self.es.log(sender, "message_send", target_path=path, op_id=op_id, outcome="denied",
                            detail={"reason": "recipient differs from a seat only in case or spacing",
                                    "given": name, "seat": near[0]})
                raise Denied(f"recipient {name!r} is not a seat here, and {near[0]!r} is. A seat's name is "
                             f"its inbox address, matched as one exact string: send to {near[0]!r}.")
            no_seat.append(name)
        return no_seat

    def check_message_supersedes(self, sender, supersedes, path, op_id):
        """`supersedes` on a message retires the SENDER'S OWN earlier message; returns the paths in
        their stored form. A path that is not a message on the sender's perspective was accepted
        and then ignored at every read, so the sender never learned the edge did nothing. It is
        refused."""
        out = []
        for p in supersedes or []:
            p = p if p.endswith(".md") else p + ".md"
            mine = p.startswith("messages/") and p != path and self.es.exists(PERSP + sender, p)
            if not mine:
                self.es.log(sender, "message_send", target_path=path, op_id=op_id, outcome="denied",
                            detail={"reason": "supersedes names no message of the sender's", "given": p})
                raise Denied(f"supersedes names {p}, which is not an earlier message you sent. A message "
                             f"retires only its sender's own earlier message: give that message's path, "
                             f"messages/<its op_id>.md, or leave `supersedes` out.")
            out.append(p)
        return out

    # ---------------------------------------------------------------- pointers that do not resolve
    def unresolved(self, ref, pointers):
        """What the server finds for each pointer that does not resolve: {pointer: finding}, empty
        when all resolve. A pointer is a path as an envelope holds it (`references`, `supersedes`, a
        message's `coordinates`), or the address of an entry in another deployment.

        REPORTED, never refused. A proposal may name an entry it has not appended yet, and a seat
        may name an entry it writes next. But an envelope cannot be changed afterwards, so the
        writer is told at once: a mistyped pointer is otherwise found by the first reader to
        follow it. A bare path resolves on the ref being written or in canon; it never names
        another seat's perspective."""
        out = {}
        where = "your perspective" if ref.startswith(PERSP) else "this proposal"
        for raw in pointers or []:
            if not isinstance(raw, str) or not raw.strip():
                continue
            m = _ADDRESS.match(raw)
            if m:
                finding = self._unresolved_address(raw, **m.groupdict())
            else:
                p = raw if raw.endswith(".md") else raw + ".md"
                if self.es.exists(ref, p) or self.es.exists(self.store.canon_ref, p):
                    continue
                finding = f"No entry at this path on {where} or in canon."
                seats = sorted(a for a in (self.es.index_db.authors_of(p) if self.es.index_db is not None else ()) if a)
                if seats:
                    finding += (f" A seat holds an entry at this path on its own perspective: {', '.join(seats)}. "
                                f"A bare path names your own entry or canon's, never another seat's.")
                held = self.copies.holders(p) if self.copies is not None else []
                if held:
                    finding += f" A canon this deployment copies from holds it: name it by its address, {held[0]}."
            if finding:
                out[raw] = finding
        return out

    def _unresolved_address(self, raw, source, seat, commit, path):
        p = path if path.endswith(".md") else path + ".md"
        if self.deployment_name and source == self.deployment_name:
            local = (PERSP + seat) if seat else self.store.canon_ref
            if commit:
                return None if self.es.blob_at(commit, p) is not None else f"This deployment holds no entry there at {commit[:12]}."
            return None if self.es.exists(local, p) else "This deployment holds no entry at that address."
        known = self.copies.names() if self.copies is not None else []
        if source not in known:
            return (f"It names {source!r}, which is not this deployment and not a canon it copies from "
                    f"(copy sources: {known or 'none'}), so the server cannot check it.")
        got = self.copies.holds(source, seat, commit, p)
        if got is None:
            return f"The source {source} could not be read, so the server cannot check it."
        return None if got else f"The source {source} holds no entry at that address."

    # ---------------------------------------------------------------- an entry's type and status
    # Types that a tool writes: a seat never gives them.
    TOOL_TYPES = {"msg": "message_send", "vap": "vantage_write", "reconciliation": "canon_reconcile"}
    # Types every deployment has. A deployment also has each type one of its entries already
    # carries, and each the practitioner lists in the config (`entry_types`).
    BASE_TYPES = frozenset({"kno", "ref", "map"})
    STATUSES = ("active", "superseded")

    def path_type(self, path):
        """The type the path decides, or None: an entry under `state/` is a state entry, one under
        `argot/` is a definition in the dictionary, one under `meta/log/` is a land's narrative, one
        under the orientation folder is an arrival slot."""
        for prefix, typ in self.path_types:
            if path.startswith(prefix):
                return typ
        return None

    def known_types(self):
        index = self.es.index_db
        held = index.types() if index is not None and hasattr(index, "types") else set()
        return (set(self.BASE_TYPES) | set(self.entry_types) | held) - set(self.TOOL_TYPES) - {t for _, t in self.path_types}

    def entry_type(self, path, type, *, copied=False):
        """The type an entry at `path` is written with. Where the path decides it, the server sets
        it and the seat's value is not asked for (the practitioner's ruling, 2026-11-28): the join
        as taught carries no type, and an argot entry written with none was missing from the
        dictionary. Elsewhere the type is one this deployment has. A type was free text before: a
        mistyped one made a new type in silence, and an envelope cannot be changed afterwards.
        A copy keeps the type its source gave it."""
        decided = self.path_type(path)
        if decided:
            return decided
        t = type or "kno"
        if copied:
            return t
        if t in self.TOOL_TYPES:
            raise Denied(f"type {t!r} is written by {self.TOOL_TYPES[t]}, never given: leave `type` out, or "
                         f"call {self.TOOL_TYPES[t]}")
        for prefix, typ in self.path_types:
            if t == typ:
                raise Denied(f"type {t!r} belongs to an entry under {prefix}, where the server sets it. "
                             f"{path} is not there: leave `type` out, or write the entry under {prefix}")
        known = self.known_types()
        if t not in known:
            raise Denied(f"type {t!r} is not a type this deployment has (it has: {', '.join(sorted(known))}). "
                         f"Leave `type` out for an ordinary entry. A new type is the practitioner's to add "
                         f"(config `entry_types`).")
        return t

    def check_status(self, status):
        """`status` is `active` or `superseded`. Search returns only `active`, and a read follows
        only `superseded` to its successor, so any other word hid an entry from both."""
        if status not in self.STATUSES:
            raise Denied(f"status must be 'active' or 'superseded', got {status!r}. To retire an entry, write "
                         f"its successor with supersedes=[<old path>], then write the old path again, "
                         f"unchanged, with status='superseded' and superseded_by=[<new path>].")

    # ---------------------------------------------------------------- the seat that relays a stage
    def check_relaying_seat(self, seat):
        """`proposal_stage` may name the seat that relays it. That name decides who may unstage, so
        it must be a seat that is here, in its exact casing: a mistyped name would hand the
        authority to a name nobody holds. Checked before the airlock is asked, so a refusal here
        never spends the practitioner's code. No name is allowed: the stage then records none, as
        every stage did before this rule."""
        if not seat:
            return
        seats = {r.name[len(PERSP):] for r in self.store.list_refs(PERSP)}
        if seat in seats:
            return
        near = sorted(s for s in seats if s.casefold() == seat.strip().casefold())
        if near:
            raise Denied(f"seat {seat!r} is not a seat here, and {near[0]!r} is. Give your seat's name as one "
                         f"exact string: seat={near[0]!r}. The practitioner's code was not used.")
        raise Denied(f"no seat named {seat!r} is here. `seat` on proposal_stage is your own seat's name; it "
                     f"records which seat relayed the stage. The practitioner's code was not used.")
