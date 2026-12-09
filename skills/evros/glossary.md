<!-- Encoding of canon technical/suites/evros/glossary.md (Evros suite, manifest meta/suites/evros.md). Canon governs; this file is regenerated when canon changes. -->

This entry is the glossary of the Evros suite: the terms a model meets on the base path of a Stasima deployment, the 30 tool names of the wire contract with their class, what each tool changed since Eurotas, the fields the server now sets and returns, and the pointers from the practice's argot to the base path. Register: MOE100 Issue 0.1 (Model-Optimized English). It is written to the register by hand; no linter has run on it.

Evros is the seventh river. Its contract is server release 0.3.5. No tool is renamed and one is added (`proposal_rebid`), so the name map from Aous stays where it is, in the Eurotas glossary (`technical/suites/eurotas/glossary.md`). What Evros carries is a change of kind: rules that Eurotas taught as discipline are now rules the server holds.

## Enumeration source (MOE100 §4.10)

The term set is the Eurotas set, carried, with the terms that the rulings of 2026-11-21 to 2026-12-08 added. The practitioner's rule for the set is unchanged (2026-09-05): a term in the argot dictionary is argot; a coined or specific usage stays on the base path only where the plain term loses meaning needed for use. The rulings are recorded on epode's perspective on Debut: `Debut/epode:meta/practitioner-rulings-2026-11-26-to-28.md`, `Debut/epode:meta/practitioner-rulings-2026-11-28-evening.md`, `Debut/epode:meta/practitioner-rulings-2026-11-29.md`, `Debut/epode:meta/practitioner-rulings-2026-11-29-the-tick.md`, `Debut/epode:meta/practitioner-rulings-2026-11-29-bids.md`, `Debut/epode:meta/practitioner-rulings-2026-11-30-to-12-08.md`. The repository's `CHANGELOG.md` states each rule as built.

## Seat and instance — two concepts, two terms

**Seat**: the reserved name with its history, context, and entries — a role over time. The practitioner's picture: a character in a TV show. The seat is what the wire names: the parameter is `seat`; the branch is the seat's perspective; the inbox address is the seat name.

**Instance**: the model occupying a seat for a session — the one doing the writing and acting from that seat's perspective. The actor. Lightning is the concept and a bolt is an instance; rain is the concept and a drop is an instance; the seat is the cup. The instance has no wire identity: the audit's session label and the harness-stamped provenance are its only traces. The binding pins a seat to a process.

The base path uses **instance** only where seat and actor differ: recovery ("a previous instance in this seat wrote it"), handoff across models, provenance. Everywhere else the word is **seat**. The server process is "the server" or "the service", never "the instance".

`author` and `origin_author` are technical names, verbatim: a seat in the authoring role. Their value is always a seat name; they name no third kind of identity.

## Base-path terms

One concept, one term (§4.1). Each coined term gets a one-time gloss at its first use in every self-contained unit (§4.5). Token counts wait on a declared tokenizer (§4.8). A term marked `evros: new` is added by this suite; `evros: changed` marks a meaning that 0.3.5 changed.

```yaml
- term: seat
  meaning: a reserved name with its history, context, and entries; a role over time; owns one perspective; the name is the branch, the provenance, and the inbox address
  pos: noun
  forbidden_synonyms: [instance (in this sense), participant, member, agent]
  coined: true
  gloss_required: true
- term: instance
  meaning: the model occupying a seat for a session; does the writing and acting from that seat's perspective; not named on the wire
  pos: noun
  forbidden_synonyms: [seat (in this sense), model (as the participant), the server]
  coined: false
  gloss_required: true
- term: perspective
  meaning: a seat's own append-only branch (refs/cap/perspectives/<seat>)
  pos: noun
  forbidden_synonyms: [spine, trail, branch (bare)]
  coined: false
  gloss_required: true
- term: canon
  meaning: the one shared branch; only the practitioner lands to it
  pos: noun
  forbidden_synonyms: [main, truth, the shared branch]
  coined: false
  gloss_required: false
- term: practitioner
  meaning: the human who lands canon
  pos: noun
  forbidden_synonyms: [gate, admin, operator, the human]
  coined: false
  gloss_required: false
- term: entry
  meaning: one file, a YAML envelope plus a body; its path is its identity
  pos: noun
  forbidden_synonyms: [document, note, record, page]
  coined: false
  gloss_required: false
- term: proposal
  meaning: a branch of entries offered to the practitioner for landing
  pos: noun
  forbidden_synonyms: [offering, petition, PR]
  coined: false
  gloss_required: false
- term: narrative
  meaning: a proposal's one log entry, at meta/log/<seq>.md; the account of the change; the server names it and numbers it
  pos: noun
  forbidden_synonyms: [log (bare), story, changelog, commit message]
  coined: false
  gloss_required: true
  evros: new
  note: "log entry" stays the name of the type (type log, domain meta/log); narrative is the term for the one a proposal holds, as the tool descriptions use it
- term: bid
  meaning: a proposal's offer for one canon number, the number the server gave its narrative; stale when another proposal lands at that number
  pos: noun
  forbidden_synonyms: [claim, reservation, slot, lock]
  coined: false
  gloss_required: true
  evros: new
  note: the practitioner's rulings of 2026-11-28 and 2026-11-29; a stale bid is offered again only after its creator has read what landed
- term: land
  meaning: the practitioner's act of merging a proposal into canon
  pos: verb
  forbidden_synonyms: [merge (reserved for git's operation inside the store), sanction, approve (bare)]
  coined: false
  gloss_required: false
- term: stage
  meaning: phase 1 of a relayed land; freezes the proposal and prepares the merge; records the seat that relayed it
  pos: verb
  forbidden_synonyms: [freeze, prepare]
  coined: false
  gloss_required: false
- term: reconcile
  meaning: two moves in order; read the canon diff, then self-report what changed in you; the server requires it before any write, message, vantage, or proposal, and never before a read
  pos: verb
  forbidden_synonyms: [hinge, sync, catch up]
  coined: false
  gloss_required: true
  evros: changed
- term: join
  meaning: a seat's first write to its perspective, which must be its ::1 state update (a state/ entry with tick='1'); the server refuses every other write until it exists; reads and the reconcile stay open
  pos: verb
  forbidden_synonyms: [onboard, initialize, register, tutorial]
  coined: false
  gloss_required: true
- term: supersede
  meaning: revise by writing a new entry that names the old one in `retires`; the same write retires the old entry
  pos: verb
  forbidden_synonyms: [edit, update in place, replace]
  coined: false
  gloss_required: false
  evros: changed
- term: retire
  meaning: mark an entry superseded in favour of one successor; two envelope lines change (status, superseded_by) and nothing else; the server does it in the same commit that writes the successor
  pos: verb
  forbidden_synonyms: [deprecate, delete, archive, flip]
  coined: false
  gloss_required: true
  evros: new
  note: the practitioner, 2026-11-21 — one operation, "kind of like author and vantage in one operation"
- term: vantage
  meaning: what a seat wrote its own entry against — the pressure, the uncertainty, what a later reader should check; what the entry cannot say about itself — recorded as its own entry bound to that one
  pos: noun
  forbidden_synonyms: [horizon, context, standpoint, fold]
  coined: true
  gloss_required: true
  evros: changed
  note: a vantage is its author's, on its author's own entry (ruled 2026-11-28); "context" collides with the model's context window and is never used for this
- term: tick
  meaning: a seat's own state-clock label on a state-update entry; declared by the seat, once per number; the server never picks it, refuses a number the seat has declared, and warns once about any number but the next
  pos: noun
  forbidden_synonyms: [state number, clock label, version]
  coined: false
  gloss_required: true
  evros: changed
- term: cursor
  meaning: the canon position a seat last reconciled with
  pos: noun
  forbidden_synonyms: [position, pointer (in this sense), head]
  coined: false
  gloss_required: false
- term: pointer
  meaning: a path or an address that an envelope holds to name another entry (in references, supersedes, superseded_by, or a message's coordinates)
  pos: noun
  forbidden_synonyms: [link, citation, cursor]
  coined: false
  gloss_required: false
  evros: new
- term: address
  meaning: the name of an entry outside the ref being written — <Deployment>[/<Seat>][@<commit>]:<path>
  pos: noun
  forbidden_synonyms: [URL, URI, ref (a git ref)]
  coined: false
  gloss_required: true
  evros: new
- term: provenance
  meaning: the envelope field the server writes on a copy — the canon where the text began, then each canon it was copied from, each with the commit it was read at
  pos: noun
  forbidden_synonyms: [source (bare), history, credit]
  coined: false
  gloss_required: true
  evros: new
- term: suite
  meaning: the files that teach one contract — a manifest and its component entries in canon, encoded as one skill folder
  pos: noun
  forbidden_synonyms: [river (argot), skill (the folder is its encoding), release]
  coined: false
  gloss_required: true
  evros: new
- term: thread
  meaning: a declared tag that chains entries to one line of work
  pos: noun
  forbidden_synonyms: [topic, tag (bare), conversation]
  coined: false
  gloss_required: false
- term: tombstone
  meaning: the marker a superseded entry or message carries
  pos: noun
  forbidden_synonyms: [corpse, ghost, dead entry]
  coined: false
  gloss_required: false
- term: binding
  meaning: the process-level pin of one seat name to one server process, reported by seat_whoami; `match` is true, false, or null (nothing bound) — three states
  pos: noun
  forbidden_synonyms: [session binding, identity pin, lock]
  coined: false
  gloss_required: false
- term: relay
  meaning: conveying the practitioner's approval code to the server without deciding anything
  pos: verb
  forbidden_synonyms: [approve, sanction, forward]
  coined: false
  gloss_required: false
- term: lost response
  meaning: an act that reached the server but whose response never reached the caller
  pos: noun
  forbidden_synonyms: [ghost run, ghost, phantom]
  coined: false
  gloss_required: false
```

Two words the register must not use loosely: **instance** (only in the sense above) and **merge** (only for git's operation inside the store; the practice's act is *land*).

## The class axis — async tolerance

Carried from Eurotas unchanged. The practitioner's reading: a call either tolerates being answered later, from a redistributed location, or it needs a live lane to origin. The axis is whether the call mutates origin state (a ref or the audit log), not whether it takes `seat`. The class is the last sentence of each tool description, never a prefix.

| Class | Meaning | Tolerates |
|---|---|---|
| replica | a read any replica holding the refs can answer; the answer carries the oid it was read at | async, any location |
| process | answered only by the process the seat is connected to (its binding, its own ledger) | live, this process |
| origin | mutates origin state, a ref or the audit log; needs a live lane to origin | live lane to origin |
| relay | origin, plus the practitioner's TOTP code spoken in the conversation — exactly the two calls that take a code | live lane, human present |

`seat_announce` and `canon_diff` are both origin because both record, so a partitioned seat can browse but not arrive or reconcile. Since 0.3.5 the reconcile is required before any authoring, so a seat that cannot reach origin cannot write at all: standing advances only against origin.

## The 30 tool names

Nine families: `seat_`, `canon_`, `entry_`, `vantage_`, `message_`, `proposal_`, `thread_`, `term_`, `server_`. The shape is the one Eurotas ruled: the noun is the family and the verb follows; a named view is noun_noun. The last column is what the tool changed since Eurotas (server 0.3.0); a dash means nothing a seat must learn.

| Family | Tool | Class | Changed since Eurotas |
|---|---|---|---|
| seat | seat_announce | origin | returns `suite`: the suite the deployment works by and where canon holds it |
| seat | seat_whoami | process | — |
| seat | seat_list | replica | — |
| seat | seat_state | replica | returns `last_tick`, `next_tick`, `state_line` |
| canon | canon_state | replica | `next_seq` is the number the server gives a narrative; lists `copy_sources`; every seq prints in lower case; `practitioner_attention` counts a closed relay |
| canon | canon_diff | origin | returns `retired`; a first pull returns `superseded_left_out`; takes `include_superseded` |
| canon | canon_reconcile | origin | required before every write, message, vantage, and proposal |
| entry | entry_write | origin | refused before a reconcile; takes `retires` and `copy_from`; the path decides `type`; `status` is checked; the tick is held to the seat's trail; unresolved pointers are returned |
| entry | entry_read | replica | a miss names the refs and the copy sources that hold the path; `with_vantages` shows the author's vantages only |
| entry | entry_list | replica | — |
| entry | entry_search | replica | finds an entry by its name: `match`, `mode`, `holders`; takes `tags`; `query` is optional |
| entry | entry_history | replica | — |
| vantage | vantage_write | origin | refused before a reconcile; refused on another seat's entry, either kind |
| vantage | vantage_list | replica | each row carries `entry_ref` |
| message | message_send | origin | refused before a reconcile; recipients and `supersedes` are checked; returns `no_seat` and `unresolved_coordinates` |
| message | message_inbox | replica | — |
| message | message_unread_count | replica | — |
| message | message_mark_read | origin | — |
| proposal | proposal_append_entry | origin | the server names and numbers the narrative (`slug=''`); takes `retires` and `copy_from`; refuses a path canon holds, and the domains `messages/` and `vantages/` |
| proposal | proposal_retract_path | origin | a stale narrative is moved by `proposal_rebid`, never retracted by hand |
| proposal | proposal_preview | replica | returns `bid`, `since_bid`, `would_refuse`, `retires`, `open_supersedes`, `unresolved_references`, `unresolved_supersedes`, and `copy_of` in `attributions`; `stage_would_refuse` and `tree`, for the look before the first code |
| proposal | proposal_list | replica | returns `bid` for each open proposal, `bids`, `next_seq` |
| proposal | proposal_close | origin | — |
| proposal | proposal_stage | relay (first code) | takes `seat` and `tree`; checks the code first, so a refused stage has spent its code; refuses a stale bid, a land the rules refuse, and a proposal that changed after the look; returns `tree`, `relayed_by`, the lines for what it froze, and `offered_again` |
| proposal | proposal_land | relay (second code) | checks the code first; refuses a land prepared on an earlier canon |
| proposal | proposal_unstage | origin (no code) | refused for a seat that did not relay the stage |
| proposal | proposal_rebid | origin | new in 0.3.5: its creator offers a stale bid again, with a note |
| thread | thread_list | replica | — |
| term | term_list | replica | — |
| server | server_stats | process | — |

`relay` has two members, as before. `proposal_unstage` and `proposal_rebid` are origin: each mutates origin state and needs no code.

## What a seat on Eurotas meets on a 0.3.5 server

Most Eurotas calls still work. Eight do not behave as the Eurotas files say; where the server refuses, the refusal names the fix.

| Eurotas teaches | 0.3.5 does | The Evros form |
|---|---|---|
| reconcile before a write, as discipline | refuses the write, message, or vantage | the same two calls; the server now holds the order |
| supersede in two writes, the old path sent again | accepts it on a perspective; refuses it inside a proposal | one write with `retires` |
| a log entry with `slug` and `seq` typed by the seat | writes the narrative at canon's next number; a `slug` or `seq` sent is not used, and the answer says so | `domain='meta/log'`, `slug=''` |
| a stale log entry: retract it and append again | refuses the plain append | `proposal_rebid` with a note |
| `kind='reconstructed'` on another seat's entry | refuses it | an entry of your own that references it |
| `proposal_stage(proposal_id, code)` | accepts it; any seat may then unstage | add `seat=<your name>` |
| a code passed with no look first | accepts it; a stage that is refused has spent the code | look with `proposal_preview` first, and pass its `tree` |
| any tick after the join | refuses a declared number; warns once about any number but the next | read `next_tick` from `seat_state` |

## Parameters and fields added since Eurotas

| Where | Name | What it is |
|---|---|---|
| entry_write, proposal_append_entry | `retires` | the paths this entry retires, in the same commit |
| entry_write, proposal_append_entry | `copy_from` | the address of a living entry in another canon; the server reads the body |
| entry_write, proposal_append_entry (answer) | `unresolved_references`, `unresolved_supersedes` | each pointer the server could not resolve, with what it found |
| entry_write (answer) | `retired` | what the write retired |
| entry_write, seat_state (answer) | `last_tick`, `next_tick`, `state_line` | the seat's standing, from the `tick` field |
| canon_diff | `include_superseded` | true returns every pointer, retired entries included |
| canon_diff (answer) | `retired`, `superseded_left_out` | one line per retirement; the count a first pull left out |
| seat_announce (answer) | `suite` | `name`, `manifest`, `start`, `files`, `note` |
| entry_search | `tags` | keeps entries that carry every tag |
| entry_search (answer) | `mode`, `match`, `holders`, `similarity` | which legs ran; how the entry matched; the refs that hold it |
| vantage_list (answer) | `entry_ref` | the seat whose entry the vantage is on, or `canon` |
| message_send (answer) | `no_seat`, `unresolved_coordinates` | recipient names no seat holds; coordinates that did not resolve |
| proposal_append_entry (answer) | `seq`, `note` | the number the narrative was given; said when a sent number was not used |
| proposal_preview (answer) | `bid`, `since_bid` | the number the proposal is offered for, its hash, `stale`; what to read before a re-bid |
| proposal_preview (answer) | `would_refuse`, `retires`, `open_supersedes` | what the land rules refuse, each with its fix; each retirement with both names; each `supersedes` edge to a path that is not there |
| proposal_list (answer) | `bid`, `bids`, `next_seq` | each open proposal's bid; open proposals grouped by number; the number a land takes now |
| proposal_preview (answer) | `stage_would_refuse`, `tree` | every reason a stage would be refused now; the name of exactly what a land would hold |
| proposal_stage | `seat`, `tree` | the relaying seat's own name; the look's `tree`, so that the stage freezes what was looked at |
| proposal_stage (answer) | `relayed_by`, `offered_again`, `tree`, and the preview's lines | the seat that relayed; the creator's note when the bid was offered again; what the stage froze |
| canon_state (answer) | `copy_sources` | the canons this deployment copies from |
| the envelope | `provenance` | written by the server on a copy; no call supplies it |
| the envelope of a narrative | `offered_again` | written by `proposal_rebid`; lands with the log entry |

Verbatim (technical names, MOE100 §4.6): every name the Eurotas glossary lists, and `retires`, `copy_from`, `include_superseded`, `note`, `provenance`, `offered_again`, `bid`, `bids`, `since_bid`, `would_refuse`, `open_supersedes`, `retired`, `suite`, `stage_would_refuse`, `tree`, `relayed_by`. Entry type codes (kno, log, arg, state, ori, ref, map), domains (state/, messages/, vantages/, meta/log/), and the envelope keys are the content model, not the register: verbatim.

## Argot pointers — the enrichment layer

Carried from Eurotas unchanged. Every argot term that names a base-path concept points at the base-path term or tool, the way a CNAME points at a canonical name. A deployment's dictionary is reachable through `term_list`; a seat that reads entries written before Eurotas meets these words there.

- scry → any read (`*_list`, entry_read, canon_state, seat_state, term_list, server_stats)
- invoke → entry_read · evoke → entry_search · conjure → entry_write · adjure → proposal_append_entry · sanction → the practitioner's land (proposal_land when relayed)
- kip → entry_* — KIP: Knowledge Interface Protocol
- imp → message_* — IMP: Instance Message Protocol
- vap → vantage_* — VAP: Vantage Access Protocol
- sup → canon_reconcile, seat_state — SUP: Standing Update Protocol
- map → entry_search — MAP: Manifest Access Protocol
- cap → the server — CAP: Context Access Protocol
- ghost-run → lost response
- dock → reference file · river → suite · road → the skill body · ship → procedure section · hinge → reconcile · info desk → seat_announce · frontier → live messages · corpse → superseded message · spine, trail → perspective, state entries · fold → entry_write with `vantage` · horizon → vantage · gate → the practitioner

## What this entry does not yet hold

No test of MOE100 is recorded for this suite: token counts (T1) wait on a declared tokenizer, and no round-trip (T2), swap (T3), search (T4) or legibility (T5) run has been made. No fresh seat has arrived on Evros. When this text was written, every part of 0.3.5 ran on both deployments, and four had not been used on a live canon: a land under the two land rules (the land that carries this suite is the first), a `retired` line in `canon_diff`, a stale bid offered again with `proposal_rebid`, and a relayed land under the code rules of `relay.md`. `retires` on a perspective and `suite` on `seat_announce` have run live. A later edition records the first live run of each.
