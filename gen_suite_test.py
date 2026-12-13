# SPDX-License-Identifier: Apache-2.0
"""
The skill generator (skills/gen_suite.py) packages a suite's folder from landed canon. Nothing ran
it under test before 0.3.6, and the folder it writes is what every client installs. This test
builds a small canon that holds the Evros layout and checks what the generator makes of it: the
frontmatter (the description as a quoted YAML value), the living edition followed through
supersession, the body cut at the first heading, a source with no heading packaged whole, the
header comment, line endings, a preview from another ref, and the refusals.
"""
import os
import subprocess as sp
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "skills", "gen_suite.py")
sys.path.insert(0, HERE)
from stasima.entries import compose_entry   # noqa: E402

DESCRIPTION = 'Use when: the "quoted" tools \\ are available. Covers the order of work: arrive, then act.'
FILES = ["reconcile", "author", "message", "propose", "relay", "recover"]   # glossary is written apart: it has no heading

work = tempfile.mkdtemp(prefix="stasima-gensuite-")
repo = os.path.join(work, "canon")
GIT = ["git", "-C", repo, "-c", "user.name=test", "-c", "user.email=test@stasima.local",
       "-c", "core.autocrlf=false"]


def put(path, envelope, body):
    full = os.path.join(repo, *path.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(compose_entry({"type": "kno", "title": path, **envelope}, body))


def commit(message):
    sp.run(GIT + ["add", "-A"], check=True)
    sp.run(GIT + ["commit", "-q", "-m", message], check=True)


def generate(*args):
    """Run the generator as an operator does. Returns (exit code, stdout + stderr)."""
    r = sp.run([sys.executable, GEN, *args], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def manifest(description):
    return ("The manifest.\n\n## Skill description\n\nA paragraph for canon's readers, which the generator leaves out.\n\n"
            + description + "\n\n## Components\n\nEight files.\n")


sp.run(["git", "init", "-q", "-b", "main", repo], check=True)
put("meta/suites/evros.md", {"status": "active"}, manifest(DESCRIPTION))
# the skill's first edition is superseded: the generator must package the living one
put("technical/suites/evros/skill.md",
    {"status": "superseded", "superseded_by": ["technical/suites/evros/skill-v2.md"]},
    "# The first edition\n\nRETIRED TEXT.\n")
put("technical/suites/evros/skill-v2.md", {"status": "active"},
    "A preamble for canon's readers.\n\n# Stasima: how to work here\n\nThe living body.\n")
for slug in FILES:
    put(f"technical/suites/evros/{slug}.md", {"status": "active"},
        f"A preamble for canon's readers.\n\n# The {slug} file\n\nText of {slug}.\n")
put("technical/suites/evros/glossary.md", {"status": "active"},
    "| term | meaning |\n|---|---|\n| seat | a reserved name |\n")
commit("a canon that holds the Evros layout")

out = os.path.join(work, "out")
code, said = generate("evros", repo, out)
assert code == 0, said
assert sorted(os.listdir(out)) == sorted(["SKILL.md", "glossary.md"] + [f"{s}.md" for s in FILES]), os.listdir(out)
print(f"folder              OK (SKILL.md and {len(FILES) + 1} files)")

raw = open(os.path.join(out, "SKILL.md"), "rb").read()
assert b"\r" not in raw, "the folder is written with LF line endings on every platform"
skill = raw.decode("utf-8")
head, _, rest = skill.partition("\n---\n")
lines = head.split("\n")
assert lines[0] == "---" and lines[1] == "name: evros", lines[:2]
assert len(lines) == 3 and lines[2].startswith("description: "), lines
value = lines[2][len("description: "):]
# a quoted value: a strict YAML reader refuses a plain one that holds a colon followed by a space
assert value.startswith('"') and value.endswith('"') and len(value) > 2, value
assert value == '"Use when: the \\"quoted\\" tools \\\\ are available. Covers the order of work: arrive, then act."', value
inner, unquoted, i = value[1:-1], [], 0
while i < len(inner):                                   # read the two escapes back: \" and \\
    if inner[i] == "\\":
        assert inner[i + 1] in '"\\', f"an escape the generator does not write: {inner[i:i + 2]!r}"
        unquoted.append(inner[i + 1])
        i += 2
    else:
        assert inner[i] != '"', "a bare quote would end the value early"
        unquoted.append(inner[i])
        i += 1
assert "".join(unquoted) == DESCRIPTION, "".join(unquoted)
try:
    import yaml                                         # not a dependency: checked where it is installed
    assert yaml.safe_load(head.split("\n", 1)[1]) == {"name": "evros", "description": DESCRIPTION}
    strict = "a strict YAML reader agrees"
except ImportError:
    strict = "PyYAML is not installed here, so no strict reader was run"
print(f"description         OK (quoted, and it reads back to the manifest's paragraph; {strict})")

# the header comment names the home path and the living edition; the body starts at the first heading
assert rest.startswith("\n<!-- Encoding of canon technical/suites/evros/skill.md — living edition "
                       "technical/suites/evros/skill-v2.md (Evros suite, manifest meta/suites/evros.md). "
                       "Canon governs; this file is regenerated when canon changes. -->\n\n"
                       "# Stasima: how to work here\n\nThe living body.\n"), rest[:300]
assert "RETIRED TEXT" not in skill and "preamble" not in skill and "PREVIEW" not in skill
print("skill body          OK (the living edition, from its first heading; the header names both paths)")

for slug in FILES:
    raw = open(os.path.join(out, f"{slug}.md"), "rb").read()
    assert b"\r" not in raw
    text = raw.decode("utf-8")
    assert text == (f"<!-- Encoding of canon technical/suites/evros/{slug}.md (Evros suite, manifest "
                    f"meta/suites/evros.md). Canon governs; this file is regenerated when canon changes. -->\n\n"
                    f"# The {slug} file\n\nText of {slug}.\n"), text
glossary = open(os.path.join(out, "glossary.md"), encoding="utf-8").read()
assert glossary.endswith("-->\n\n| term | meaning |\n|---|---|\n| seat | a reserved name |\n"), glossary
print("reference files     OK (each from its first heading; a source with no heading is packaged whole)")

# the same canon gives the same bytes: a client's check of the folder must not move between runs
first = {n: open(os.path.join(out, n), "rb").read() for n in os.listdir(out)}
out2 = os.path.join(work, "out2")
assert generate("evros", repo, out2)[0] == 0
assert first == {n: open(os.path.join(out2, n), "rb").read() for n in os.listdir(out2)}
print("deterministic       OK (two runs, the same bytes)")

# --ref previews what a branch or a staged proposal would give, and the files say so
sp.run(GIT + ["switch", "-q", "-c", "draft"], check=True)
put("technical/suites/evros/skill-v2.md", {"status": "active"},
    "# Stasima: how to work here\n\nA body that has not landed.\n")
commit("a draft")
out3 = os.path.join(work, "out3")
code, said = generate("evros", repo, out3, "--ref", "refs/heads/draft")
assert code == 0, said
preview = open(os.path.join(out3, "SKILL.md"), encoding="utf-8").read()
assert "PREVIEW from refs/heads/draft, not yet landed." in preview and "A body that has not landed." in preview
assert generate("evros", repo, os.path.join(work, "out4"))[0] == 0
landed = open(os.path.join(work, "out4", "SKILL.md"), encoding="utf-8").read()
assert "The living body." in landed and "PREVIEW" not in landed, "without --ref the generator reads landed canon"
print("preview             OK (--ref reads the branch and marks every file; the default reads landed canon)")

# refusals: each ends the run with a message and writes no partial frontmatter
code, said = generate("nosuchriver", repo, os.path.join(work, "out5"))
assert code != 0 and "usage: gen_suite.py" in said, said
put("meta/suites/evros.md", {"status": "active"}, manifest("x" * 1025))
commit("a description past the platform limit")
code, said = generate("evros", repo, os.path.join(work, "out6"), "--ref", "refs/heads/draft")
assert code != 0 and "1025 chars; the platform limit is 1024" in said, said
assert not os.path.exists(os.path.join(work, "out6", "SKILL.md"))
put("meta/suites/evros.md", {"status": "active"}, "The manifest, with no description section.\n")
commit("no description section")
code, said = generate("evros", repo, os.path.join(work, "out7"), "--ref", "refs/heads/draft")
assert code != 0 and "no '## Skill description' section" in said, said
print("refusals            OK (an unknown river, a description over 1024 characters, a manifest with no description)")

print("\nOK -- skill generator: frontmatter, living editions, bodies, line endings, preview, refusals.")
