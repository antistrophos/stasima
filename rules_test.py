# SPDX-License-Identifier: Apache-2.0
"""
The rules, tested as rules: each one called directly, with no server, no git and no client.

The handlers' tests reach these same rules through tool calls. This file is the other half: a rule
is a named piece that takes what it needs and either returns or refuses with the fix, so it can be
checked alone. The rules that read storage are given a small stand-in for the entry store.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from stasima.authz import Denied
from stasima.entries import compose_entry
from stasima.rules import Rules, JOIN_CALL


def refused(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except Denied as e:
        return str(e)
    return None


# ---- 1. the declared tick: its form and its place
assert Rules.check_tick("", "practice") == ""                      # no tick is no declaration
assert Rules.check_tick("::1A", "state") == "1a"                   # stored lower case, no '::'
assert Rules.check_tick("2f", "state") == "2f"
assert "state/ entries only" in refused(Rules.check_tick, "1", "practice")
assert "hex seq" in refused(Rules.check_tick, "one", "state")
print("1. tick: stored in lower case; refused outside state/ and when it is not hex")

# ---- 2. the thread tag's form
assert refused(Rules.check_thread, "evros") is None and refused(Rules.check_thread, "multi-canon-2") is None
for bad in ("", "-lead", "Upper", "has space", "x" * 65, "under_score"):
    assert "ref-safe tag" in refused(Rules.check_thread, bad), bad
print("2. thread: lower-case letters, digits and hyphens, 64 at most, never a leading hyphen")

# ---- 3. a proposal's log entry
assert refused(Rules.check_log_entry, "") is None                   # its name and number are the server's
assert "copy_from is refused on meta/log" in refused(Rules.check_log_entry, "Old:meta/log/1.md")
print("3. log entry: the server names and numbers it; it is never a copy")

# ---- 4. no copy under state/
assert refused(Rules.check_copy_not_state, "", "state/x.md") is None
assert refused(Rules.check_copy_not_state, "Old:practice/x.md", "practice/x.md") is None
assert "refused under state/" in refused(Rules.check_copy_not_state, "Old/Wren:state/s1.md", "state/s1.md")
print("4. copy: refused under state/")


# ---- the rules that read storage, over a stand-in
class _Ref:
    def __init__(self, name):
        self.name = name


class _Git:
    canon_ref = "refs/heads/main"

    def __init__(self):
        self.refs = {"refs/heads/main": "c" * 40}
        self.paths = {}          # ref -> [paths]
        self.subjects = {}       # ref -> tip subject

    def list_refs(self, prefix):
        return [_Ref(n) for n in self.refs if n.startswith(prefix)]

    def resolve_ref(self, ref):
        return self.refs.get(ref)

    def list_paths(self, ref):
        return self.paths.get(ref, [])

    def tip_subject(self, ref):
        return self.subjects.get(ref, "")


class _Index:
    def __init__(self, by_path=None, by_body=None):
        self.by_path, self.by_body = by_path or {}, by_body or {}

    def authors_of(self, path):
        return set(self.by_path.get(path, ()))

    def authors_of_body(self, body):
        return dict(self.by_body.get(body, {}))


class _Store:
    """What the rules ask of the entry store."""
    def __init__(self, git, index=None, audit=object()):
        self.store, self.index_db, self.audit = git, index, audit
        self.has_map = index is not None
        self.rows, self.blobs, self.held, self.details = [], {}, set(), []

    def log(self, actor, op, **kw):
        self.rows.append((actor, op, kw.get("outcome"), (kw.get("detail") or {}).get("reason")))
        self.details.append((actor, op, kw.get("detail") or {}))

    def last_event(self, actor, op):
        if self.audit is None:
            return None
        found = [d for a, o, d in self.details if (a, o) == (actor, op)]
        return {"detail": found[-1]} if found else None

    details = None

    def exists(self, ref, path):
        return (ref, path) in self.held

    def blob_at(self, tip, path):
        return self.blobs.get((tip, path))

    def ticks_at(self, tip):
        return list(self.ticks.get(tip, ()))        # [(tick, path)], in the order of first writes

    ticks = {}


P = "refs/cap/perspectives/"

# ---- 5. a name that differs only in case
git = _Git()
git.refs[P + "Wren"] = "a" * 40
es = _Store(git)
rules = Rules(es)
assert rules.name_collision("wren") == "Wren" and rules.name_collision("Wren") is None
assert refused(rules.check_name, P + "Wren", "Wren") is None
assert "FORK your identity" in refused(rules.check_name, P + "wren", "wren")
assert refused(rules.check_name, "refs/cap/proposals/p-1", "wren") is None      # a proposal's name is not a seat
assert es.rows == [("wren", "name_collision", "denied", None)], es.rows
print("5. name: a casing that differs from a seat's is refused before a write, and the refusal is audited")

# ---- 6. the join
git.paths[P + "Wren"] = ["state/reconciled-abc.md"]
assert rules.joined("Wren") is False, "a reconcile report alone is not a join"
said = refused(rules.join_gate, "Wren", "message_send")
assert "no state label yet" in said and JOIN_CALL.format(seat="Wren") in said, said
assert refused(rules.join_gate, "Wren", "entry_write", domain="state", tick="1") is None
assert "no state label yet" in refused(rules.join_gate, "Wren", "entry_write", domain="state", tick="2")
assert "no state label yet" in refused(rules.join_gate, "Wren", "entry_write", domain="practice", tick="")
git.paths[P + "Wren"].append("state/first-standing.md")
assert rules.joined("Wren") is True and refused(rules.join_gate, "Wren", "message_send") is None
assert refused(Rules(es, join_gate=False).join_gate, "Nobody", "message_send") is None
print("6. join: only a state/ entry with tick 1 passes before it; after it everything opens")

# ---- 7. reconcile before reaching into canon
es2 = _Store(git)
r2 = Rules(es2)
said = refused(r2.require_reconciled, "Wren", "entry_write")
assert "reconcile with current canon cccccccccccc first" in said and "entry_write is refused until then" in said, said
assert es2.rows[-1][:3] == ("Wren", "entry_write", "denied"), es2.rows[-1]      # the row names the op refused
assert es2.rows[-1][3] == "not reconciled with current canon"
es2.held.add((P + "Wren", "state/reconciled-cccccccccccc.md"))
assert refused(r2.require_reconciled, "Wren") is None
assert refused(Rules(_Store(git, audit=None)).require_reconciled, "Wren") is None      # no audit log, no cursor to ask
off = Rules(_Store(git), reconcile_gate=False)
assert refused(off.require_reconciled, "Nova", "entry_write") is None                # the switch frees a write ...
assert "reconcile with current canon" in refused(off.require_reconciled, "Nova")      # ... never a proposal
print("7. reconcile: refused until the seat holds a report for canon's tip; the switch never frees a proposal")

# ---- 8. a body never changes
es3 = _Store(git)
es3.blobs[("tip1", "practice/x.md")] = compose_entry({"type": "kno", "title": "X", "status": "active"}, "the body").encode()
r3 = Rules(es3)
assert refused(r3.check_immutable, "Wren", "tip1", "practice/x.md", "the body") is None
assert refused(r3.check_immutable, "Wren", "tip1", "practice/x.md", "  the body\n") is None      # same text
assert refused(r3.check_immutable, "Wren", "tip1", "practice/new.md", "anything") is None
said = refused(r3.check_immutable, "Wren", "tip1", "practice/x.md", "another body")
assert "an entry's body never changes" in said and "retires=['practice/x.md']" in said, said
assert "status='superseded'" not in said, said                       # the two-write form is not taught
print("8. body: the same text may be written again; a different one is refused, and the fix is `retires`")

# ---- 9. another seat's work, carried
idx = _Index(by_path={"technical/a.md": {"Hesper"}}, by_body={"hesper's words": {"Hesper": "technical/a.md"}})
es4 = _Store(git, idx)
r4 = Rules(es4)
assert refused(r4.check_attribution, "Wren", "refs/p", "technical/mine.md", "my own words", "") is None
assert "already exists under another seat's name" in refused(r4.check_attribution, "Wren", "refs/p", "technical/a.md", "x", "")
assert "already exists under another seat's name" in refused(r4.check_attribution, "Wren", "refs/p", "technical/b.md", "hesper's words", "")
assert refused(r4.check_attribution, "Wren", "refs/p", "technical/a.md", "hesper's words", "Hesper") is None
assert "contradicts the record" in refused(r4.check_attribution, "Wren", "refs/p", "technical/a.md", "x", "Lintel")
assert refused(r4.check_attribution, "Hesper", "refs/p", "technical/a.md", "hesper's words", "") is None
assert refused(Rules(_Store(git)).check_attribution, "Wren", "refs/p", "technical/a.md", "x", "") is None   # no index
print("9. attribution: the path or the same body under another name needs origin_author, and the right one")

# ---- 10. whose entry a vantage is on
assert refused(r4.check_vantage_entry, "Hesper", "technical/a.md", "vantages/v.md", "v", "confirmed") is None
for kind in ("confirmed", "reconstructed"):
    said = refused(r4.check_vantage_entry, "Wren", "technical/a.md", "vantages/v.md", "v", kind)
    assert "is not your entry: its author is Hesper" in said and "send a message" in said, said
assert refused(r4.check_vantage_entry, "Wren", "technical/nobody-holds-this.md", "vantages/v.md", "v", "confirmed") is None
assert refused(r4.check_vantage_entry, "Wren", "", "vantages/v.md", "v", "confirmed") is None
print("10. vantage: either kind is refused on an entry another seat wrote; a path nobody holds passes")

# ---- 11. a proposal's state
git.subjects["refs/cap/proposals/p-1"] = "close: superseded by p-2"
git.subjects["refs/cap/proposals/p-2"] = "KIP practice/x.md"
assert rules.closed_reason("p-1") == "superseded by p-2" and rules.closed_reason("p-2") is None
assert "is closed (superseded by p-2)" in refused(rules.check_not_closed, "p-1")
assert refused(rules.check_not_closed, "p-2") is None


class _Airlock:
    def state(self, pid):
        return {"state": "staged" if pid == "p-2" else "open"}


assert "staged for review and frozen" in refused(Rules(es, airlock=_Airlock()).check_not_staged, "p-2")
assert refused(Rules(es, airlock=_Airlock()).check_not_staged, "p-1") is None
assert refused(rules.check_not_staged, "p-2") is None                    # no airlock, nothing is ever staged
print("11. proposal: a closed one and a staged one are refused to seats")

# ---- 12. a message's recipients
git5 = _Git()
git5.refs[P + "Tilth"] = "a" * 40
es5 = _Store(git5)
r5 = Rules(es5)
M = ("messages/m.md", "m")
assert r5.check_recipients("Wren", ["Tilth"], *M) == []
assert r5.check_recipients("Wren", ["Tilth", "Later", "practitioner"], *M) == ["Later"]      # sent, and reported
assert "send to 'Tilth'" in refused(r5.check_recipients, "Wren", ["tilth"], *M)
assert "send to 'Tilth'" in refused(r5.check_recipients, "Wren", [" Tilth "], *M)
assert "send to 'practitioner'" in refused(r5.check_recipients, "Wren", ["Practitioner"], *M)
for none in ([], None, [""], ["Tilth", " "]):
    assert "a message has recipients" in refused(r5.check_recipients, "Wren", none, *M), none
assert [row[3] for row in es5.rows].count("recipient differs from a seat only in case or spacing") == 3, es5.rows
print("12. recipients: a near miss is refused with the seat's own name; a name no seat holds is returned")

# ---- 13. a message's supersedes edge
es5.held.add((P + "Wren", "messages/a1.md"))
es5.held.add((P + "Tilth", "messages/t1.md"))
A2 = ("messages/a2.md", "a2")
assert r5.check_message_supersedes("Wren", ["messages/a1"], *A2) == ["messages/a1.md"]
assert r5.check_message_supersedes("Wren", None, *A2) == [] and r5.check_message_supersedes("Wren", [], *A2) == []
for bad in (["messages/t1.md"], ["messages/never.md"], ["practice/x.md"], ["messages/a2.md"],
            ["messages/a1.md", "messages/t1.md"]):
    assert "not an earlier message you sent" in refused(r5.check_message_supersedes, "Wren", bad, *A2), bad
print("13. supersedes: only the sender's own earlier message; anything else is refused")

# ---- 14. pointers that do not resolve: reported, never refused
class _Copies:
    def names(self):
        return ["Old"]

    def holders(self, path):
        return [f"Old:{path}"] if path == "practice/in-old.md" else []

    def holds(self, source, seat, commit, path):
        return path == "practice/in-old.md" and not seat


es6 = _Store(git5, _Index(by_path={"practice/brams.md": {"Bram"}}))
es6.held.update({(P + "Wren", "practice/mine.md"), ("refs/heads/main", "practice/seed.md"),
                 (P + "Bram", "practice/brams.md")})
r6 = Rules(es6, copies=_Copies(), deployment_name="New")
assert r6.unresolved(P + "Wren", None) == {} and r6.unresolved(P + "Wren", []) == {}
assert r6.unresolved(P + "Wren", ["practice/mine", "practice/seed.md", "Old:practice/in-old.md",
                                   "New:practice/seed.md", "New/Bram:practice/brams.md"]) == {}
got = r6.unresolved(P + "Wren", ["practice/typo.md", "practice/brams.md", "practice/in-old.md",
                                 "Old:practice/gone.md", "Elsewhere:x/y.md", "New/Bram:practice/gone.md"])
assert got["practice/typo.md"] == "No entry at this path on your perspective or in canon.", got
assert "on its own perspective: Bram" in got["practice/brams.md"], got
assert "name it by its address, Old:practice/in-old.md" in got["practice/in-old.md"], got
assert got["Old:practice/gone.md"] == "The source Old holds no entry at that address.", got
assert "not a canon it copies from" in got["Elsewhere:x/y.md"], got
assert "This deployment holds no entry at that address" in got["New/Bram:practice/gone.md"], got
assert "on this proposal or in canon" in r6.unresolved("refs/cap/proposals/p-1", ["practice/typo.md"])["practice/typo.md"]
print("14. pointers: each one that does not resolve comes back with what the server found; nothing is refused")

# ---- 15. an entry's type: the path decides it where it can
class _TypedIndex(_Index):
    def types(self):
        return {"kno", "arg", "msg", "apo"}        # what this deployment's entries carry


r7 = Rules(_Store(git5, _TypedIndex()), entry_types=["sup"], orientation_base="technical/orientation")
for path, given, want in [("state/s.md", "", "state"), ("state/s.md", "kno", "state"), ("argot/t.md", None, "arg"),
                          ("meta/log/2f.md", "kno", "log"), ("technical/orientation/conduct.md", "", "ori"),
                          ("practice/x.md", "", "kno"), ("practice/x.md", None, "kno"), ("practice/x.md", "ref", "ref"),
                          ("practice/x.md", "apo", "apo"),      # a type an entry here already carries
                          ("practice/x.md", "sup", "sup")]:     # a type the practitioner added
    assert r7.entry_type(path, given) == want, (path, given, r7.entry_type(path, given))
assert "is not a type this deployment has (it has: apo, kno, map, ref, sup)" in refused(r7.entry_type, "practice/x.md", "knoo")
assert "belongs to an entry under argot/" in refused(r7.entry_type, "practice/x.md", "arg")
assert "is written by message_send" in refused(r7.entry_type, "practice/x.md", "msg")
assert r7.entry_type("practice/x.md", "arg", copied=True) == "arg"            # a copy keeps its source's type
assert r7.entry_type("argot/x.md", "kno", copied=True) == "arg"               # and the path still decides
assert Rules(_Store(git5)).known_types() == {"kno", "ref", "map"}             # no index: the base types alone
print("15. type: set by the server under state/, argot/, meta/log/ and the orientation folder; elsewhere one the deployment has")

# ---- 16. an entry's status
assert refused(r7.check_status, "active") is None and refused(r7.check_status, "superseded") is None
for bad in ("retired", "Active", "", None):
    said = refused(r7.check_status, bad)
    assert "status must be 'active' or 'superseded'" in said and "retires=[<old path>]" in said, (bad, said)
    assert "write the old path again" not in said, said               # the two-write form is not taught
print("16. status: `active` or `superseded`, no other word")

# ---- 17. the seat that relays a stage
assert refused(r5.check_relaying_seat, "") is None and refused(r5.check_relaying_seat, "Tilth") is None
for near in ("tilth", " Tilth "):
    said = refused(r5.check_relaying_seat, near)
    assert "is not a seat here, and 'Tilth' is" in said and "Nothing was staged" in said, said
    # the code is checked before the name now, and a code is good for one call (code_guard_test.py)
    assert "code is spent" in said and "code was not used" not in said, said
said = refused(r5.check_relaying_seat, "Ghost")
assert "no seat named 'Ghost' is here" in said and "code is spent" in said, said
print("17. the relaying seat: no name, or a seat that is here in its exact casing")

# ---- 18. the tick against the seat's own trail
for text, want in [("::1A", "1a"), ("00a", "a"), ("0", "0")]:
    assert Rules.check_tick(text, "state") == want, text                  # one stored form
for bad in ("0x1a", "-1", "1_0", "::", "one"):
    assert "hex seq" in refused(Rules.check_tick, bad, "state"), bad

es8 = _Store(git)
es8.ticks = {"t": [("1", "state/one.md"), ("2", "state/two.md"), ("7", "state/seven.md"), ("3", "state/three.md")]}
es8.blobs[("t", "state/two.md")] = compose_entry({"type": "state", "title": "2", "status": "active", "tick": "2"}, "b").encode()
es8.blobs[("t", "state/bare.md")] = compose_entry({"type": "state", "title": "b", "status": "active"}, "b").encode()
r8 = Rules(es8)
trail = r8.tick_trail("t")
assert trail["last"] == (3, "state/three.md") and trail["next"] == 4, trail        # the last WRITTEN, not the highest
assert trail["held"] == {1: "state/one.md", 2: "state/two.md", 7: "state/seven.md", 3: "state/three.md"}
assert r8.tick_trail("empty") == {"held": {}, "last": None, "next": None}
tick = lambda path, t, seat="Wren": r8.check_tick_declared(seat, "t", path, t)
assert tick("state/new.md", "4") == ("4", None) and tick("state/new.md", "") == ("", None)
assert tick("practice/x.md", "") == ("", None)                                     # not a state entry: nothing to ask
for _ in range(2):                                                                 # sent again: still refused
    assert "::7 is already declared, at state/seven.md" in refused(tick, "state/new.md", "7")
said = refused(tick, "state/new.md", "9")
assert "::9 is not your next number" in said and "::3 (state/three.md), so the next is ::4" in said, said
assert "send the same call again: this warning is given once" in said and "Nothing was written" in said, said
assert "::9 is not your next number" in refused(tick, "state/new.md", "9", "Bram")  # a warning is the seat's own
assert tick("state/new.md", "9") == ("9", "3")                                     # warned once: now it is accepted
assert "::8 is not your next number" in refused(tick, "state/new.md", "8")         # another number, another warning
assert "::9 is not your next number" in refused(tick, "state/new.md", "9")         # the latest warning alone is held
assert tick("state/two.md", "") == ("2", None) and tick("state/two.md", "2") == ("2", None)   # written again: kept
assert "is already written and declared ::2" in refused(tick, "state/two.md", "5")
assert "is already written and carries no tick" in refused(tick, "state/bare.md", "4")
assert tick("state/bare.md", "") == ("", None)
assert "a reconcile report never carries a tick" in refused(tick, "state/reconciled-abc.md", "4")
assert Rules(_Store(git)).check_tick_declared("Wren", "t", "state/first.md", "3b") == ("3b", None)   # no last: free
quiet = _Store(git, audit=None)                                                    # no audit log: nothing remembers
quiet.ticks = es8.ticks
assert Rules(quiet).check_tick_declared("Wren", "t", "state/new.md", "9") == ("9", None)
assert "::7 is already declared" in refused(Rules(quiet).check_tick_declared, "Wren", "t", "state/new.md", "7")
assert [(row[1], row[3]) for row in es8.rows] == [
    ("entry_write", "tick already declared"), ("entry_write", "tick already declared"),
    ("tick_warning", "tick is not the next number"), ("tick_warning", "tick is not the next number"),
    ("tick_warning", "tick is not the next number"), ("tick_warning", "tick is not the next number"),
    ("entry_write", "an entry's tick never changes"), ("entry_write", "an entry's tick never changes")], es8.rows
print("18. tick: declared once; the next is the first free number after the last written, and any other is warned "
      "about once; a written path keeps its tick")

# ---- 19. a proposal is a bid for one number
es9 = _Store(git)
r9 = Rules(es9)
assert refused(r9.check_bid_current, "Wren", "p-1", None, 3) is None        # no narrative yet
assert refused(r9.check_bid_current, "Wren", "p-1", 3, 3) is None           # the bid is for canon's next number
said = refused(r9.check_bid_current, "Wren", "p-1", 2, 3)
assert "is a bid for ::2" in said and "canon's next number is ::3" in said and "proposal_rebid(proposal_id, note)" in said, said
assert es9.rows[-1] == ("Wren", "proposal_append_entry", "denied", "the bid is stale"), es9.rows
assert "holds no narrative" in refused(Rules.check_rebid, "p-1", None, 3, "a note")
assert "it is not stale" in refused(Rules.check_rebid, "p-1", 3, 3, "a note")
for empty in ("", "   ", None):
    assert "a re-bid carries a note" in refused(Rules.check_rebid, "p-1", 2, 3, empty), empty
assert refused(Rules.check_rebid, "p-1", 2, 3, "read ::2; no change required") is None
assert refused(r9.check_creator, "Wren", "proposal_rebid", "p-1", "Wren") is None
assert refused(r9.check_creator, "Wren", "proposal_rebid", "p-1", None) is None      # no commit of its own yet
assert "was opened by Bram" in refused(r9.check_creator, "Wren", "proposal_rebid", "p-1", "Bram")
assert es9.rows[-1] == ("Wren", "proposal_rebid", "denied", "not the proposal's creator"), es9.rows
assert "reconcile with current canon" in refused(off.require_reconciled, "Nova", "proposal_rebid")   # never freed
print("19. bid: a stale one is not rewritten by an append; a re-bid needs a narrative, a stale bid, a note and the creator")

# ---- 20. one write supersedes whole: `retires`
assert Rules.check_retires("practice/new.md", None) == [] and Rules.check_retires("practice/new.md", []) == []
assert Rules.check_retires("practice/new.md", ["practice/old", "practice/old.md", " practice/b.md "]) == [
    "practice/old.md", "practice/b.md"]                                        # stored with .md, once each
assert "does not retire itself" in refused(Rules.check_retires, "practice/new.md", ["practice/new"])
for under in ("messages/m1.md", "vantages/v1"):
    assert "does not act under messages/ or vantages/" in refused(Rules.check_retires, "practice/new.md", [under])
for bad in ("practice/a,b", "practice/[x]", "practice/a---b"):
    assert "a comma, a bracket or '---'" in refused(Rules.check_retires, "practice/new.md", [bad]), bad
assert "holds an empty path" in refused(Rules.check_retires, "practice/new.md", ["  "])
assert "a proposal's log entry retires nothing" in refused(Rules.check_log_entry, "", ["practice/old.md"])
es10 = _Store(git)
r10 = Rules(es10)
assert refused(r10.check_retire_on_perspective, "Wren", "practice/old.md", True) is None
assert "is not on your perspective" in refused(r10.check_retire_on_perspective, "Wren", "practice/old.md", False)
in_prop = lambda **kw: refused(r10.check_retire_in_proposal, "Wren", "p-1", "practice/old.md", **kw)
assert in_prop(held=True, canon_now=b"x", canon_at_branch=b"x") is None        # canon holds it, as the proposal was cut
assert in_prop(held=True, canon_now=None, canon_at_branch=None) is None        # the proposal added it
assert "landed or changed in canon after proposal p-1 was cut" in in_prop(held=True, canon_now=b"y", canon_at_branch=b"x")
assert "landed or changed in canon after proposal p-1 was cut" in in_prop(held=False, canon_now=b"y", canon_at_branch=None)
assert "neither canon nor proposal p-1 holds" in in_prop(held=False, canon_now=None, canon_at_branch=None)
live = {"status": "active"}
assert r10.check_retirable("Wren", "entry_write", "practice/old.md", live, "practice/new.md") is False
gone = {"status": "superseded", "superseded_by": ["practice/new.md"]}
assert r10.check_retirable("Wren", "entry_write", "practice/old.md", gone, "practice/new.md") is True      # this pair, again
assert "is already superseded, by practice/new.md" in refused(r10.check_retirable, "Wren", "entry_write",
                                                              "practice/old.md", gone, "practice/other.md")
assert [row[3] for row in es10.rows] == ["retires: the old path is not on the perspective",
                                         "retires: canon's entry changed after the proposal was cut",
                                         "retires: canon's entry changed after the proposal was cut",
                                         "retires: neither canon nor the proposal holds the old path",
                                         "retires: the entry is already superseded"], es10.rows
print("20. retires: its form; the old entry must be on the ref written, as canon held it at the cut, and not yet retired")

# ---- 21. where a proposal may write
es11 = _Store(git)
r11 = Rules(es11)
assert refused(r11.check_proposal_path, "Wren", "p-1", "practice/new.md", False) is None
said = refused(r11.check_proposal_path, "Wren", "p-1", "practice/held.md", True)
assert "canon holds practice/held.md" in said and "retires=['practice/held.md']" in said, said
for under in ("messages/m.md", "vantages/v.md"):
    assert "a proposal holds no entry under messages/ or vantages/" in refused(r11.check_proposal_path, "Wren", "p-1", under, False)
assert [row[3] for row in es11.rows] == ["canon holds the path", "a proposal holds no message or vantage",
                                         "a proposal holds no message or vantage"], es11.rows
print("21. a proposal's path: not one canon holds, and not a message or a vantage")

print("\nOK -- twenty-one rules, each checked alone.")
