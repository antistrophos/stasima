# SPDX-License-Identifier: Apache-2.0
"""
The unstage has an owner — a stage records the seat that relayed it, and only that seat or the
practitioner's console unstages it.

`proposal_unstage` needs no code, so that declining a relay is free. The suite's relay file has
always said that only the seat that relayed the stage unstages it; the server could not enforce it,
because the stage call carried no seat. Now `proposal_stage` may name the seat.

  1. A stage that names its seat: another seat's unstage is refused and audited, the stage stands,
     and the relaying seat unstages freely.
  2. A stage that names no seat is unstaged by any seat, as before (a client on the earlier skill).
  3. The name must be a seat that is here, in its exact casing; a refusal spends no code.
  4. The console unstages any stage.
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
from stasima.airlock import Airlock, AirlockError, totp_at, generate_secret
from stasima.cap_server import build_server, compose_entry, land_and_record, _validate_log_entry
from mcp.client import Client as connect
from _testkit import payload, is_err, err_text


class Clock:
    def __init__(self, t=1_000_000.0): self.t = t
    def __call__(self): return self.t
    def advance(self, s): self.t += s


async def main():
    work = tempfile.mkdtemp(prefix="cap-unstage-")
    gd = os.path.join(work, "stasima.git")
    sp.run(["git", "init", "--bare", "-q", gd], check=True)
    store = LocalCapStore(gd, approvers={"practitioner"})
    index, emb, audit = SqliteMapIndex(":memory:"), StubEmbedder(dim=64), SqliteAuditLog(":memory:")
    store.bootstrap_canon(
        {"practice/seed.md": compose_entry({"type": "kno", "title": "Seed", "status": "active"}, "seed").encode()},
        "bootstrap")
    secret_path = os.path.join(work, "totp.secret")
    with open(secret_path, "w") as f:
        f.write(generate_secret())
    secret = open(secret_path).read().strip()
    clock = Clock()
    code = lambda: totp_at(secret, int(clock.t // 30))       # the code the practitioner's app shows "now"
    airlock = Airlock(store, audit, secret_path=secret_path,
                      land_fn=lambda prepared, approval: land_and_record(store, index, emb, audit, prepared, approval),
                      validate_fn=lambda prepared: _validate_log_entry(store, prepared),
                      approver="practitioner", floor_s=120, ceiling_s=7200, clock=clock)
    # the join and the reconcile requirement have their own tests
    mcp = build_server(store, index, emb, audit, DefaultPolicy(), airlock, binding_mode="off",
                       join_gate=False, reconcile_gate=False)
    async with connect(mcp) as client:
        async def call(name, **kw):
            return await client.call_tool(name, kw)

        for seat in ("r2", "r3"):                                  # two seats that are here
            await call("canon_diff", seat=seat)
            assert not is_err(await call("canon_reconcile", seat=seat, body="read canon"))
        for pid in ("p-1", "p-2", "p-3"):
            assert not is_err(await call("proposal_append_entry", seat="r2", proposal_id=pid, domain="practice",
                                         slug=pid, body=f"{pid} entry", op_id=f"{pid}-1"))
            assert not is_err(await call("proposal_append_entry", seat="r2", proposal_id=pid, domain="meta/log",
                                         slug="3c", seq="3c", body="the first land", op_id=f"{pid}-log"))

        # ---- 1. a stage that names its seat
        st = payload(await call("proposal_stage", proposal_id="p-1", code=code(), seat="r2"))
        assert st["relayed_by"] == "r2" and len(st["staged_oid"]) == 40, st
        r = await call("proposal_unstage", seat="r3", proposal_id="p-1")
        said = err_text(r)
        assert is_err(r) and "was staged through r2" in said and "Only r2, or the practitioner at the console" in said, said
        assert "Nothing was changed" in said, said
        assert airlock.state("p-1")["state"] == "staged", "a refused unstage leaves the stage standing"
        denied = audit.events(op="airlock_revert_denied")
        assert len(denied) == 1 and denied[0]["actor"] == "r3" and denied[0]["outcome"] == "denied", denied
        assert denied[0]["detail"] == {"proposal": "p-1", "relayed_by": "r2"}, denied[0]
        out = payload(await call("proposal_unstage", seat="r2", proposal_id="p-1"))
        assert out["state"] == "open" and airlock.state("p-1")["state"] == "open", out
        print("1. a stage that names its seat: another seat's unstage is refused and audited; the relaying seat unstages")

        # ---- 2. a stage that names no seat: any seat unstages, as before
        clock.advance(31)
        st = payload(await call("proposal_stage", proposal_id="p-2", code=code()))
        assert "relayed_by" not in st, st
        out = payload(await call("proposal_unstage", seat="r3", proposal_id="p-2"))
        assert out["state"] == "open", out
        print("2. a stage that names no seat: any seat unstages it, as before")

        # ---- 3. the name must be a seat that is here. The code is checked before the name, and a
        # code is good for one call (the practitioner, 2026-11-30): the refused call has spent it.
        for bad, words in [("R2", "is not a seat here, and 'r2' is"), (" r2 ", "is not a seat here, and 'r2' is"),
                           ("ghost", "no seat named 'ghost' is here")]:
            clock.advance(31)
            the_code = code()
            r = await call("proposal_stage", proposal_id="p-3", code=the_code, seat=bad)
            said = err_text(r)
            assert is_err(r) and words in said and "Nothing was staged" in said, (bad, said)
            assert "code is spent" in said and "new code" in said, (bad, said)
        assert airlock.state("p-3")["state"] == "open"
        r = await call("proposal_stage", proposal_id="p-3", code=the_code, seat="r2")
        assert is_err(r) and "a code is good for one call" in err_text(r), ("the same code does not stage", err_text(r))
        clock.advance(31)
        st = payload(await call("proposal_stage", proposal_id="p-3", code=code(), seat="r2"))
        assert st["relayed_by"] == "r2", st
        print("3. the seat's name: a near miss and an unknown name stage nothing and spend the code; a new code stages")

        # ---- 4. the console unstages any stage
        assert airlock.revert("p-3")["state"] == "open"                       # the console passes no seat
        clock.advance(31)
        airlock.stage("p-3", code(), relayed_by="r2")
        try:
            airlock.revert("p-3", actor="r3")
            raise AssertionError("another seat unstaged a relay that is not its own")
        except AirlockError as e:
            assert "was staged through r2" in str(e)
        assert airlock.revert("p-3", actor="practitioner")["state"] == "open"
        print("4. the console unstages a stage whatever seat relayed it")

    print("\nOK -- a stage records its relaying seat; only that seat or the console unstages it; "
          "a stage with no seat behaves as before.")


anyio.run(main)
