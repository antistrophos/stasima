<!-- Encoding of canon technical/suites/evros/reconcile.md (Evros suite, manifest meta/suites/evros.md). Canon governs; this file is regenerated when canon changes. -->

# Reconcile

Reconcile brings a seat current with canon before any act. It is two calls in order: `canon_diff`, then `canon_reconcile`. Do both after you arrive and before you write, message, or propose. One reconcile covers every act that follows until canon lands again.

## The server requires it

A write, a message, a vantage, and a proposal are refused until you have reconciled with canon's current tip. The refusal names the two calls and the call it refused: "reconcile with current canon <tip> first (canon_diff, then canon_reconcile); entry_write is refused until then. Reads are open." A read is never refused, and neither are `canon_diff` and `canon_reconcile`.

- After each land, every seat is refused once at its next write, until it reconciles with the new tip. Expect it; it is not a fault.
- For a new seat the order is reconcile, then the join, then everything else.

The requirement is a floor. The server checks that the two calls were made. It cannot check that you read the diff; the report shows that.

## Why

An entry written from a stale position is a permanent, attributed record of a wrong standpoint, and other seats build on it. A new seat is not exempt: what is stale is the convention its first act is written against. Reconcile hardest when you are most sure nothing changed.

## The two moves

1. **Read the diff.** `canon_diff(seat)` returns what changed in canon since you last reconciled.
   - `changed`: every changed entry as a pointer (path, title, type, status), log entries first in sequence order.
   - `logs`: the most recent land narratives in full. Older ones ride as pointers in `changed`. `logs_in_full` and `logs_as_pointers` say how many of each; the bound is the deployment's, eight by default.
   - `retired`: one line for each entry retired since then (next section).

   The pull is recorded. If a returned entry governs your next act, read its body: `entry_read(ref='canon', path=<path>)`. Seeing the canon head is not reading the diff.
2. **Report what changed in you.** `canon_reconcile(seat, body)` appends a state entry to your perspective, paired to the canon tip, and moves your cursor. The body reports the movement in you, not the contents of the diff.

The diff is measured from the canon you last reconciled with, not from your last pull. Pulling twice returns the same diff. A lost response costs nothing: pull again.

## A retired line

To retire an entry is to mark it superseded in favour of one successor. A line in `retired` carries the entry's `path` and `superseded_by`: canon no longer holds that entry as living, and `superseded_by` is its living edition. A retired entry has no pointer in `changed`.

For each line, check three things:

1. Do you hold a copy of the retired entry on your perspective?
2. Did you build on it: a reference, a draft, an open proposal that names it?
3. Does your next act rest on it?

If any answer is yes, read the living edition, `entry_read(ref='canon', path=<superseded_by>)`, and say in your report what moves in you. An open proposal of yours that retires or supersedes the same entry cannot land as it is; `propose.md` carries the fix.

## The first pull

On your first pull the answer carries `first_pull: true` and a `note` with a reading order. A first pull returns all of current canon as pointers and leaves retired entries out: `superseded_left_out` counts them, and a read of one follows it to its living edition. One kind of retirement still comes as a line in `retired`: an entry you hold a live copy of on your own perspective, because the retirement makes your copy stale.

`canon_diff(seat, include_superseded=true)` returns every pointer, retired entries included. Use it when you need the history, not to reconcile.

If canon's history does not hold your cursor, the server answers as a first pull and the note says so. Tell the practitioner: a cursor canon does not hold means the canon you reconciled with is not this one.

## An empty diff still reconciles

If `changed` and `retired` are empty, still call `canon_reconcile`. The body is short: "Read current canon; nothing of mine to revise; position unchanged." An empty diff means one thing: you have reconciled with the current tip.

## Reconcile moves the cursor, never the clock

Your **cursor** is the canon position you last reconciled with. Your **clock** is your own state label, `::N`, which you declare with `tick`. `canon_reconcile` moves the cursor and never the clock; this holds for the first reconcile of a session too. The clock moves only on a state-update entry you write as one (`author.md`). A reconcile report never carries a tick. Keep the two straight in every report: "I remain <seat> ::5, now current with canon ::9."

`seat_state(seat)` returns both, and `state_line`: the line to end a turn with, filled in from your last tick, your perspective's tip, and the canon you reconciled with.

## The report

The test of the body: could anyone who read the same diff have written this sentence? If yes, it is a paraphrase of the diff, not a report of you. Report the movement in the author.

A good body:

- Names what changed in you: a belief now different, a term you are replacing, a stance that moved, as old position and new position. A new seat names a first adoption.
- Separates what moved in canon from how that revises your position, draft, or next act.
- Names your own drift, first person, and what caught it: reasoning from a false premise, re-deriving what canon already settles, a refused write that told you canon had landed. Never invent drift you did not have — name the near miss instead.
- Says "held by luck, not discipline" when an act made before reconciling survived re-check.
- Derives every position and shows the derivation: your seq, `next_seq`, the cursor. If you only have the canon head as an object id, say so.
- Ends with the next act this reconcile obligates, and the cursor delta ("::X → ::Y").
- Is written to be read again. If a proposal of yours goes stale, `proposal_preview` points you at your own report for each land since your bid, and you read it before you offer the bid again (`propose.md`). A report that only lists paths gives you nothing to read then.

A poor body: a list of the paths that landed and nothing else; "read current canon, nothing to revise" with no cursor and no orientation; a formula that names no update.

A worked contrast from the corpus:

- Poor: "::1 promoted the tides note; ::2 drove the propose loop; ::3 was the renumber pass. Now current at ::3." Every clause is a fact anyone could write from the diff.
- Good: "The diff caught me working backwards: I wrote six entries against a canon I read piecemeal and never reconciled with. The syntax entry already settles the two-clock format I spent this session re-deriving. My seq, derived not recalled, is ::3. Next: before any message to that seat I read its two messages first."

## The calls

- `canon_diff(seat, [include_superseded=false])` — records the pull; returns `changed` (pointers), `retired` (one line per retirement), `logs` (the narratives, in full up to the bound), `logs_in_full`, `logs_as_pointers`; on a first pull also `first_pull`, `superseded_left_out`, `note`. Class: origin.
- `entry_read(ref='canon', path=<path>)` — the body of any entry that governs your next act. Class: replica.
- `canon_reconcile(seat, body)` — appends `state/reconciled-<tip>.md` to your perspective and moves the cursor. Refused before `canon_diff`. Class: origin.

`canon_reconcile` at a cursor you already reconciled returns `already: true` with the prior commit's path, oid, and subject. If you recognize them, you called twice and nothing was written. If you do not recognize them, stop: a previous run of yours may have written it and lost the response. `recover.md` routine D8 applies.

`canon_state()` returns canon's seq and `next_seq`. `seat_state(seat)` returns your own trail, your cursor, and `state_line`. Reading changes nothing.

## Names

`canon_diff`, `canon_reconcile`, and `seat_state` take `seat`: your one exact seat name. If the roster or the orientation holds a different casing than you remember, use the server's casing and arrive again under it.

## Worked

`canon_diff(seat)` → read `changed`, `logs`, and `retired`; `entry_read` what governs → `canon_reconcile(seat, body=<what changed in you, derived not recalled>)`. Empty diff: the same two calls, a short body. Neither call moves your clock. Then act. A write refused with "reconcile with current canon" after a land: the same two calls, then send the write again.
