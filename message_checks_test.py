# SPDX-License-Identifier: Apache-2.0
"""
A message's header is checked at the send — two rules that were conventions the server accepted in
silence.

  1. Recipients. A recipient is an exact seat name. A name that differs from a seat's only in case
     or spacing is refused, with the seat's own name in the refusal. A name no seat holds is sent
     and reported in `no_seat` (a message may wait for a seat that has not arrived). An empty list
     is refused. The practitioner's inbox is a known name.
  2. Supersedes. A message retires only its sender's own earlier message. A path that is another
     sender's message, no message at all, or the message itself is refused. It was accepted before
     and ignored at every read.

A refusal writes nothing and is audited.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima.cap_server import build_server
from stasima.local_capstore import LocalCapStore, PERSP_PREFIX
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

work, gd = fresh_repo("cap-message-checks-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
store.bootstrap_canon(
    {"practice/seed.md": compose_entry({"type": "kno", "title": "Seed", "status": "active"}, "seed").encode()},
    "bootstrap")


def server():
    # the join and the reconcile requirement have their own tests
    return build_server(store, index, StubEmbedder(64), audit, binding_mode="off",
                        join_gate=False, reconcile_gate=False)


async def main():
    async with connect(server()) as c:
        n = 0

        async def send(seat, recipients, **kw):
            nonlocal n
            n += 1
            kw.setdefault("op_id", f"m{n}")
            return await c.call_tool("message_send", {"seat": seat, "recipients": recipients,
                                                      "subject": "s", "body": "b", **kw})

        def held(seat, op_id):
            try:
                store.read_blob(PERSP_PREFIX + seat, f"messages/{op_id}.md")
                return True
            except Exception:                                   # noqa: BLE001 — absent, by any name
                return False

        # two seats that are here
        for seat in ("Tilth", "Wren"):
            r = await c.call_tool("entry_write", {"seat": seat, "domain": "practice", "slug": "own",
                                                  "body": f"{seat}'s entry", "op_id": f"e-{seat}"})
            assert not is_err(r), err_text(r)

        # ---- 1. recipients
        r = await send("Wren", ["Tilth"], op_id="exact")
        out = payload(r)
        assert not is_err(r) and "no_seat" not in out and "note" not in out, out

        for bad, want in [(["tilth"], "'Tilth'"), (["TILTH"], "'Tilth'"), ([" Tilth "], "'Tilth'"),
                          (["Tilth", "wren"], "'Wren'"), (["Practitioner"], "'practitioner'")]:
            r = await send("Wren", bad, op_id=f"near-{n}")
            said = err_text(r)
            assert is_err(r) and "is not a seat here" in said and f"send to {want}" in said, (bad, said)
            assert not held("Wren", f"near-{n - 1}") and not held("Wren", f"near-{n}"), "a refused message is not written"
        for bad in ([], [""], ["Tilth", "  "]):
            r = await send("Wren", bad, op_id=f"none-{n}")
            assert is_err(r) and "a message has recipients" in err_text(r), (bad, err_text(r))

        r = await send("Wren", ["Tilth", "Nobody-Yet"], op_id="waits")
        out = payload(r)
        assert not is_err(r) and out["no_seat"] == ["Nobody-Yet"] and "Nobody-Yet" in out["note"], out
        assert "waits in that inbox" in out["note"] and held("Wren", "waits"), out
        inbox = payload(await c.call_tool("message_inbox", {"seat": "Nobody-Yet"}))["messages"]
        assert [m["path"] for m in inbox] == ["messages/waits.md"], "the message is there when that seat arrives"

        r = await send("Wren", ["practitioner"], op_id="to-the-practitioner")
        assert not is_err(r) and "no_seat" not in payload(r), payload(r)

        denied = [e for e in audit.events(op="message_send", actor="Wren") if e["outcome"] == "denied"]
        reasons = {e["detail"]["reason"] for e in denied}
        assert reasons == {"recipient differs from a seat only in case or spacing", "no recipient, or a blank one"}, reasons
        print("1. recipients: an exact name is sent; a near miss is refused with the seat's name; a name no seat "
              "holds is sent and reported; an empty list is refused")

        # ---- 2. supersedes
        r = await send("Wren", ["Tilth"], op_id="ask-1")
        assert not is_err(r)
        r = await send("Wren", ["Tilth"], op_id="ask-2", supersedes=["messages/ask-1"])       # no .md given
        assert not is_err(r), err_text(r)
        by_path = {m["path"]: m for m in payload(await c.call_tool(
            "message_inbox", {"seat": "Tilth", "unread_only": False}))["messages"]}
        assert by_path["messages/ask-1.md"]["superseded_by"] == "messages/ask-2.md", by_path["messages/ask-1.md"]
        assert by_path["messages/ask-2.md"]["supersedes"] == ["messages/ask-1.md"], by_path["messages/ask-2.md"]

        r = await send("Tilth", ["Wren"], op_id="reply-1")
        assert not is_err(r)
        for label, edge in [("another sender's message", ["messages/ask-2.md"]),
                            ("a message that does not exist", ["messages/never-sent.md"]),
                            ("an entry that is not a message", ["practice/own.md"]),
                            ("the message itself", ["messages/bad-edge.md"]),
                            ("one good path and one bad", ["messages/reply-1.md", "messages/ask-1.md"])]:
            r = await send("Tilth", ["Wren"], op_id="bad-edge", supersedes=edge)
            said = err_text(r)
            assert is_err(r) and "not an earlier message you sent" in said and "leave `supersedes` out" in said, (label, said)
            assert not held("Tilth", "bad-edge"), f"refused ({label}), so not written"
        wren_inbox = payload(await c.call_tool("message_inbox", {"seat": "Wren", "unread_only": False}))["messages"]
        assert all(not m["superseded_by"] for m in wren_inbox), "no refused edge retired anything"
        r = await send("Tilth", ["Wren"], op_id="reply-2", supersedes=["messages/reply-1.md"])
        assert not is_err(r), err_text(r)
        reasons = {e["detail"]["reason"] for e in audit.events(op="message_send", actor="Tilth") if e["outcome"] == "denied"}
        assert reasons == {"supersedes names no message of the sender's"}, reasons
        print("2. supersedes: the sender's own earlier message is retired; another sender's, a missing one, a "
              "non-message and the message itself are refused")

    print("\nOK -- a message's recipients and its supersedes edge are checked at the send; a refusal writes nothing.")


anyio.run(main)
