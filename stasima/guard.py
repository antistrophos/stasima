# SPDX-License-Identifier: Apache-2.0
"""
The code guard: one call for each code, and a limit on wrong codes at the relay.

The airlock decides whether a code may stage or land. The guard stands in front of it on the two
relay calls (`proposal_stage`, `proposal_land`) and holds two rules the practitioner set
(2026-11-30):

  1. A code is good for one call. The server remembers every code that arrives for `window_s`
     seconds (longer than a code's life), and refuses the same code inside that time, whatever the
     first call did. After the window the value is forgotten: the same six digits later are a new
     code.
  2. Wrong codes are limited by canon's clock, not by time. A fail is a row where the server
     checked the code and the code was wrong; nothing else is a fail. `seat_limit` fails from one
     seat, or `canon_limit` fails from all callers, close the relay at this canon clock. A land
     moves the clock and opens it; so does the console (`admin guard --clear`). Until then no code
     is checked, so a caller that guesses learns nothing more.

Each call leaves one row: the call side (when, which call, the caller, the canon and its clock, the
code) and three marks the server sets in turn.

    is_code   six digits arrived (0: something else did, and nothing was checked)
    valid     the code was right (0: a fail). NULL means the code was NEVER CHECKED.
    done      the action answered and succeeded. NULL means the server gave no answer.

The mark `valid` is written in the same transaction that checks the code, before the server
answers or acts. So a row never holds a code that was checked and not marked, and a caller who
drops the call after the check cannot hide a wrong guess.

This is an operational table, apart from the audit log and from git. It holds no names and no
codes: the caller, the canon and the clock are keyed labels (the default key gives the same label
on every server; a key of your own hides the names from a reader who lacks it), and the code is a
value keyed with the airlock's own secret, erased when its window has passed. The table is the
SERVER'S view: a row with every mark set means the server answered, not that the caller heard it.
"""
from __future__ import annotations

import hashlib
import hmac
import sqlite3
import threading
import time
from datetime import datetime, timezone

from .airlock import DIGITS, STEP, verify_code
from .authz import Denied
from .audit_log import _wal

DEFAULT_LABEL_KEY = "stasima-guard-labels-v1"
CODE_LIFE_S = 3 * STEP        # a code is accepted in its own window and in one on each side
KEEP_ROWS = 5000              # the table holds the last so many calls


class CodeRefused(Denied):
    """The guard refused a relay call. It is a `Denied`, so the seat reads the sentence as written,
    with no class name before it: what was checked, what counts, and the fix."""


class CodeGuard:
    def __init__(self, db_path: str = ":memory:", *, secret, epoch, canon: str = "",
                 seat_limit: int = 5, canon_limit: int = 25, window_s: int = 120,
                 label_key: str = "", clock=time.time, audit=None):
        """`secret()` returns the airlock's TOTP secret (it raises when none is provisioned);
        `epoch()` returns canon's tip commit, which is the canon and its clock in one value;
        `canon` is the canon's name. The clock is the airlock's, so a test moves both together."""
        if window_s < CODE_LIFE_S:
            raise ValueError(f"window_s must be at least {CODE_LIFE_S}: a code lives that long, and "
                             f"a shorter memory would let one code be sent twice")
        if not (1 <= seat_limit <= canon_limit):
            raise ValueError("the limits must satisfy 1 <= seat_limit <= canon_limit")
        self._secret = secret
        self._epoch = epoch
        self.canon = canon
        self.seat_limit = int(seat_limit)
        self.canon_limit = int(canon_limit)
        self.window_s = int(window_s)
        self._label_key = (label_key or DEFAULT_LABEL_KEY).encode()
        self.clock = clock
        self.audit = audit
        # one connection for the process, as the audit log holds one (see SqliteAuditLog)
        self.conn = sqlite3.connect(db_path, check_same_thread=False, cached_statements=0)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        _wal(self.conn, db_path)
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS code_guard (
                 id INTEGER PRIMARY KEY, received REAL NOT NULL, op TEXT NOT NULL,
                 seat TEXT, canon TEXT NOT NULL, epoch TEXT NOT NULL, code TEXT,
                 is_code INTEGER NOT NULL, valid INTEGER, done INTEGER,
                 refused TEXT, cleared INTEGER NOT NULL DEFAULT 0)""")
        self.conn.execute("CREATE INDEX IF NOT EXISTS ix_cg_fails ON code_guard(canon, epoch, valid, cleared)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS ix_cg_code ON code_guard(code)")
        self.conn.commit()

    # ---------------------------------------------------------------- labels
    def _label(self, kind: str, value: str) -> str:
        # one name gives one label; the kind is inside the keyed text, so a seat and a canon of the
        # same name never share a label
        return hmac.new(self._label_key, f"{kind}\0{value}".encode(), hashlib.sha256).hexdigest()[:24]

    def _code_value(self, secret: str, text: str) -> str:
        # keyed with the airlock's secret: whoever can turn this back into a code already holds the
        # secret that makes every code. Never the label key, never a default.
        return hmac.new(secret.encode(), b"code-guard\0" + text.encode(), hashlib.sha256).hexdigest()

    def _where(self):
        return self._label("canon", self.canon), self._label("epoch", self._epoch() or "")

    # ---------------------------------------------------------------- counts
    def _fails(self, canon, epoch, seat=None) -> int:
        sql = "SELECT COUNT(*) c FROM code_guard WHERE canon=? AND epoch=? AND valid=0 AND cleared=0"
        args = [canon, epoch]
        if seat is not None:
            sql += " AND seat=?"
            args.append(seat)
        return self.conn.execute(sql, args).fetchone()["c"]

    def closed(self) -> bool:
        """True when the relay is closed for every caller at canon's current clock."""
        canon, epoch = self._where()
        with self._lock:
            return self._fails(canon, epoch) >= self.canon_limit

    # ---------------------------------------------------------------- the call side
    def receive(self, op: str, code, obj: str = "", seat: str | None = None) -> int:
        """A relay call arrived with `code`. Writes its row, and returns the row's id when the code
        is right. Refuses, in this order: something that is not six digits; a code seen inside the
        window; a closed relay; a wrong code. Only the last is a fail. `seat` is the caller the
        SERVER resolved (a bound process's seat), or None: a name the call only claims is never
        given here, so no caller can run up another seat's count."""
        secret = self._secret()                      # not provisioned: the airlock's own error, no row
        now = self.clock()
        text = str(code).strip()                     # as the verifier reads it
        is_code = len(text) == DIGITS and text.isascii() and text.isdigit()
        canon, epoch = self._where()
        who = self._label("seat", seat) if seat else None
        value = self._code_value(secret, text) if is_code else None
        refused = said = None
        valid = None
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                self._forget(now, canon, epoch)
                n_canon = self._fails(canon, epoch)
                n_seat = self._fails(canon, epoch, who) if who else 0
                if not is_code:
                    refused = "not-a-code"
                    said = ("A code is six digits, and this call did not carry one. Nothing was checked, and "
                            "it does not count against the relay. Tell the practitioner: a new attempt needs "
                            "a new code from them.")
                    value = None
                else:
                    seen = self.conn.execute(
                        "SELECT received FROM code_guard WHERE code=? AND received>? ORDER BY id DESC LIMIT 1",
                        (value, now - self.window_s)).fetchone()
                    if seen is not None:
                        refused = "seen"
                        said = (f"This code reached the server {max(0, int(now - seen['received']))} s ago, and a "
                                f"code is good for one call. It was not checked again, and it does not count "
                                f"against the relay. Never send a code twice: read the proposal's state "
                                f"(proposal_list) to learn what the first call did, then tell the practitioner. "
                                f"A new attempt needs a new code from them.")
                        value = None             # the first row remembers it; this one adds no time
                    elif n_canon >= self.canon_limit:
                        refused = "canon-closed"
                        said = (f"The relay is closed at this canon clock: {n_canon} wrong codes were received, "
                                f"and the limit is {self.canon_limit}. This code was not checked. Only the "
                                f"practitioner opens it, at the console: a land there, or "
                                f"`stasima-admin guard --clear`. Tell them. proposal_unstage needs no code and "
                                f"still works.")
                    elif who and n_seat >= self.seat_limit:
                        refused = "seat-closed"
                        said = (f"The relay is closed for this seat at this canon clock: it sent {n_seat} wrong "
                                f"codes, and the limit is {self.seat_limit}. This code was not checked. Only "
                                f"the practitioner opens it, at the console: a land there, or "
                                f"`stasima-admin guard --clear`. Tell them. proposal_unstage needs no code and "
                                f"still works.")
                    else:
                        valid = verify_code(secret, text, now) is not None
                cur = self.conn.execute(
                    "INSERT INTO code_guard (received, op, seat, canon, epoch, code, is_code, valid, refused) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (now, op, who, canon, epoch, value, int(is_code),
                     None if valid is None else int(valid), refused))
                row = cur.lastrowid
                self.conn.commit()               # the mark is on disk before anything is answered or done
            except BaseException:
                self.conn.rollback()
                raise
        if refused is not None:
            raise CodeRefused(said)
        if valid:
            return row
        n_canon += 1
        n_seat += 1 if who else 0
        self._say(op, obj, n_canon, n_seat if who else None)
        mine = f" ({n_seat} of {self.seat_limit} for this seat)" if who else ""
        raise CodeRefused(
            f"The code is wrong or expired. It is wrong code {n_canon} of {self.canon_limit} at this canon "
            f"clock{mine}; at the limit the relay closes until canon lands or the practitioner clears it at "
            f"the console. Never send it again, and never guess: tell the practitioner. A new attempt needs "
            f"a new code from them.")

    def finish(self, row: int, done: bool) -> None:
        """The action answered: it succeeded (`done`) or it was refused or failed. A valid code whose
        action did not succeed is neither a fail nor a usage."""
        with self._lock:
            self.conn.execute("UPDATE code_guard SET done=? WHERE id=?", (int(bool(done)), row))
            self.conn.commit()

    def _forget(self, now, canon, epoch) -> None:
        # inside the caller's transaction. A code's value goes when its window has passed; the row
        # keeps its marks. The table keeps the last KEEP_ROWS calls and every fail that still counts.
        self.conn.execute("UPDATE code_guard SET code=NULL WHERE code IS NOT NULL AND received<=?",
                          (now - self.window_s,))
        self.conn.execute(
            "DELETE FROM code_guard WHERE id <= (SELECT COALESCE(MAX(id), 0) FROM code_guard) - ? "
            "AND NOT (valid=0 AND cleared=0 AND canon=? AND epoch=?)", (KEEP_ROWS, canon, epoch))

    def _say(self, op, obj, n_canon, n_seat) -> None:
        # the audit trail keeps what it always held for a wrong code, and says when a limit is reached
        if self.audit is None:
            return
        detail = {"purpose": op, "object": obj, "reason": "invalid", "wrong_at_this_clock": n_canon}
        if n_seat is not None:
            detail["wrong_from_this_seat"] = n_seat
        self.audit.append("system", "totp_reject", detail=detail)
        if n_canon == self.canon_limit:
            self.audit.append("system", "relay_closed", outcome="denied",
                              detail={"scope": "canon", "wrong": n_canon, "limit": self.canon_limit,
                                      "canon_tip": self._epoch() or ""})
        elif n_seat is not None and n_seat == self.seat_limit:
            self.audit.append("system", "relay_closed", outcome="denied",
                              detail={"scope": "seat", "wrong": n_seat, "limit": self.seat_limit,
                                      "canon_tip": self._epoch() or ""})

    # ---------------------------------------------------------------- the console
    def state(self, last: int = 12) -> dict:
        """What the console shows: the limits, the fails that count at canon's clock, and the last calls."""
        canon, epoch = self._where()
        with self._lock:
            n = self._fails(canon, epoch)
            seats = [{"seat": r["seat"], "wrong": r["c"], "closed": r["c"] >= self.seat_limit}
                     for r in self.conn.execute(
                         "SELECT seat, COUNT(*) c FROM code_guard WHERE canon=? AND epoch=? AND valid=0 "
                         "AND cleared=0 AND seat IS NOT NULL GROUP BY seat ORDER BY c DESC", (canon, epoch))]
            rows = [dict(r) for r in self.conn.execute(
                "SELECT id, received, op, seat, is_code, valid, done, refused, cleared, "
                "(epoch=?) AS at_this_clock FROM code_guard WHERE canon=? ORDER BY id DESC LIMIT ?",
                (epoch, canon, int(last)))]
        for r in rows:
            r["received"] = datetime.fromtimestamp(r["received"], timezone.utc).isoformat(timespec="seconds")
            r["at_this_clock"] = bool(r["at_this_clock"])
        return {"closed": n >= self.canon_limit, "wrong_at_this_clock": n,
                "canon_limit": self.canon_limit, "seat_limit": self.seat_limit, "window_s": self.window_s,
                "seats": seats, "calls": rows,
                "note": ("a fail is a call whose code the server checked and found wrong; `valid` null = "
                         "never checked, `done` null = no answer. Seats are labels, not names.")}

    def clear(self, actor: str = "practitioner") -> dict:
        """Open the relay at canon's current clock: the fails there stop counting. The rows stay."""
        canon, epoch = self._where()
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                n = self.conn.execute(
                    "UPDATE code_guard SET cleared=1 WHERE canon=? AND epoch=? AND valid=0 AND cleared=0",
                    (canon, epoch)).rowcount
                self.conn.commit()
            except BaseException:
                self.conn.rollback()
                raise
        if self.audit is not None:
            self.audit.append(actor, "relay_cleared", detail={"cleared": n, "canon_tip": self._epoch() or ""})
        return {"cleared": n, "closed": False,
                "note": "the wrong codes at this canon clock no longer count; the rows stay in the table"}
