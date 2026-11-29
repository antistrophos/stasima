# SPDX-License-Identifier: Apache-2.0
"""
The entry store — an entry as the server reads it and writes it, over the git store.

This is the one module that knows how an entry is held in git. Today an entry is one file: an
envelope and a body, in the serialization `entries.py` defines. Every other module asks here for an
entry and is given the pair (envelope, body); and it hands a pair here to get the files a commit
should hold. So the stored form can change in this one place.

The layer below is the git store (`local_capstore`): refs, blobs, commits. It knows nothing of
entries. The layer above is the stacks: the rules, which should know nothing of files.
`layering_test.py` holds the line: no other server module calls the serialization directly.
"""
from .entries import compose_entry, parse_entry


def parse_text(text: str):
    """(envelope, body) of an entry already in hand as text."""
    return parse_entry(text)


def parse(raw: bytes):
    """(envelope, body) of an entry's stored bytes. A byte that is not UTF-8 is read as a
    replacement mark and never refused: one bad byte must not make an entry unreadable."""
    return parse_entry(raw.decode("utf-8", "replace"))


def read(store, ref: str, path: str):
    """(envelope, body) of the entry at `path` on `ref`. A miss raises what the store raises
    (PathNotFound, RefNotFound): the caller decides what a miss means."""
    return parse(store.read_blob(ref, path))


def read_at(store, commit: str, path: str):
    """(envelope, body) of the entry at `path` in one commit."""
    return parse(store.read_blob_at(commit, path))


def read_text(store, ref: str, path: str) -> str:
    """The entry at `path` on `ref` as one text, envelope and body: what `entry_read` returns to a
    seat as `text`. Strict: a stored entry that is not UTF-8 is an error here, not a silent repair."""
    return store.read_blob(ref, path).decode()


def compose(envelope: dict, body: str) -> str:
    """The stored form of one entry, as text."""
    return compose_entry(envelope, body)


def files(path: str, envelope: dict, body: str) -> dict:
    """The files that hold one entry, for a commit: {path in the tree: content}. One file today."""
    return {path: compose_entry(envelope, body)}


def source_text(raw: bytes, *, strict: bool) -> str:
    """A source file as text. A byte-order mark is not part of the entry: with it the first line is
    not `---`, the envelope reads as empty, and every rule that rests on the envelope is skipped."""
    text = raw.decode("utf-8") if strict else raw.decode("utf-8", "replace")
    return text[1:] if text.startswith("﻿") else text


def exact_body(text: str) -> str:
    """The body as the file holds it, without the frame `compose_entry` adds (the blank line after the
    envelope, the trailing whitespace). `parse_entry` strips more: the first line's indentation,
    which is content — an indented first line is a code block."""
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is not None:
            text = "\n".join(lines[end + 1:])
    return text.lstrip("\r\n").rstrip()
