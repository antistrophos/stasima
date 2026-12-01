# SPDX-License-Identifier: Apache-2.0
"""
The code guard: one call for each code, and a limit on wrong codes at the relay.

The practitioner's rules (2026-11-30). A code is good for one call: the server remembers every code
that arrives for a short window and refuses it again, whatever the first call did. A fail is a call
whose code the server CHECKED and found wrong, and nothing else is a fail. Fails are counted at
canon's clock: so many from one seat the server can check, or so many from all callers, close the
relay until canon lands or the console clears it. The code is checked first, before the proposal.

Five parts: the guard alone; the two relay calls through the tools; a process bound to a seat (the
seat's limit); the airlock's own rule that a window it accepted is used once, to stage or to land;
the console command.
"""
import json
import os
import subprocess as sp
import sys
import tempfile

import anyio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stasima.local_capstore import LocalCapStore
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.authz import DefaultPolicy
from stasima.airlock import Airlock, AirlockError, totp_at, generate_secret
from stasima.guard import CodeGuard, CodeRefused, DEFAULT_LABEL_KEY
from stasima.cap_server import build_server, compose_entry, land_and_record, _validate_log_entry
from stasima import admin
from _testkit import payload, is_err, err_text

from mcp.client import Client as connect

CANON = "refs/heads/main"


class Clock:
    def __init__(self, t=1_000_000.0): self.t = t
    def __call__(self): return self.t
    def advance(self, s): self.t += s


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except CodeRefused as e:
        return str(e)
    raise AssertionError("the guard let the call through")


def rows(guard):
    return [dict(r) for r in guard.conn.execute("SELECT * FROM code_guard ORDER BY id")]


# ================================================================== 1. the guard alone
secret = generate_secret()
clock = Clock()
code = lambda: totp_at(secret, int(clock.t // 30))            # the code the practitioner's app shows now
_given = set()


def wrong():
    """Six digits that are not a code now, and that this test has not sent before."""
    good = {totp_at(secret, int(clock.t // 30) + d) for d in (-1, 0, 1)}
    n = 0
    while f"{n:06d}" in good or f"{n:06d}" in _given:
        n += 1
    _given.add(f"{n:06d}")
    return f"{n:06d}"


tip = ["a" * 40]
audit = SqliteAuditLog(":memory:")
g = CodeGuard(secret=lambda: secret, epoch=lambda: tip[0], canon="Debut", clock=clock, audit=audit,
              seat_limit=2, canon_limit=4)

# -- what is not a code is not checked, not remembered, and not a fail
for junk in ("12345", "1234567", "12 3456", "abcdef", "", "１２３４５６"):
    said = refused(g.receive, "stage", junk)
    assert "A code is six digits" in said and "Nothing was checked" in said, (junk, said)
assert all(r["is_code"] == 0 and r["valid"] is None and r["code"] is None for r in rows(g)), rows(g)
assert not g.closed() and g.state()["wrong_at_this_clock"] == 0
print("1a. not six digits: refused unchecked; no fail; nothing remembered")

# -- a right code: the mark is on the row when receive returns; the action's mark comes after
c1 = code()
row = g.receive("stage", f" {c1} ", "p-1")                    # the verifier strips the ends; so does the guard
r = rows(g)[-1]
assert r["id"] == row and (r["is_code"], r["valid"], r["done"], r["refused"]) == (1, 1, None, None), r
assert r["code"] and r["code"] != c1 and len(r["code"]) == 64, "the table holds a keyed value, never the code"
g.finish(row, True)
assert rows(g)[-1]["done"] == 1
print("1b. a right code: valid is marked with the check; done is marked when the action answers")

# -- the same code again, inside the window: refused unchecked, whatever the first call did; no fail
said = refused(g.receive, "land", c1, "abc")
assert "a code is good for one call" in said and "was not checked again" in said, said
assert "does not count against the relay" in said and "proposal_list" in said, said
r = rows(g)[-1]
assert (r["refused"], r["valid"], r["code"]) == ("seen", None, None), r
assert g.state()["wrong_at_this_clock"] == 0
print("1c. the same code inside the window: refused for either call, unchecked, and not a fail")

# -- after the window the value is forgotten: the same digits are checked as any code is. These are
#    dead by then (a code lives 90 s), so the check finds them wrong, and THAT is a fail.
clock.advance(121)
said = refused(g.receive, "stage", c1, "p-1")
assert "wrong or expired" in said and "wrong code 1 of 4" in said and "for this seat" not in said, said
assert rows(g)[-3]["code"] is None, "the first row's code value is erased when its window has passed"
assert g.state()["wrong_at_this_clock"] == 1
assert [e["detail"]["reason"] for e in audit.events(op="totp_reject")] == ["invalid"]
print("1d. after the window the value is forgotten; an old code sent again is wrong at the check: a fail")
g.clear()

# -- the seat's limit counts a seat the server resolved; the canon's limit counts every caller
said = refused(g.receive, "stage", wrong(), "p-1", seat="Wren")
assert "wrong code 1 of 4" in said and "(1 of 2 for this seat)" in said, said
said = refused(g.receive, "stage", wrong(), "p-1", seat="Wren")
assert "(2 of 2 for this seat)" in said, said
clock.advance(31)
c2 = code()
said = refused(g.receive, "stage", c2, "p-1", seat="Wren")
assert "closed for this seat" in said and "it sent 2 wrong codes" in said and "was not checked" in said, said
assert "guard --clear" in said and "proposal_unstage needs no code" in said, said
r = rows(g)[-1]
assert (r["refused"], r["valid"]) == ("seat-closed", None) and r["code"], r   # unchecked, and remembered
assert "one call" in refused(g.receive, "stage", c2, "p-1", seat="Lark"), "a code that arrived is spent for every caller"
clock.advance(31)
g.finish(g.receive("stage", code(), "p-1", seat="Lark"), False)   # another seat is still served
assert g.state()["wrong_at_this_clock"] == 2, "a right code whose action failed is not a fail"
assert rows(g)[-1]["valid"] == 1 and rows(g)[-1]["done"] == 0
refused(g.receive, "land", wrong(), "abc")                         # a caller the server resolved as nobody
said = refused(g.receive, "land", wrong(), "abc")
assert "wrong code 4 of 4" in said and "for this seat" not in said, said
assert g.closed()
clock.advance(31)
said = refused(g.receive, "stage", code(), "p-1", seat="Lark")
assert "The relay is closed at this canon clock: 4 wrong codes" in said and "was not checked" in said, said
closed = audit.events(op="relay_closed")
assert [e["detail"]["scope"] for e in closed] == ["seat", "canon"], closed
assert closed[1]["detail"] == {"scope": "canon", "wrong": 4, "limit": 4, "canon_tip": "a" * 40}, closed[1]
print("1e. two limits: a seat's own count closes it; every caller's count closes the relay; no code is checked then")

# -- the console's view names nobody and holds no code
st = g.state()
assert st["closed"] and st["wrong_at_this_clock"] == 4 and (st["canon_limit"], st["seat_limit"]) == (4, 2), st
assert [s["wrong"] for s in st["seats"]] == [2] and st["seats"][0]["closed"], st["seats"]
blob = json.dumps(st) + json.dumps(rows(g))
assert "Wren" not in blob and "Lark" not in blob and "Debut" not in blob
assert all("code" not in call for call in st["calls"]), "the console view carries no code column"
assert all(r["code"] not in (c1, c2) for r in rows(g))
print("1f. the table and the console view hold labels and marks: no seat name, no canon name, no code")

# -- the console clear opens it; the rows stay; the act is audited
out = g.clear("practitioner")
assert out["cleared"] == 4 and not g.closed() and g.state()["wrong_at_this_clock"] == 0, out
assert len([r for r in rows(g) if r["valid"] == 0 and r["cleared"] == 1]) == 5      # 4 here, and 1d's one
assert audit.events(op="relay_cleared")[-1]["actor"] == "practitioner"
clock.advance(31)
g.finish(g.receive("stage", code(), "p-1", seat="Wren"), True)                      # Wren is served again
print("1g. guard --clear: the fails stop counting, for the canon and for each seat; the rows stay")

# -- a land moves canon's clock, and the count starts again by itself
refused(g.receive, "stage", wrong(), "p-1", seat="Wren")
assert g.state()["wrong_at_this_clock"] == 1
tip[0] = "b" * 40
assert g.state()["wrong_at_this_clock"] == 0 and g.state()["seats"] == []
said = refused(g.receive, "stage", wrong(), "p-1", seat="Wren")
assert "wrong code 1 of 4" in said and "(1 of 2 for this seat)" in said, said
print("1h. canon's clock moves: the fails of the earlier clock no longer count")

# -- labels: one name, one label on every server with the default key; a key of your own changes it
same = CodeGuard(secret=lambda: secret, epoch=lambda: tip[0], canon="Debut", clock=clock)
keyed = CodeGuard(secret=lambda: secret, epoch=lambda: tip[0], canon="Debut", clock=clock, label_key="ours")
assert g._label("seat", "Wren") == same._label("seat", "Wren") != keyed._label("seat", "Wren")
assert g._label("seat", "Debut") != g._label("canon", "Debut"), "a seat and a canon of one name have two labels"
other = CodeGuard(secret=lambda: generate_secret(), epoch=lambda: tip[0], canon="Debut", clock=clock)
assert g._code_value(secret, "123456") != other._code_value(generate_secret(), "123456"), \
    "the code's value is keyed with the server's own secret, never with the label key"
assert DEFAULT_LABEL_KEY.encode() == g._label_key
for bad in (dict(window_s=89), dict(seat_limit=0), dict(seat_limit=6, canon_limit=5)):
    try:
        CodeGuard(secret=lambda: secret, epoch=lambda: "", **bad)
        raise AssertionError(f"accepted {bad}")
    except ValueError:
        pass
print("1i. labels and limits: the default key agrees across servers; the code has its own key; bad limits are refused")


# ================================================================== 2-4. through the server
async def main():
    work = tempfile.mkdtemp(prefix="cap-guard-")
    gd = os.path.join(work, "stasima.git")
    sp.run(["git", "init", "--bare", "-q", gd], check=True)
    store = LocalCapStore(gd, approvers={"practitioner"})
    index, emb, audit = SqliteMapIndex(":memory:"), StubEmbedder(dim=64), SqliteAuditLog(":memory:")
    store.bootstrap_canon(
        {"practice/seed.md": compose_entry({"type": "kno", "title": "Seed", "status": "active"}, "seed").encode()},
        "bootstrap")
    secret_path = os.path.join(work, "totp.secret")
    with open(secret_path, "w") as f:
        f.write(secret)
    mk = lambda floor: Airlock(store, audit, secret_path=secret_path,
                               land_fn=lambda prepared, approval: land_and_record(store, index, emb, audit, prepared, approval),
                               validate_fn=lambda prepared: _validate_log_entry(store, prepared),
                               approver="practitioner", floor_s=floor, ceiling_s=7200, clock=clock)
    airlock = mk(120)
    guard = CodeGuard(secret=lambda: secret, epoch=lambda: store.resolve_ref(CANON), canon="Test",
                      clock=clock, audit=audit, seat_limit=3, canon_limit=3)
    fails = lambda: guard.state()["wrong_at_this_clock"]
    mcp = build_server(store, index, emb, audit, DefaultPolicy(), airlock, binding_mode="off", guard=guard,
                       join_gate=False, reconcile_gate=False)
    async with connect(mcp) as client:
        async def call(name, **kw):
            return await client.call_tool(name, kw)

        for seat in ("r2", "r3"):
            await call("canon_diff", seat=seat)
            assert not is_err(await call("canon_reconcile", seat=seat, body="read canon"))
        for pid in ("p-1", "p-2", "p-3"):
            assert not is_err(await call("proposal_append_entry", seat="r2", proposal_id=pid, domain="practice",
                                         slug=pid, body=f"{pid} entry", op_id=f"{pid}-1"))
            assert not is_err(await call("proposal_append_entry", seat="r2", proposal_id=pid, domain="meta/log",
                                         slug="3c", seq="3c", body="the first land", op_id=f"{pid}-log"))

        # ---- 2a. one code, one call: the code that staged p-1 stages nothing else
        clock.advance(31)
        c = code()
        st = payload(await call("proposal_stage", proposal_id="p-1", code=c, seat="r2"))
        staged_at = clock.t
        assert len(st["staged_oid"]) == 40, st
        r = await call("proposal_stage", proposal_id="p-2", code=c, seat="r2")
        assert is_err(r) and "a code is good for one call" in err_text(r), err_text(r)
        assert "CodeRefused" not in err_text(r), "the seat reads the sentence, with no class name before it"
        r = await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=c)
        assert is_err(r) and "a code is good for one call" in err_text(r), err_text(r)
        assert airlock.state("p-2")["state"] == "open" and fails() == 0
        print("2a. one code, one call: the code that staged one proposal is refused for another stage and for a land")

        # ---- 2b. a land before the floor: the code was right, so no fail; it is spent all the same
        clock.advance(31)
        c = code()
        r = await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=c)
        assert is_err(r) and "review floor not met" in err_text(r), err_text(r)
        last = rows(guard)[-1]
        assert (last["valid"], last["done"]) == (1, 0), last
        r = await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=c)
        assert is_err(r) and "a code is good for one call" in err_text(r), err_text(r)
        assert fails() == 0
        print("2b. a land before the floor: refused by the airlock, not a fail, and the code is spent")

        # ---- 2c. the code is checked first: a wrong code is refused as wrong, whatever else is wrong
        r = await call("proposal_stage", proposal_id="no-such-proposal", code=wrong())
        said = err_text(r)
        assert is_err(r) and "wrong or expired" in said and "wrong code 1 of 3" in said, said
        assert "for this seat" not in said, "with binding off the server resolves no caller, so no seat is counted"
        assert "Never send it again" in said and "never guess" in said, said
        clock.advance(31)
        r = await call("proposal_stage", proposal_id="no-such-proposal", code=code())
        assert is_err(r) and "wrong or expired" not in err_text(r), err_text(r)
        last = rows(guard)[-1]
        assert (last["valid"], last["done"]) == (1, 0) and fails() == 1, "a right code whose action failed is not a fail"
        print("2c. the code first: a wrong code is a fail even on a proposal that is not there; a right one is not")

        # ---- 2d. a call refused over the seat's name has spent its code
        clock.advance(31)
        c = code()
        r = await call("proposal_stage", proposal_id="p-2", code=c, seat="R2")
        said = err_text(r)
        assert is_err(r) and "is not a seat here, and 'r2' is" in said and "Nothing was staged" in said, said
        assert "code is spent: a code is good for one call" in said and "new code" in said, said
        r = await call("proposal_stage", proposal_id="p-2", code=c, seat="r2")
        assert is_err(r) and "a code is good for one call" in err_text(r), err_text(r)
        assert airlock.state("p-2")["state"] == "open" and fails() == 1
        clock.advance(31)
        st2 = payload(await call("proposal_stage", proposal_id="p-2", code=code(), seat="r2"))
        assert st2["relayed_by"] == "r2", st2
        print("2d. a mistyped seat name: nothing is staged and the code is spent; a new code stages")

        # ---- 2e. the limit: the relay closes; no code is checked; declining stays free; the doorbell rings
        assert payload(await call("canon_state"))["practitioner_attention"] == 0
        await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=wrong())
        r = await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=wrong())
        assert "wrong code 3 of 3" in err_text(r), err_text(r)
        clock.advance(31)
        assert clock.t - staged_at >= 120, "past the floor: only the closed relay stands in the way now"
        r = await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=code())
        said = err_text(r)
        assert is_err(r) and "The relay is closed at this canon clock" in said and "was not checked" in said, said
        assert airlock.state("p-1")["state"] == "staged", "a closed relay lands nothing"
        assert payload(await call("canon_state"))["practitioner_attention"] == 1, "a closed relay waits for the practitioner"
        look = payload(await call("proposal_preview", proposal_id="p-3"))
        assert any("The relay is closed at this canon clock" in why for why in look["stage_would_refuse"]), \
            ("the look before a code says the door will not close", look["stage_would_refuse"])
        out = payload(await call("proposal_unstage", seat="r2", proposal_id="p-2"))
        assert out["state"] == "open", "to decline is free: an unstage needs no code and no open relay"
        print("2e. at the limit the relay closes for every caller; an unstage still works; practitioner_attention counts it")

        # ---- 4. the airlock alone: a window it accepted is used once, to stage or to land
        free = mk(0)
        canon_before = store.resolve_ref(CANON)
        clock.advance(31)
        s3 = free.stage("p-3", code())
        clock.advance(31)
        free.stage("p-2", code())                              # this window is now used, to stage
        try:
            free.land(s3["staged_oid"][:12], code())           # later than p-3's stage, and used all the same
            raise AssertionError("one code staged one proposal and landed another")
        except AirlockError as e:
            assert "already used for stage" in str(e) and "consume-once" in str(e), str(e)
        assert store.resolve_ref(CANON) == canon_before and airlock.state("p-3")["state"] == "staged"
        free.revert("p-3"); free.revert("p-2")
        print("4.  the airlock: the window that staged one proposal lands no other")

        # ---- 2f. the console clear opens the relay; a land moves the clock and the count starts again
        guard.clear("practitioner")
        assert payload(await call("canon_state"))["practitioner_attention"] == 0
        r = await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=wrong())
        assert "wrong code 1 of 3" in err_text(r), err_text(r)
        clock.advance(31)
        out = payload(await call("proposal_land", staged_oid_prefix=st["staged_oid"][:12], code=code()))
        assert out["seq"] == "3c", out
        last = rows(guard)[-1]
        assert (last["is_code"], last["valid"], last["done"]) == (1, 1, 1), "all three marks: a usage"
        r = await call("proposal_stage", proposal_id="p-2", code=wrong())
        assert "wrong code 1 of 3" in err_text(r), ("the land moved canon's clock; the count began again", err_text(r))
        print("2f. guard --clear opens the relay; the land is a usage; after it the count starts at one")

    # ================================================================== 3. a process bound to a seat
    guard2 = CodeGuard(secret=lambda: secret, epoch=lambda: store.resolve_ref(CANON), canon="Test",
                       clock=clock, audit=audit, seat_limit=2, canon_limit=5)
    pinned = build_server(store, index, emb, audit, DefaultPolicy(), airlock, bound_instance="r2",
                          binding_mode="strict", guard=guard2, join_gate=False, reconcile_gate=False)
    async with connect(pinned) as client:
        r = await client.call_tool("proposal_stage", {"proposal_id": "p-2", "code": wrong()})   # no name given
        assert "(1 of 2 for this seat)" in err_text(r), ("the seat is the one the process is bound to", err_text(r))
        r = await client.call_tool("proposal_stage", {"proposal_id": "p-2", "code": wrong(), "seat": "r2"})
        assert "(2 of 2 for this seat)" in err_text(r), err_text(r)
        before = len(rows(guard2))
        r = await client.call_tool("proposal_stage", {"proposal_id": "p-2", "code": wrong(), "seat": "r3"})
        assert is_err(r) and "pinned to 'r2'" in err_text(r) and "code was not used" in err_text(r), err_text(r)
        assert len(rows(guard2)) == before, "a call the binding refuses never reaches the relay: no row, no count"
        clock.advance(31)
        r = await client.call_tool("proposal_stage", {"proposal_id": "p-2", "code": code(), "seat": "r2"})
        assert is_err(r) and "The relay is closed for this seat" in err_text(r), err_text(r)
        assert not guard2.closed(), "the seat is closed; the canon's own limit is not reached"
    print("3.  a bound process: the seat's limit counts the bound seat, whatever name the call gives")

    print("\nOK -- the code guard: one call for each code; only a checked, wrong code is a fail; "
          "two limits at canon's clock; the console and a land open the relay.")


anyio.run(main)

# ================================================================== 5. the console
work = tempfile.mkdtemp(prefix="cap-guard-admin-")
gd = os.path.join(work, "stasima.git")
sp.run(["git", "init", "--bare", "-q", gd], check=True)
LocalCapStore(gd, approvers={"practitioner"}).bootstrap_canon(
    {"practice/seed.md": compose_entry({"type": "kno", "title": "Seed", "status": "active"}, "seed").encode()},
    "bootstrap")
with open(os.path.join(work, "totp.secret"), "w") as f:
    f.write(secret)
cfgpath = os.path.join(work, "stasima.toml")
with open(cfgpath, "w", encoding="utf-8") as f:
    f.write(f'git_dir = "{gd.replace(os.sep, "/")}"\nguard_seat_limit = 1\nguard_canon_limit = 2\n')


def run(*argv):
    return admin.run(admin.build_parser().parse_args(["--config", cfgpath, *argv]))


st = run("guard")
assert not st["closed"] and (st["seat_limit"], st["canon_limit"], st["window_s"]) == (1, 2, 120), st
assert os.path.exists(os.path.join(work, "guard.sqlite")), "the table is its own file, beside the audit log"

from stasima.config import Config                                           # noqa: E402
from stasima.cap_server import components_from_config, guard_from_config   # noqa: E402
import time                                                                 # noqa: E402
cfg = Config.load(cfgpath)
store, _, _, audit, _, airlock = components_from_config(cfg)
service = guard_from_config(cfg, store, audit, airlock)                     # the table the service writes
now_ok = {totp_at(secret, int(time.time() // 30) + d) for d in (-2, -1, 0, 1, 2)}
bad = [f"{n:06d}" for n in range(20) if f"{n:06d}" not in now_ok][:2]
for b in bad:
    refused(service.receive, "stage", b, "p-1")
st = run("guard")
assert st["closed"] and st["wrong_at_this_clock"] == 2 and len(st["calls"]) == 2, st
out = run("guard", "--clear")
assert out["cleared"] == 2, out
assert not run("guard")["closed"] and not service.closed()
assert audit.events(op="relay_cleared")[-1]["detail"]["cleared"] == 2
from stasima.config import ConfigError                                      # noqa: E402
for line, words in (("guard_window_s = 60", "guard_window_s must be at least 90"),
                    ("guard_seat_limit = 9\nguard_canon_limit = 3", "1 <= guard_seat_limit <= guard_canon_limit"),
                    ("guard_canon_limit = \"many\"", "guard_canon_limit must be an integer")):
    badcfg = os.path.join(work, "bad.toml")
    with open(badcfg, "w", encoding="utf-8") as f:
        f.write(f'git_dir = "{gd.replace(os.sep, "/")}"\n{line}\n')
    try:
        Config.load(badcfg)
        raise AssertionError(f"the config accepted: {line}")
    except ConfigError as e:
        assert words in str(e), e
print("5.  the console: `guard` shows the count the service wrote; `guard --clear` opens the relay and is audited")
