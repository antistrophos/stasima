# SPDX-License-Identifier: Apache-2.0
"""
The two land rules (the practitioner's rule of 2026-11-21, taken as designed on 2026-11-28): an
entry is retired in the same land as its successor, and a land changes nothing else at a path canon
holds. Each case below is one way a land could go wrong, built on a proposal's branch directly,
as a proposal from before the rules or a seat with another client could hold it.

  1. a clean retirement passes, and is reported;
  2. rule A, clause 1: a successor with no retirement; a second successor of a retired entry;
  3. rule A, clause 2: a retirement that names an entry which does not supersede it;
  4. rule A, clauses 3 and 4: a retirement that leads nowhere; an entry that names itself;
  5. rule B: a list of two successors, a changed body, a rebuilt envelope, and any change to an
     entry canon holds as retired;
  6. a land adds no message or vantage;
  7. a `supersedes` edge to a path that is not there is reported, not refused; the path can then
     land only as retired in that entry's favour; a chain may land at once;
  8. canon moved since the land was prepared;
  9. at the tools: an append at a path canon holds is refused, and `proposal_preview` runs the
     rules and shows each retirement with both names; the console's preview prints them.
"""
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima import entry_store, tui
from stasima.cap_server import build_server, land_and_record
from stasima.canon import validate_log_entry, land_rules, canon_seq
from stasima.local_capstore import LocalCapStore, Identity, Approval
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry

CANON = "refs/heads/main"
prop = lambda p: f"refs/cap/proposals/{p}"
work, gd = fresh_repo("cap-landrules-")
store = LocalCapStore(gd, approvers={"practitioner"})
index = SqliteMapIndex(os.path.join(work, "map.sqlite"))
audit = SqliteAuditLog(os.path.join(work, "audit.sqlite"))
emb = StubEmbedder(64)


def ent(title, body, status="active", **more):
    env = {"type": "kno", "title": title, "status": status, "tags": ["t"], "references": ["practice/z.md"],
           **more, "canon_state": "c" * 40, "instance_depth": "3"}
    return compose_entry(env, body)


X, Z = ent("X", "x body"), ent("Z", "z body")
CUR = ent("Cur", "cur body", supersedes=["practice/old.md"])
OLD = entry_store.retire(ent("Old", "old body"), "practice/cur.md")
store.bootstrap_canon({p: t.encode() for p, t in {"practice/x.md": X, "practice/z.md": Z, "practice/cur.md": CUR,
                                                  "practice/old.md": OLD}.items()}, "bootstrap")


def make(pid, files, seq=None):
    """A proposal cut from canon's tip, holding `files` and a narrative at canon's next number."""
    tip = store.resolve_ref(CANON)
    n = format(seq or canon_seq(store, 0) + 1, "x")
    log = compose_entry({"type": "log", "title": f"::{n}", "status": "active", "seq": n}, f"the story of {pid}")
    store.create_branch(prop(pid), tip)
    store.commit(prop(pid), {**{p: t.encode() for p, t in files.items()}, f"meta/log/{n}.md": log.encode()},
                 f"propose {pid}", Identity("Bram"), expected_parent=tip, op_id=f"op-{pid}")
    return store.prepare_merge(prop(pid))


def found(prepared):
    return land_rules(store, store.resolve_ref(CANON), prepared.candidate_oid)


def refused(prepared, *needles):
    try:
        validate_log_entry(store, prepared, 0)
    except ValueError as err:
        missing = [n for n in needles if n not in str(err)]
        assert not missing, (missing, str(err))
        return str(err)
    raise AssertionError(f"the land was not refused; expected {needles}")


def land(prepared):
    return land_and_record(store, index, emb, audit, prepared,
                           Approval(prepared.candidate_oid, "practitioner", "test"), origin=0)


X2 = ent("X, second edition", "x2 body", supersedes=["practice/x.md"])

# 2a. a successor with no retirement (checked before the clean one lands)
p = make("p-noretire", {"practice/x2.md": X2})
refused(p, "this land is refused", "practice/x2.md supersedes practice/x.md", "it is not retired", "(clause 1)",
        "retires=['practice/x.md']")

# 1. a clean retirement
p = make("p-clean", {"practice/x2.md": X2, "practice/x.md": entry_store.retire(X, "practice/x2.md")})
f = found(p)
assert f == {"refusals": [], "retires": [{"path": "practice/x.md", "superseded_by": "practice/x2.md"}],
             "open_supersedes": []}, f
assert validate_log_entry(store, p, 0) == "1"
late = make("p-late", {"practice/w.md": ent("W", "w body")}, seq=2)        # prepared now, for case 8
land(p)
print("1. a clean retirement passes the rules and is reported as one retirement")

# 2b. a second successor of an entry that is already retired
p = make("p-second", {"practice/x3.md": ent("X, third", "x3 body", supersedes=["practice/x.md"])})
refused(p, "practice/x3.md supersedes practice/x.md", "it is retired in favour of practice/x2.md", "(clause 1)")
print("2. clause 1: a successor with no retirement, and a second successor, are refused")

# 3. a false successor
p = make("p-false", {"practice/z.md": entry_store.retire(Z, "practice/cur.md")})
refused(p, "practice/z.md would be retired", "is not one entry in this land whose `supersedes` names it", "(clause 2)")
print("3. clause 2: a retirement that names an entry which does not supersede it is refused")

# 4. a retirement that leads nowhere, by an entry that names itself
DEAD = ent("Dead", "dead body", status="superseded", supersedes=["practice/z.md"], superseded_by=["practice/dead.md"])
p = make("p-dead", {"practice/dead.md": DEAD, "practice/z.md": entry_store.retire(Z, "practice/dead.md")})
said = refused(p, "practice/dead.md names itself", "(clause 4)", "does not reach a living entry", "(clause 3)")
assert "(clause 2)" in said, said                      # and `dead` itself is retired in favour of no true successor
print("4. clauses 3 and 4: a retirement that leads nowhere, and an entry that names itself, are refused")

# 5. rule B
Z2 = ent("Z, second", "z2 body", supersedes=["practice/z.md"])
two = entry_store.retire(Z, "practice/z2.md").replace("[practice/z2.md]", "[practice/cur.md, practice/z2.md]")
p = make("p-two", {"practice/z2.md": Z2, "practice/z.md": two})
refused(p, "canon holds practice/z.md, and this land would change it", "except to retire it by two envelope lines")
p = make("p-body", {"practice/z.md": Z.replace("z body", "z body, improved")})
refused(p, "canon holds practice/z.md, and this land would change it")
rebuilt = entry_store.retire(Z, "practice/z2.md").replace("tags: [t]", "tags: []").replace("instance_depth: 3", "instance_depth: 9")
p = make("p-rebuilt", {"practice/z2.md": Z2, "practice/z.md": rebuilt})          # the two-write form: its envelope rebuilt
refused(p, "canon holds practice/z.md, and this land would change it", "retires=['practice/z.md']")
p = make("p-pointer", {"practice/old.md": OLD.replace("[practice/cur.md]", "[practice/z.md]")})
refused(p, "practice/old.md is retired in canon, and a retired entry never changes again")
p = make("p-undone", {"practice/old.md": ent("Old", "old body")})
refused(p, "practice/old.md is retired in canon, and a retired entry never changes again")
print("5. rule B: two successors, a changed body, a rebuilt envelope, and any change to a retired entry are refused")

# 6. a land adds no message or vantage
p = make("p-msg", {"messages/m1.md": ent("M", "a message", supersedes=["practice/z.md"])})
refused(p, "messages/m1.md: a land adds no entry under messages/ or vantages/")
print("6. a land that adds a path under messages/ or vantages/ is refused")

# 7. an edge to a path that is not there; that path later; a chain at once
Y = ent("Y", "y body", supersedes=["practice/never"])
p = make("p-open", {"practice/y.md": Y})
f = found(p)
assert f["refusals"] == [] and f["open_supersedes"] == [{"entry": "practice/y.md", "supersedes": "practice/never.md"}], f
land(p)
p = make("p-never-live", {"practice/never.md": ent("Never", "never body")})
refused(p, "practice/y.md supersedes practice/never.md", "it is not retired", "(clause 1)")
gone = ent("Never", "never body", status="superseded", superseded_by=["practice/y.md"])
C1 = ent("C1", "c1 body", status="superseded", superseded_by=["practice/c2.md"])
C2 = ent("C2", "c2 body", supersedes=["practice/c1.md"])
p = make("p-chain", {"practice/never.md": gone, "practice/c1.md": C1, "practice/c2.md": C2})
assert found(p)["refusals"] == [] and validate_log_entry(store, p, 0) == "3", found(p)
print("7. an edge to a path that is not there is reported; the path lands only as retired; a chain lands at once")

# 8. canon moved since the land was prepared
refused(late, "canon moved since this land was prepared")
print("8. a land prepared on an earlier canon is refused: what was reviewed is not what would land")

# 9. at the tools
mcp = build_server(store, index, emb, audit, binding_mode="off", deployment_name="Trial", seq_origin=0)


async def main():
    async with connect(mcp) as c:
        async def call(tool, **kw):
            return await c.call_tool(tool, kw)

        for tool, kw in [("canon_diff", {}), ("canon_reconcile", {"body": "read canon"}),
                         ("entry_write", {"domain": "state", "slug": "arrived", "body": "here", "tick": "1", "op_id": "j"})]:
            r = await call(tool, seat="Bram", **kw)
            assert not is_err(r), err_text(r)
        r = await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="practice", slug="z",
                       body="z body, improved", op_id="t1")
        assert is_err(r) and "canon holds practice/z.md" in err_text(r) and "retires=['practice/z.md']" in err_text(r), err_text(r)
        r = await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="messages", slug="m",
                       body="a message", op_id="t2")
        assert is_err(r) and "a proposal holds no entry under messages/ or vantages/" in err_text(r), err_text(r)
        r = await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="practice", slug="z9",
                       body="z, ninth", op_id="t3", supersedes=["practice/z.md"])        # the successor alone
        assert not is_err(r), err_text(r)
        r = await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="meta/log", slug="", body="the story", op_id="t4")
        assert not is_err(r), err_text(r)
        pv = payload(await call("proposal_preview", proposal_id="p-t"))
        assert len(pv["would_refuse"]) == 1 and "(clause 1)" in pv["would_refuse"][0] and pv["retires"] == [], pv
        try:
            validate_log_entry(store, store.prepare_merge(prop("p-t")), 0)
            raise AssertionError("the stage's check must refuse it")
        except ValueError as err:
            assert "this land is refused" in str(err) and "(clause 1)" in str(err), err
        r = await call("proposal_append_entry", seat="Bram", proposal_id="p-t", domain="practice", slug="z9",
                       body="z, ninth", op_id="t5", retires=["practice/z.md"])           # the fix the refusal names
        assert not is_err(r), err_text(r)
        pv = payload(await call("proposal_preview", proposal_id="p-t"))
        assert pv["would_refuse"] == [] and pv["open_supersedes"] == [], pv
        assert pv["retires"] == [{"path": "practice/z.md", "superseded_by": "practice/z9.md",
                                  "author": "practitioner", "proposed_by": "Bram"}], pv["retires"]
        assert validate_log_entry(store, store.prepare_merge(prop("p-t")), 0) == "3"
        out = io.StringIO()
        with redirect_stdout(out):
            tui._print_preview("p-t", {**pv, "log_entries": ["meta/log/3.md"], "log_entry_ok": True, "authors": ["Bram"],
                                       "copies": {}, "expected_seq": "3"})
        assert "retires practice/z.md, superseded by practice/z9.md" in out.getvalue(), out.getvalue()
        assert "practitioner's entry; proposed by Bram" in out.getvalue(), out.getvalue()
    print("9. an append at a held path is refused; both previews run the rules and show a retirement with both names")


anyio.run(main)
print("\nOK -- the land rules: the pair lands together, and a land changes nothing else at a path canon holds.")
