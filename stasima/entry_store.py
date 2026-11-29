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
from .local_capstore import Identity, PathNotFound, RefNotFound, StaleRef
from .map_index import index_entry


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


def _envelope_span(lines):
    """(first, end) line numbers of an entry's envelope in `lines`: the lines between them are its
    fields. None when the text has no envelope. The same cut `parse_entry` makes."""
    if not lines or lines[0].strip() != "---":
        return None
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    return None if end is None else (1, end)


def _field_line(lines, span, key):
    """The number of the envelope line that holds `key`, or None."""
    for i in range(span[0], span[1]):
        if ":" in lines[i] and lines[i].split(":", 1)[0].strip() == key:
            return i
    return None


def retire(text: str, successor: str) -> str:
    """The stored text of an entry, retired in favour of `successor`. Two envelope lines change and
    nothing else does: the `status` line reads `status: superseded`, and one line
    `superseded_by: [<successor>]` is added directly after `supersedes`, or after `references`
    when the entry has no `supersedes` (after `status` when it has neither). Every other envelope
    line stays as it is, the server's pins among them, and every byte after the envelope is the
    same. Retirement is the one change to a written envelope, and this is the whole of it.

    The result is read back before it is returned: it must read as superseded by exactly this
    path, with the same body and the same other fields. A text this cannot retire raises
    ValueError with the reason; nothing is guessed."""
    lines = text.split("\n")
    span = _envelope_span(lines)
    if span is None:
        raise ValueError("the entry has no envelope")
    at_status = _field_line(lines, span, "status")
    if at_status is None:
        raise ValueError("the entry's envelope has no status line")
    if _field_line(lines, span, "superseded_by") is not None:
        raise ValueError("the entry's envelope already holds a superseded_by line")
    after = _field_line(lines, span, "supersedes")
    if after is None:
        after = _field_line(lines, span, "references")
    if after is None:
        after = at_status
    out = list(lines)
    out[at_status] = "status: superseded"
    out.insert(after + 1, f"superseded_by: [{successor}]")
    retired = "\n".join(out)
    was_env, was_body = parse_text(text)
    now_env, now_body = parse_text(retired)
    same = {k: v for k, v in now_env.items() if k not in ("status", "superseded_by")}
    if (now_body != was_body or exact_body(retired) != exact_body(text)
            or now_env.get("status") != "superseded" or now_env.get("superseded_by") != [successor]
            or same != {k: v for k, v in was_env.items() if k not in ("status", "superseded_by")}):
        raise ValueError("the retired text does not read back as the same entry, superseded by one path")
    return retired


def is_retirement(before: str, after: str) -> bool:
    """True when `after` is `before` retired and nothing more: the one change a land may make at a
    path canon holds. The successor is read from `after` and the retirement is made again from
    `before`; the two texts must be the same, byte for byte."""
    by = parse_text(after)[0].get("superseded_by")
    if not isinstance(by, list) or len(by) != 1:
        return False
    try:
        return retire(before, by[0]) == after
    except ValueError:
        return False


class EntryStore:
    """The storage side of a write, and the reads that guard one: the git store, the map index and
    the audit log behind one object. The stacks hold the rules and ask here for storage; nothing
    here decides whether an act is allowed.

    `session` returns the transport-session label of the call in progress, or None. It is the
    stacks' to know (the desk sets it); the audit row carries it for forensics, never as identity."""

    def __init__(self, store, index=None, embedder=None, audit=None, *, session=None):
        self.store = store
        self.index_db = index
        self.embedder = embedder
        self.audit = audit
        self.has_map = index is not None and embedder is not None
        self._session = session or (lambda: None)

    # ---- reads that a guard keys to one commit ----
    def blob_at(self, tip, path):
        """The stored bytes at `path` in commit `tip`'s tree, or None — the tip-keyed read the
        guards use."""
        if tip is None:
            return None
        try:
            return self.store.read_blob_at(tip, path)
        except (PathNotFound, RefNotFound):
            return None

    def exists(self, ref, path) -> bool:
        try:
            self.store.read_blob(ref, path)
            return True
        except (PathNotFound, RefNotFound):
            return False

    def ticks_at(self, tip):
        """The state labels a perspective's entries carry in the `tick` field at commit `tip`, as
        (tick, path) pairs in the order the entries were first written, oldest first. A reconcile
        report never carries one. Read from git at that commit and not from the map, so a guard
        that asks holds on the same commit its write is checked against. A label declared in prose
        only is not here: the field is all the server reads."""
        if tip is None:
            return []
        out = []
        for path in self.store.added_paths(tip, "state/"):
            if path.startswith("state/reconciled-") or not path.endswith(".md"):
                continue
            blob = self.blob_at(tip, path)
            if blob is None:
                continue
            tick = str(parse(blob)[0].get("tick") or "").lower().lstrip(":")
            if tick:
                out.append((tick, path))
        return out

    # ---- the audit log ----
    def log(self, actor, op, **kw):
        if self.audit is not None:
            tag = self._session()
            if tag:
                # session-labelled audit (the http transport): every row names the transport
                # session it came from — forensics, not identity
                d = dict(kw.get("detail") or {})
                d.setdefault("session", tag)
                kw["detail"] = d
            self.audit.append(actor, op, **kw)

    def last_event(self, actor, op):
        """The actor's most recent audit row for `op`, or None. It is how the server remembers an
        act that wrote nothing, such as a warning it gave. One row, served by the index."""
        if self.audit is None:
            return None
        return self.audit.latest(actor=actor, op=op)

    def canon_cursor(self, actor):
        """The canon oid the seat last pulled — a server-tracked audit fact, not a self-claim.
        Index-served tail lookup: one row, not the seat's whole canon_pull history (this runs on
        every write via `pin`, and once per seat in seat_list)."""
        if self.audit is None:
            return None
        ev = self.audit.latest(actor=actor, op="canon_pull")
        return ev["result_oid"] if ev else None

    def reconciled_cursor(self, actor):
        """The canon oid the seat last RECONCILED with (its reconcile_report row) — the diff base:
        what the seat has taken up, as opposed to what it has merely been shown."""
        if self.audit is None:
            return None
        ev = self.audit.latest(actor=actor, op="reconcile_report")
        return (ev.get("detail") or {}).get("canon_cursor") if ev else None

    # ---- the map index ----
    def index(self, ref, path, is_canon, author, oid, envelope, body):
        if self.has_map:
            index_entry(self.index_db, self.embedder, ref=ref, path=path, is_canon=is_canon,
                        authoring_instance=author, content_oid=oid, envelope=envelope, body=body)

    # ---- the commit ----
    def pin(self, envelope, seat, tip):
        """The mechanical two-clock pin, stamped on EVERY write: the author's canon cursor
        (`canon_state`, server-sourced — the shared primitive VAP introduced) and the target ref's
        commit position (`instance_depth`, parent-count+1 — monotonic per ref, survives a reindex
        because it rides the envelope). Deliberately NOT the declared personal label: the clock
        sweep proved the seq is a declared, social fact the server must never pretend to derive.
        `tip` is the CAS attempt's expected_parent — pin and precondition share one oid, so a retry
        re-pins. A parentless first commit is depth 1 (no fallback: a fresh perspective is BORN at 1;
        a proposal branch is created from canon before its first commit, so its tip already exists).
        Both faces of an atomic fold share one commit, hence one depth."""
        envelope.setdefault("canon_state", self.canon_cursor(seat) or "")
        envelope["instance_depth"] = (self.store.commit_count(tip) + 1) if tip else 1
        return envelope

    def commit(self, ref, path, build, author, op_id):
        """One commit on `ref` under compare-and-swap, tried twice. `build(tip)` returns
        {path: content-str}, composed FRESH per attempt so all per-tip work — the mechanical pins,
        the immutability guard, the fold's reuse guard — is keyed to the very oid passed as
        expected_parent. A StaleRef retry therefore re-runs guards and re-pins against the new tip;
        nothing stamped or checked against a superseded tip can survive into the commit. A
        multi-file build is the atomic-fold carrier: entry and vantage land together or not at all."""
        for attempt in range(2):
            tip = self.store.resolve_ref(ref)
            changes = {p: (None if c is None else c.encode()) for p, c in build(tip).items()}   # None removes a path
            try:
                return self.store.commit(ref, changes, f"KIP {path}",
                                         Identity(author), expected_parent=tip, op_id=op_id)
            except StaleRef:
                if attempt == 1:
                    raise

    def write(self, ref, path, build, author, op_id, *, index=True):
        """Commit entries, then index them: the one place a write reaches git and then the map, in
        that order. `build(tip)` returns the entries to write as (path, envelope, body) triples,
        composed fresh for each attempt, as `commit` requires. The files that hold them are made
        here, so a caller never handles the stored form.

        A replayed op wrote nothing, so nothing is indexed: its rows already exist. `index=False`
        is for a ref the map does not hold (a proposal). The audit row is the caller's and is
        written after this returns: git first, then the map, then the audit log.

        A triple whose envelope is None removes its path in the same commit. Only a proposal uses
        it, to move its narrative to a new number; a perspective never removes.

        An item with a fourth part carries the stored text itself, to be written as it is: a
        retirement (`retire`), whose file must keep every byte but two envelope lines. Its
        envelope and body are what that text reads as, for the index."""
        made = []

        def as_files(tip):
            made[:] = build(tip)
            out = {}
            for item in made:
                p, envelope, body = item[:3]
                if envelope is None:
                    out[p] = None
                elif len(item) > 3:
                    out[p] = item[3]
                else:
                    out.update(files(p, envelope, body))
            return out

        r = self.commit(ref, path, as_files, author, op_id)
        if index and not r.replayed:
            for item in made:
                p, envelope, body = item[:3]
                if envelope is not None:
                    self.index(ref, p, False, author, r.oid, envelope, body)
        return r
