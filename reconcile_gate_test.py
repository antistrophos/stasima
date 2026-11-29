# SPDX-License-Identifier: Apache-2.0
"""
Reconcile before authoring — a seat that has not reconciled with canon's current tip can read
everything and author nothing (the practitioner's ruling, 2026-11-28).

  1. A fresh seat: a write, a message and a vantage are refused, each naming the two calls and the
     op refused. Nothing is written, and each refusal is audited under its own op.
  2. Reads are never refused for it.
  3. After the two calls the order is the taught one: reconcile, then the join, then everything.
     One reconcile covers every act that follows.
  4. Canon lands: the same seat is refused again until it reconciles with the new tip. Reads stay open.
  5. reconcile_gate=False frees a write on a scratch server. It never frees a proposal.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima.cap_server import build_server, land_and_record
from stasima.local_capstore import LocalCapStore, Approval, PERSP_PREFIX
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

work, gd = fresh_repo("cap-reconcile-gate-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
emb = StubEmbedder(64)
store.bootstrap_canon(
    {"practice/seed.md": compose_entry({"type": "kno", "title": "Seed", "status": "active"}, "seed").encode()},
    "bootstrap")
CANON = "refs/heads/main"


def server(**kw):
    return build_server(store, index, emb, audit, binding_mode="off", **kw)


JOIN = {"domain": "state", "slug": "first-standing", "body": "where I stand", "op_id": "join", "tick": "1"}


async def main():
    async with connect(server()) as c:
        async def call(tool, seat="Nova", **args):
            return await c.call_tool(tool, {"seat": seat, **args} if seat else args)

        tip = store.resolve_ref(CANON)

        # 1. a fresh seat authors nothing before it reconciles, the join included
        for tool, args in [
            ("entry_write", JOIN),
            ("entry_write", {"domain": "practice", "slug": "note", "body": "b", "op_id": "n1"}),
            ("message_send", {"recipients": ["Old"], "subject": "s", "body": "b", "op_id": "n2"}),
            ("vantage_write", {"entry": "practice/note.md", "body": "v", "op_id": "n3"}),
        ]:
            r = await call(tool, **args)
            said = err_text(r)
            assert is_err(r) and f"reconcile with current canon {tip[:12]} first" in said, (tool, said)
            assert "canon_diff, then canon_reconcile" in said and f"{tool} is refused until then" in said, said
            assert "Reads are open" in said, said
        assert store.resolve_ref(PERSP_PREFIX + "Nova") is None, "a refused seat wrote nothing"
        for op in ("entry_write", "message_send", "vantage_write"):
            rows = [e for e in audit.events(op=op, actor="Nova") if e["outcome"] == "denied"]
            assert rows and all(e["detail"]["reason"] == "not reconciled with current canon"
                                and e["detail"]["canon_tip"] == tip for e in rows), (op, rows)
        print("1. before a reconcile: a write, a message and a vantage are refused and audited, each under its own op")

        # 2. reads are never refused for it
        for tool, seat, args in [
            ("canon_state", None, {}),
            ("seat_list", None, {}),
            ("entry_read", None, {"ref": "canon", "path": "practice/seed.md"}),
            ("entry_list", None, {"ref": "canon"}),
            ("seat_state", "Nova", {}),
            ("message_inbox", "Nova", {}),
            ("entry_search", "Nova", {"query": "seed"}),
            ("seat_whoami", "Nova", {}),
        ]:
            r = await call(tool, seat, **args)
            assert not is_err(r), (tool, err_text(r))
        print("2. reads stay open to a seat that has not reconciled")

        # 3. reconcile, then the join, then everything; one reconcile covers what follows
        assert not is_err(await call("canon_diff"))
        r = await call("entry_write", domain="practice", slug="note", body="b", op_id="n1")
        assert is_err(r) and "reconcile with current canon" in err_text(r), "a pull alone is not a reconcile"
        assert not is_err(await call("canon_reconcile", body="read the seed; nothing of mine to revise"))
        r = await call("entry_write", domain="practice", slug="note", body="b", op_id="n1")
        assert is_err(r) and "::1 state update" in err_text(r), ("after the reconcile the next refusal is the join", err_text(r))
        assert not is_err(await call("entry_write", **JOIN))
        for tool, args in [
            ("entry_write", {"domain": "practice", "slug": "note", "body": "b", "op_id": "n1"}),
            ("message_send", {"recipients": ["Old"], "subject": "s", "body": "b", "op_id": "n2"}),
            ("vantage_write", {"entry": "practice/note.md", "body": "v", "op_id": "n3"}),
            ("proposal_append_entry", {"proposal_id": "p-1", "domain": "practice", "slug": "note", "body": "b",
                                       "op_id": "p1"}),
            ("proposal_append_entry", {"proposal_id": "p-1", "domain": "meta/log", "slug": "3c", "type": "log",
                                       "seq": "3c", "body": "the first land", "op_id": "p1-log"}),
        ]:
            r = await call(tool, **args)
            assert not is_err(r), (tool, err_text(r))
        print("3. reconcile, then the join, then a write, a message, a vantage and a proposal: one reconcile covers all")

        # 4. canon lands: refused again until the seat reconciles with the new tip
        prepared = store.prepare_merge("refs/cap/proposals/p-1")
        land_and_record(store, index, emb, audit, prepared, Approval(prepared.candidate_oid, "practitioner", "cli"))
        new_tip = store.resolve_ref(CANON)
        assert new_tip != tip
        r = await call("entry_write", domain="practice", slug="after-the-land", body="b", op_id="n4")
        assert is_err(r) and f"reconcile with current canon {new_tip[:12]} first" in err_text(r), err_text(r)
        r = await call("message_send", recipients=["Old"], subject="s2", body="b", op_id="n5")
        assert is_err(r) and "message_send is refused until then" in err_text(r), err_text(r)
        assert not is_err(await call("entry_read", None, ref="canon", path="practice/note.md")), "reads stay open"
        assert not is_err(await call("canon_diff"))
        assert not is_err(await call("canon_reconcile", body="my note landed; position unchanged"))
        assert not is_err(await call("entry_write", domain="practice", slug="after-the-land", body="b", op_id="n4"))
        print("4. after a land the seat is refused until it reconciles with the new tip; reads stay open")

    # 5. the switch frees a write on a scratch server, never a proposal
    async with connect(server(reconcile_gate=False)) as c:
        r = await c.call_tool("entry_write", {"seat": "Scratch", **JOIN})
        assert not is_err(r), err_text(r)
        r = await c.call_tool("entry_write", {"seat": "Scratch", "domain": "practice", "slug": "s", "body": "b",
                                              "op_id": "s1"})
        assert not is_err(r), err_text(r)
        r = await c.call_tool("proposal_append_entry", {"seat": "Scratch", "proposal_id": "p-s", "domain": "practice",
                                                        "slug": "s", "body": "b", "op_id": "s2"})
        assert is_err(r) and "reconcile with current canon" in err_text(r), err_text(r)
        print("5. reconcile_gate=False: a write passes with no reconcile; a proposal is still refused")

    print("\nOK -- reconcile before authoring: refused and audited, reads open, the taught order, again after a land.")


anyio.run(main)
