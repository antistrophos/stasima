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

# The calls that write toward canon. The switch that frees a scratch server from the reconcile
# requirement never frees these.
PROPOSAL_OPS = ("proposal_append_entry", "proposal_rebid")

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
        if op not in PROPOSAL_OPS and not self.reconcile_gate_on:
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

    # ---------------------------------------------------------------- one write supersedes whole
    @staticmethod
    def check_retires(path, retires):
        """The form of `retires`: the entries a write retires in favour of the entry it writes.
        Returns the paths as stored, with `.md`. The write adds each to the new entry's
        `supersedes`, so the pair is made in one commit (the practitioner, 2026-11-21: "retires
        and supersedes in one operation kind of like author and vantage in one operation")."""
        out = []
        for old in retires or []:
            p = str(old or "").strip()
            p = p if p.endswith(".md") else p + ".md"
            if p == ".md":
                raise Denied("`retires` holds an empty path. Give the path of the entry this one retires, "
                             "or leave `retires` out.")
            if p == path:
                raise Denied(f"an entry does not retire itself: `retires` names {path}, the path being written. "
                             f"Write the new edition at a new path and name the old one in `retires`.")
            if p.startswith(("messages/", "vantages/")):
                raise Denied(f"`retires` does not act under messages/ or vantages/ (got {p}). A message is "
                             f"retired by its sender's next message (`supersedes` on message_send); a vantage "
                             f"is never retired.")
            if any(c in p for c in ",[]") or "---" in p:
                raise Denied(f"`retires` cannot name {p!r}: a path that holds a comma, a bracket or '---' "
                             f"cannot be written in an envelope's list.")
            if p not in out:
                out.append(p)
        return out

    def check_retire_on_perspective(self, actor, old, held):
        """On a perspective a write retires the seat's own copy and nothing else: canon's entry is
        retired at a land. So the old path must be on the perspective."""
        if not held:
            self.es.log(actor, "entry_write", target_path=old, outcome="denied",
                        detail={"reason": "retires: the old path is not on the perspective"})
            raise Denied(f"{old} is not on your perspective, so there is no copy of yours to retire. Write this "
                         f"entry with supersedes=['{old}'] and no `retires`; then pass retires=['{old}'] when you "
                         f"append it to a proposal. Canon's entry is retired at the land. Nothing was written.")

    def check_retire_in_proposal(self, actor, proposal_id, old, *, held, canon_now, canon_at_branch):
        """In a proposal a write retires an entry canon holds, or one this proposal added. For an
        entry canon holds, canon's copy must be the one the proposal was cut from: the comparison is
        canon's tip against the proposal's branch point, never against the proposal's own copy, so
        the same call sent twice passes."""
        if canon_now is not None:
            if canon_at_branch != canon_now:
                self.es.log(actor, "proposal_append_entry", target_ref=PROP + proposal_id, target_path=old,
                            outcome="denied", detail={"reason": "retires: canon's entry changed after the proposal was cut"})
                raise Denied(f"{old} landed or changed in canon after proposal {proposal_id} was cut, so this "
                             f"proposal cannot retire it. Open a new proposal from current canon; "
                             f"proposal_retract_path does not repair this. Nothing was written.")
        elif not held:
            self.es.log(actor, "proposal_append_entry", target_ref=PROP + proposal_id, target_path=old,
                        outcome="denied", detail={"reason": "retires: neither canon nor the proposal holds the old path"})
            raise Denied(f"neither canon nor proposal {proposal_id} holds {old}. `retires` acts on an entry canon "
                         f"holds or one this proposal added. For an entry that is in neither, append with "
                         f"supersedes=['{old}'] and no `retires`. Nothing was written.")

    def check_retirable(self, actor, op, old, envelope, new_path):
        """An entry is retired once, in favour of one entry. Returns True when it is already
        retired in favour of the entry being written (the write then leaves it as it is, so a seat
        can send its successor again), False when it is still to be retired."""
        if envelope.get("status") != "superseded":
            return False
        by = envelope.get("superseded_by")
        by = by if isinstance(by, list) else [by] if by else []
        if by == [new_path]:
            return True
        self.es.log(actor, op, target_path=old, outcome="denied",
                    detail={"reason": "retires: the entry is already superseded", "superseded_by": by})
        raise Denied(f"{old} is already superseded" + (f", by {', '.join(by)}" if by else "") + ". An entry is "
                     f"retired once. Read it with entry_read (the read follows it to its living edition) and "
                     f"name that entry in `retires` instead. Nothing was written.")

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
    def _tick_number(text):
        """A tick as a number, or None when the text is not one. Only hex digits count: int() also
        reads '0x1a', '1_0' and a sign, and none of those is the form a seq is written in."""
        text = str(text or "").strip().lower().lstrip(":")
        if not text or set(text) - set("0123456789abcdef"):
            return None
        return int(text, 16)

    @staticmethod
    def check_tick(tick, domain):
        """The form and the place of a declared tick; returns it in its stored form: lower-case hex,
        no '::', no leading zero. Form and scope are structure (the shapes accepted at write). The
        VALUE is the seat's: it is never compared to prose and the server never counts it. What the
        server holds a new value to is the seat's own declared trail (`check_tick_declared`)."""
        if not tick:
            return tick
        if domain != "state":
            raise Denied("tick is allowed on state/ entries only (two-clock conventions v3, clause 5) — "
                         "declare the tick on a state/ entry, or drop the field")
        n = Rules._tick_number(tick)
        if n is None:
            raise Denied(f"tick= must be a hex seq (e.g. '1a' — lowercase, no '::'), got {tick!r}")
        return format(n, "x")

    def tick_trail(self, tip):
        """A seat's declared trail at commit `tip`, as the `tick` field holds it: `held` is
        {number: the path that first declared it}, `last` is (number, path) for the tick declared
        most recently, or None, and `next` is the first number after the last that the seat has not
        declared (None with no last). The order is the order the entries were first written, so a
        seat that declared a wrong number is held to it once, not from then on."""
        held, last = {}, None
        for text, path in self.es.ticks_at(tip):
            n = self._tick_number(text)
            if n is None:
                continue                                   # a field from before the form was checked
            held.setdefault(n, path)
            last = (n, path)
        nxt = None
        if last is not None:
            nxt = last[0] + 1
            while nxt in held:
                nxt += 1
        return {"held": held, "last": last, "next": nxt}

    def check_tick_declared(self, actor, tip, path, tick):
        """A seat declares its own clock and the server never moves it. The server holds a new
        declaration to the seat's own trail in two ways (the practitioner's rulings, 2026-11-28
        and 2026-11-29).

        The hard rule: a number the seat has declared is never declared again. The soft rule: the
        next number is the first one after the seat's last that it has not declared. Any other
        number is warned about once: the write is refused with the last and the next in the
        refusal, and the same number sent again is accepted. The warning is a row in the audit
        log (`tick_warning`), and the seat's most recent one is what is remembered: it frees that
        number against that last tick, and nothing else. With no audit log nothing can remember
        a warning, so none is given.

        Both rules read the `tick` field only. A label a seat declared in prose is not seen, so a
        seat whose field is behind its prose is warned once. A seat with no tick in the field has
        no last, and nothing to be held to; the join holds a new seat to 1.

        A tick belongs to the first write of its entry (the conventions' "no back-fill"). Writing
        a path again declares nothing: a call that gives no tick keeps what the path holds (a
        retirement sends the body again, and must not drop the number), and a call that gives
        another tick is refused. Without this the hard rule could be passed by rewriting an entry.

        Keyed to the CAS attempt's tip, like the body guard, so two writes of one number cannot
        both pass. Returns (the tick the entry carries, the last tick when the number came through
        after its warning or None)."""
        if not path.startswith("state/"):
            return tick, None
        old = self.es.blob_at(tip, path)
        if old is not None:
            raw = str(entry_store.parse(old)[0].get("tick") or "")
            held_n = self._tick_number(raw)
            if not tick:
                return raw, None
            if held_n is not None and int(tick, 16) == held_n:
                return tick, None
            has = f"declared ::{held_n:x}" if held_n is not None else "carries no tick"
            fix = f"Send tick='{held_n:x}', or leave `tick` out" if held_n is not None else "Leave `tick` out"
            self.es.log(actor, "entry_write", target_path=path, outcome="denied",
                        detail={"reason": "an entry's tick never changes", "tick": tick, "held": raw})
            raise Denied(f"{path} is already written and {has}. A tick is declared when its entry is first "
                         f"written, and it never changes after. {fix}. To declare ::{int(tick, 16):x}, write "
                         f"a new state update. Nothing was written.")
        if not tick:
            return "", None
        if path.startswith("state/reconciled-"):
            raise Denied("a reconcile report never carries a tick: reconciling moves your cursor, never your "
                         "clock. Declare the tick on a state update under another name.")
        n = int(tick, 16)
        trail = self.tick_trail(tip)
        last, nxt = trail["last"], trail["next"]
        where = f"Your last tick is ::{last[0]:x} ({last[1]}), so the next is ::{nxt:x}." if last else ""
        if n in trail["held"]:
            self.es.log(actor, "entry_write", target_path=path, outcome="denied",
                        detail={"reason": "tick already declared", "tick": tick, "held_at": trail["held"][n]})
            raise Denied(f"::{n:x} is already declared, at {trail['held'][n]}. A seat never declares a number "
                         f"twice: a correction is declared forward, as a new state update. {where} "
                         f"Send tick='{nxt:x}', or leave `tick` out if this entry is not a state update. "
                         f"Nothing was written.")
        if last is None or n == nxt or self.es.audit is None:
            return tick, None
        was = format(last[0], "x")
        warned = (self.es.last_event(actor, "tick_warning") or {}).get("detail") or {}
        if warned.get("tick") == tick and warned.get("last") == was:
            return tick, was                               # warned once about this number; it is the seat's to declare
        self.es.log(actor, "tick_warning", target_path=path, outcome="denied",
                    detail={"reason": "tick is not the next number", "tick": tick,
                            "last": was, "next": format(nxt, "x")})
        raise Denied(f"::{n:x} is not your next number. {where} Send tick='{nxt:x}'. To declare ::{n:x} on "
                     f"purpose, send the same call again: this warning is given once. Nothing was written.")

    # ---------------------------------------------------------------- where a copy may go
    @staticmethod
    def check_copy_not_state(copy_from, path):
        if copy_from and path.startswith("state/"):
            raise Denied("a state update is your own statement of where you stand; copy_from is refused "
                         "under state/. Write it yourself, and name the old one in its body if it matters.")

    # ---------------------------------------------------------------- a proposal's log entry
    @staticmethod
    def check_log_entry(copy_from, retires=()):
        """A proposal's entry under meta/log/ is its narrative: the account of this land. The
        server names it and numbers it with canon's next number, so no seat types the number and
        nothing of the name is checked here (the practitioner's ruling, 2026-11-28). Keyed on the
        path by the caller, not on `domain`. The narrative is never a copy."""
        if copy_from:
            raise Denied("a proposal's log entry is the account of THIS land and is written for it; "
                         "copy_from is refused on meta/log. Copy an old narrative to another path.")
        if retires:
            raise Denied("a proposal's log entry retires nothing: a land's account is never superseded. "
                         "Give `retires` on the entry that takes the old entry's place.")

    # ---------------------------------------------------------------- where a proposal may write
    def check_proposal_path(self, actor, proposal_id, path, canon_holds):
        """A land changes nothing at a path canon holds, except to retire it (land rule B), so an
        append there is refused where the seat can still fix it, and not at the stage. And a
        proposal holds no entry under messages/ or vantages/: those belong to a perspective."""
        if path.startswith(("messages/", "vantages/")):
            self.es.log(actor, "proposal_append_entry", target_ref=PROP + proposal_id, target_path=path,
                        outcome="denied", detail={"reason": "a proposal holds no message or vantage"})
            raise Denied(f"a proposal holds no entry under messages/ or vantages/ (got {path}): a message and a "
                         f"vantage belong to a seat's perspective, and a land never adds one. Write it with "
                         f"message_send or vantage_write, or choose another domain.")
        if canon_holds:
            self.es.log(actor, "proposal_append_entry", target_ref=PROP + proposal_id, target_path=path,
                        outcome="denied", detail={"reason": "canon holds the path"})
            raise Denied(f"canon holds {path}, and a land changes nothing at a path canon holds. To revise the "
                         f"entry, append its new edition at a new path with retires=['{path}']: one append "
                         f"writes the new entry and retires the old one. Nothing was written.")

    # ---------------------------------------------------------------- a proposal is a bid for one number
    def check_bid_current(self, actor, proposal_id, held_seq, next_seq):
        """Before a proposal's narrative is written again. The narrative is the proposal's bid for
        one number: canon's next when it was written. When another proposal lands at that number
        the bid is stale, and a plain append does not move it: its creator offers it again with
        `proposal_rebid`, which carries a note (the practitioner's rulings, 2026-11-28 and
        2026-11-29: a bid is not offered again by a button; the seat reads what landed first)."""
        if held_seq is None or held_seq == next_seq:
            return
        self.es.log(actor, "proposal_append_entry", target_ref=PROP + proposal_id, outcome="denied",
                    detail={"reason": "the bid is stale", "bid": format(held_seq, "x"),
                            "next": format(next_seq, "x")})
        raise Denied(f"proposal {proposal_id} is a bid for ::{held_seq:x}, and canon's next number is "
                     f"::{next_seq:x}: another proposal landed first, so the bid is stale. Its creator offers "
                     f"it again: read proposal_preview('{proposal_id}') for `since_bid`, then call "
                     f"proposal_rebid(proposal_id, note). After that the narrative can be written again here. "
                     f"Nothing was written.")

    @staticmethod
    def check_rebid(proposal_id, held_seq, next_seq, note):
        """What `proposal_rebid` needs: a narrative to move, a bid that is stale, and a note."""
        if held_seq is None:
            raise Denied(f"proposal {proposal_id} holds no narrative, so it has made no bid. Append one: "
                         f"proposal_append_entry(proposal_id, domain='meta/log', slug='', body=<the account of "
                         f"this change>). The server numbers it.")
        if held_seq == next_seq:
            raise Denied(f"proposal {proposal_id} is a bid for ::{held_seq:x}, which is canon's next number: "
                         f"it is not stale, and there is nothing to offer again.")
        if not (note or "").strip():
            raise Denied("a re-bid carries a note. Say what you read since your bid (the lands, and your own "
                         "reconcile reports for them) and whether the proposal changed. If nothing in them bears "
                         "on it, say that you confirmed no change was required.")

    def check_creator(self, actor, op, proposal_id, owner):
        """Removing from a proposal is its creator's: adding is open to every seat, because an
        addition is attributed and reviewed at the land, and a removal erases another's work."""
        if owner and owner != actor:
            self.es.log(actor, op, target_ref=PROP + proposal_id, outcome="denied",
                        detail={"reason": "not the proposal's creator", "owner": owner})
            raise Denied(f"proposal {proposal_id} was opened by {owner} — only its creator may do this. "
                         f"If it should move, send {owner} a message.")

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
    CODE_SPENT = ("The practitioner's code is spent: a code is good for one call. Tell them; a new "
                  "attempt needs a new code from them.")

    def check_relaying_seat(self, seat):
        """`proposal_stage` may name the seat that relays it. That name decides who may unstage, so
        it must be a seat that is here, in its exact casing: a mistyped name would hand the
        authority to a name nobody holds. Checked before the airlock is asked and AFTER the code
        guard has checked the code: a code is good for one call, so the code of a call refused
        here is spent. No name is allowed: the stage then records none, as every stage did before
        this rule."""
        if not seat:
            return
        seats = {r.name[len(PERSP):] for r in self.store.list_refs(PERSP)}
        if seat in seats:
            return
        near = sorted(s for s in seats if s.casefold() == seat.strip().casefold())
        if near:
            raise Denied(f"seat {seat!r} is not a seat here, and {near[0]!r} is. Give your seat's name as one "
                         f"exact string: seat={near[0]!r}. Nothing was staged. {self.CODE_SPENT}")
        raise Denied(f"no seat named {seat!r} is here. `seat` on proposal_stage is your own seat's name; it "
                     f"records which seat relayed the stage. Nothing was staged. {self.CODE_SPENT}")
