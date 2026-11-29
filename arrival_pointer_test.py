# SPDX-License-Identifier: Apache-2.0
"""
The arrival pointer (the practitioner, 2026-11-28: "we can point at home canon for default skill if
otherwise not indicated"). `seat_announce` names the suite the deployment works by and where canon
holds it, so a seat whose client loaded no skill reads the order of work from canon itself.

  1. a canon with no suite manifest gives no pointer;
  2. the pointer names the suite, its manifest, the file to start with, and its living files;
  3. the suite is the one that entered canon last; a later edition of an older suite's manifest
     does not make that suite the newest;
  4. the deployment may name its suite (config `suite`); a name canon holds no manifest for is said.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima import entry_store
from stasima.cap_server import build_server, land_and_record
from stasima.canon import canon_seq
from stasima.local_capstore import LocalCapStore, Identity, Approval
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

CANON = "refs/heads/main"
prop = lambda p: f"refs/cap/proposals/{p}"
work, gd = fresh_repo("cap-arrival-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
emb = StubEmbedder(64)


def ent(title, body="b", status="active", **more):
    return compose_entry({"type": "kno", "title": title, "status": status, "tags": [], "references": [], **more}, body)


def land(pid, files):
    tip = store.resolve_ref(CANON)
    n = format(canon_seq(store, 0) + 1, "x")
    log = compose_entry({"type": "log", "title": f"::{n}", "status": "active", "seq": n}, f"the story of {pid}")
    store.create_branch(prop(pid), tip)
    store.commit(prop(pid), {**{p: t.encode() for p, t in files.items()}, f"meta/log/{n}.md": log.encode()},
                 f"propose {pid}", Identity("Bram"), expected_parent=tip, op_id=f"op-{pid}")
    prepared = store.prepare_merge(prop(pid))
    land_and_record(store, index, emb, audit, prepared, Approval(prepared.candidate_oid, "practitioner", "test"), origin=0)


store.bootstrap_canon({"practice/seed.md": ent("Seed").encode()}, "bootstrap")


async def announce(**kw):
    async with connect(build_server(store, index, emb, audit, binding_mode="off", **kw)) as c:
        r = await c.call_tool("seat_announce", {"seat": "Nova"})
        assert not is_err(r), err_text(r)
        return payload(r)


async def main():
    # 1. no manifest, no pointer
    assert "suite" not in await announce()
    print("1. a canon with no suite manifest gives no pointer")

    # 2. one suite
    land("p-alpha", {"meta/suites/alpha.md": ent("Alpha, the manifest"),
                     "technical/suites/alpha/skill.md": ent("Alpha skill"),
                     "technical/suites/alpha/reconcile.md": ent("Alpha reconcile")})
    s = (await announce())["suite"]
    assert s["name"] == "alpha" and s["manifest"] == "meta/suites/alpha.md", s
    assert s["start"] == "technical/suites/alpha/skill.md", s
    assert s["files"] == ["technical/suites/alpha/reconcile.md", "technical/suites/alpha/skill.md"], s
    assert "If your client loaded no skill" in s["note"] and "entry_read(ref='canon'" in s["note"], s["note"]
    print("2. the pointer names the suite, its manifest, the file to start with, and its files")

    # 3. a second suite succeeds the first; its skill takes a second edition in the same land
    land("p-beta", {"meta/suites/beta.md": ent("Beta, the manifest"),
                    "technical/suites/beta/skill.md": ent("Beta skill", status="superseded",
                                                          superseded_by=["technical/suites/beta/skill-v2.md"]),
                    "technical/suites/beta/skill-v2.md": ent("Beta skill, v2", supersedes=["technical/suites/beta/skill.md"]),
                    "technical/suites/beta/relay.md": ent("Beta relay")})
    s = (await announce())["suite"]
    assert s["name"] == "beta" and s["manifest"] == "meta/suites/beta.md", s
    assert s["start"] == "technical/suites/beta/skill-v2.md", s                      # the living edition
    assert s["files"] == ["technical/suites/beta/relay.md", "technical/suites/beta/skill-v2.md"], s
    # the older suite's manifest takes a new edition, later: alpha is still the older suite
    old = entry_store.read_text(store, CANON, "meta/suites/alpha.md")
    land("p-alpha-2", {"meta/suites/alpha-v2.md": ent("Alpha, the manifest, corrected", supersedes=["meta/suites/alpha.md"]),
                       "meta/suites/alpha.md": entry_store.retire(old, "meta/suites/alpha-v2.md")})
    s = (await announce())["suite"]
    assert s["name"] == "beta", s
    print("3. the suite that entered canon last is the one; a later edition of an older manifest does not change it")

    # 4. the deployment names its suite
    s = (await announce(suite="alpha"))["suite"]
    assert s["name"] == "alpha" and s["manifest"] == "meta/suites/alpha-v2.md", s    # its living manifest
    assert s["start"] == "technical/suites/alpha/skill.md", s
    s = (await announce(suite="gamma"))["suite"]
    assert s["manifest"] is None and s["files"] == [] and "canon holds no living manifest" in s["note"], s
    print("4. a named suite is used, with its living manifest; a name canon holds no manifest for is said")


anyio.run(main)
print("\nOK -- the arrival pointer: seat_announce names the suite and where canon holds it.")
