# SPDX-License-Identifier: Apache-2.0
"""
An entry's `type` and `status` are checked, and the path decides the type where it can.

Both were free text. A mistyped type made a new type in silence, an argot entry written with no
type was missing from the dictionary, and a status that was neither word hid an entry from search
and from the read that follows a retirement. An envelope cannot be changed afterwards.

  1. The path decides: under `state/`, `argot/`, `meta/log/` and the orientation folder the server
     sets the type, whatever the call gave.
  2. Elsewhere a type must be one this deployment has: a base type, a type one of its entries
     already carries, or one the config adds. A type a path decides, or a tool writes, is refused
     anywhere else.
  3. `status` is `active` or `superseded`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima.cap_server import build_server
from stasima.local_capstore import LocalCapStore
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

work, gd = fresh_repo("cap-type-status-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
store.bootstrap_canon(
    {"practice/seed.md": compose_entry({"type": "kno", "title": "Seed", "status": "active"}, "seed").encode()},
    "bootstrap")


def server(**kw):
    # the join and the reconcile requirement have their own tests
    return build_server(store, index, StubEmbedder(64), audit, binding_mode="off", join_gate=False,
                        reconcile_gate=False, seq_origin=0, **kw)


async def main():
    async with connect(server()) as c:
        n = 0

        async def write(domain, slug, **kw):
            nonlocal n
            n += 1
            return await c.call_tool("entry_write", {"seat": "Aria", "domain": domain, "slug": slug,
                                                     "body": f"body {n}", "op_id": f"w{n}", **kw})

        async def typed(path, ref="Aria"):
            listed = payload(await c.call_tool("entry_list", {"ref": ref}))["entries"]
            return {e["path"]: e["type"] for e in listed}[path]

        # ---- 1. the path decides
        for domain, slug, given, want in [("state", "first-standing", None, "state"),
                                          ("argot", "legenda", None, "arg"),
                                          ("argot", "kith", "kno", "arg"),              # a contrary value is not asked for
                                          ("technical/orientation", "conduct", None, "ori"),
                                          ("practice", "plain", None, "kno")]:
            r = await write(domain, slug, **({"type": given} if given else {}))
            assert not is_err(r), (domain, err_text(r))
            assert await typed(f"{domain}/{slug}.md") == want, (domain, slug, await typed(f"{domain}/{slug}.md"))
        terms = payload(await c.call_tool("term_list", {}))["terms"]
        assert {"legenda", "kith"} <= set(terms), ("an argot entry written with no type is in the dictionary", terms)
        # a proposal's log entry needs no type
        await c.call_tool("canon_diff", {"seat": "Aria"})
        await c.call_tool("canon_reconcile", {"seat": "Aria", "body": "current"})
        r = await c.call_tool("proposal_append_entry", {"seat": "Aria", "proposal_id": "p-1", "domain": "meta/log",
                                                        "slug": "1", "seq": "1", "body": "the first land", "op_id": "p1"})
        assert not is_err(r), err_text(r)
        log_text = payload(await c.call_tool("entry_read", {"ref": "refs/cap/proposals/p-1", "path": "meta/log/1.md"}))["text"]
        assert "type: log" in log_text, log_text[:200]
        print("1. the path decides: state, arg, ori and log are set by the server; an argot entry with no type is in the dictionary")

        # ---- 2. a given type
        assert not is_err(await write("practice", "a-reference", type="ref"))
        for given, words in [("knoo", "is not a type this deployment has"),
                             ("Kno", "is not a type this deployment has"),
                             ("arg", "belongs to an entry under argot/"),
                             ("state", "belongs to an entry under state/"),
                             ("log", "belongs to an entry under meta/log/"),
                             ("ori", "belongs to an entry under technical/orientation/"),
                             ("msg", "is written by message_send"),
                             ("vap", "is written by vantage_write"),
                             ("reconciliation", "is written by canon_reconcile"),
                             ("apo", "is not a type this deployment has")]:
            r = await write("practice", f"typed-{given.lower()}", type=given)
            assert is_err(r) and words in err_text(r), (given, err_text(r))
        said = err_text(await write("practice", "typed-x", type="knoo"))
        assert "it has: kno, map, ref" in said and "config `entry_types`" in said, said
        r = await c.call_tool("proposal_append_entry", {"seat": "Aria", "proposal_id": "p-1", "domain": "practice",
                                                        "slug": "typo", "body": "b", "op_id": "p2", "type": "knoo"})
        assert is_err(r) and "is not a type this deployment has" in err_text(r), err_text(r)
        print("2. a given type: a mistyped one is refused with the types this deployment has; a type a path decides "
              "or a tool writes is refused anywhere else")

        # ---- 3. status
        assert not is_err(await write("practice", "old", status="active"))
        for bad in ("retired", "Active", "", "supersded"):
            r = await write("practice", f"status-{bad or 'empty'}", status=bad)
            said = err_text(r)
            assert is_err(r) and "status must be 'active' or 'superseded'" in said and "To retire an entry" in said, (bad, said)
        r = await c.call_tool("proposal_append_entry", {"seat": "Aria", "proposal_id": "p-1", "domain": "practice",
                                                        "slug": "bad-status", "body": "b", "op_id": "p3", "status": "retired"})
        assert is_err(r) and "status must be" in err_text(r), err_text(r)
        print("3. status: `active` and `superseded` only; any other word is refused with the way to retire an entry")

    # ---- a type the practitioner added in the config, then one an entry already carries
    async with connect(server(entry_types=["apo"])) as c:
        r = await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice", "slug": "an-apology",
                                              "body": "sorry", "op_id": "apo1", "type": "apo"})
        assert not is_err(r), err_text(r)
    async with connect(server()) as c:        # no config now: the type is known because an entry carries it
        r = await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice", "slug": "a-second-apology",
                                              "body": "sorry again", "op_id": "apo2", "type": "apo"})
        assert not is_err(r), err_text(r)
        said = err_text(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice", "slug": "z",
                                                          "body": "b", "op_id": "z1", "type": "knoo"}))
        assert "it has: apo, kno, map, ref" in said, said
    print("4. a new type: the practitioner adds it in the config; after that it is known because an entry carries it")

    print("\nOK -- the path decides the type where it can; elsewhere a type and a status must be ones the deployment has.")


anyio.run(main)
