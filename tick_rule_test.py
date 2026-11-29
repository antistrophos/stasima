# SPDX-License-Identifier: Apache-2.0
"""
The tick rule (the practitioner's rulings, 2026-11-28 and 2026-11-29): a seat declares its own
clock, the server never moves it, and the server holds a new declaration to the seat's own trail.

  1. `seat_state` and a state update's answer carry the standing: `last_tick`, `next_tick`, and
     the `state_line`, filled in from the `tick` field and the canon the seat reconciled with;
  2. the hard rule: a number the seat has declared is refused, however often it is sent;
  3. the soft rule: a number that is not the next one is warned about once: refused with the last
     and the next in the refusal, and accepted when the same call is sent again;
  4. the order is the order of first writes: after a deliberate step back, the next number follows
     the step, and a number already held is passed over;
  5. a warning frees one number against one last tick, and only the most recent one is remembered;
  6. a tick belongs to the first write of its entry: a path written again keeps the tick it has,
     and a call that gives another is refused;
  7. the forms: one stored form for a tick; a reconcile report never ticks;
  8. a seat with no tick in the field has no last and is held to nothing;
  9. each refusal and each warning is audited, and nothing is written by either.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima.cap_server import build_server
from stasima.local_capstore import LocalCapStore, Identity, PERSP_PREFIX
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

work, gd = fresh_repo("cap-tick-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
e = lambda t, b: compose_entry({"type": t, "title": "x", "status": "active"}, b).encode()
store.bootstrap_canon({"practice/seed.md": e("kno", "seed"), "meta/log/1.md": e("log", "::1")}, "bootstrap")
canon = store.resolve_ref("refs/heads/main")

# a seat from before the field: entries, and no tick in any envelope
store.commit(PERSP_PREFIX + "Old", {"practice/legacy.md": e("kno", "written before the field")}, "legacy",
             Identity("Old"), expected_parent=None, op_id="old-1")

mcp = build_server(store, index, StubEmbedder(64), audit, binding_mode="off", deployment_name="Trial", seq_origin=0)
n_op = [0]
WARNED = ["send the same call again: this warning is given once", "Nothing was written"]


async def main():
    async with connect(mcp) as c:
        async def state(seat="Nova"):
            return payload(await c.call_tool("seat_state", {"seat": seat}))

        async def write(slug, tick="", seat="Nova", **kw):
            n_op[0] += 1
            args = {"seat": seat, "domain": "state", "slug": slug, "body": f"where I stand: {slug}",
                    "op_id": kw.pop("op_id", f"op-{n_op[0]}"), **kw}
            if tick:
                args["tick"] = tick
            return await c.call_tool("entry_write", args)

        async def ok(slug, tick="", **kw):
            r = await write(slug, tick, **kw)
            assert not is_err(r), err_text(r)
            return payload(r)

        async def no(wants, slug, tick="", **kw):
            r = await write(slug, tick, **kw)
            assert is_err(r), (slug, tick, payload(r))
            for w in wants:
                assert w in err_text(r), (w, err_text(r))
            return err_text(r)

        def held(path, seat="Nova"):
            return path in store.list_paths(PERSP_PREFIX + seat)

        # 1. the standing, before and after the join
        s = await state()
        assert "last_tick" not in s and "next_tick" not in s and "state_line" not in s, s
        await c.call_tool("canon_diff", {"seat": "Nova"})
        await c.call_tool("canon_reconcile", {"seat": "Nova", "body": "first pull"})
        s = await state()
        assert s["state_line"] == f"Nova @ Trial ::0 ({canon[:7]})" and "last_tick" not in s, s
        j = await ok("arrived", "::1")
        line = f"Nova ::1 ({j['oid'][:7]}) @ Trial ::0 ({canon[:7]})"
        assert j["state_line"] == line and j["last_tick"] == {"tick": "1", "path": "state/arrived.md"}, j
        assert j["next_tick"] == "2", j
        s = await state()
        assert s["state_line"] == line and s["next_tick"] == "2" and s["ticks"] == {"state/arrived.md": "1"}, s
        w = await ok("second", "2")
        assert w["last_tick"]["tick"] == "2" and w["next_tick"] == "3" and "::2 (" in w["state_line"], w
        plain = await ok("a-note")                       # a state entry that declares nothing
        assert "state_line" not in plain and "last_tick" not in plain, plain
        print("1. standing: the canon clock alone before the join; after a tick, the line, the last and the next")

        # 2. the hard rule
        for _ in range(2):                               # sending it again frees nothing
            said = await no(["::2 is already declared, at state/second.md", "declared forward", "Send tick='3'",
                             "Nothing was written"], "again", "2")
            assert "this warning is given once" not in said, said
        assert not held("state/again.md")
        print("2. a number the seat has declared is refused, however often it is sent")

        # 3. the soft rule: warned once
        await no(["::5 is not your next number", "Your last tick is ::2 (state/second.md), so the next is ::3",
                  "Send tick='3'", *WARNED], "fifth", "5")
        assert not held("state/fifth.md")
        w = await ok("fifth", "5")                       # the same call again
        assert w["last_tick"] == {"tick": "5", "path": "state/fifth.md"} and w["next_tick"] == "6", w
        print("3. a number that is not the next is refused once, then accepted when the call is sent again")

        # 4. the order is the order of first writes
        await no(["::3 is not your next number", "so the next is ::6", *WARNED], "third", "3")
        await ok("third", "3")                           # a deliberate step back
        s = await state()
        assert s["last_tick"]["tick"] == "3" and s["next_tick"] == "4", s      # the next follows the step
        await ok("fourth", "4")
        s = await state()
        assert s["last_tick"]["tick"] == "4" and s["next_tick"] == "6", s      # ::5 is held, so it is passed over
        await no(["::5 is already declared, at state/fifth.md", "Send tick='6'"], "fifth-again", "5")
        last = await ok("sixth", "6", op_id="the-sixth")
        replay = await ok("sixth", "6", op_id="the-sixth")          # the same act, sent again at once
        assert replay.get("replayed") is True and replay["oid"] == last["oid"], replay
        print("4. after a step back the next number follows the step; a held number is passed over")

        # 5. what a warning frees
        await no(["::9 is not your next number", *WARNED], "ninth", "9")
        await no(["::8 is not your next number", *WARNED], "eighth", "8")      # another number: its own warning
        await no(["::9 is not your next number", *WARNED], "ninth", "9")       # only the latest warning is remembered
        await ok("seventh", "7")                                                # the seat takes the next number after all
        await no(["::9 is not your next number", "Your last tick is ::7 (state/seventh.md), so the next is ::8",
                  *WARNED], "ninth", "9")                                       # its standing changed: warned again
        await ok("ninth", "9")
        assert not held("state/eighth.md")
        print("5. a warning frees one number against one last tick; the most recent warning is the one remembered")

        # 6. a tick belongs to the first write of its entry
        again = dict(status="superseded", superseded_by=["state/fifth.md"])
        r = await c.call_tool("entry_write", {"seat": "Nova", "domain": "state", "slug": "second",
                                             "body": "where I stand: second", "op_id": "retire-2", **again})
        assert not is_err(r), err_text(r)
        text = store.read_blob(PERSP_PREFIX + "Nova", "state/second.md").decode()
        assert "status: superseded" in text and "\ntick: 2\n" in text, text       # the number was not dropped
        r = await c.call_tool("entry_write", {"seat": "Nova", "domain": "state", "slug": "second", "tick": "2",
                                             "body": "where I stand: second", "op_id": "retire-2b", **again})
        assert not is_err(r), err_text(r)
        for _ in range(2):                               # not a warning: sending it again frees nothing
            r = await c.call_tool("entry_write", {"seat": "Nova", "domain": "state", "slug": "second", "tick": "b",
                                                 "body": "where I stand: second", "op_id": "retire-2c", **again})
            assert is_err(r) and "state/second.md is already written and declared ::2" in err_text(r), err_text(r)
            assert "never changes after" in err_text(r) and "Send tick='2', or leave `tick` out" in err_text(r)
        r = await c.call_tool("entry_write", {"seat": "Nova", "domain": "state", "slug": "a-note", "tick": "a",
                                             "body": "where I stand: a-note", "op_id": "backfill"})
        assert is_err(r) and "is already written and carries no tick" in err_text(r), err_text(r)
        await ok("sixth", "6", op_id="the-sixth-later")             # the same entry again, after other writes
        s = await state()
        assert s["last_tick"] == {"tick": "9", "path": "state/ninth.md"} and s["next_tick"] == "a", s
        print("6. a path written again keeps its tick; another tick, or a first tick, is refused there")

        # 7. the forms
        for bad in ("0x1a", "-1", "1_0", "::"):
            await no(["tick= must be a hex seq"], "bad", bad)
        await ok("tenth", "::00A")                       # ten, the next number, in another spelling
        s = await state()
        assert s["ticks"]["state/tenth.md"] == "a" and s["last_tick"]["tick"] == "a" and s["next_tick"] == "b", s
        await no(["a reconcile report never carries a tick"], "reconciled-by-hand", "b")
        print("7. one stored form for a tick; a reconcile report never ticks")

        # 8. a seat with no tick in the field
        await c.call_tool("canon_diff", {"seat": "Old"})
        await c.call_tool("canon_reconcile", {"seat": "Old", "body": "first pull"})
        s = await state("Old")
        assert "last_tick" not in s and s["state_line"] == f"Old @ Trial ::0 ({canon[:7]})", s
        w = await ok("now", "3b", seat="Old")            # its prose trail is its own; nothing to hold it to
        assert w["last_tick"]["tick"] == "3b" and w["next_tick"] == "3c", w
        await ok("next", "3c", seat="Old")
        await no(["::3b is already declared, at state/now.md"], "once-more", "3b", seat="Old")
        print("8. a seat with no tick in the field declares its first freely, and is held to it after")

    # 9. the audit log holds each refusal and each warning
    reasons = [(ev.get("detail") or {}).get("reason") for ev in audit.events(op="entry_write")
               if ev.get("outcome") == "denied"]
    for want, count in [("tick already declared", 4), ("an entry's tick never changes", 3)]:
        assert reasons.count(want) == count, (want, reasons.count(want), reasons)
    warnings = [(ev["detail"]["tick"], ev["detail"]["last"], ev["detail"]["next"], ev["outcome"])
                for ev in audit.events(op="tick_warning")]
    assert warnings == [("5", "2", "3", "denied"), ("3", "5", "6", "denied"), ("9", "6", "7", "denied"),
                        ("8", "6", "7", "denied"), ("9", "6", "7", "denied"), ("9", "7", "8", "denied")], warnings
    came_through = [(ev["detail"]["tick"], ev["detail"]["last_tick"]) for ev in audit.events(op="entry_write")
                    if (ev.get("detail") or {}).get("warned")]
    assert came_through == [("5", "2"), ("3", "5"), ("9", "7")], came_through
    print("9. each refusal and each warning is a row; a number that came through after one is recorded with the tick it left")


anyio.run(main)
print("\nOK -- the tick rule: a number is declared once; the next is expected; any other is warned about once.")
