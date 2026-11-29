# SPDX-License-Identifier: Apache-2.0
"""
VAP — vantages: an organ recording the contextual horizon an authored act was figured against,
parallel to IMP. Proves the load-bearing shape (built from axis-coverage / reverse-binding / tested
index-exclusion, no scaffold):
  - a vantage lives in KIP but is EXCLUDED from universal search exactly as a message is — verbatim
    horizon text never surfaces a vantage (the echo-guard), yet the same text is retrievable via vantage_list;
  - it surfaces only via the reverse-bound vantage_list projection: by entry (melody + harmony), by author,
    by canon-state;
  - provenance is first-class and asserted: confirmed (the author's context at the writing) vs
    reconstructed-by-X (the author's later reading of its own older entry);
  - a vantage is its author's, on its author's own entry: either kind on another seat's entry is
    refused, and the refusal names what to do instead (an entry of your own, with its vantage);
  - a path names one entry per seat: an entry's read shows its author's vantages and no other seat's;
  - canon-state is pinned server-side from the reconcile cursor, not author-supplied.
"""
import os
import subprocess as sp
import sys
import tempfile

import anyio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stasima.local_capstore import LocalCapStore, Approval
from stasima.map_index import SqliteMapIndex, StubEmbedder, MapRow
from stasima.audit_log import SqliteAuditLog
from stasima.authz import DefaultPolicy
from stasima.cap_server import build_server as _build_server_gated, compose_entry, land_and_record

def build_server(*a, **k):   # this test exercises other machinery; the join gate has its own test (join_test.py)
    k.setdefault("join_gate", False)
    k.setdefault("reconcile_gate", False)   # reconcile before authoring has its own test (reconcile_gate_test.py)
    return _build_server_gated(*a, **k)

from stasima.entries import parse_entry
from mcp.client import Client as connect   # v2: the in-process client — one Client, one connection

work = tempfile.mkdtemp(prefix="cap-vap-")
gd = os.path.join(work, "stasima.git")
sp.run(["git", "init", "--bare", "-q", gd], check=True)
mapdb, auditdb = os.path.join(work, "map.sqlite"), os.path.join(work, "audit.sqlite")
LocalCapStore(gd, approvers={"p"}).bootstrap_canon(
    {"practice/seed.md": compose_entry({"type": "kno", "title": "Seed", "status": "active"}, "seed").encode()},
    "bootstrap")


store = LocalCapStore(gd, approvers={"p"})
index, emb, audit = SqliteMapIndex(mapdb), StubEmbedder(64), SqliteAuditLog(auditdb)


def make_server():
    # many seats speak through one connection here — the server-owned bypass; binding_test owns the guard
    return build_server(store, index, emb, audit, DefaultPolicy(), binding_mode="off")


from _testkit import payload as pay, err_text   # the suite's shared result readers


HORIZON = "the salient surrounding I figured against was tidal-flux-under-low-attention-zarquon-glimmerwharf"


async def main():
    async with connect(make_server()) as c:
        # Aria authors an entry, then pulls canon so she has a cursor (the canon-state to pin)
        await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice", "slug": "tide-note",
                                          "body": "a note on tides", "op_id": "k1"})
        await c.call_tool("canon_diff", {"seat": "Aria"})
        await c.call_tool("canon_diff", {"seat": "Bram"})

        # Aria records a CONFIRMED vantage on her OWN entry — her real horizon, canon-state pinned server-side
        rec = pay(await c.call_tool("vantage_write", {"seat": "Aria", "entry": "practice/tide-note.md",
                                                   "body": HORIZON, "op_id": "v1", "kind": "confirmed"}))
        assert rec["kind"] == "confirmed" and rec["entry"] == "practice/tide-note.md", rec
        assert rec["canon_state"], "canon-state pinned from the cursor (server-sourced), not blank"

        # EXCLUSION (the headline): the verbatim horizon must NOT surface a vantage in universal search,
        # exactly as an IMP message doesn't — yet it IS retrievable via the scoped vantage_list below.
        hits = pay(await c.call_tool("entry_search", {"seat": "Aria", "query": HORIZON}))["results"]
        assert not any(h["type"] == "vap" for h in hits), ("a vantage leaked into universal search", hits)
        assert not any("vantages/" in h["path"] for h in hits), hits

        # PROJECTION by entry: the reverse-bound set, attributed, horizon retrievable
        vf = pay(await c.call_tool("vantage_list", {"entry": "practice/tide-note.md"}))["vantages"]
        assert len(vf) == 1 and vf[0]["author"] == "Aria" and vf[0]["kind"] == "confirmed", vf
        # pointers by default: preview-240 + title + the BOUND entry's status ride; no full horizon
        assert HORIZON in vf[0]["preview"] and "body" not in vf[0], vf[0]
        assert vf[0]["entry_status"] == "active", vf[0]
        vff = pay(await c.call_tool("vantage_list", {"entry": "practice/tide-note.md", "detail": "full"}))["vantages"]
        assert HORIZON in vff[0]["body"], "the excluded-from-search horizon surfaces via vantage_list (detail=full)"

        # A VANTAGE IS ITS AUTHOR'S, ON ITS AUTHOR'S ENTRY (the practitioner's ruling, 2026-11-28): Bram
        # did not write Aria's entry from where she stood, so he has no vantage on it. BOTH kinds are
        # refused, and the refusal names what he does instead.
        for op, kind in (("v2", "reconstructed"), ("v3", "confirmed")):
            bad = await c.call_tool("vantage_write", {"seat": "Bram", "entry": "practice/tide-note.md",
                                                   "body": "reading it now, the horizon looks like X",
                                                   "op_id": op, "kind": kind})
            assert bad.is_error, f"a {kind!r} vantage on another seat's entry must be refused"
            msg = err_text(bad)
            assert "not your entry" in msg and "Aria" in msg and "entry_write" in msg and "message" in msg, msg

        # WHAT BRAM DOES INSTEAD: his position is an entry on HIS branch, and his vantage is on that
        own = pay(await c.call_tool("entry_write", {"seat": "Bram", "domain": "practice",
                "slug": "on-arias-tide-note", "body": "my reading of Aria's note", "op_id": "b-pos",
                "references": ["practice/tide-note.md"], "vantage": "read cold, a week after she wrote it"}))
        assert own["folded"]["kind"] == "confirmed", own

        # RECONSTRUCTED stays, for a seat's later reading of ITS OWN older entry
        ar = pay(await c.call_tool("vantage_write", {"seat": "Aria", "entry": "practice/tide-note.md",
                                                  "body": "reading my own note back from the record",
                                                  "op_id": "v2a", "kind": "reconstructed"}))
        assert ar["kind"] == "reconstructed-by-Aria-from-record", ar

        # MELODY: one author's vantages on one entry, over time. The refusals left no trace.
        vf2 = pay(await c.call_tool("vantage_list", {"entry": "practice/tide-note.md"}))["vantages"]
        assert len(vf2) == 2 and {v["author"] for v in vf2} == {"Aria"}, vf2
        assert all(v["entry_ref"] == "Aria" for v in vf2), ("each row says whose entry it is on", vf2)
        mine = pay(await c.call_tool("vantage_list", {"author": "Aria"}))["vantages"]
        assert len(mine) == 2 and all(v["entry"] == "practice/tide-note.md" for v in mine), mine

        # ONE PATH, TWO SEATS, TWO ENTRIES (the second-seat finding on Debut: every join that takes the
        # taught slug is state/first-standing.md). Each seat's read shows its own vantage and not the
        # other's; the list by path shows both, and says whose entry each is on.
        for who in ("Aria", "Bram"):
            r = await c.call_tool("entry_write", {"seat": who, "domain": "state", "slug": "first-standing",
                    "body": f"{who} stands here", "op_id": f"join-{who}", "tick": "1",
                    "vantage": f"what {who} joined against"})
            assert not r.is_error, r
        for who, other in (("Aria", "Bram"), ("Bram", "Aria")):
            jr = pay(await c.call_tool("entry_read", {"ref": who, "path": "state/first-standing.md",
                                                    "with_vantages": True}))
            assert [v["author"] for v in jr["vantages"]] == [who], (f"{other}'s vantage listed on {who}'s join", jr)
        both = pay(await c.call_tool("vantage_list", {"entry": "state/first-standing.md"}))["vantages"]
        assert {(v["author"], v["entry_ref"]) for v in both} == {("Aria", "Aria"), ("Bram", "Bram")}, both
        one = pay(await c.call_tool("vantage_list", {"entry": "state/first-standing.md", "author": "Bram"}))
        assert one["total"] == 1, ("entry with author lists one entry's vantages", one)

        # THE SERVER FILLS IN WHAT THE PATH DECIDES: those two joins carried no `type`, as the taught
        # call carries none, and both are type `state`
        for who in ("Aria", "Bram"):
            listed = pay(await c.call_tool("entry_list", {"ref": who, "path": "state"}))["entries"]
            assert [e["type"] for e in listed if e["path"] == "state/first-standing.md"] == ["state"], listed

        # binds normalization: a bare coordinate (missing .md) is normalized at write, never stored
        # unresolvable (the mis-bound-coordinate finding from the live vantage audit). Last so the
        # projection counts above stay undisturbed.
        rec_b = pay(await c.call_tool("vantage_write", {"seat": "Aria", "entry": "practice/tide-note",
                                                     "body": HORIZON, "op_id": "v1b", "kind": "confirmed"}))
        assert rec_b["entry"] == "practice/tide-note.md", rec_b

        # THE ATOMIC FOLD: entry_write(horizon=) authors entry + confirmed vantage in ONE act (one
        # commit, one op_id) — confirmed-by-construction, canon_state pinned at the commit itself
        af = pay(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "fold-note", "body": "a folded note", "op_id": "af1",
                "vantage": "the standpoint the note cannot carry",
                "vantage_title": "Horizon — the fold test"}))
        assert af["folded"]["path"] == "vantages/af1-vap.md" and af["folded"]["kind"] == "confirmed", af
        assert af["folded"]["canon_state"], "the fold pins canon-state at the commit"
        fv = pay(await c.call_tool("vantage_list", {"entry": "practice/fold-note.md"}))["vantages"]
        assert any(v["path"] == "vantages/af1-vap.md" and v["author"] == "Aria" for v in fv), fv
        # BOTH FAIL TOGETHER: a refused entry (body change on an existing path) must not orphan a vantage
        bad_fold = await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "fold-note", "body": "DIFFERENT body", "op_id": "af2",
                "vantage": "this horizon must never land"})
        assert bad_fold.is_error, "the entry refusal must fire"
        orphan = await c.call_tool("entry_read", {"ref": "Aria", "path": "vantages/af2-vap.md"})
        assert orphan.is_error, "no orphaned vantage on a refused entry"
        # OMISSION STAYS HONEST: no horizon means no vantage — never auto-filled
        plain = pay(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "plain-note", "body": "no fold", "op_id": "af3"}))
        assert "folded" not in plain, plain

        # REPLAY IS MARKED AND WRITES NOTHING: retrying the tip's own op returns the prior commit
        rep = pay(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "plain-note", "body": "no fold", "op_id": "af3"}))
        assert rep.get("replayed") is True and rep["oid"] == plain["oid"], rep
        # PHANTOM GUARD: replaying that op WITH a horizon must not conjure a vantage git never held
        rep2 = pay(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "plain-note", "body": "no fold", "op_id": "af3", "vantage": "phantom horizon"}))
        assert rep2.get("replayed") is True and "folded" not in rep2 and "note" in rep2, rep2
        ph = await c.call_tool("entry_read", {"ref": "Aria", "path": "vantages/af3-vap.md"})
        assert ph.is_error, "no phantom vantage blob in git"
        fvp = pay(await c.call_tool("vantage_list", {"entry": "practice/plain-note.md"}))["vantages"]
        assert not any(v["path"] == "vantages/af3-vap.md" for v in fvp), "no phantom vantage in the index"

        # OP_ID REUSE MUST NOT REWRITE A RECORDED VANTAGE: af1's fold exists; a later fold under af1
        # (tip has moved on) is refused, and the original horizon stays intact — append-only standpoints
        reuse = await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "reuse-note", "body": "a different entry", "op_id": "af1",
                "vantage": "would silently overwrite af1's recorded horizon"})
        assert reuse.is_error, "op_id reuse with a fold must be refused"
        v_orig = pay(await c.call_tool("entry_read", {"ref": "Aria", "path": "vantages/af1-vap.md"}))
        assert "standpoint the note cannot carry" in v_orig["text"], "original horizon intact"

        # COMBINED READ: entry_read(with_vantages=true) — the entry PLUS its bound vantages, one call,
        # full attribution/kind/canon_state per vantage; the search-exclusion is untouched by this flag
        cr = pay(await c.call_tool("entry_read", {"ref": "Aria", "path": "practice/fold-note.md",
                                               "with_vantages": True}))
        assert any(v["path"] == "vantages/af1-vap.md" and "standpoint" in v["body"]
                   and v["kind"] == "confirmed" and v["canon_state"] for v in cr["vantages"]), cr

        # STALE EDITION SURFACED AT READ (the fourth supersession-visibility surface): supersede the
        # folded entry; its vantage's pointer must now carry binds_status=superseded
        r4 = await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "fold-note-v2", "body": "a folded note, restated", "op_id": "af4",
                "supersedes": ["practice/fold-note.md"]})
        assert not r4.is_error, r4
        r5 = await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "fold-note", "body": "a folded note", "op_id": "af5", "status": "superseded",
                "superseded_by": ["practice/fold-note-v2.md"]})
        assert not r5.is_error, r5
        sv = pay(await c.call_tool("vantage_list", {"entry": "practice/fold-note.md"}))["vantages"]
        assert any(v["path"] == "vantages/af1-vap.md" and v["entry_status"] == "superseded" for v in sv), sv

        # STALENESS ON EVERY VANTAGE OF A RETIRED ENTRY: Aria gives xref two vantages, one at the
        # writing and one read back later, then supersedes it; both pointers carry
        # entry_status=superseded. Two vantages are also the material the paging assertion needs.
        await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice", "slug": "xref",
                "body": "cross-ref target", "op_id": "xr1"})
        pay(await c.call_tool("vantage_write", {"seat": "Aria", "entry": "practice/xref.md",
                "body": "Aria's own horizon on xref", "op_id": "xrva", "kind": "confirmed"}))
        pay(await c.call_tool("vantage_write", {"seat": "Aria", "entry": "practice/xref.md",
                "body": "my own xref, read back from the record", "op_id": "xrv", "kind": "reconstructed"}))
        await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice", "slug": "xref-v2",
                "body": "restated", "op_id": "xr2", "supersedes": ["practice/xref.md"]})
        await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice", "slug": "xref",
                "body": "cross-ref target", "op_id": "xr3", "status": "superseded",
                "superseded_by": ["practice/xref-v2.md"]})
        xrv = pay(await c.call_tool("vantage_list", {"entry": "practice/xref.md"}))["vantages"]
        assert len(xrv) == 2, ("two vantages on xref", xrv)
        assert all(v["entry_status"] == "superseded" and v["entry_ref"] == "Aria" for v in xrv), xrv

        # A RECORD FROM BEFORE THE RULING: older canons hold vantages one seat wrote on ANOTHER seat's
        # entry. The row stays on its author's branch and lists there; the entry's own read no longer
        # shows it, and the list says the entry it names is not on the vantage's own branch.
        index.upsert(MapRow(ref="refs/cap/perspectives/Bram", path="vantages/old-reading.md", is_canon=False,
                            authoring_instance="Bram", type="vap", status="active",
                            vantage="reconstructed-by-Bram-from-record", links=["practice/xref-v2.md"],
                            title="an old reading", body_text="written when this was allowed"))
        old = pay(await c.call_tool("vantage_list", {"author": "Bram", "entry": "practice/xref-v2.md"}))["vantages"]
        assert len(old) == 1 and old[0]["entry_ref"] == "" and old[0]["entry_status"] == "active", old
        seen = pay(await c.call_tool("entry_read", {"ref": "Aria", "path": "practice/xref-v2.md",
                                                  "with_vantages": True}))["vantages"]
        assert seen == [], ("another seat's old vantage must not list on the entry", seen)

        # CANON: a landed entry shows its AUTHOR's vantages. Aria proposes her own fold-note-v2 (she
        # holds no vantage on it yet, so she writes one); Bram holds an entry of his own at the same
        # path with a vantage. Canon's read shows hers alone.
        pay(await c.call_tool("vantage_write", {"seat": "Aria", "entry": "practice/fold-note-v2.md",
                "body": "why I restated the fold note", "op_id": "fn2v", "kind": "confirmed"}))
        await c.call_tool("canon_reconcile", {"seat": "Aria", "body": "current"})
        for args in ({"domain": "practice", "slug": "fold-note-v2", "body": "a folded note, restated",
                      "op_id": "p1"},
                     {"domain": "meta/log", "slug": "3c", "body": "the first land", "op_id": "p1-log",
                      "type": "log", "seq": "3c"}):
            r = await c.call_tool("proposal_append_entry", {"seat": "Aria", "proposal_id": "p-1", **args})
            assert not r.is_error, r
        r = await c.call_tool("entry_write", {"seat": "Bram", "domain": "practice", "slug": "fold-note-v2",
                "body": "Bram's different text at the same path", "op_id": "b-fn2",
                "vantage": "Bram's own, on Bram's own"})
        assert not r.is_error, r
        prepared = store.prepare_merge("refs/cap/proposals/p-1")
        land_and_record(store, index, emb, audit, prepared, Approval(prepared.candidate_oid, "p", "cli"))
        landed = pay(await c.call_tool("entry_read", {"ref": "canon", "path": "practice/fold-note-v2.md",
                                                    "with_vantages": True}))
        assert [v["path"] for v in landed["vantages"]] == ["vantages/fn2v.md"], landed["vantages"]

        # OFFSET paging (review finding 6): limit 1 + offset walks the full list without loss
        pg0 = pay(await c.call_tool("vantage_list", {"entry": "practice/xref.md", "limit": 1}))
        assert pg0["truncated"] and pg0["count"] == 1 and pg0["total"] == 2 and pg0["offset"] == 0, pg0
        pg1 = pay(await c.call_tool("vantage_list", {"entry": "practice/xref.md", "limit": 1, "offset": 1}))
        assert pg1["count"] == 1 and not pg1["truncated"], pg1
        assert {pg0["vantages"][0]["path"], pg1["vantages"][0]["path"]} == {v["path"] for v in xrv}, (pg0, pg1)

        # THE MECHANICAL TWO-CLOCK PIN: every write stamps canon_state + instance_depth (monotonic
        # per ref, parent-count+1) into the ENVELOPE — so the pin survives a reindex by construction
        pay(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "pin-1", "body": "first pinned", "op_id": "pin1"}))
        pay(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "pin-2", "body": "second pinned", "op_id": "pin2"}))
        env1 = parse_entry(pay(await c.call_tool("entry_read", {"ref": "Aria", "path": "practice/pin-1.md"}))["text"])[0]
        env2 = parse_entry(pay(await c.call_tool("entry_read", {"ref": "Aria", "path": "practice/pin-2.md"}))["text"])[0]
        assert env1.get("canon_state"), "the canon cursor rides every envelope"
        assert int(env2["instance_depth"]) == int(env1["instance_depth"]) + 1, (env1, env2)
        # both faces of an atomic fold share ONE commit — hence one depth
        pay(await c.call_tool("entry_write", {"seat": "Aria", "domain": "practice",
                "slug": "pin-3", "body": "pinned fold", "op_id": "pin3", "vantage": "pin probe horizon"}))
        e3 = parse_entry(pay(await c.call_tool("entry_read", {"ref": "Aria", "path": "practice/pin-3.md"}))["text"])[0]
        v3 = parse_entry(pay(await c.call_tool("entry_read", {"ref": "Aria", "path": "vantages/pin3-vap.md"}))["text"])[0]
        assert e3["instance_depth"] == v3["instance_depth"], (e3["instance_depth"], v3["instance_depth"])
        assert int(e3["instance_depth"]) == int(env2["instance_depth"]) + 1, "depth stays monotonic through a fold"

    print("OK -- VAP: index-excluded like IMP (horizon never in universal search, retrievable via vantage_list); "
          "a vantage is its author's on its author's own entry (either kind on another seat's is refused, "
          "no trace); one path on two seats reads as two entries; canon shows the author's.")


anyio.run(main)


# ---- migration: a pre-VAP index (old schema, no vantage/canon_state) must UPGRADE on open, not crash.
# The full-DB tests all start fresh, so CREATE TABLE hands them the columns and they never exercise this;
# the wrong index-ordering crashed a live server on its real map.sqlite. Lock the upgrade path.
import sqlite3
from stasima.map_index import SqliteMapIndex as _Idx, MapRow as _Row

oldpath = os.path.join(work, "pre-vap-map.sqlite")
_old = sqlite3.connect(oldpath)
_old.executescript("""
    CREATE TABLE map_entries (
        ref TEXT NOT NULL, path TEXT NOT NULL, is_canon INTEGER NOT NULL,
        authoring_instance TEXT, content_oid TEXT, type TEXT, title TEXT, status TEXT,
        tags TEXT, refs TEXT, region_labels TEXT, links TEXT, salience REAL,
        recipients TEXT, subject TEXT, body_text TEXT, embedding TEXT, model_id TEXT,
        PRIMARY KEY (ref, path)
    );
""")
_old.commit()
_old.close()

_idx = _Idx(oldpath)   # opens the pre-VAP db — must migrate, never raise 'no such column'
_cols = {r["name"] for r in _idx.conn.execute("PRAGMA table_info(map_entries)")}
assert {"vantage", "canon_state"} <= _cols, ("migration did not add the VAP columns", _cols)
_idx.upsert(_Row(ref="refs/cap/perspectives/Q", path="vantages/m1.md", is_canon=False,
                 authoring_instance="Q", type="vap", vantage="confirmed", canon_state="deadbeef",
                 links=["practice/x.md"], body_text="post-migration horizon"))
_got = _idx.vantages_for(entry="practice/x.md")
assert len(_got) == 1 and _got[0].canon_state == "deadbeef", _got
print("OK -- VAP migration: a pre-VAP index upgrades on open (columns added before their index), "
      "and a vantage round-trips through the migrated db.")
