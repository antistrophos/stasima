# SPDX-License-Identifier: Apache-2.0
"""
One write supersedes whole: `retires` (the practitioner, 2026-11-21 and 2026-11-28).

  1. the stored form: a retirement changes two envelope lines and nothing else;
  2. on a perspective, one commit writes the new entry, adds the old path to its `supersedes`, and
     retires the seat's copy of the old entry; the seat sends no old body;
  3. the refusals on a perspective, each with its fix: a path that is not there, the entry itself,
     a message or a vantage, a path an envelope cannot hold, an entry already superseded;
  4. the same pair sent again leaves the old entry as it is; a replay reports what the commit holds;
  5. one entry may retire two; a retired state update keeps its tick;
  6. in a proposal, `retires` acts on an entry canon holds, and the retirement lands with its
     successor; the old entry's author is not asked for, because no body is sent;
  7. in a proposal it also acts on an entry the proposal added; and it refuses an entry that is in
     neither, an entry canon changed after the proposal was cut, and the narrative.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima import entry_store
from stasima.cap_server import build_server, land_and_record
from stasima.local_capstore import LocalCapStore, Approval, PERSP_PREFIX
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

# ---- 1. the stored form
E = {"type": "kno", "title": "A rule --- with dashes", "status": "active", "tags": ["a", "b"],
     "references": ["practice/other.md"], "canon_state": "c" * 40, "instance_depth": "7"}
BODY = "    an indented first line\n\nstatus: active\n---\nthe body holds lines that look like an envelope"
plain = compose_entry(E, BODY)
got = entry_store.retire(plain, "practice/new.md")
was, now = plain.split("\n"), got.split("\n")
assert len(now) == len(was) + 1 and now.index("superseded_by: [practice/new.md]") == was.index("references: [practice/other.md]") + 1
assert [l for l in now if l not in was] == ["status: superseded", "superseded_by: [practice/new.md]"], now[:10]
assert [l for l in was if l not in now] == [], was[:10]                  # 'status: active' is still a body line
assert got.split("---", 2)[2] != "" and got.endswith(plain[plain.index("    an indented"):])
with_edge = compose_entry({**E, "supersedes": ["practice/older.md"]}, BODY)
lines = entry_store.retire(with_edge, "practice/new.md").split("\n")
assert lines.index("superseded_by: [practice/new.md]") == lines.index("supersedes: [practice/older.md]") + 1
bare = compose_entry({"type": "reconciliation", "title": "r", "status": "active"}, "b")
lines = entry_store.retire(bare, "state/next.md").split("\n")
assert lines[3:5] == ["status: superseded", "superseded_by: [state/next.md]"], lines
for bad, why in [("no envelope at all", "no envelope"), (got, "already holds a superseded_by line"),
                 (compose_entry({"type": "kno", "title": "t"}, "b"), "no status line")]:
    try:
        entry_store.retire(bad, "practice/new.md")
        raise AssertionError(f"retired a text it must refuse: {why}")
    except ValueError as err:
        assert why in str(err), err
assert entry_store.is_retirement(plain, got) and entry_store.is_retirement(with_edge, "\n".join(lines)) is False
assert not entry_store.is_retirement(plain, got.replace("the body holds", "the body held"))          # a changed body
assert not entry_store.is_retirement(plain, got.replace("tags: [a, b]", "tags: [a]"))                 # another line
assert not entry_store.is_retirement(plain, got.replace("[practice/new.md]", "[practice/z.md, practice/new.md]"))
assert not entry_store.is_retirement(plain, plain)
print("1. the stored form: two envelope lines change; every other line and every byte of the body stay")

CANON = "refs/heads/main"
prop = lambda p: f"refs/cap/proposals/{p}"
work, gd = fresh_repo("cap-retires-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
emb = StubEmbedder(64)
SEED = compose_entry({"type": "kno", "title": "Seed", "status": "active", "tags": ["seed"], "references": []}, "the seed")
store.bootstrap_canon({"practice/seed.md": SEED.encode()}, "bootstrap")
mcp = build_server(store, index, emb, audit, binding_mode="off", deployment_name="Trial", seq_origin=0)
n_op = [0]
text_of = lambda ref, path: store.read_blob(ref, path).decode()
P = lambda seat: PERSP_PREFIX + seat


def land(pid):
    prepared = store.prepare_merge(prop(pid))
    return land_and_record(store, index, emb, audit, prepared,
                           Approval(prepared.candidate_oid, "practitioner", "test"), origin=0)


async def main():
    async with connect(mcp) as c:
        async def call(tool, seat=None, **kw):
            n_op[0] += 1
            args = dict(kw)
            if seat:
                args["seat"] = seat
            if tool in ("entry_write", "proposal_append_entry"):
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
            await ok("canon_reconcile", seat, body="read what landed")

        for seat in ("Aria", "Bram"):
            await reconcile(seat)
            await ok("entry_write", seat, domain="state", slug="arrived", body="here", tick="1")

        # 2. on a perspective
        await ok("entry_write", "Aria", domain="practice", slug="rule", body="The rule, first edition.",
                 title="The rule", tags=["rules", "draft"], references=["practice/seed.md"])
        before = text_of(P("Aria"), "practice/rule.md")
        w = await ok("entry_write", "Aria", domain="practice", slug="rule-v2", body="The rule, second edition.",
                     title="The rule, v2", retires=["practice/rule"], op_id="v2")
        assert w["retired"] == [{"path": "practice/rule.md", "superseded_by": "practice/rule-v2.md"}], w
        after = text_of(P("Aria"), "practice/rule.md")
        assert entry_store.is_retirement(before, after), after
        assert [l for l in after.split("\n") if l not in before.split("\n")] == [
            "status: superseded", "superseded_by: [practice/rule-v2.md]"], after
        new_env = entry_store.read(store, P("Aria"), "practice/rule-v2.md")[0]
        assert new_env["supersedes"] == ["practice/rule.md"], new_env
        both = store.history(P("Aria"), "practice/rule.md")[0]["oid"]
        assert both == w["oid"] == store.history(P("Aria"), "practice/rule-v2.md")[0]["oid"], "one commit holds the pair"
        rd = await ok("entry_read", ref="Aria", path="practice/rule")
        assert rd["path"] == "practice/rule-v2.md" and rd.get("resolved_from"), rd      # a read follows it at once
        print("2. one write: the new entry, its `supersedes`, and the old entry retired, in one commit")

        # 3. the refusals on a perspective
        tip = store.resolve_ref(P("Aria"))
        new = dict(domain="practice", slug="another", body="Another entry.")
        await no(["practice/seed.md is not on your perspective", "supersedes=['practice/seed.md']",
                  "when you append it to a proposal", "Nothing was written"], "entry_write", "Aria", **new, retires=["practice/seed.md"])
        await no(["an entry does not retire itself"], "entry_write", "Aria", **new, retires=["practice/another"])
        await no(["does not act under messages/ or vantages/"], "entry_write", "Aria", **new, retires=["messages/m1.md"])
        await no(["a comma, a bracket or '---'"], "entry_write", "Aria", **new, retires=["practice/a,b.md"])
        await no(["`retires` holds an empty path"], "entry_write", "Aria", **new, retires=[""])
        await no(["practice/rule.md is already superseded, by practice/rule-v2.md", "retired once",
                  "living edition"], "entry_write", "Aria", **new, retires=["practice/rule.md"])
        assert store.resolve_ref(P("Aria")) == tip
        print("3. refused, with the fix: a path not on the perspective, the entry itself, a message, a path an "
              "envelope cannot hold, an entry already superseded")

        # 4. the same pair again; a replay
        again = await ok("entry_write", "Aria", domain="practice", slug="rule-v2", body="The rule, second edition.",
                         title="The rule, v2", retires=["practice/rule"], op_id="v2-again")
        assert again["retired"] == [{"path": "practice/rule.md", "superseded_by": "practice/rule-v2.md", "already": True}]
        assert text_of(P("Aria"), "practice/rule.md") == after
        replay = await ok("entry_write", "Aria", domain="practice", slug="rule-v2", body="The rule, second edition.",
                          title="The rule, v2", retires=["practice/rule"], op_id="v2-again")
        assert replay["replayed"] is True and replay["retired"] == [
            {"path": "practice/rule.md", "superseded_by": "practice/rule-v2.md"}], replay
        print("4. the same pair sent again leaves the old entry as it is; a replay reports what the commit holds")

        # 5. two at once; a state update keeps its tick
        await ok("entry_write", "Aria", domain="practice", slug="a", body="Part a.")
        await ok("entry_write", "Aria", domain="practice", slug="b", body="Part b.")
        w = await ok("entry_write", "Aria", domain="practice", slug="ab", body="Parts a and b, as one.",
                     supersedes=["practice/a"], retires=["practice/a.md", "practice/b"])
        assert [d["path"] for d in w["retired"]] == ["practice/a.md", "practice/b.md"], w
        assert entry_store.read(store, P("Aria"), "practice/ab.md")[0]["supersedes"] == ["practice/a", "practice/b.md"]
        for old in ("practice/a.md", "practice/b.md"):
            assert entry_store.read(store, P("Aria"), old)[0]["superseded_by"] == ["practice/ab.md"]
        await ok("entry_write", "Aria", domain="state", slug="second", body="second standing", tick="2")
        w = await ok("entry_write", "Aria", domain="state", slug="third", body="third standing", tick="3",
                     retires=["state/second"])
        env = entry_store.read(store, P("Aria"), "state/second.md")[0]
        assert env["tick"] == "2" and env["status"] == "superseded" and w["last_tick"]["tick"] == "3", env
        print("5. one entry may retire two; a retired state update keeps its tick")

        # 6. in a proposal: an entry canon holds
        await ok("proposal_append_entry", "Aria", proposal_id="p-late", domain="practice", slug="late1", body="cut early")
        w = await ok("proposal_append_entry", "Bram", proposal_id="p-r", domain="practice", slug="seed-v2",
                     body="The seed, second edition.", retires=["practice/seed.md"])
        assert w["retired"] == [{"path": "practice/seed.md", "superseded_by": "practice/seed-v2.md"}], w
        assert entry_store.is_retirement(SEED, text_of(prop("p-r"), "practice/seed.md"))
        assert entry_store.read(store, prop("p-r"), "practice/seed-v2.md")[0]["supersedes"] == ["practice/seed.md"]
        w = await ok("proposal_append_entry", "Bram", proposal_id="p-r", domain="practice", slug="seed-v2",
                     body="The seed, second edition, corrected.", retires=["practice/seed.md"])       # its successor, corrected
        assert w["retired"][0].get("already") is True, w
        await no(["a proposal's log entry retires nothing"], "proposal_append_entry", "Bram", proposal_id="p-r",
                 domain="meta/log", slug="", body="The story.", retires=["practice/seed.md"])
        await ok("proposal_append_entry", "Bram", proposal_id="p-r", domain="meta/log", slug="", body="The seed takes a second edition.")
        pv = await ok("proposal_preview", proposal_id="p-r")
        assert pv["modifies"] == ["practice/seed.md"] and "practice/seed-v2.md" in pv["adds"] and not pv["conflicts"], pv
        land("p-r")
        assert entry_store.is_retirement(SEED, text_of(CANON, "practice/seed.md"))
        rd = await ok("entry_read", ref="canon", path="practice/seed")
        assert rd["path"] == "practice/seed-v2.md", rd
        print("6. in a proposal the retirement lands with its successor; canon's old entry changes by two lines")

        # 7. in a proposal: the other cases
        for seat in ("Aria", "Bram"):
            await reconcile(seat)
        await ok("proposal_append_entry", "Bram", proposal_id="p-x", domain="practice", slug="x1", body="x, first")
        w = await ok("proposal_append_entry", "Bram", proposal_id="p-x", domain="practice", slug="x2", body="x, second",
                     retires=["practice/x1"])
        assert w["retired"] == [{"path": "practice/x1.md", "superseded_by": "practice/x2.md"}], w
        assert entry_store.read(store, prop("p-x"), "practice/x1.md")[0]["superseded_by"] == ["practice/x2.md"]
        await no(["neither canon nor proposal p-x holds practice/nowhere.md", "supersedes=['practice/nowhere.md']"],
                 "proposal_append_entry", "Bram", proposal_id="p-x", domain="practice", slug="x3", body="x, third",
                 retires=["practice/nowhere"])
        for old in ("practice/seed.md", "practice/seed-v2.md"):          # canon changed it, or gained it, after the cut
            await no([f"{old} landed or changed in canon after proposal p-late was cut", "Open a new proposal"],
                     "proposal_append_entry", "Aria", proposal_id="p-late", domain="practice", slug="seed-v3",
                     body="The seed, third edition.", retires=[old])
        await no(["practice/seed.md is already superseded, by practice/seed-v2.md"],
                 "proposal_append_entry", "Aria", proposal_id="p-new", domain="practice", slug="seed-v3",
                 body="The seed, third edition.", retires=["practice/seed.md"])
        w = await ok("proposal_append_entry", "Aria", proposal_id="p-new", domain="practice", slug="seed-v3",
                     body="The seed, third edition.", retires=["practice/seed-v2.md"])      # the living edition
        assert w["retired"] == [{"path": "practice/seed-v2.md", "superseded_by": "practice/seed-v3.md"}], w
        print("7. in a proposal: an entry it added is retired there; one in neither, or changed after the cut, is refused")

    reasons = [(r.get("detail") or {}).get("reason") for r in audit.events() if r["outcome"] == "denied"]
    for want in ("retires: the old path is not on the perspective", "retires: the entry is already superseded",
                 "retires: neither canon nor the proposal holds the old path",
                 "retires: canon's entry changed after the proposal was cut"):
        assert want in reasons, (want, reasons)
    done = [r["detail"]["retires"] for r in audit.events() if r["outcome"] == "ok" and (r.get("detail") or {}).get("retires")]
    assert ["practice/rule.md"] in done and ["practice/a.md", "practice/b.md"] in done and ["practice/seed.md"] in done, done
    print("8. each retirement and each refusal is a row in the audit log")


anyio.run(main)
print("\nOK -- retires: one write supersedes whole; the old entry changes by two envelope lines and nothing else.")
