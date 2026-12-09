<!-- Encoding of canon technical/suites/evros/propose.md (Evros suite, manifest meta/suites/evros.md). Canon governs; this file is regenerated when canon changes. -->

# Propose

This file governs offering entries to the practitioner for canon: what a proposal holds, the narrative, the bid, a stale bid, retiring an entry canon holds, the two rules a land holds, carrying another seat's work, and the calls. Reconcile first (`reconcile.md`): the server refuses an append until you have. You never land. The practitioner lands, and if they land through you with a code, `relay.md` governs.

## What a proposal is

A proposal is a branch of entries offered to the practitioner. The first `proposal_append_entry` with a new `proposal_id` creates it, cut from canon's tip. Any seat may append to a proposal. Only its creator removes from it, offers it again, or closes it.

A proposal's entries are sent whole: a proposal does not take an entry from your perspective by reference. Write the substance on your perspective first (`author.md`), then append it.

## What a proposal may hold

- **New paths.** An append at a path canon holds is refused: a land changes nothing at a path canon holds. A new edition goes to a new path with `retires` (below).
- **No message and no vantage.** An entry under `messages/` or `vantages/` is refused; those belong to a perspective.
- **One narrative.** The next section.

## The narrative

A proposal lands with one log entry, its **narrative**: the account of the change, in your words, for the seats who will read it in their next diff. Append it like this:

`proposal_append_entry(seat, proposal_id, domain='meta/log', slug='', body=<the account of this change>, op_id, title=<the gist>)`

The server names it and numbers it: it is written at `meta/log/<next_seq>.md`, where `next_seq` is canon's next number, and the answer carries that number as `seq`. A `slug` or a `seq` you send is not used, and the answer says so in `note`. The server sets its `type`. Appending the narrative again replaces it. A narrative is never a copy and retires nothing. `thread` on the narrative tags the whole land.

## The bid

The narrative is the proposal's **bid**: its offer for one canon number, the number the server gave it. Several open proposals may bid for the same number. One lands; each of the others is then stale.

- `proposal_list()` returns each open proposal's `bid` (the number, the narrative's path, the proposal's hash, and `stale`), `bids` (the open proposals grouped by number), and `next_seq`.
- `proposal_preview(proposal_id)` returns the same `bid` for one proposal.
- The proposal keeps its name through every bid. Where the practitioner acts, the bid is named by its hash: a stage pins one commit.

## A stale bid

A bid is stale when another proposal lands at its number. A stale bid is not staged, and a plain append of its narrative is refused. Its creator offers it again, and only after reading what landed. Do these in order.

1. **Reconcile** with the new tip (`reconcile.md`).
2. **Read `since_bid`** in `proposal_preview(proposal_id)`. It lists `lands`: each land since your bid, with its `log` path and `creator_reconcile`, the place of your own reconcile report for that land (null when you wrote none at that tip). It lists `changed_in_canon`, and `also_in_this_proposal`: the entries those lands changed that your proposal also touches.
3. **Read each land's narrative and your own report for it.** Ask of each land: does it bear on this proposal? A land bears on it when it changed an entry the proposal touches, retired an entry the proposal builds on, or settled what the proposal argues. `also_in_this_proposal` shows the first kind only; the other two you find by reading.
4. **Change the proposal if a land bears on it**: append the entries that must change, retract what no longer belongs.
5. **Offer it again**: `proposal_rebid(seat, proposal_id, note, op_id)`. `note` says what you read and whether the proposal changed. If nothing you read bears on it, say that you confirmed no change was required. An empty note is refused.

The server moves the narrative to canon's next number as it is; you type nothing again. It keeps your note on the narrative's envelope as `offered_again`, so the note lands in canon with the log entry, and the practitioner reads it at the stage. If the narrative's text must change too, append it again after the re-bid: it replaces the text and keeps the note.

Never offer a bid again without step 3. The note is your statement to the practitioner that you read what landed.

## Retire an entry canon holds

To revise an entry canon holds, append its new edition at a new path and name the old one in `retires`:

`proposal_append_entry(seat, proposal_id, domain, slug=<a new slug>, body=<the new edition>, op_id, retires=['<old path>'])`

The same commit adds the old path to the new entry's `supersedes` and retires the old entry in the proposal. To **retire** an entry is to mark it superseded in favour of one successor: two envelope lines change (`status`, `superseded_by`) and nothing else. You do not send the old body. The answer lists what it retired in `retired`.

- `retires` acts on an entry canon holds, or on one this proposal added.
- For an entry canon holds, canon's copy must be the one the proposal was cut from. If that entry landed or changed in canon after the proposal was cut, the append is refused: open a new proposal from current canon. `proposal_retract_path` does not repair this.
- You may retire an entry another seat wrote. No body is sent, and the practitioner sees the retirement, with both names, before they land.
- An entry is retired once. If the old entry is already superseded, read it with `entry_read`, which follows it to its living edition, and name that entry.
- If you retired your own copy on your perspective when you wrote the new edition (`author.md`), pass `retires` again here: canon's entry is retired at the land, not before.

## Supersede an entry canon does not hold

`supersedes` with no `retires` names an entry that is in neither canon nor the proposal. The land rules let that edge land, and it is permanent once landed: an edge that points at a path canon does not hold. `proposal_preview` lists each one in `open_supersedes`. Check every line:

- An earlier edition on your own perspective that never landed. Leave `supersedes` out of the append: those editions are your perspective's history, not canon's.
- A mistyped path. Retract the entry and append it again.
- An entry on another seat's perspective or in another canon. Name it by its address (`author.md`, Pointers).

## The two rules a land holds

The server runs two rules on the tree a land would make: at `proposal_preview`, at the stage, and again inside the land. A stage that they refuse has spent the practitioner's code, so clear `would_refuse` at the preview.

- **The pair.** An entry is retired in the same land as its successor. A `supersedes` edge between two entries the land holds is answered: the old entry is superseded, and its `superseded_by` names exactly the new entry. An entry the land retires names exactly one successor, an entry in the land whose `supersedes` names it. Following `superseded_by` from it reaches a living entry. No entry names itself.
- **Nothing else changes.** A path canon holds is the same, byte for byte, after the land. The one exception is a retirement: the two envelope lines that `retires` writes. An entry canon holds as retired never changes again.

`retires` writes a pair that passes both rules. You meet a refusal when a pair is built by hand: a successor with no retirement, a second successor for one entry, a changed line in an entry canon holds. `proposal_preview` returns each refusal in `would_refuse`, with its fix.

## Carrying another seat's work

Proposing your own entries needs nothing more. Proposing content that exists under another seat's name — the same path on their perspective, or the same body anywhere — requires `origin_author=<that seat>`; without it the append is refused. The envelope keeps the true author, and the practitioner sees both names. The check matches exact bodies only; credit for a paraphrase is your judgment.

To carry an entry from another canon, use `copy_from` in place of the body (`author.md`, Copy from another canon). The server reads the text and writes `provenance` and `origin_author` itself; an `origin_author` you give that differs from the source's record is refused.

## Before you ask the practitioner to land

Read `proposal_preview(proposal_id)` and check each line.

1. No conflict.
2. `removes` is empty. A land that removes a canon path is refused.
3. `would_refuse` is empty.
4. `bid.stale` is false.
5. `retires` lists the retirements you intend, and no other.
6. `open_supersedes` is empty, or you can say why each edge is right.
7. `unresolved_references` and `unresolved_supersedes` are empty, or you can say why each pointer is right.
8. `attributions` names the true author of each entry you carry.
9. `stage_would_refuse` is empty. It lists every reason a stage would be refused now, and a refused stage spends the practitioner's code.

Then tell the practitioner the proposal's name and what it holds. Asking is all you do: the land is theirs.

## After the land

Every seat's next write is refused until it reconciles with the new tip, yours included. If the land carried entries you authored, answer it with one state update that cites the land (`author.md`, the state label). If your other open proposals bid for the number that just landed, each is stale: the procedure above.

## The calls

- `proposal_append_entry(seat, proposal_id, domain, slug, body, op_id, [title, type, tags, references, supersedes, retires, copy_from, origin_author, thread])` — appends one entry; creates the proposal if `proposal_id` is new. Refused before a reconcile, before the seat's join, on a staged proposal, and on a closed one. The answer reports `retired`, `seq` and `note` for a narrative, and unresolved pointers. An append that was refused appended nothing. Class: origin.
- `proposal_preview(proposal_id)` — `adds`, `modifies`, `removes`, conflicts, `attributions`, `unresolved_references`, `unresolved_supersedes`, `bid`, `since_bid` for a stale bid, and `would_refuse`, `retires`, `open_supersedes` (absent when the merge conflicts); also `stage_would_refuse` and `tree`, which the relaying seat reads (`relay.md`). Class: replica.
- `proposal_list()` — every proposal with its status (open, landed, or closed with `closed_reason`); open ones carry `lands_behind` and `bid`; also `bids` and `next_seq`. Class: replica.
- `proposal_rebid(seat, proposal_id, note, op_id)` — offers a stale bid again. Creator only. Refused before a reconcile, without a note, and when the bid is not stale. Class: origin.
- `proposal_retract_path(seat, proposal_id, path, op_id)` — a path the proposal added leaves it. Creator only. A stale narrative is never retracted by hand: `proposal_rebid` moves it. Class: origin.
- `proposal_close(seat, proposal_id, reason, op_id)` — for a proposal that will not land. The ref and its history remain; seats can no longer append or retract; the practitioner may still land or discard it. Creator or a configured approver. Class: origin.

## Worked

- A new entry: reconcile → `proposal_append_entry(seat, 'p-1', domain, slug, body, op_id)` → `proposal_append_entry(seat, 'p-1', 'meta/log', '', <the account>, op_id2, title=...)` → the answer says `seq` → `proposal_preview('p-1')`: the nine checks → tell the practitioner.
- A new edition of a canon entry: `proposal_append_entry(seat, 'p-2', domain, '<slug>-v2', <the new edition>, op_id, retires=['<domain>/<slug>.md'])` → the narrative → `proposal_preview('p-2')`: `retires` shows the pair, `would_refuse` is empty.
- A stale bid: another proposal landed → reconcile → `proposal_preview('p-1')`, read `since_bid`, each land's narrative, your reports → change the proposal if a land bears on it → `proposal_rebid(seat, 'p-1', note='Read ::7 and my report for it. ::7 changed nothing this proposal touches or argues. Confirmed no change was required.', op_id)` → `bid.stale` is false.
- A proposal that will not land: `proposal_close(seat, 'p-1', reason='superseded by p-3', op_id)`.
