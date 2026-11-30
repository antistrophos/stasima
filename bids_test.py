# SPDX-License-Identifier: Apache-2.0
"""
A proposal is a bid for one number (the practitioner's rulings, 2026-11-28 and 2026-11-29).

  1. the server names and numbers a proposal's narrative with canon's next number; a number the
     seat sends is not used, and the answer says so;
  2. a proposal holds one narrative: appending it again replaces it;
  3. `proposal_list` shows the bids: each open proposal's number, hash and `stale`, grouped by number;
  4. when another proposal lands first the bid is stale: a plain append of the narrative is refused,
     and the land's check names the fix;
  5. `proposal_preview` gives the lookup: the canon the bid was made against, each land since with
     its narrative and the creator's own reconcile report, and the entries those lands changed that
     the proposal also touches;
  6. `proposal_rebid` offers it again: creator only, after a reconcile, with a note; the narrative
     moves to the new number as it is, and the note is kept with it;
  7. the re-bid lands, and canon's log entry carries the note; a narrative revised after a re-bid
     keeps the note;
  8. a proposal from before the rule, holding two log entries, is left with one.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima import entry_store
from stasima.cap_server import build_server, land_and_record
from stasima.canon import validate_log_entry
from stasima.local_capstore import LocalCapStore, Identity, Approval
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

CANON = "refs/heads/main"
prop = lambda p: f"refs/cap/proposals/{p}"
work, gd = fresh_repo("cap-bids-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
emb = StubEmbedder(64)
e = lambda t, b: compose_entry({"type": t, "title": "x", "status": "active"}, b).encode()
store.bootstrap_canon({"practice/seed.md": e("kno", "seed")}, "bootstrap")
mcp = build_server(store, index, emb, audit, binding_mode="off", deployment_name="Trial", seq_origin=0)
n_op = [0]


def land(pid):
    prepared = store.prepare_merge(prop(pid))
    return land_and_record(store, index, emb, audit, prepared,
                           Approval(prepared.candidate_oid, "practitioner", "test"), origin=0)


def logs_of(pid):
    return sorted(p for p in store.list_paths(prop(pid)) if p.startswith("meta/log/"))


async def main():
    async with connect(mcp) as c:
        async def call(tool, seat=None, **kw):
            n_op[0] += 1
            args = dict(kw)
            if seat:
                args["seat"] = seat
            if tool in ("entry_write", "proposal_append_entry", "proposal_rebid"):
                args.setdefault("op_id", f"op-{n_op[0]}")
            return await c.call_tool(tool, args)

        async def ok(tool, seat=None, **kw):
            r = await call(tool, seat, **kw)
            assert not is_err(r), err_text(r)
            return payload(r)

        async def no(wants, tool, seat=None, **kw):
            r = await call(tool, seat, **kw)
            assert is_err(r), (tool, kw, payload(r))
            for w in wants:
                assert w in err_text(r), (w, err_text(r))
            return err_text(r)

        async def reconcile(seat):
            await ok("canon_diff", seat)
            return await ok("canon_reconcile", seat, body="read what landed")

        async def narrative(seat, pid, body, **kw):
            kw.setdefault("slug", "")
            return await ok("proposal_append_entry", seat, proposal_id=pid, domain="meta/log", body=body, **kw)

        for seat in ("Aria", "Bram"):
            await reconcile(seat)
            await ok("entry_write", seat, domain="state", slug="arrived", body="here", tick="1")

        # 1. the server names and numbers the narrative
        await ok("proposal_append_entry", "Aria", proposal_id="p-a", domain="practice", slug="a", body="aria's entry")
        await ok("proposal_append_entry", "Aria", proposal_id="p-a", domain="practice", slug="seed-a",
                 body="the seed, aria's edition", retires=["practice/seed.md"])
        w = await narrative("Aria", "p-a", "The story of p-a.")
        assert w["path"] == "meta/log/1.md" and w["seq"] == "1" and "note" not in w, w
        env, body = entry_store.read(store, prop("p-a"), "meta/log/1.md")
        assert env["seq"] == "1" and env["type"] == "log" and body == "The story of p-a.", env
        await ok("proposal_append_entry", "Bram", proposal_id="p-b", domain="practice", slug="b", body="bram's entry")
        w = await narrative("Bram", "p-b", "The story of p-b, first draft.", slug="7", seq="7")     # a number sent
        assert w["path"] == "meta/log/1.md" and w["seq"] == "1" and "The number you sent was not used" in w["note"], w
        print("1. the server numbers a narrative with canon's next number; a number sent is not used, and said")

        # 2. one narrative for each proposal
        w = await narrative("Bram", "p-b", "The story of p-b.", slug="1", seq="1")                 # the earlier way
        assert w["path"] == "meta/log/1.md" and "note" not in w, w
        w = await ok("proposal_append_entry", "Bram", proposal_id="p-b", domain="meta", slug="log/9", body="The story of p-b.")
        assert w["path"] == "meta/log/1.md", w                       # keyed on the path, not on `domain`
        assert logs_of("p-b") == ["meta/log/1.md"], logs_of("p-b")
        assert entry_store.read(store, prop("p-b"), "meta/log/1.md")[1] == "The story of p-b."
        print("2. a proposal holds one narrative: appending it again replaces it")

        # 3. the bids, shown
        await ok("proposal_append_entry", "Bram", proposal_id="p-o", domain="practice", slug="seed-o",
                 body="the seed, bram's edition", retires=["practice/seed.md"])
        await narrative("Bram", "p-o", "The story of p-o.")
        await ok("proposal_append_entry", "Aria", proposal_id="p-c", domain="practice", slug="c", body="no narrative yet")
        pl = await ok("proposal_list")
        assert pl["next_seq"] == "1" and sorted(pl["bids"]["1"]) == ["p-a", "p-b", "p-o"] and len(pl["bids"]) == 1, pl
        assert pl["statuses"]["p-a"]["bid"] == {"seq": "1", "path": "meta/log/1.md", "stale": False,
                                               "oid": store.resolve_ref(prop("p-a"))}, pl["statuses"]["p-a"]
        assert pl["statuses"]["p-c"]["bid"] is None, pl["statuses"]["p-c"]
        pv = await ok("proposal_preview", proposal_id="p-b")
        assert pv["bid"]["stale"] is False and "since_bid" not in pv, pv
        print("3. proposal_list groups the open proposals by the number they bid for")

        # 4. another proposal lands first
        bid_canon = store.resolve_ref(CANON)
        landed = land("p-a")
        assert landed["seq"] == "1", landed
        pl = await ok("proposal_list")
        assert pl["next_seq"] == "2" and sorted(pl["bids"]["1"]) == ["p-b", "p-o"], pl
        assert pl["statuses"]["p-b"]["bid"]["stale"] is True and "bid" not in pl["statuses"]["p-a"], pl["statuses"]
        await no(["reconcile with current canon", "proposal_rebid is refused until then"],
                 "proposal_rebid", "Bram", proposal_id="p-b", note="not reconciled yet")
        report = await reconcile("Bram")
        tip = store.resolve_ref(prop("p-b"))
        await no(["proposal p-b is a bid for ::1", "canon's next number is ::2", "the bid is stale",
                  "proposal_rebid(proposal_id, note)", "Nothing was written"],
                 "proposal_append_entry", "Bram", proposal_id="p-b", domain="meta/log", slug="", body="The story, again.")
        assert store.resolve_ref(prop("p-b")) == tip
        print("4. a stale bid is shown as stale, and a plain append of its narrative is refused")

        # 5. the lookup
        pv = await ok("proposal_preview", proposal_id="p-b")
        since = pv["since_bid"]
        assert pv["bid"]["stale"] is True and since["creator"] == "Bram", pv["bid"]
        assert since["bid_at"] == {"seq": "0", "oid": bid_canon}, since["bid_at"]
        assert since["canon_now"] == {"seq": "1", "oid": landed["landed"]}, since["canon_now"]
        assert since["lands"] == [{"seq": "1", "oid": landed["landed"], "log": "meta/log/1.md", "title": "1",
                                   "creator_reconcile": f"Bram:{report['path']}"}], since["lands"]
        assert sorted(since["changed_in_canon"]) == ["practice/a.md", "practice/seed-a.md", "practice/seed.md"], since
        assert since["changed_in_canon_count"] == 3 and since["also_in_this_proposal"] == [], since
        assert "proposal_rebid('p-b', note)" in since["then"], since["then"]
        po = await ok("proposal_preview", proposal_id="p-o")              # this one retires what the land retired
        assert po["since_bid"]["also_in_this_proposal"] == ["practice/seed.md"], po["since_bid"]
        print("5. the preview of a stale bid lists each land since, the creator's reconcile report, and the overlap")

        # 6. the re-bid
        await reconcile("Aria")
        await no(["proposal p-b was opened by Bram", "only its creator"],
                 "proposal_rebid", "Aria", proposal_id="p-b", note="not mine to move")
        await no(["a re-bid carries a note", "confirmed no change was required"],
                 "proposal_rebid", "Bram", proposal_id="p-b", note="   ")
        await no(["proposal p-c holds no narrative"], "proposal_rebid", "Aria", proposal_id="p-c", note="nothing to move")
        assert store.resolve_ref(prop("p-b")) == tip
        note = "Read meta/log/1.md and my reconcile report for it.\nNothing in it bears on p-b: no change required."
        w = await ok("proposal_rebid", "Bram", proposal_id="p-b", note=note, op_id="rebid-b")
        said = "after ::1: Read meta/log/1.md and my reconcile report for it. Nothing in it bears on p-b: no change required."
        assert w["path"] == "meta/log/2.md" and w["seq"] == "2" and w["was"] == "1" and w["offered_again"] == said, w
        assert logs_of("p-b") == ["meta/log/2.md"], logs_of("p-b")
        env, body = entry_store.read(store, prop("p-b"), "meta/log/2.md")
        assert body == "The story of p-b." and env["seq"] == "2" and env["offered_again"] == said, env
        assert env["canon_state"] == landed["landed"], env                # the bid is made again, against this canon
        again = await ok("proposal_rebid", "Bram", proposal_id="p-b", note=note, op_id="rebid-b")
        assert again["replayed"] is True and again["oid"] == w["oid"] and again["seq"] == "2", again
        await no(["is a bid for ::2, which is canon's next number", "it is not stale"],
                 "proposal_rebid", "Bram", proposal_id="p-b", note="once more")
        pv = await ok("proposal_preview", proposal_id="p-b")
        assert pv["bid"] == {"seq": "2", "path": "meta/log/2.md", "oid": w["oid"], "stale": False,
                             "offered_again": said} and "since_bid" not in pv, pv["bid"]
        assert pv["conflicts"] is False, pv
        print("6. proposal_rebid: creator only, with a note; the narrative moves as it is and the note stays with it")

        # 7. a narrative revised after a re-bid keeps the note; the re-bid lands
        w = await narrative("Bram", "p-b", "The story of p-b, told against ::1.")
        assert w["path"] == "meta/log/2.md", w
        env, body = entry_store.read(store, prop("p-b"), "meta/log/2.md")
        assert body == "The story of p-b, told against ::1." and env["offered_again"] == said, env
        assert validate_log_entry(store, store.prepare_merge(prop("p-b")), 0) == "2"
        landed2 = land("p-b")
        assert landed2["seq"] == "2", landed2
        env, body = entry_store.read(store, CANON, "meta/log/2.md")
        assert env["offered_again"] == said and body == "The story of p-b, told against ::1.", env
        print("7. the note survives a revision of the narrative, and lands in canon's log entry")

    # 8. a proposal from before the rule: two log entries, numbered by hand
    store.create_branch(prop("p-old"), store.resolve_ref(CANON))
    old_log = lambda seq, b: compose_entry({"type": "log", "title": seq, "status": "active", "seq": seq}, b).encode()
    store.commit(prop("p-old"), {"practice/old.md": e("kno", "old"), "meta/log/5.md": old_log("5", "an early draft"),
                                 "meta/log/6.md": old_log("6", "the story of p-old")},
                 "propose p-old", Identity("Aria"), expected_parent=store.resolve_ref(prop("p-old")), op_id="op-old")
    try:
        validate_log_entry(store, store.prepare_merge(prop("p-old")), 0)
        raise AssertionError("two log entries must not validate")
    except ValueError as err:
        assert "exactly one log entry" in str(err) and "the server numbers it" in str(err), err
    async with connect(mcp) as c:
        for tool, args in [("canon_diff", {}), ("canon_reconcile", {"body": "read ::2"})]:
            r = await c.call_tool(tool, {"seat": "Aria", **args})
            assert not is_err(r), err_text(r)
        r = await c.call_tool("proposal_rebid", {"seat": "Aria", "proposal_id": "p-old", "op_id": "rebid-old",
                                                 "note": "Numbered by hand before the server did it; no change required."})
        assert not is_err(r), err_text(r)
        assert payload(r)["path"] == "meta/log/3.md" and payload(r)["was"] == "6", payload(r)
    assert logs_of("p-old") == ["meta/log/1.md", "meta/log/2.md", "meta/log/3.md"], logs_of("p-old")   # canon's two, and its own
    assert entry_store.read(store, prop("p-old"), "meta/log/3.md")[1] == "the story of p-old"
    assert validate_log_entry(store, store.prepare_merge(prop("p-old")), 0) == "3"
    print("8. a proposal that held two log entries is left with one, at canon's next number")

    # the audit log
    rows = audit.events(op="proposal_rebid")
    done = [(r["actor"], r["detail"]["from"], r["detail"]["to"]) for r in rows if r["outcome"] == "ok"]
    assert done == [("Bram", "1", "2"), ("Aria", "6", "3")], done
    assert [r["detail"]["reason"] for r in rows if r["outcome"] == "denied"] == ["not reconciled with current canon",
                                                                                 "not the proposal's creator"], rows
    stale = [r for r in audit.events(op="proposal_append_entry") if (r.get("detail") or {}).get("reason") == "the bid is stale"]
    assert len(stale) == 1 and stale[0]["detail"]["bid"] == "1" and stale[0]["detail"]["next"] == "2", stale
    print("9. each re-bid is a row with the two numbers and the note; each refusal is a row")


anyio.run(main)
print("\nOK -- bids: the server numbers a narrative; a stale bid is offered again by its creator, with a note.")
