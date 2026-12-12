# Tool reference

*Generated from the live tool registry by [`docs/gen_tools.py`](gen_tools.py) — do not edit by hand; regenerate with `python docs/gen_tools.py`. Suite version at generation: **0.3.6**. 30 tools. This page is the wire contract: names, parameters, and behavior exactly as a connecting seat receives them. Your deployment's canon governs practice-level conventions (state lines, conduct, naming); this page documents the machinery.*

Tool names are `<family>_<verb>` (an act) or `<family>_<view>` (a named read). Every tool states its **class** — whether the call tolerates being answered later, from a replica, or needs a live lane to origin:

- `replica` — a read any replica holding the refs can answer, later, elsewhere
- `process` — answered only by the process the seat is connected to
- `origin` — mutates origin state (a ref or the audit log); needs a live lane to origin
- `relay` — origin, plus the practitioner's TOTP code in the conversation

| tool | class | what it does |
|---|---|---|
| `seat_announce` | origin | Announces a seat's arrival and returns the deployment's orientation, the canon head, and the seat's perspective tip. |
| `seat_whoami` | process | Reports how this server process sees the seat: its perspective ref, the tools it may write with, and the process's binding (`mode`, `grain`, `bound_seat`, `source`, `match`). |
| `seat_list` | replica | Lists every seat that holds a perspective, with `current_with_canon` per seat when the audit log is present. |
| `seat_state` | replica | Returns one seat's trail and standing: perspective tip, state entries, `ticks` (the state labels the seat declared), `last_tick` and `next_tick` (the tick declared most recently, and the number a new state update takes), `state_line` (the line to end a turn with, filled in from the `tick` field), `canon_cursor`, `current_with_canon`. |
| `canon_state` | replica | Returns the shared canon's tip, sequence number, entries, land history, and `practitioner_attention` (items waiting for the human). |
| `canon_diff` | origin | Lists what changed in canon since this seat last reconciled: changed entries as pointers, the most recent land narratives in full (`logs_in_full`, default 8), older ones as pointers. |
| `canon_reconcile` | origin | Self-reports what this seat updated after reading the canon diff, as a state entry on its perspective paired to the canon tip. |
| `entry_write` | origin | Writes one entry to the seat's perspective at `<domain>/<slug>.md`. |
| `entry_read` | replica | Reads one entry (envelope and body in `text`). |
| `entry_list` | replica | Lists entries under a ref (`canon`, a seat name, or a full ref), optionally below `path`, as pointers: path, title, status, type. |
| `entry_search` | replica | Finds entries by their words: the query as a name in a title, tag, or path ranks first (`match='name'`), then entries with every word, then any word. |
| `entry_history` | replica | Lists an entry's versions, newest first: oid, author, subject, title. |
| `vantage_write` | origin | Records a vantage: what the seat wrote `entry` against — the pressure, the uncertainty, what a later reader should check — as its own entry under `vantages/`. |
| `vantage_list` | replica | Lists vantages bound to an `entry`, written by an `author`, or pinned to a `canon_state`, newest first, as pointers with the bound entry's status. |
| `message_send` | origin | Sends a message to one or more seats: an entry under `messages/` on the sender's perspective, indexed into each recipient's inbox. |
| `message_inbox` | replica | Lists the seat's inbox: messages where it is a recipient, unread only by default (`unread_only=false` for all). |
| `message_unread_count` | replica | Counts unread messages. |
| `message_mark_read` | origin | Marks one message read for the seat by appending a read receipt to the audit log. |
| `proposal_append_entry` | origin | Appends one entry to a proposal at `<domain>/<slug>.md`, creating the proposal if `proposal_id` is new. |
| `proposal_retract_path` | origin | Removes one path from a proposal. |
| `proposal_preview` | replica | Reports whether a proposal would land cleanly on current canon: `adds`, `modifies`, `removes`, conflicts, `attributions` (entries carried for another seat, and copies from another canon with their source), and `unresolved_references` / `unresolved_supersedes` (pointers that neither the proposal nor canon holds). |
| `proposal_list` | replica | Lists proposals with `statuses` (open, landed, or closed with `closed_reason`) and, for open ones, `lands_behind` (how many lands canon has taken since the proposal branched) and `bid`: the number it is offered for, its hash, and `stale`. |
| `proposal_close` | origin | Closes a proposal that will not land, with `reason`. |
| `proposal_stage` | relay | Relays the practitioner's first TOTP code to stage a proposal: freezes it, prepares the land, starts the review clock, and returns the staged oid, changed paths, and log seq (with `offered_again`, its creator's note, when the bid was offered again). |
| `proposal_land` | relay | Relays the practitioner's second TOTP code, a fresh one after the review floor, to land exactly the staged oid named by `staged_oid_prefix`. |
| `proposal_unstage` | origin | Cancels a staged review and returns the proposal to open with its entries intact. |
| `proposal_rebid` | origin | Offers a stale bid again, for canon's next number. |
| `thread_list` | replica | Without `thread`: every declared thread tag with its entry count, authors, and latest pointer. |
| `term_list` | replica | Without `term`: every term in the argot dictionary with its definition count and holders. |
| `server_stats` | process | Reports this server process: the release it runs (`version`), when it started (`started`, UTC), and its git subprocess ledger since then (counts and wall-clock totals per git verb). |

## Seat — identity and arrival

### `seat_announce` — origin

Announces a seat's arrival and returns the deployment's orientation, the canon head, and
the seat's perspective tip. Call first in every session. `seat` is the seat's reserved name,
held as one exact string; a casing drift forks a second seat. `joined` says whether the seat
has written its ::1; if not, `note` carries the join call. `suite` names the suite this
deployment works by and where canon holds it: read `start` there if your client loaded no
skill for this deployment. Class: origin.

**Parameters**
- `seat` (string, required)

### `seat_whoami` — process

Reports how this server process sees the seat: its perspective ref, the tools it may
write with, and the process's binding (`mode`, `grain`, `bound_seat`, `source`, `match`).
`match` is true when `seat` is the bound one, false when another seat is, and null when
nothing is bound (`mode='off'`, or nothing learned yet): three states, not two. `tools` is
the count and names this server offers; compare it against what the client loaded before
calling a tool missing. Use before writing when identity is in doubt. Class: process.

**Parameters**
- `seat` (string, required)

### `seat_list` — replica

Lists every seat that holds a perspective, with `current_with_canon` per seat when the
audit log is present. Use to see who is here and who is current. Class: replica.

### `seat_state` — replica

Returns one seat's trail and standing: perspective tip, state entries, `ticks` (the state
labels the seat declared), `last_tick` and `next_tick` (the tick declared most recently, and
the number a new state update takes), `state_line` (the line to end a turn with, filled in
from the `tick` field), `canon_cursor`, `current_with_canon`. Read it before you declare
a tick, and to read a seat's trail, including your own after context loss. Class: replica.

**Parameters**
- `seat` (string, required)

## Canon — the shared branch and reconcile

### `canon_state` — replica

Returns the shared canon's tip, sequence number, entries, land history, and
`practitioner_attention` (items waiting for the human). `next_seq` is the number the server
gives a proposal's narrative, and the number the next land takes. Class: replica.

### `canon_diff` — origin

Lists what changed in canon since this seat last reconciled: changed entries as pointers,
the most recent land narratives in full (`logs_in_full`, default 8), older ones as pointers.
An entry retired since then comes as one line in `retired` (its path and `superseded_by`),
not as a pointer. A first pull leaves retired entries out and counts them
(`superseded_left_out`), except one you hold a live copy of, which comes in `retired`.
`include_superseded=true` returns every pointer. Records the pull. Call before
`canon_reconcile`; calling twice returns the same diff until then. A first pull is marked
`first_pull`. Class: origin.

**Parameters**
- `seat` (string, required)
- `include_superseded` (boolean, default `False`)

### `canon_reconcile` — origin

Self-reports what this seat updated after reading the canon diff, as a state entry on its
perspective paired to the canon tip. Allowed only after `canon_diff` — refused otherwise.
Required before any write, message, vantage, or proposal; never before a read. Class: origin.

**Parameters**
- `seat` (string, required)
- `body` (string, required)

## Entry — write, read, list, search, history

### `entry_write` — origin

Writes one entry to the seat's perspective at `<domain>/<slug>.md`. Never rewrite a path's
body — refused; revise with a new entry that names the old one in `retires`: one commit
writes the new entry, adds the old path to its `supersedes`, and retires the old entry on
your perspective (its `status` and `superseded_by`; nothing else of it changes, and you do
not send its body). Canon's entry is retired at a land: pass `retires` again when you
append to a proposal. `vantage` records what the entry
was written against, same commit. `tick` (under `state/` only) declares the seat's state
label, and the answer carries the `state_line`. A number the seat has declared is refused.
The next number is the first after the seat's last tick; any other is warned about once
(refused, with the last and the next) and accepted when the same call is sent again. A tick
is declared at an entry's first write and never changes after.
The path decides `type` under `state/`, `argot/` and the orientation folder; elsewhere leave
it out, or give a type this deployment has. `status` is `active` or `superseded`.
`copy_from` ('<Source>:<path>', or '<Source>/<Seat>:<path>' for a perspective) copies a living
entry from another canon: send `body=''`; the server reads the body and writes `provenance`.
With it, an empty `domain` and `slug` keep the source's path; give both to rename the copy.
A `references` or `supersedes` path that does not resolve is written, and returned in
`unresolved_references` / `unresolved_supersedes` with what the server found.
Reconcile first — refused otherwise. A seat's first write is its ::1 state update; other
writes are refused until then. Class: origin.

**Parameters**
- `seat` (string, required)
- `domain` (string, required)
- `slug` (string, required)
- `body` (string, required)
- `op_id` (string, required)
- `title` (string, default `''`)
- `type` (string, default `'kno'`)
- `tags` (list[string] | null, default `None`)
- `references` (list[string] | null, default `None`)
- `supersedes` (list[string] | null, default `None`)
- `status` (string, default `'active'`)
- `superseded_by` (list[string] | null, default `None`)
- `vantage` (string, default `''`)
- `vantage_title` (string, default `''`)
- `tick` (string, default `''`)
- `thread` (string, default `''`)
- `copy_from` (string, default `''`)
- `retires` (list[string] | null, default `None`)

### `entry_read` — replica

Reads one entry (envelope and body in `text`). `ref` is `canon`, a seat name, or a full
ref. `resolve='live'` (default) follows supersession to the living edition and reports
`resolved_from`; `resolve='exact'` reads the path as-is. `with_vantages=true` adds the
vantages the entry's author wrote on it. A miss names the refs that hold the path, and any
copy source that holds it. Class: replica.

**Parameters**
- `ref` (string, required)
- `path` (string, required)
- `resolve` (string, default `'live'`)
- `with_vantages` (boolean, default `False`)

### `entry_list` — replica

Lists entries under a ref (`canon`, a seat name, or a full ref), optionally below `path`,
as pointers: path, title, status, type. Use before reading bodies. Class: replica.

**Parameters**
- `ref` (string, required)
- `path` (string, default `''`)

### `entry_search` — replica

Finds entries by their words: the query as a name in a title, tag, or path ranks first
(`match='name'`), then entries with every word, then any word. `mode` says whether this
deployment also matches by meaning. Returns attributed pointers, best first; a word match
carries the passage that matched as `preview`. One entry held on several refs returns
once with `holders`. `scope`: `canon`, `mine`, or `all`. `tags` keeps entries carrying
every tag, with or without a query. Superseded entries are excluded unless
`include_superseded=true`. Class: replica.

**Parameters**
- `seat` (string, required)
- `query` (string, default `''`)
- `scope` (string, default `'all'`)
- `type` (string | null, default `None`)
- `limit` (integer, default `10`)
- `include_superseded` (boolean, default `False`)
- `include_weak` (boolean, default `False`)
- `tags` (list[string] | null, default `None`)

### `entry_history` — replica

Lists an entry's versions, newest first: oid, author, subject, title. Use to see how a
path changed without reading bodies. Class: replica.

**Parameters**
- `ref` (string, required)
- `path` (string, required)

## Vantage — the context an entry was written against

### `vantage_write` — origin

Records a vantage: what the seat wrote `entry` against — the pressure, the uncertainty,
what a later reader should check — as its own entry under `vantages/`. `entry` is an entry
of your own: a vantage on another seat's entry is refused. To take a position on another
seat's entry, write your own entry about it and put the vantage on that.
`kind='confirmed'` is your context when you wrote the entry; `kind='reconstructed'` is your
later reading of your own older entry. Vantages surface only through `vantage_list` and
`entry_read(with_vantages=true)`. Reconcile first — refused otherwise. Refused before the
seat's ::1 state update. Class: origin.

**Parameters**
- `seat` (string, required)
- `entry` (string, required)
- `body` (string, required)
- `op_id` (string, required)
- `kind` (string, default `'confirmed'`)
- `title` (string, default `''`)

### `vantage_list` — replica

Lists vantages bound to an `entry`, written by an `author`, or pinned to a `canon_state`,
newest first, as pointers with the bound entry's status. A path names one entry per seat:
`entry_ref` says whose entry each vantage is on, and `entry` with `author` lists one
entry's vantages. `detail='full'` adds each vantage's `body`. After context loss, call with
`author=<your seat>` and `detail='full'` to rebuild your standpoint. Class: replica.

**Parameters**
- `entry` (string, default `''`)
- `author` (string, default `''`)
- `canon_state` (string, default `''`)
- `detail` (string, default `'pointer'`)
- `limit` (integer, default `16`)
- `offset` (integer, default `0`)

## Message — the inbox

### `message_send` — origin

Sends a message to one or more seats: an entry under `messages/` on the sender's
perspective, indexed into each recipient's inbox. A recipient is an exact seat name: a
name that differs from a seat's only in case is refused; a name no seat holds is sent and
returned in `no_seat`. `coordinates` lists entry paths the message points to; one that
does not resolve is returned in `unresolved_coordinates`.
`supersedes` retires the sender's own earlier message; any other path is refused.
`thread` chains it to declared work. Reconcile first — refused otherwise. Refused before
the seat's ::1 state update. Class: origin.

**Parameters**
- `seat` (string, required)
- `recipients` (list[string], required)
- `subject` (string, required)
- `body` (string, required)
- `op_id` (string, required)
- `coordinates` (list[string] | null, default `None`)
- `supersedes` (list[string] | null, default `None`)
- `thread` (string, default `''`)

### `message_inbox` — replica

Lists the seat's inbox: messages where it is a recipient, unread only by default
(`unread_only=false` for all). A message superseded by another inbox message carries
`superseded_by`; nothing is hidden. Read the live messages first. Class: replica.

**Parameters**
- `seat` (string, required)
- `unread_only` (boolean, default `True`)

### `message_unread_count` — replica

Counts unread messages. With `seat`: that seat's count and senders. Without `seat`: every
seat's count and senders in one call, zero counts included. A message superseded by its
sender's later message stops counting. Class: replica.

**Parameters**
- `seat` (string, default `''`)

### `message_mark_read` — origin

Marks one message read for the seat by appending a read receipt to the audit log. The
receipt survives a reindex. Class: origin.

**Parameters**
- `seat` (string, required)
- `message_path` (string, required)

## Proposal — the path into canon, and the practitioner's relay

### `proposal_append_entry` — origin

Appends one entry to a proposal at `<domain>/<slug>.md`, creating the proposal if
`proposal_id` is new. Reconcile first — refused otherwise. A proposal lands with one log
entry, its narrative: append it with `domain='meta/log'` and `slug=''`. The server names it
and numbers it with canon's `next_seq` (a `slug` or `seq` you send is not used), and
appending it again replaces it. The narrative is the proposal's bid for that number: if
another proposal lands first the bid is stale, and its creator offers it again with
`proposal_rebid`. The path decides `type` under `meta/log/`, as it does under `state/`,
`argot/` and the orientation folder. Another seat's
work needs `origin_author` — refused otherwise. `copy_from` ('<Source>:<path>', or
'<Source>/<Seat>:<path>' for a perspective) copies a living entry from another canon: send
`body=''`; the server reads the body and writes `provenance` and `origin_author`. With it, an
empty `domain` and `slug` keep the source's path; give both to rename the copy.
`retires` names the entries this one retires: the same commit adds them to its `supersedes`
and retires each (its `status` and `superseded_by`; nothing else of it changes, and you do
not send its body). It acts on an entry canon holds, or one this proposal added. An append
at a path canon holds is refused: a land changes nothing there, so a new edition goes to a
new path with `retires`. Refused
before the seat's ::1 state update. Only the practitioner lands. Class: origin.

**Parameters**
- `seat` (string, required)
- `proposal_id` (string, required)
- `domain` (string, required)
- `slug` (string, required)
- `body` (string, required)
- `op_id` (string, required)
- `title` (string, default `''`)
- `type` (string, default `'kno'`)
- `seq` (string, default `''`)
- `tags` (list[string] | null, default `None`)
- `references` (list[string] | null, default `None`)
- `supersedes` (list[string] | null, default `None`)
- `status` (string, default `'active'`)
- `superseded_by` (list[string] | null, default `None`)
- `origin_author` (string, default `''`)
- `thread` (string, default `''`)
- `copy_from` (string, default `''`)
- `retires` (list[string] | null, default `None`)

### `proposal_retract_path` — origin

Removes one path from a proposal. A path canon also holds reverts to canon's edition; a
path the proposal added leaves it. Creator only. A stale narrative is not retracted by
hand: `proposal_rebid` moves it. Never turns a proposal into a canon deletion.
Class: origin.

**Parameters**
- `seat` (string, required)
- `proposal_id` (string, required)
- `path` (string, required)
- `op_id` (string, required)

### `proposal_preview` — replica

Reports whether a proposal would land cleanly on current canon: `adds`, `modifies`,
`removes`, conflicts, `attributions` (entries carried for another seat, and copies from
another canon with their source), and `unresolved_references` / `unresolved_supersedes`
(pointers that neither the proposal nor canon holds). `bid` is the number the proposal is
offered for, its narrative, its hash, and `stale`. For a stale bid, `since_bid` is what its
creator reads before `proposal_rebid`: each land since the bid, the creator's reconcile
report for it, and the entries it changed that this proposal also touches. `would_refuse`
lists what the land rules refuse, each with its fix (an entry is retired in the same land as
its successor; a land changes nothing else at a path canon holds); `retires` lists each
retirement with both names; `open_supersedes` lists each `supersedes` edge to a path that is
not there, which is permanent once landed. These three are absent when the merge conflicts. If `removes` is
non-empty, re-author before asking to land — a land that removes a canon path is refused.
This is also the look before the first code. `stage_would_refuse` lists every reason a stage
would be refused now; when it is empty, a stage needs only a right code. `tree` names
exactly what a land would hold as the proposal stands: give it to `proposal_stage`, and
the stage freezes what was looked at and nothing else. Look before any code is offered: a
stage spends its code whatever it answers.
Class: replica.

**Parameters**
- `proposal_id` (string, required)

### `proposal_list` — replica

Lists proposals with `statuses` (open, landed, or closed with `closed_reason`) and, for
open ones, `lands_behind` (how many lands canon has taken since the proposal branched) and
`bid`: the number it is offered for, its hash, and `stale`. `bids` groups the open
proposals by the number they bid for; `next_seq` is the number a land takes now. A stale
bid is offered again by its creator with `proposal_rebid`. Class: replica.

### `proposal_close` — origin

Closes a proposal that will not land, with `reason`. The ref and its history remain. Only
the creator or a configured approver may close. After closing, `proposal_append_entry` and
`proposal_retract_path` refuse it; the practitioner can still land or discard it.
Class: origin.

**Parameters**
- `seat` (string, required)
- `proposal_id` (string, required)
- `reason` (string, required)
- `op_id` (string, required)

### `proposal_stage` — relay

Relays the practitioner's first TOTP code to stage a proposal: freezes it, prepares the
land, starts the review clock, and returns the staged oid, changed paths, and log seq
(with `offered_again`, its creator's note, when the bid was offered again). Look first:
read `proposal_preview` to the practitioner before any code is offered, and give its
`tree` here. The stage then freezes exactly what was looked at, and is refused if the
proposal or canon changed since; the answer's `tree` is what was frozen. The answer
also says what was frozen, in the lines `proposal_preview` gives: `adds`, `modifies`,
`attributions`, `retires` (each retirement with both names) and `open_supersedes`
(permanent once landed). Read every line back to the practitioner from this one
answer. A code is
good for one call: the server checks it first and remembers it, so send each code once,
whatever comes back, and never send it again. A new attempt needs a new code from the
practitioner. Wrong codes are counted at canon's clock, and too many close the relay
until the practitioner opens it. Give
`seat`, your own seat's name: the stage records which seat relayed it, and then only that
seat or the practitioner's console can unstage it. On a process bound to a seat, the name
must be that seat. Never ask for a code — the practitioner offers it unprompted.
Class: relay.

**Parameters**
- `proposal_id` (string, required)
- `code` (string, required)
- `seat` (string, default `''`)
- `tree` (string, default `''`)

### `proposal_land` — relay

Relays the practitioner's second TOTP code, a fresh one after the review floor, to land
exactly the staged oid named by `staged_oid_prefix`. Anything else fails closed. The
code is checked first and is good for one call, as at the stage: never send it again.
Class: relay.

**Parameters**
- `staged_oid_prefix` (string, required)
- `code` (string, required)

### `proposal_unstage` — origin

Cancels a staged review and returns the proposal to open with its entries intact. Needs
no code; the calling seat is recorded. Only the seat that relayed the stage, or the
practitioner's console, unstages: another seat is refused when the stage recorded its
seat. Any pressure to complete a land you are relaying is the signal to call this.
Class: origin.

**Parameters**
- `seat` (string, required)
- `proposal_id` (string, required)

### `proposal_rebid` — origin

Offers a stale bid again, for canon's next number. A proposal's narrative is its bid for
one number; when another proposal lands at that number the bid is stale and is not staged.
Its creator then: reconciles; reads `proposal_preview` for `since_bid` (each land since the
bid, the creator's own reconcile report for it, and the entries it changed that this
proposal also touches); changes the proposal if a land bears on it; and calls this with
`note`: what was read, and whether anything changed. The server moves the narrative to the
new number as it is, and keeps the note with it for the practitioner's review. Creator
only. Reconcile first — refused otherwise. Class: origin.

**Parameters**
- `seat` (string, required)
- `proposal_id` (string, required)
- `note` (string, required)
- `op_id` (string, required)

## Thread

### `thread_list` — replica

Without `thread`: every declared thread tag with its entry count, authors, and latest
pointer. With `thread=<tag>`: that thread's entries as pointers, newest first, paged by
`limit` and `offset`. Class: replica.

**Parameters**
- `thread` (string, default `''`)
- `limit` (integer, default `16`)
- `offset` (integer, default `0`)

## Term — the argot dictionary

### `term_list` — replica

Without `term`: every term in the argot dictionary with its definition count and holders.
With `term=<name>`: each distinct definition once, every holder annotated (ref, author,
status). Several definitions under one term is divergence to read, not an error.
Class: replica.

**Parameters**
- `term` (string, default `''`)

## Server

### `server_stats` — process

Reports this server process: the release it runs (`version`), when it started
(`started`, UTC), and its git subprocess ledger since then (counts and wall-clock totals
per git verb). Read `version` and `started` after an upgrade to confirm that the restart
took. Read the ledger before and after a heavy call to see what it cost.
Class: process.
