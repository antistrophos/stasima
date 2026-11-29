# SPDX-License-Identifier: Apache-2.0
"""
Copy with lineage: a write that gives `copy_from` has the server read the body from another canon,
and the copy's envelope records where it came from (`provenance`), nested, for any number of copies.

Three deployments, each a real bare repository: Old (the source), New (copies from Old), Third
(copies from New). Proven here:

  1. config: `copy_sources` parses to {name: path}; each malformed item is refused with the fix;
  2. a copy from canon: the body is the source's body exactly, the title, type and tags come from
     the source when the call leaves them empty, references never do, and `provenance` is the
     address the text was read at: source, pinned commit, path;
  3. what the entry replaced at its source is not listed: one hop, however long the chain there;
  4. the true author comes from the source's record, for canon and for a perspective, travels with
     the text through every copy, and stays unknown where the source names none;
  5. every refusal names its fix: a body beside copy_from, an unknown source, this deployment's own
     name, a missing path, a retired entry (the living edition is named), a message, a vantage, a
     seat that is not there, a malformed copy_from, a source that cannot be read;
  6. a proposal copies the same way, the practitioner's preview shows the source, a seat's
     origin_author cannot contradict the source, and the log entry is never a copy;
  7. a land carries the provenance into canon;
  8. a copy of a copy adds one hop to the end of the path it carried: the origin first, with its
     name; a later hop with a name only where the name changed; every hop holds the same text; a
     text first written here starts a new path; and the default is no name change (an empty
     domain and slug keep the source's path);
  9. a retirement keeps the provenance, with the body sent again or with copy_from again; a write
     of another text to the same path is still refused;
 10. a path that holds a comma is quoted, and the list reads back whole.

After an independent review (each case below was a defect it reproduced):

 11. the body is the source's body exactly: a first line's indentation is kept; a file that is not
     valid UTF-8 is refused, not altered; a byte-order mark does not hide the envelope; a file with
     no envelope is refused; a chain that ends on a retired entry is not offered as living;
 12. the author is the seat that wrote THIS body (a body replaced before it landed is the second
     seat's), read from git's author field with the path taken literally; a seat's name is quoted
     in an address like a path; a line break in an op_id cannot write a trailer;
 13. no call can put its own origin_author beside the server's provenance; the log entry cannot be
     a copy by another spelling of its path; a seat's ::1 state update is never a copy;
 14. inside a deployment the lineage follows the text: a seat that copied an entry to its
     perspective and proposes it with the body sent again still proposes a copy;
 15. the practitioner's console preview shows each copy's source;
 16. a replay of an op reports what git holds and does not read the source again.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anyio
from mcp.client import Client as connect
from _testkit import fresh_repo, payload, is_err, err_text
from stasima.cap_server import build_server
from stasima.config import Config, ConfigError
from stasima.local_capstore import LocalCapStore, Identity, Approval, PERSP_PREFIX
from stasima.map_index import SqliteMapIndex, StubEmbedder
from stasima.audit_log import SqliteAuditLog
from stasima.entries import compose_entry, parse_entry
from stasima.canon import land_and_record
from stasima.provenance import read_provenance

CANON = "refs/heads/main"


def e(body, type="kno", title="x", status="active", **extra):
    return compose_entry({"type": type, "title": title, "status": status, **extra}, body).encode()


def deployment(prefix, seed):
    work, gd = fresh_repo(prefix)
    store = LocalCapStore(gd, approvers={"practitioner"})
    store.bootstrap_canon(seed, "bootstrap")
    return work, gd, store, SqliteMapIndex(os.path.join(work, "map.sqlite")), SqliteAuditLog(os.path.join(work, "audit.sqlite"))


def land(store, index, audit, pid):
    prepared = store.prepare_merge("refs/cap/proposals/" + pid)
    return land_and_record(store, index, StubEmbedder(64), audit, prepared,
                           Approval(prepared.candidate_oid, "practitioner", "test"), origin=0)


SKILL_BODY = "The living skill text.\n\nSecond paragraph, with a comma, and [brackets]: kept exactly.\n\n    indented line"

# ---- Old: the source. Canon holds chains; a seat's perspective holds work that never landed.
_, old_gd, old, old_index, old_audit = deployment("cap-copy-old-", {
    "technical/skill.md": e("The first skill text.", title="Skill", status="superseded",
                            superseded_by=["technical/skill-v2.md"]),
    "technical/skill-v2.md": e(SKILL_BODY, title="Skill, second edition: the order of work", tags=["suite", "skill"],
                               supersedes=["technical/skill.md"], references=["technical/clock-v3.md"]),
    # a one-sided pair: the retired edition names its successor; the successor does not name it back
    "technical/orientation/syntax.md": e("Syntax, first.", status="superseded",
                                         superseded_by=["technical/orientation/syntax-v2.md"]),
    "technical/orientation/syntax-v2.md": e("Syntax, living.", type="ori", title="Syntax"),
    "technical/clock.md": e("Clock one.", status="superseded", superseded_by=["technical/clock-v2"]),
    "technical/clock-v2.md": e("Clock two.", status="superseded", supersedes=["technical/clock.md"],
                               superseded_by=["technical/clock-v3.md"]),
    "technical/clock-v3.md": e("Clock three.", title="Clock", supersedes=["technical/clock-v2.md"]),
    "argot/term.md": e("**term** (n.) a word.", type="arg", title="term", tags=["argot"]),
    "practice/alone.md": e("Retired, with no successor.", status="superseded"),
    "practice/a,b.md": e("A path that holds a comma."),
    "meta/log/1.md": e("The first land.", type="log", title="::1", seq="1"),
    "practice/indented.md": e("    first line is code\n\nthen text"),
    "chain/a.md": e("Chain a.", status="superseded", superseded_by=["chain/b.md"]),
    "chain/b.md": e("Chain b.", status="superseded", superseded_by=["chain/missing.md"]),
    "technical/v1.md": e("v1, seeded at the bootstrap."),
    "practice/bom.md": b"\xef\xbb\xbf" + e("Retired, and the file opens with a byte-order mark.", status="superseded"),
    "practice/latin.md": e("cafX au lait").replace(b"X", b"\xe9"),
    "practice/plain.md": b"No front matter here.\n",
})
# an entry that reached Old's canon through a proposal by Hesper: the source's record names the author
old.create_branch("refs/cap/proposals/p-old", old.resolve_ref(CANON))
for n, (p, blob) in enumerate({"technical/criterion.md": e("The criterion, by Hesper.", title="The criterion"),
                               "technical/v[12].md": e("A bracketed path, by Hesper."),
                               "technical/replaced.md": e("First text, by Hesper."),
                               "meta/log/2.md": e("Land two.", type="log", title="::2", seq="2")}.items()):
    old.commit("refs/cap/proposals/p-old", {p: blob}, f"KIP {p}", Identity("Hesper"),
               expected_parent=old.resolve_ref("refs/cap/proposals/p-old"), op_id=f"p-old-{n}")
# a second seat replaces a body in the proposal before it lands: the text that lands is Ivo's
old.commit("refs/cap/proposals/p-old", {"technical/replaced.md": e("Second text, by Ivo.")}, "KIP technical/replaced.md",
           Identity("Ivo"), expected_parent=old.resolve_ref("refs/cap/proposals/p-old"), op_id="p-old-ivo")
# origin=0 and one bootstrap land already counted: this is Old's ::1 by its own count
old_prepared = old.prepare_merge("refs/cap/proposals/p-old")
try:
    land_and_record(old, old_index, StubEmbedder(64), old_audit, old_prepared,
                    Approval(old_prepared.candidate_oid, "practitioner", "test"), origin=1)
except Exception:
    # the sequence bookkeeping of a hand-built source is not what this test is about: land the merge itself
    old.land_merge(old_prepared, Approval(old_prepared.candidate_oid, "practitioner", "test"))
wren = PERSP_PREFIX + "Wren"
old.commit(wren, {"technical/old.md": e("Wren's first draft.", status="superseded", superseded_by=["technical/draft.md"]),
                  "technical/draft.md": e("Wren's living draft.", title="Wren's draft", supersedes=["technical/old.md"]),
                  "messages/m1.md": e("hello", type="msg"), "vantages/v1-vap.md": e("standpoint", type="vap"),
                  "state/s1.md": e("Wren stands here.", type="state", title="Wren ::1"),
                  # itself a copy, and its source named no author
                  "technical/unknown.md": e("A text from elsewhere, its author not on record.",
                                            provenance=["Elsewhere@" + "0" * 40 + ":x.md"])},
           "seed", Identity("Wren"), expected_parent=None, op_id="wren-1")
ab, mover = PERSP_PREFIX + "A,B", PERSP_PREFIX + "Mover"
old.commit(ab, {"technical/x.md": e("By the seat whose name holds a comma.")}, "seed", Identity("A,B"),
           expected_parent=None, op_id="ab-1")
old.commit(mover, {"technical/moving.md": e("Mover's text.")}, "seed", Identity("Mover"),
           expected_parent=None, op_id="mover-1")
OLD_TIP, WREN_TIP, AB_TIP = old.resolve_ref(CANON), old.resolve_ref(wren), old.resolve_ref(ab)
assert "technical/criterion.md" in old.list_paths(CANON)

# ---- New: copies from Old.
new_work, new_gd, new, new_index, new_audit = deployment("cap-copy-new-", {"practice/seed.md": e("seed")})
# ---- Third: copies from New.
third_work, third_gd, third, third_index, third_audit = deployment("cap-copy-third-", {"practice/seed.md": e("seed")})


def new_server():
    return build_server(new, new_index, StubEmbedder(64), new_audit, binding_mode="off", join_gate=False, reconcile_gate=False,
                        seq_origin=0, deployment_name="New",
                        copy_sources={"Old": old_gd, "Gone": os.path.join(new_work, "no-such.git")})


def third_server():
    return build_server(third, third_index, StubEmbedder(64), third_audit, binding_mode="off", join_gate=False, reconcile_gate=False,
                        seq_origin=0, deployment_name="Third", copy_sources={"New": new_gd})


def held(store, ref, path):
    return parse_entry(store.read_blob(ref, path).decode("utf-8"))


# 1. config
cfgp = os.path.join(new_work, "stasima.toml")


def cfg(lines):
    with open(cfgp, "w", encoding="utf-8") as f:
        f.write(f'git_dir = "{new_gd.replace(os.sep, "/")}"\ndeployment_name = "New"\n' + lines)
    return Config.load(cfgp, env={})


assert cfg("").resolved_copy_sources() == {}
got = cfg(f'copy_sources = ["Old={old_gd.replace(os.sep, "/")}"]').resolved_copy_sources()
assert got == {"Old": old_gd.replace(os.sep, "/")}, got
for bad, word in [('copy_sources = ["Old"]', "Name=path"), ('copy_sources = ["O ld=x.git"]', "letters"),
                  ('copy_sources = ["Old=a.git", "old=b.git"]', "twice"), ('copy_sources = ["New=a.git"]', "own name"),
                  (f'copy_sources = ["Self={new_gd.replace(os.sep, "/")}"]', "own repository"),
                  ('copy_sources = "Old=a.git"', "list")]:
    try:
        cfg(bad)
    except ConfigError as err:
        assert word in str(err), (bad, str(err))
    else:
        raise AssertionError(f"accepted: {bad}")
print("1. config: copy_sources parses; six malformed forms refused, each with the fix")


async def main():
    async with connect(new_server()) as c:
        async def call(tool, **args):
            return await c.call_tool(tool, args)

        # 2. a copy from canon
        r = payload(await call("entry_write", seat="Ada", domain="technical", slug="skill", body="",
                               op_id="a1", copy_from="Old:technical/skill-v2.md"))
        want = [f"Old@{OLD_TIP}:technical/skill-v2.md"]
        assert r["provenance"] == want and r["copy_of"] == f"Old@{OLD_TIP}:technical/skill-v2.md", r
        ada = PERSP_PREFIX + "Ada"
        env, body = held(new, ada, "technical/skill.md")
        assert body == SKILL_BODY == held(old, CANON, "technical/skill-v2.md")[1], body
        raw = new.read_blob(ada, "technical/skill.md").decode("utf-8")
        assert raw.endswith("---\n\n" + SKILL_BODY + "\n"), raw[-80:]
        assert env["provenance"] == want and env["title"] == "Skill, second edition: the order of work", env
        assert env["tags"] == ["suite", "skill"] and env["type"] == "kno", env
        assert env["references"] == [] and "supersedes" not in env, env        # they name things in Old
        assert read_provenance(env["provenance"]) == [
            {"source": "Old", "seat": None, "commit": OLD_TIP, "path": "technical/skill-v2.md", "named": True}]
        # what the call gives, the call keeps
        r = payload(await call("entry_write", seat="Ada", domain="argot", slug="term", body="", op_id="a2",
                               copy_from="Old:argot/term", title="term, as New holds it", tags=["kept"]))
        env, _ = held(new, ada, "argot/term.md")
        assert env["title"] == "term, as New holds it" and env["tags"] == ["kept"] and env["type"] == "arg", env
        assert env["provenance"] == [f"Old@{OLD_TIP}:argot/term.md"], env
        assert env["origin_author"] == "practitioner", env     # the bootstrap is the practitioner's commit
        st = payload(await call("canon_state"))
        assert st["copy_sources"] == ["Gone", "Old"], st
        # a miss here names the source that holds the path, as a copy_from address: "held in the
        # source" must not read as "does not exist". A source that is gone names nothing.
        miss = await call("entry_read", ref="canon", path="technical/criterion.md")
        assert is_err(miss) and "Old:technical/criterion.md" in err_text(miss), err_text(miss)
        miss = await call("entry_read", ref="canon", path="technical/draft.md")     # on a seat's branch there
        assert is_err(miss) and "Old/Wren:technical/draft.md" in err_text(miss), err_text(miss)
        miss = await call("entry_read", ref="canon", path="technical/no-such-entry.md")
        assert is_err(miss) and "copies from" not in err_text(miss), err_text(miss)
        print("2. copy from canon: body exact, envelope defaults from the source, provenance pinned; "
              "a miss names the source that holds the path")

        # 3. chains: the one-sided pair, and three editions
        r = payload(await call("entry_write", seat="Ada", domain="technical/orientation", slug="syntax", body="",
                               op_id="a3", copy_from="Old:technical/orientation/syntax-v2.md"))
        assert r["provenance"] == [f"Old@{OLD_TIP}:technical/orientation/syntax-v2.md"], r
        assert held(new, ada, "technical/orientation/syntax.md")[0]["type"] == "ori"
        r = payload(await call("entry_write", seat="Ada", domain="technical", slug="clock", body="", op_id="a4",
                               copy_from="Old:technical/clock-v3.md"))
        assert r["provenance"] == [f"Old@{OLD_TIP}:technical/clock-v3.md"], r
        print("3. one hop, whatever the entry replaced at its source: that record stays there")

        # 4. the true author
        r = payload(await call("entry_write", seat="Ada", domain="technical", slug="criterion", body="", op_id="a5",
                               copy_from="Old:technical/criterion.md"))
        assert held(new, ada, "technical/criterion.md")[0]["origin_author"] == "Hesper"
        r = payload(await call("entry_write", seat="Ada", domain="technical", slug="draft", body="", op_id="a6",
                               copy_from="Old/Wren:technical/draft.md"))
        env, body = held(new, ada, "technical/draft.md")
        assert env["origin_author"] == "Wren" and body == "Wren's living draft.", env
        assert env["provenance"] == [f"Old/Wren@{WREN_TIP}:technical/draft.md"], env
        print("4. the true author: from the source's history for canon, the seat for a perspective")

        # 5. refusals, each with its fix
        async def refused(words, **args):
            base = dict(seat="Ada", domain="practice", slug="r", body="", op_id="r")
            res = await call("entry_write", **{**base, **args})
            assert is_err(res), (args, payload(res))
            for w in words:
                assert w in err_text(res), (w, err_text(res))
        await refused(["not both", "body=''"], copy_from="Old:argot/term.md", body="my own text")
        await refused(["'Nowhere'", "Gone, Old"], copy_from="Nowhere:argot/term.md")
        await refused(["this deployment", "origin_author"], copy_from="New:practice/seed.md")
        await refused(["holds no entry at technical/none.md"], copy_from="Old:technical/none.md")
        await refused(["retired at the source", "Old:technical/skill-v2.md", "copy that one"],
                      copy_from="Old:technical/skill.md")
        await refused(["retired at the source", "Old:technical/clock-v3.md"], copy_from="Old:technical/clock.md")
        await refused(["retired at the source", "no living edition"], copy_from="Old:practice/alone.md")
        await refused(["a message", "stays where"], copy_from="Old/Wren:messages/m1.md")
        await refused(["a vantage"], copy_from="Old/Wren:vantages/v1-vap.md")
        await refused(["no perspective named 'wren'", "it has 'Wren'", "exact"], copy_from="Old/wren:technical/draft.md")
        await refused(["no perspective named 'Nobody'"], copy_from="Old/Nobody:technical/draft.md")
        await refused(["'<Source>:<path>'"], copy_from="technical/skill-v2.md")
        await refused(["'<Source>:<path>'", "pins the commit"], copy_from=f"Old@{OLD_TIP}:technical/skill-v2.md")
        await refused(["Gone", "copy_sources"], copy_from="Gone:technical/skill-v2.md")
        assert "practice/r.md" not in new.list_paths(ada)
        denied = [x for x in new_audit.events(op="entry_write") if x.get("outcome") == "denied"]
        assert any((x.get("detail") or {}).get("reason") == "copy_from refused" for x in denied), denied[-2:]
        print("5. refusals: fourteen, each naming its fix; nothing written; each on the audit log")

        # 6. a proposal copies the same way
        payload(await call("canon_diff", seat="Ada"))
        payload(await call("canon_reconcile", seat="Ada", body="first pull; nothing to revise"))
        r = payload(await call("proposal_append_entry", seat="Ada", proposal_id="p1", domain="technical", slug="skill",
                               body="", op_id="p1-a", copy_from="Old:technical/skill-v2.md"))
        assert r["provenance"] == want, r
        r = payload(await call("proposal_append_entry", seat="Ada", proposal_id="p1", domain="technical",
                               slug="criterion", body="", op_id="p1-b", copy_from="Old:technical/criterion.md"))
        res = await call("proposal_append_entry", seat="Ada", proposal_id="p1", domain="technical", slug="crit2",
                         body="", op_id="p1-c", copy_from="Old:technical/criterion.md", origin_author="Ada")
        assert is_err(res) and "written by 'Hesper'" in err_text(res), err_text(res)
        res = await call("proposal_append_entry", seat="Ada", proposal_id="p1", domain="meta/log", slug="1", seq="1",
                         type="log", body="", op_id="p1-d", copy_from="Old:meta/log/1.md")
        assert is_err(res) and "account of THIS land" in err_text(res), err_text(res)
        payload(await call("proposal_append_entry", seat="Ada", proposal_id="p1", domain="meta/log", slug="1", seq="1",
                           type="log", title="::1", body="Two entries copied from Old.", op_id="p1-e"))
        pv = payload(await call("proposal_preview", proposal_id="p1"))
        assert pv["attributions"]["technical/criterion.md"] == {
            "authored": "Hesper", "proposed": "Ada", "copy_of": f"Old@{OLD_TIP}:technical/criterion.md"}, pv
        assert pv["attributions"]["technical/skill.md"]["copy_of"] == f"Old@{OLD_TIP}:technical/skill-v2.md", pv
        print("6. proposal: copies the same way; the preview shows each source; the log entry is never a copy")

        # 7. the land carries it into canon
        out = land(new, new_index, new_audit, "p1")
        assert out["landed"] and not out.get("warnings"), out
        env, body = held(new, CANON, "technical/skill.md")
        assert env["provenance"] == want and body == SKILL_BODY, env
        hits = payload(await call("entry_search", seat="Ada", query="living skill text", scope="canon"))
        assert "technical/skill.md" in str(hits), hits
        print("7. land: canon holds the copy with its provenance; search finds it")

        # 9. a retirement keeps the provenance
        payload(await call("entry_write", seat="Ada", domain="technical", slug="skill-next", op_id="a7",
                           body="Ada's new edition, written in New.", supersedes=["technical/skill.md"]))
        payload(await call("entry_write", seat="Ada", domain="technical", slug="skill", op_id="a8", body=SKILL_BODY,
                           status="superseded", superseded_by=["technical/skill-next.md"],
                           title="Skill, second edition: the order of work"))
        env, body = held(new, ada, "technical/skill.md")
        assert env["status"] == "superseded" and env["provenance"] == want, env
        payload(await call("entry_write", seat="Ada", domain="technical", slug="criterion", op_id="a8b",
                           body="The criterion, by Hesper.", status="superseded",
                           superseded_by=["technical/criterion-next.md"]))
        env, _ = held(new, ada, "technical/criterion.md")
        assert env["origin_author"] == "Hesper" and env["provenance"] == [f"Old@{OLD_TIP}:technical/criterion.md"], env
        payload(await call("entry_write", seat="Ada", domain="technical", slug="clock", op_id="a9", body="",
                           copy_from="Old:technical/clock-v3.md", status="superseded",
                           superseded_by=["technical/clock-next.md"]))
        env, _ = held(new, ada, "technical/clock.md")
        assert env["status"] == "superseded" and env["provenance"] == [f"Old@{OLD_TIP}:technical/clock-v3.md"], env
        res = await call("entry_write", seat="Ada", domain="technical", slug="clock", op_id="a10", body="",
                         copy_from="Old:argot/term.md")
        assert is_err(res) and "body never changes" in err_text(res), err_text(res)
        # an entry with both a copy source and an earlier edition of its own
        payload(await call("entry_write", seat="Ada", domain="technical", slug="b", op_id="a11", body="Ada's own b."))
        payload(await call("entry_write", seat="Ada", domain="technical", slug="b-v2", op_id="a12", body="",
                           copy_from="Old:argot/term.md", supersedes=["technical/b.md"]))
        r = payload(await call("entry_write", seat="Ada", domain="practice", slug="a-b", op_id="a13", body="",
                               copy_from="Old:practice/a,b.md"))
        assert r["provenance"] == [f"Old@{OLD_TIP}:practice/a%2Cb.md"], r
        assert read_provenance(r["provenance"])[0]["path"] == "practice/a,b.md"
        assert held(new, ada, "practice/a-b.md")[0]["provenance"] == r["provenance"]
        print("9. retirement keeps the provenance (body sent, or copy_from again); another text is refused")
        print("10. a comma in a source path is quoted; the list reads back whole")

    NEW_TIP, ADA_TIP = new.resolve_ref(CANON), new.resolve_ref(PERSP_PREFIX + "Ada")
    async with connect(third_server()) as c:
        async def call(tool, **args):
            return await c.call_tool(tool, args)
        # 8. a copy of a copy
        r = payload(await call("entry_write", seat="Bea", domain="technical", slug="skill", body="", op_id="b1",
                               copy_from="New:technical/skill.md"))
        # the origin first, with its name; then New, where the name changed
        assert r["provenance"] == [f"Old@{OLD_TIP}:technical/skill-v2.md", f"New@{NEW_TIP}:technical/skill.md"], r
        assert r["copy_of"] == f"New@{NEW_TIP}:technical/skill.md", r
        env, body = held(third, PERSP_PREFIX + "Bea", "technical/skill.md")
        assert body == SKILL_BODY and env["provenance"] == r["provenance"], env
        stores = {"Old": old, "New": new}

        def every_hop_holds(provenance, text):
            # each hop, its name filled in, read from its own repository at its pinned commit
            for hop in read_provenance(provenance):
                assert held(stores[hop["source"]], hop["commit"], hop["path"])[1] == text, hop
        every_hop_holds(env["provenance"], body)
        # Ada's new edition is her own text: its path starts with her, whatever it replaced there
        r = payload(await call("entry_write", seat="Bea", domain="technical", slug="skill-next", body="", op_id="b2",
                               copy_from="New/Ada:technical/skill-next.md"))
        assert r["provenance"] == [f"New/Ada@{ADA_TIP}:technical/skill-next.md"], r
        assert held(third, PERSP_PREFIX + "Bea", "technical/skill-next.md")[0]["origin_author"] == "Ada"
        # Ada's b-v2 was itself a copy from Old (and replaced an entry of her own, which is not listed)
        r = payload(await call("entry_write", seat="Bea", domain="technical", slug="b", body="", op_id="b3",
                               copy_from="New/Ada:technical/b-v2.md"))
        assert r["provenance"] == [f"Old@{OLD_TIP}:argot/term.md", f"New/Ada@{ADA_TIP}:technical/b-v2.md"], r
        every_hop_holds(r["provenance"], held(old, OLD_TIP, "argot/term.md")[1])
        # the text is Old's, seeded there by the practitioner: Ada, who copied it, is not named as its author
        assert held(third, PERSP_PREFIX + "Bea", "technical/b.md")[0]["origin_author"] == "practitioner"
        # the default is no name change: an empty domain and slug keep the source's path, and a hop
        # where the name did not change is the source alone
        r = payload(await call("entry_write", seat="Bea", domain="", slug="", body="", op_id="b4",
                               copy_from="New:technical/criterion.md"))
        assert r["path"] == "technical/criterion.md", r
        assert r["provenance"] == [f"Old@{OLD_TIP}:technical/criterion.md", f"New@{NEW_TIP}"], r
        assert r["copy_of"] == f"New@{NEW_TIP}:technical/criterion.md", r
        rows = read_provenance(r["provenance"])
        assert [x["named"] for x in rows] == [True, False] and rows[1]["path"] == "technical/criterion.md", rows
        every_hop_holds(r["provenance"], "The criterion, by Hesper.")
        assert held(third, PERSP_PREFIX + "Bea", "technical/criterion.md")[0]["origin_author"] == "Hesper"
        res = await call("entry_write", seat="Bea", domain="argot", slug="", body="", op_id="b5",
                         copy_from="New/Ada:argot/term.md")
        assert is_err(res) and "give both" in err_text(res), err_text(res)
        print("8. a copy of a copy: one hop added at the end; a name only where it changed; default: no name change")

    # the sources were only read
    assert old.resolve_ref(CANON) == OLD_TIP and old.resolve_ref(wren) == WREN_TIP
    assert new.resolve_ref(CANON) == NEW_TIP
    print("the sources are unchanged")


async def after_review():
    from stasima import admin
    async with connect(new_server()) as c:
        async def call(tool, **args):
            return await c.call_tool(tool, args)

        async def ok(tool, **args):
            res = await call(tool, **args)
            assert not is_err(res), err_text(res)
            return payload(res)

        async def no(words, tool="entry_write", **args):
            base = dict(seat="Cy", domain="practice", slug="n", body="", op_id="n") if tool == "entry_write" else {}
            res = await call(tool, **{**base, **args})
            assert is_err(res), (args, payload(res))
            for w in words:
                assert w in err_text(res), (w, err_text(res))
        cy = PERSP_PREFIX + "Cy"

        # 11. the body is the source's body exactly
        await ok("entry_write", seat="Cy", domain="practice", slug="indented", body="", op_id="c1",
                 copy_from="Old:practice/indented.md")
        raw = new.read_blob(cy, "practice/indented.md").decode("utf-8")
        assert raw.endswith("---\n\n    first line is code\n\nthen text\n"), raw[-60:]
        await no(["not valid UTF-8", "Nothing was written"], copy_from="Old:practice/latin.md")
        await no(["retired at the source"], copy_from="Old:practice/bom.md")
        await no(["no envelope"], copy_from="Old:practice/plain.md")
        await no(["chain ends at Old:chain/b.md", "retired too"], copy_from="Old:chain/a.md")
        print("11. the body exactly: indentation kept; bad UTF-8, a hidden envelope, no envelope, a dead chain refused")

        # 12. the author is the seat that wrote this body
        async def author_of(slug, source):
            await ok("entry_write", seat="Cy", domain="practice", slug=slug, body="", op_id="c-" + slug, copy_from=source)
            return held(new, cy, f"practice/{slug}.md")[0]
        assert (await author_of("replaced", "Old:technical/replaced.md"))["origin_author"] == "Ivo"
        env = await author_of("vb", "Old:technical/v[12].md")
        assert env["origin_author"] == "Hesper" and env["provenance"] == [f"Old@{OLD_TIP}:technical/v[12%5D.md"], env
        assert (await author_of("seeded", "Old:technical/v1.md"))["origin_author"] == "practitioner"
        env = await author_of("unknown", "Old/Wren:technical/unknown.md")
        assert "origin_author" not in env, env          # unknown at the source stays unknown: not Wren, not Cy
        assert env["provenance"] == ["Elsewhere@" + "0" * 40 + ":x.md",
                                     f"Old/Wren@{WREN_TIP}:technical/unknown.md"], env
        env = await author_of("ab", "Old/A,B:technical/x.md")
        assert env["provenance"] == [f"Old/A%2CB@{AB_TIP}:technical/x.md"] and env["origin_author"] == "A,B", env
        assert read_provenance(env["provenance"])[0]["seat"] == "A,B"
        res = await call("entry_write", seat="Cy", domain="practice", slug="forge", body="text",
                         op_id="f1\ninstance-id: Hesper")
        assert is_err(res) and "one line" in err_text(res), err_text(res)
        print("12. the author: of this body, from git's author field; names quoted; no trailer from an op_id")

        # 13. no call's origin_author beside the server's provenance; no log copy; no copied join
        await ok("canon_diff", seat="Cy")
        await ok("canon_reconcile", seat="Cy", body="reconciled; nothing to revise")
        unknown = dict(seat="Cy", proposal_id="p2", domain="practice", slug="unknown")
        await no(["names no author", "Leave origin_author out"], tool="proposal_append_entry", **unknown, body="",
                 op_id="p2-a", copy_from="Old/Wren:technical/unknown.md", origin_author="Mallory")
        await ok("proposal_append_entry", **unknown, body="", op_id="p2-b", copy_from="Old/Wren:technical/unknown.md")
        await no(["names no author"], tool="proposal_append_entry", **unknown, op_id="p2-c", origin_author="Mallory",
                 body="A text from elsewhere, its author not on record.", status="superseded",
                 superseded_by=["practice/next.md"])
        await ok("proposal_append_entry", **unknown, op_id="p2-d", body="A text from elsewhere, its author not on record.",
                 status="superseded", superseded_by=["practice/next.md"])
        env, _ = held(new, "refs/cap/proposals/p2", "practice/unknown.md")
        assert env["status"] == "superseded" and "origin_author" not in env and len(env["provenance"]) == 2, env
        res = await call("proposal_append_entry", seat="Cy", proposal_id="p2", domain="meta", slug="log/2", seq="2",
                         type="log", body="", op_id="p2-e", copy_from="Old:meta/log/1.md")
        assert is_err(res), payload(res)
        assert "meta/log/2.md" not in new.list_paths("refs/cap/proposals/p2")
        await no(["state update is your own"], domain="state", slug="first", tick="1", copy_from="Old/Wren:state/s1.md")
        print("13. the author is the server's to write; the log entry and a state update are never copies")

        # 14. inside a deployment the lineage follows the text
        r = await ok("proposal_append_entry", seat="Cy", proposal_id="p2", domain="technical", slug="replaced",
                     body="Second text, by Ivo.", op_id="p2-f")
        want = [f"Old@{OLD_TIP}:technical/replaced.md"]
        env, _ = held(new, "refs/cap/proposals/p2", "technical/replaced.md")
        assert r["provenance"] == want and env["provenance"] == want and env["origin_author"] == "Ivo", env
        await ok("canon_diff", seat="Dee")
        await ok("canon_reconcile", seat="Dee", body="reconciled; nothing to revise")
        dee = dict(seat="Dee", proposal_id="p3", domain="technical", slug="replaced", body="Second text, by Ivo.")
        await no(["written by 'Ivo'"], tool="proposal_append_entry", **dee, op_id="p3-a", origin_author="Cy")
        await ok("proposal_append_entry", **dee, op_id="p3-b", origin_author="Ivo")
        env, _ = held(new, "refs/cap/proposals/p3", "technical/replaced.md")
        assert env["provenance"] == want and env["origin_author"] == "Ivo", env
        # a body the deployment does not hold as a copy gets no lineage
        r = await ok("proposal_append_entry", seat="Dee", proposal_id="p3", domain="technical", slug="own",
                     body="Dee's own text.", op_id="p3-c")
        assert "provenance" not in r and "provenance" not in held(new, "refs/cap/proposals/p3", "technical/own.md")[0]
        # a proposal keeps the source's path by default too
        r = await ok("proposal_append_entry", seat="Dee", proposal_id="p3", domain="", slug="", body="", op_id="p3-d",
                     copy_from="Old:technical/v1.md")
        assert r["path"] == "technical/v1.md" and r["provenance"] == [f"Old@{OLD_TIP}:technical/v1.md"], r
        print("14. the lineage follows the text: the body sent again, by its copier or another seat, is still a copy")

        # 15. the practitioner's console preview shows the source
        cfg(f'seq_origin = 0\ncopy_sources = ["Old={old_gd.replace(os.sep, "/")}"]')
        pv = admin.main(["--config", cfgp, "preview", "p2"])
        assert pv["copies"]["technical/replaced.md"] == {
            "copy_of": f"Old@{OLD_TIP}:technical/replaced.md", "authored": "Ivo",
            "path": [f"Old@{OLD_TIP}:technical/replaced.md"]}, pv
        assert pv["copies"]["practice/unknown.md"] == {
            "copy_of": f"Old/Wren@{WREN_TIP}:technical/unknown.md", "authored": "",
            "path": ["Elsewhere@" + "0" * 40 + ":x.md", f"Old/Wren@{WREN_TIP}:technical/unknown.md"]}, pv
        print("15. the console preview lists each copy with its source and author")

        # 16. a replay reports what git holds and does not read the source again
        first = dict(seat="Cy", domain="practice", slug="moving", body="", op_id="m1",
                     copy_from="Old/Mover:technical/moving.md")
        r1 = await ok("entry_write", **first)
        old.commit(mover, {"technical/moving.md": e("Mover's text.", status="superseded", superseded_by=["technical/moved.md"]),
                           "technical/moved.md": e("Mover's next text.")}, "move", Identity("Mover"),
                   expected_parent=old.resolve_ref(mover), op_id="mover-2")
        r2 = await ok("entry_write", **first)             # the source has retired the entry since
        assert r2["replayed"] is True and r2["oid"] == r1["oid"] and r2["provenance"] == r1["provenance"], r2
        second = dict(seat="Cy", proposal_id="p4", domain="practice", slug="moved", body="", op_id="p4-a",
                      copy_from="Old/Mover:technical/moved.md")
        p1 = await ok("proposal_append_entry", **second)
        old.commit(mover, {"technical/other.md": e("Unrelated.")}, "more", Identity("Mover"),
                   expected_parent=old.resolve_ref(mover), op_id="mover-3")
        p2 = await ok("proposal_append_entry", **second)   # the source's tip has moved since
        assert p2["replayed"] is True and p2["oid"] == p1["oid"] and p2["provenance"] == p1["provenance"], p2
        assert held(new, "refs/cap/proposals/p4", "practice/moved.md")[0]["provenance"] == p1["provenance"]
        print("16. replay: the first write's provenance, with the source moved or the entry retired since")


anyio.run(main)
anyio.run(after_review)
print("\ncopy with lineage: ALL PASS")
