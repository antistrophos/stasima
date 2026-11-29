# SPDX-License-Identifier: Apache-2.0
"""
Layering — the lines between the server's layers, held as a test.

  1. Only `stasima/entries.py` (the serialization) and `stasima/entry_store.py` (the entry store)
     call `parse_entry` or `compose_entry`. Every other server module asks the entry store for an
     entry and is given (envelope, body). So the form an entry is stored in can change in one place.
  2. The entry store's own reads and writes agree with the serialization they wrap.

`cap_server.py` imports the two names so that tests can reach them through it; an import is not a
call, and this test reads calls.
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from stasima import entry_store
from stasima.entries import compose_entry, parse_entry

ALLOWED = {"entries.py", "entry_store.py"}
CALL = re.compile(r"\b(parse_entry|compose_entry)\s*\(")

found = []
for path in sorted(glob.glob(os.path.join(HERE, "stasima", "*.py"))):
    name = os.path.basename(path)
    if name in ALLOWED:
        continue
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            code = line.split("#", 1)[0]
            if CALL.search(code):
                found.append(f"{name}:{n}: {line.strip()[:100]}")
assert not found, ("a server module calls the entry serialization directly; ask stasima/entry_store.py "
                   "for the entry instead:\n  " + "\n  ".join(found))
print("1. only entries.py and entry_store.py call the serialization")


class _Store:
    """The two reads the entry store makes of the git store, over a dict."""
    def __init__(self, held):
        self.held = held

    def read_blob(self, ref, path):
        return self.held[(ref, path)]

    def read_blob_at(self, commit, path):
        return self.held[(commit, path)]


env = {"type": "kno", "title": "[draft] A rule [v2]", "status": "active", "tags": ["a", "b"]}
body = "    an indented first line\n\nthen text"
files = entry_store.files("practice/x.md", env, body)
assert list(files) == ["practice/x.md"] and files["practice/x.md"] == compose_entry(env, body), files
assert entry_store.compose(env, body) == files["practice/x.md"]
raw = files["practice/x.md"].encode("utf-8")
store = _Store({("refs/heads/main", "practice/x.md"): raw, ("abc123", "practice/x.md"): raw})
want = parse_entry(raw.decode("utf-8"))
assert entry_store.read(store, "refs/heads/main", "practice/x.md") == want
assert entry_store.read_at(store, "abc123", "practice/x.md") == want
assert entry_store.parse(raw) == want and entry_store.parse_text(raw.decode("utf-8")) == want
assert entry_store.read_text(store, "refs/heads/main", "practice/x.md") == raw.decode("utf-8")
# one bad byte does not make an entry unreadable through the tolerant reads; the strict read refuses it
bad = raw.replace(b"then", b"th\xffn")
store.held[("refs/heads/main", "practice/bad.md")] = bad
assert entry_store.read(store, "refs/heads/main", "practice/bad.md")[0]["title"] == env["title"]
try:
    entry_store.read_text(store, "refs/heads/main", "practice/bad.md")
except UnicodeDecodeError:
    pass
else:
    raise AssertionError("the strict read accepted a byte that is not UTF-8")
print("2. the entry store's reads and writes agree with the serialization")
print("OK -- layering: one module knows an entry's stored form.")
