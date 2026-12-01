# SPDX-License-Identifier: Apache-2.0
"""
The stage answers with what it froze.

The practitioner's rulings (2026-11-30): the seat that relays a stage reads back the same lines the
console's preview shows, in full, and it reads them from the stage's own answer, not from a second
call. So `proposal_stage` returns `adds`, `modifies`, `attributions`, `retires` (each retirement
with who wrote the entry and who proposes to retire it) and `open_supersedes`, as `proposal_preview`
gives them for the proposal it has just frozen.
"""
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
from stasima.airlock import Airlock, totp_at, generate_secret
from stasima.cap_server import build_server, compose_entry, land_and_record, _validate_log_entry
from _testkit import payload, is_err, err_text

from mcp.client import Client as connect

LINES = ("adds", "modifies", "attributions", "retires", "open_supersedes")


class Clock:
    def __init__(self, t=1_000_000.0): self.t = t
    def __call__(self): return self.t
    def advance(self, s): self.t += s


async def main():
    work = tempfile.mkdtemp(prefix="cap-stage-answer-")
    gd = os.path.join(work, "stasima.git")
    sp.run(["git", "init", "--bare", "-q", gd], check=True)
    store = LocalCapStore(gd, approvers={"practitioner"})
    index, emb, audit = SqliteMapIndex(":memory:"), StubEmbedder(dim=64), SqliteAuditLog(":memory:")
    store.bootstrap_canon(
        {"practice/z.md": compose_entry({"type": "kno", "title": "Z", "status": "active"}, "z body").encode()},
        "bootstrap")
    secret_path = os.path.join(work, "totp.secret")
    with open(secret_path, "w") as f:
        f.write(generate_secret())
    secret = open(secret_path).read().strip()
    clock = Clock()
    code = lambda: totp_at(secret, int(clock.t // 30))
    airlock = Airlock(store, audit, secret_path=secret_path,
                      land_fn=lambda prepared, approval: land_and_record(store, index, emb, audit, prepared, approval),
                      validate_fn=lambda prepared: _validate_log_entry(store, prepared),
                      approver="practitioner", floor_s=120, ceiling_s=7200, clock=clock)
    mcp = build_server(store, index, emb, audit, DefaultPolicy(), airlock, binding_mode="off",
                       join_gate=False, reconcile_gate=False)
    async with connect(mcp) as client:
        async def call(name, **kw):
            r = await client.call_tool(name, kw)
            assert not is_err(r), (name, err_text(r))
            return payload(r)

        for seat in ("Bram", "Wren"):
            await call("canon_diff", seat=seat)
            await call("canon_reconcile", seat=seat, body="read canon")
        await call("entry_write", seat="Wren", domain="practice", slug="w", body="w body", op_id="w1")

        # one proposal with every kind of line: an entry that retires canon's; an entry whose
        # `supersedes` names a path that is not there; an entry carried for the seat that wrote it
        await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="practice", slug="z9",
                   body="z, ninth", op_id="t1", retires=["practice/z.md"])
        await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="practice", slug="y",
                   body="y body", op_id="t2", supersedes=["practice/never.md"])
        await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="practice", slug="w",
                   body="w body", op_id="t3", origin_author="Wren")
        await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="meta/log", slug="",
                   body="the story", op_id="t4")
        # and a plain one
        await call("proposal_append_entry", seat="Bram", proposal_id="p-u", domain="practice", slug="u",
                   body="u body", op_id="u1")
        await call("proposal_append_entry", seat="Bram", proposal_id="p-u", domain="meta/log", slug="",
                   body="the other story", op_id="u2")

        seen = await call("proposal_preview", proposal_id="p-t")
        st = await call("proposal_stage", proposal_id="p-t", code=code(), seat="Bram")
        assert len(st["staged_oid"]) == 40 and st["relayed_by"] == "Bram" and st["changed_paths"], st
        for name in LINES:
            assert st[name] == seen[name], (name, st[name], seen[name])
        assert st["retires"] == [{"path": "practice/z.md", "superseded_by": "practice/z9.md",
                                  "author": "practitioner", "proposed_by": "Bram"}], st["retires"]
        assert st["open_supersedes"] == [{"entry": "practice/y.md", "supersedes": "practice/never.md"}], st
        assert st["attributions"] == {"practice/w.md": {"authored": "Wren", "proposed": "Bram"}}, st["attributions"]
        assert st["modifies"] == ["practice/z.md"], st["modifies"]
        assert {"practice/z9.md", "practice/y.md", "practice/w.md"} <= set(st["adds"]), st["adds"]
        assert sorted(st["adds"] + st["modifies"]) == sorted(st["changed_paths"]), "the split is the whole change"
        print("1. the stage's answer carries the preview's lines for what it froze: a retirement with both names, "
              "an open edge, an entry carried for another seat")

        clock.advance(31)
        st = await call("proposal_stage", proposal_id="p-u", code=code(), seat="Bram")
        assert (st["retires"], st["open_supersedes"], st["attributions"], st["modifies"]) == ([], [], {}, []), st
        assert "practice/u.md" in st["adds"], st["adds"]
        print("2. a plain proposal: every line is there, and the ones with nothing to say are empty")

    print("\nOK -- the stage answers with what it froze, in the preview's own lines.")


anyio.run(main)
