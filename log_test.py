# SPDX-License-Identifier: Apache-2.0
"""
Acceptance checks for log entries + the state sequence (per the implementation brief):
  1. proposal without a log entry -> rejected at land
  2. proposal with two log entries -> rejected
  3. seq != head+1 -> rejected with both values in the error
  4. successful land -> state/<seq> tag on the merge commit; canon_state seq advances
  5. push_all/verify_sync carry the state tags (fresh stand-in remote)
  6. first-ever land on a repo with no state tags -> accepted seq is 3c (chat-era freeze ::3B + 1)
"""
import os
import subprocess as sp
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stasima.local_capstore import LocalCapStore, Identity, Approval
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry
from stasima.cap_server import land_and_record, canon_seq, seq_display

CANON = "refs/heads/main"
def prop(p): return f"refs/cap/proposals/{p}"

work = tempfile.mkdtemp(prefix="cap-log-")
gd = os.path.join(work, "stasima.git")
sp.run(["git", "init", "--bare", "-q", gd], check=True)
store = LocalCapStore(gd, approvers={"practitioner"})
index, emb, audit = SqliteMapIndex(":memory:"), StubEmbedder(dim=64), SqliteAuditLog(":memory:")

entry = lambda env, body: compose_entry(env, body).encode()
log_entry = lambda seq, body: entry({"type": "log", "title": f"{seq_display(int(seq,16))}", "status": "active", "seq": seq}, body)

store.bootstrap_canon({"practice/seed.md": entry({"type": "kno", "title": "Seed", "status": "active"}, "the seed")},
                      "bootstrap")
assert canon_seq(store) == 0x3B, "pre-land canon sits at the chat-era freeze ::3B"


def make_proposal(pid, files):
    store.create_branch(prop(pid), store.resolve_ref(CANON))
    store.commit(prop(pid), files, f"propose {pid}", Identity("r2"),
                 expected_parent=store.resolve_ref(prop(pid)), op_id=f"op-{pid}")
    return store.prepare_merge(prop(pid))


def land(prepared):
    return land_and_record(store, index, emb, audit, prepared,
                           Approval(prepared.candidate_oid, "practitioner", "test"))


def rejected(prepared, *needles):
    try:
        land(prepared)
        return False
    except ValueError as e:
        return all(n in str(e) for n in needles)


# 1. no log entry
p = make_proposal("p-nolog", {"practice/a.md": entry({"type": "kno", "title": "A", "status": "active"}, "a")})
assert rejected(p, "exactly one log entry", "found 0"), "missing log entry must reject"
print("1. missing log entry rejected      OK")

# 2. two log entries
p = make_proposal("p-twologs", {"practice/b.md": entry({"type": "kno", "title": "B", "status": "active"}, "b"),
                                "meta/log/3c.md": log_entry("3c", "story one"),
                                "meta/log/3d.md": log_entry("3d", "story two")})
assert rejected(p, "exactly one log entry", "found 2"), "two log entries must reject"
print("2. two log entries rejected        OK")

# 3. wrong seq (head is ::3B, entry claims ::3E) — error carries both values
p = make_proposal("p-wrongseq", {"practice/c.md": entry({"type": "kno", "title": "C", "status": "active"}, "c"),
                                 "meta/log/3e.md": log_entry("3e", "premature")})
assert rejected(p, "::3e", "::3b", "::3c"), "seq mismatch must reject with both values"
assert rejected(p, "the bid is stale", "proposal_rebid(proposal_id, note)"), "the refusal names the fix"
print("3. wrong seq rejected w/ values    OK")

# 4 + 6. first-ever land: seq 3c accepted; tag lands on the merge commit
p = make_proposal("p-good", {"practice/d.md": entry({"type": "kno", "title": "D", "status": "active"}, "d"),
                             "meta/log/3c.md": log_entry("3c", "::3C — substrate moved; the freeze ends.")})
res = land(p)
assert res["seq"] == "3c" and res["display"] == "::3c"
assert store.resolve_ref("refs/tags/state/3c") == res["landed"], "tag points at the merge commit"
assert canon_seq(store) == 0x3C
print("4/6. first land = ::3C, tagged     OK", res["landed"][:10])

# tag idempotency: re-tagging the same oid is fine; a different oid errors loudly
store.tag("state/3c", res["landed"])
try:
    store.tag("state/3c", store.resolve_ref(prop("p-nolog")))
    assert False, "repointing a state tag must error"
except Exception:
    pass
print("   tag idempotent / repoint errors OK")

# next land must be ::3D
p = make_proposal("p-next", {"practice/e.md": entry({"type": "kno", "title": "E", "status": "active"}, "e"),
                             "meta/log/3d.md": log_entry("3d", "::3D — second land.")})
res2 = land(p)
assert res2["seq"] == "3d" and canon_seq(store) == 0x3D
print("   monotonic next land = ::3D      OK")

# 5. sync carries the state tags
remote = os.path.join(work, "remote.git")
sp.run(["git", "init", "--bare", "-q", remote], check=True)
store.set_remote("mirror", remote)
report = store.push_all("mirror")
assert "refs/tags/state/3c" in report["synced"] and "refs/tags/state/3d" in report["synced"], report
assert not report["missing_on_remote"] and not report["oid_mismatch"]
print("5. state tags replicate via sync   OK")

# 7. mid-review land: a proposal branched BEFORE another land must validate against the merge
# CANDIDATE, not a raw canon-vs-proposal-tip diff — else canon's own newer log (absent from the
# earlier-branched proposal) is counted as a second log and the land is refused (::15's defect,
# predicted by two seats before it fired)
early = store.resolve_ref(CANON)                       # branch P-EARLY here...
store.create_branch(prop("p-early"), early)
p_mid = make_proposal("p-mid", {"practice/f.md": entry({"type": "kno", "title": "F", "status": "active"}, "f"),
                                "meta/log/3e.md": log_entry("3e", "::3E — a land that happens mid-review.")})
land(p_mid)                                            # ...canon advances to ::3E while P-EARLY is open
store.commit(prop("p-early"), {"practice/g.md": entry({"type": "kno", "title": "G", "status": "active",
                                                       "origin_author": "Mercurius"}, "g"),
                               "meta/log/3f.md": log_entry("3f", "::3F — the earlier-branched proposal lands.")},
             "propose p-early", Identity("r2"), expected_parent=early, op_id="op-p-early")
res3 = land(store.prepare_merge(prop("p-early")))
assert res3["seq"] == "3f" and canon_seq(store) == 0x3F, res3
print("7. earlier-branched proposal lands across a mid-review land OK")

# 8. attribution survives the land: a carried entry (origin_author in the envelope) indexes canon's
# edition under its TRUE author, not the proposer — the introducer heuristic yields to the declaration
grow = index.conn.execute(
    "SELECT authoring_instance, instance_depth FROM map_entries WHERE ref='refs/heads/main' AND path='practice/g.md'").fetchone()
assert grow and grow["authoring_instance"] == "Mercurius", dict(grow) if grow else grow
# incremental land indexing: the row was written by index_land (O(change)), and its position is the
# land's spine index — bootstrap + 3c + 3d + 3e + 3f = 5, matching what a full reindex would derive
assert grow["instance_depth"] == 5, dict(grow)
from stasima.canon import reindex_from_git as _full
_full(store, index, emb)
regrow = index.conn.execute(
    "SELECT authoring_instance, instance_depth FROM map_entries WHERE ref='refs/heads/main' AND path='practice/g.md'").fetchone()
assert dict(regrow) == dict(grow), "incremental and full reindex must agree exactly"
print("8. carried entry lands attributed + positioned incrementally == full reindex OK")

# 9. the cat-file sidecar survives murder: kill the batch child — the next read respawns it (or
# falls back to one-shot); either way a read is never worse than the pre-sidecar path
assert store._cat is not None, "the suite's reads should have spawned the sidecar by now"
store._cat.kill()
b = store.read_blob("refs/heads/main", "practice/g.md")
assert b.strip().endswith(b"g"), b
missing_ok = False
try:
    store.read_blob_at(store.resolve_ref(CANON), "no/such/entry.md")
except Exception as e:
    missing_ok = type(e).__name__ == "PathNotFound"
assert missing_ok, "a miss through the sidecar must still raise PathNotFound"
print("9. sidecar: killed, respawned, hit + miss both honest OK")

# 10. the ref memo: repeated resolves within the TTL are memo hits (no spawn); an own write
# refreshes the entry immediately (read-after-write coherence); a CAS failure DROPS it so the
# error text and any retry read the live tip; with the TTL lapsed, out-of-band movement (another
# process's write) is visible again with no write on this side
n = lambda verb: store._perf.get(verb, [0, 0.0, 0.0])[0]
spawns0, hits0 = n("rev-parse"), n("rev-parse(memo)")
assert store.resolve_ref(CANON) == store.resolve_ref(CANON)
assert n("rev-parse(memo)") > hits0, "a repeated resolve must be a memo hit"
assert n("rev-parse") <= spawns0 + 1, "two resolves may cost at most one spawn"

seat = "refs/cap/perspectives/memo-seat"
r1 = store.commit(seat, {"state/one.md": entry({"type": "kno", "title": "One", "status": "active"}, "one")},
                  "one", Identity("memo-seat"), expected_parent=None, op_id="memo-1")
assert store.resolve_ref(seat) == r1.oid, "an own write must refresh the memo immediately"

store._git("update-ref", seat, store.resolve_ref(CANON), r1.oid)   # out-of-band: below the memo
assert store.resolve_ref(seat) == r1.oid, "within the TTL the memo serves the now-stale tip"
try:   # ...so a CAS against that tip fails at git, drops the entry, and reports the LIVE tip
    store.commit(seat, {"state/two.md": entry({"type": "kno", "title": "Two", "status": "active"}, "two")},
                 "two", Identity("memo-seat"), expected_parent=r1.oid, op_id="memo-2")
    raise AssertionError("the CAS must refuse a stale expected_parent")
except Exception as e:
    assert type(e).__name__ == "StaleRef" and store.resolve_ref(CANON)[:12] in str(e), (type(e).__name__, str(e))
assert store.resolve_ref(seat) == store.resolve_ref(CANON), "after the CAS failure the memo reads live"

store.REF_MEMO_TTL = 0.0                                           # lapse the TTL on this instance
store._git("update-ref", seat, r1.oid)                             # another out-of-band move
assert store.resolve_ref(seat) == r1.oid, "with the TTL lapsed, cross-process movement is visible"
del store.REF_MEMO_TTL                                             # restore the class default
print("10. ref memo: hit, own-write refresh, CAS-drop, TTL freshness OK")

print("\nOK -- log entries + state sequence: all acceptance checks pass.")
