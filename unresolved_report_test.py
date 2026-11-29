# SPDX-License-Identifier: Apache-2.0
"""
A pointer that does not resolve is written, and said — never refused.

A pointer is a path an envelope holds (`references`, `supersedes`, a message's `coordinates`) or the
address of an entry in another deployment. The server accepted any string in silence; a mistyped one
was found by the first reader to follow it, and an envelope cannot be changed afterwards.

  1. A write returns `unresolved_references` and `unresolved_supersedes`, each {pointer: finding}.
     The finding says where the path IS held, when it is held somewhere: on another seat's
     perspective, or in a canon this deployment copies from.
  2. An address is checked where the server can check it: this deployment, or a copy source.
  3. A message returns `unresolved_coordinates`.
  4. A proposal may point forward. The append says so, and `proposal_preview` lists what neither
     the proposal nor canon holds, until the proposal holds it.
Every such write is still written.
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


def e(body, **extra):
    return compose_entry({"type": "kno", "title": "x", "status": "active", **extra}, body).encode()


# ---- Old: a canon this deployment copies from, with one seat's perspective
_, old_gd = fresh_repo("cap-unresolved-old-")
old = LocalCapStore(old_gd, approvers={"practitioner"})
old.bootstrap_canon({"practice/held-in-old.md": e("held in Old's canon")}, "bootstrap")
old.commit(PERSP_PREFIX + "Wren", {"technical/wrens-draft.md": e("Wren's draft, on Old")}, "seed",
           Identity("Wren"), expected_parent=None, op_id="wren-1")
OLD_TIP = old.resolve_ref("refs/heads/main")

# ---- New: the deployment under test
work, gd = fresh_repo("cap-unresolved-new-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
store.bootstrap_canon({"practice/seed.md": e("seed")}, "bootstrap")


def server():
    # the join and the reconcile requirement have their own tests
    return build_server(store, index, StubEmbedder(64), audit, binding_mode="off", join_gate=False,
                        reconcile_gate=False, seq_origin=0, deployment_name="New", copy_sources={"Old": old_gd})


async def main():
    async with connect(server()) as c:
        async def call(tool, seat="Aria", **args):
            r = await c.call_tool(tool, {"seat": seat, **args} if seat else args)
            assert not is_err(r), (tool, err_text(r))
            return payload(r)

        await call("entry_write", domain="practice", slug="mine", body="Aria's own", op_id="a1")
        await call("entry_write", "Bram", domain="practice", slug="brams", body="Bram's own", op_id="b1")

        # ---- 1. references and supersedes on a write
        out = await call("entry_write", domain="practice", slug="pointing", body="it points", op_id="a2",
                         references=["practice/mine.md",            # my own entry
                                     "practice/seed",               # canon's, given with no .md
                                     "practice/no-such-entry.md",   # nowhere
                                     "practice/brams.md",           # only on another seat's perspective
                                     "practice/held-in-old.md"],    # only in the copy source's canon
                         supersedes=["practice/never-written.md"])
        found = out["unresolved_references"]
        assert set(found) == {"practice/no-such-entry.md", "practice/brams.md", "practice/held-in-old.md"}, found
        assert found["practice/no-such-entry.md"] == "No entry at this path on your perspective or in canon.", found
        assert "on its own perspective: Bram" in found["practice/brams.md"] and "never another seat's" in found["practice/brams.md"]
        assert "name it by its address, Old:practice/held-in-old.md" in found["practice/held-in-old.md"], found
        assert set(out["unresolved_supersedes"]) == {"practice/never-written.md"}, out
        assert out["path"] == "practice/pointing.md" and store.read_blob(PERSP_PREFIX + "Aria", "practice/pointing.md"), \
            "reported, and written all the same"
        clean = await call("entry_write", domain="practice", slug="clean", body="all resolve", op_id="a3",
                           references=["practice/mine.md", "practice/seed.md", "practice/pointing.md"])
        assert "unresolved_references" not in clean and "unresolved_supersedes" not in clean, clean
        print("1. a write: three references and one supersedes edge reported, each with what the server found; "
              "the entry is written; a write whose pointers all resolve reports nothing")

        # ---- 2. an address in a deployment
        out = await call("entry_write", domain="practice", slug="addresses", body="by address", op_id="a4",
                         references=["Old:practice/held-in-old.md",             # the source's canon: resolves
                                     "Old/Wren:technical/wrens-draft.md",       # a seat's perspective there: resolves
                                     f"Old@{OLD_TIP}:practice/held-in-old.md",  # pinned to a commit: resolves
                                     "New:practice/seed.md",                    # this deployment's canon: resolves
                                     "New/Bram:practice/brams.md",              # a seat's perspective here: resolves
                                     "Old:practice/missing.md",
                                     "Old/Nobody:technical/x.md",
                                     "New/Bram:practice/missing.md",
                                     "Elsewhere:practice/x.md"])
        found = out["unresolved_references"]
        assert set(found) == {"Old:practice/missing.md", "Old/Nobody:technical/x.md", "New/Bram:practice/missing.md",
                              "Elsewhere:practice/x.md"}, found
        assert found["Old:practice/missing.md"] == "The source Old holds no entry at that address.", found
        assert "This deployment holds no entry at that address" in found["New/Bram:practice/missing.md"], found
        assert "not this deployment and not a canon it copies from" in found["Elsewhere:practice/x.md"], found
        assert "['Old']" in found["Elsewhere:practice/x.md"], found
        print("2. an address: checked on this deployment and on a copy source, by canon, by seat and by commit; "
              "an address the server cannot check says so")

        # ---- 3. a message's coordinates
        out = await call("message_send", recipients=["Bram"], subject="s", body="b", op_id="m1",
                         coordinates=["practice/mine.md", "practice/seed.md", "practice/typo.md"])
        assert set(out["unresolved_coordinates"]) == {"practice/typo.md"}, out
        out = await call("message_send", recipients=["Bram"], subject="s", body="b", op_id="m2",
                         coordinates=["practice/mine.md"])
        assert "unresolved_coordinates" not in out, out
        print("3. a message: a coordinate that does not resolve is reported; the message is sent")

        # ---- 4. a proposal may point forward
        await call("canon_diff")
        await call("canon_reconcile", body="current")
        out = await call("proposal_append_entry", proposal_id="p-1", domain="technical", slug="first",
                         body="builds on the second", op_id="p1", references=["technical/second.md", "practice/seed.md"])
        assert set(out["unresolved_references"]) == {"technical/second.md"}, out
        assert out["unresolved_references"]["technical/second.md"].startswith("No entry at this path on this proposal or in canon"), out
        pv = payload(await c.call_tool("proposal_preview", {"proposal_id": "p-1"}))
        assert pv["unresolved_references"] == {"technical/first.md": out["unresolved_references"]}, pv["unresolved_references"]
        assert pv["unresolved_supersedes"] == {}, pv
        out = await call("proposal_append_entry", proposal_id="p-1", domain="technical", slug="second",
                         body="the second", op_id="p2", references=["technical/first.md"])
        assert "unresolved_references" not in out, out
        pv = payload(await c.call_tool("proposal_preview", {"proposal_id": "p-1"}))
        assert pv["unresolved_references"] == {} and pv["unresolved_supersedes"] == {}, pv
        print("4. a proposal: a forward pointer is reported at the append and in the preview, until the proposal holds it")

    print("\nOK -- a pointer that does not resolve is written and said, with where the path is held when it is held.")


anyio.run(main)
