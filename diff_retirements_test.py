# SPDX-License-Identifier: Apache-2.0
"""
`canon_diff` shows a retirement as one line (the retirement design, section 4; the request Cairn
carried and the practitioner took as designed, 2026-11-28).

  1. a first pull leaves retired entries out and counts them; `include_superseded=true` lists them;
  2. a first pull by a seat that holds a live copy of a retired entry shows that retirement as a line;
  3. after a land that retires an entry, a returning seat gets one line for it, `path` and
     `superseded_by`, and no pointer; the successor and the narrative come as before;
  4. the same call again returns the same; `include_superseded=true` returns the pointer instead;
  5. a cursor that this canon's history does not hold is answered as a first pull, and says so.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima import entry_store
from stasima.cap_server import build_server, land_and_record
from stasima.local_capstore import LocalCapStore, Identity, Approval, PERSP_PREFIX
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

CANON = "refs/heads/main"
prop = lambda p: f"refs/cap/proposals/{p}"
work, gd = fresh_repo("cap-diffret-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
emb = StubEmbedder(64)


def ent(title, body, **more):
    return compose_entry({"type": "kno", "title": title, "status": "active", "tags": [], "references": [], **more}, body)


OLD_LIVE = ent("Old", "old body")
store.bootstrap_canon({p: t.encode() for p, t in {
    "practice/a.md": ent("A", "a body"),
    "practice/cur.md": ent("Cur", "cur body", supersedes=["practice/old.md"]),
    "practice/old.md": entry_store.retire(OLD_LIVE, "practice/cur.md")}.items()}, "bootstrap")
# a seat from before the reconcile requirement: it holds its own live copy of an entry canon has retired
store.commit(PERSP_PREFIX + "Cara", {"practice/old.md": OLD_LIVE.encode()}, "a copy", Identity("Cara"),
             expected_parent=None, op_id="cara-1")
mcp = build_server(store, index, emb, audit, binding_mode="off", deployment_name="Trial", seq_origin=0)
paths = lambda d: sorted(c["path"] for c in d["changed"])


async def main():
    async with connect(mcp) as c:
        async def ok(tool, **kw):
            r = await c.call_tool(tool, kw)
            assert not is_err(r), err_text(r)
            return payload(r)

        # 1. a first pull
        d = await ok("canon_diff", seat="Bram")
        assert d["first_pull"] is True and paths(d) == ["practice/a.md", "practice/cur.md"], d
        assert d["retired"] == [] and d["superseded_left_out"] == 1 and d["changed_count"] == 2, d
        assert "1 retired entries are left out" in d["note"] and "include_superseded=true" in d["note"], d["note"]
        full = await ok("canon_diff", seat="Bram", include_superseded=True)
        assert paths(full) == ["practice/a.md", "practice/cur.md", "practice/old.md"] and full["superseded_left_out"] == 0, full
        assert next(x for x in full["changed"] if x["path"] == "practice/old.md")["status"] == "superseded"
        print("1. a first pull leaves retired entries out and counts them; include_superseded=true lists them")

        # 2. a first pull by a seat that holds a live copy
        d = await ok("canon_diff", seat="Cara")
        assert d["retired"] == [{"path": "practice/old.md", "superseded_by": "practice/cur.md"}], d
        assert d["superseded_left_out"] == 0 and "practice/old.md" not in paths(d), d
        print("2. a first pull shows the retirement of an entry the seat holds a live copy of")

        # 3. a land retires an entry; a returning seat reads one line
        await ok("canon_reconcile", seat="Bram", body="first pull read")
        await ok("entry_write", seat="Bram", domain="state", slug="arrived", body="here", tick="1", op_id="j")
        await ok("proposal_append_entry", seat="Bram", proposal_id="p-1", domain="practice", slug="a2",
                 body="a, second edition", retires=["practice/a.md"], op_id="p1")
        await ok("proposal_append_entry", seat="Bram", proposal_id="p-1", domain="meta/log", slug="",
                 body="A takes a second edition.", op_id="p2")
        prepared = store.prepare_merge(prop("p-1"))
        land_and_record(store, index, emb, audit, prepared, Approval(prepared.candidate_oid, "practitioner", "test"), origin=0)
        d = await ok("canon_diff", seat="Bram")
        assert "first_pull" not in d and d["retired"] == [{"path": "practice/a.md", "superseded_by": "practice/a2.md"}], d
        assert paths(d) == ["meta/log/1.md", "practice/a2.md"] and d["changed_count"] == 2, d
        assert d["logs"][0]["body"] == "A takes a second edition.", d["logs"]
        print("3. a returning seat gets one line for the retirement, and no pointer for the retired entry")

        # 4. the same again; every pointer on request
        assert await ok("canon_diff", seat="Bram") == d
        full = await ok("canon_diff", seat="Bram", include_superseded=True)
        assert full["retired"] == [] and paths(full) == ["meta/log/1.md", "practice/a.md", "practice/a2.md"], full
        await ok("canon_reconcile", seat="Bram", body="read the retirement of a")
        after = await ok("canon_diff", seat="Bram")
        assert after["changed"] == [] and after["retired"] == [], after
        print("4. the same call returns the same; include_superseded=true returns the pointer; a reconcile clears it")

        # 5. a cursor this canon does not hold
        stray = store.commit(prop("p-stray"), {"practice/s.md": ent("S", "s").encode()}, "stray", Identity("Dana"),
                             expected_parent=None, op_id="stray-1").oid            # a commit off canon's history
        audit.append("Dana", "reconcile_report", detail={"canon_cursor": stray})
        d = await ok("canon_diff", seat="Dana")
        assert d["first_pull"] is True and d["from"] == stray and "is not in this canon's history" in d["note"], d
        assert "practice/a2.md" in paths(d) and d["superseded_left_out"] == 2, d
        print("5. a cursor that canon's history does not hold is answered as a first pull, and says so")


anyio.run(main)
print("\nOK -- canon_diff: a retirement is one line; a first pull leaves the retired out and counts them.")
