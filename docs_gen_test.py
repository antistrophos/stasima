# SPDX-License-Identifier: Apache-2.0
"""
The tool-reference generator stays alive: docs/tools.md is DERIVED from the live registry (the
drift-killer for the doc-rot class the 0.1.3 review caught), so the generator itself must not rot.
Generates into a temp file and asserts the wire contract made it through.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs"))
import gen_tools  # noqa: E402

out = os.path.join(tempfile.mkdtemp(prefix="stasima-docgen-"), "tools.md")
n = gen_tools.generate(out)
assert n >= gen_tools.MIN_EXPECTED, f"tool count regressed: {n}"

text = open(out, encoding="utf-8").read()
# every registered tool renders as a heading; the fixed floor keeps a silent dropout loud
assert text.count("### `") == n, "every tool must render exactly once"
# the contracts this release added must ride the generated page (they live in docstrings/schemas)
for must in ("vantage", "resolve", "include_superseded", "detail", "with_vantages",
             "supersedes", "### `proposal_stage` — relay", "### `vantage_list` — replica", "context loss",
             "| tool | class | what it does |"):
    assert must in text, f"generated reference is missing {must!r}"
# a description is the same text on every interpreter. Python 3.12 keeps a docstring's indentation
# and 3.13 strips it at compile time, so the desk cleans each one; a description that cleaning would
# still change was not cleaned, and the page below would then differ between interpreters.
import inspect  # noqa: E402
import anyio  # noqa: E402
for name, desc, _schema, _cls in anyio.run(gen_tools._collect):
    assert desc == inspect.cleandoc(desc), f"{name}: the description is not cleaned of its docstring's indentation"
# the committed page IS the generator's output. A tool, a parameter, a docstring or the version
# that changes without a regenerated page fails here, and the message names the fix.
committed = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "tools.md"),
                 encoding="utf-8").read()
assert committed == text, ("docs/tools.md is not what the generator writes from this code: "
                           "run `python docs/gen_tools.py` and commit the page")
print(f"OK -- tool reference generates: {n} tools, contracts present, and the committed page equals it.")
