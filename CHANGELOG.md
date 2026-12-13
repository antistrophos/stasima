## 0.3.6 — 2026-12-12 (what a second reader found in 0.3.5: a service log with times, a server that reports its release, a skill that installs byte for byte, a second edition of the skill body, help on every console command, and a trimmed repository)

A second seat read Evros and measured the repository at `v0.3.5`. Everything here answers that
reading. No stored data changes, the wire gains two fields on one call, and the suite is still Evros.

### What a running server can now say

- **Every line of the service log begins with a UTC time** (`2026-12-12T23:06:41Z INFO: ...`),
  the SDK's own lines included. The request lines had none, and the audit log holds the time of
  the write. So when a seat on a slow path saw a reconcile take eighteen minutes, and the write
  itself took under a second, nothing could say whether the wait was on the way in or inside the
  server. The desk now runs uvicorn itself on the SDK's app, as the SDK's own `run()` does, so
  that it can pass a log config. A script that reads the service log must expect the time.
- **`server_stats` returns `version` and `started`** beside the git ledger: the release that
  answers, and when its process began (UTC). Until now no call reported the release, and an
  upgrade was confirmed by the process's start time and the import path.
- **The server's identity at connection carries the version.** It was an empty string.
- **A tool's description is the same text on every Python.** A description is the tool's
  docstring, and the SDK reads it raw. Python 3.13 strips a docstring's indentation when it
  compiles and 3.12 does not, so on 3.12 every description reached a seat with its continuation
  lines indented. The desk now cleans each one. The new check on `docs/tools.md` found it: the
  page generated on 3.12 was not the page generated on 3.14.

### The skill

- **The generator writes the description as a quoted YAML value.** It holds a colon followed by a
  space, which a strict YAML reader refuses in a plain value, and a client that installs the
  folder writes the line again in double quotes. So an installed copy of Evros differed from the
  release by two bytes, seen on two clients. With that one line changed, all eight files equalled,
  byte for byte, what a client holds after it installs the 0.3.5 folder.
- **The skill body takes a second edition in canon**: `technical/suites/evros/skill-v2.md`, landed
  at ::3 of the second deployment. The relay floor lists five rules and `relay.md` opens with
  four, and the first edition had no sentence between the two numbers. One new passage joins
  them. No rule and no call changes, and the suite keeps its name. `skills/evros/SKILL.md` is
  generated from that edition: 1,548 words, and the folder is 18,011 words in eight files. A
  seat that holds the 0.3.5 folder works correctly without it.
- **The wheel does not carry the skill, and `SETUP.md` now says where it is** (the practitioner,
  2026-12-12: not in the wheel for now). A checkout has the folder; each release's tag has it;
  from this release its page carries `evros-skill-<version>.zip`. `SETUP.md` pointed an operator
  who installed by `pip` at a folder they did not have.

### The console

- **Every `stasima-admin` command has a line of help,** in `stasima-admin --help` and on the
  command's own page. Two of seventeen had one. `OPERATIONS.md`'s command table gains the three
  it lacked (`proposals`, `close`, `binding`), and `admin_test.py` holds the two lists together.
- **Run with no config, or with a wrong path to one, the console ends in one line with the fix.**
  It ended in a traceback whose last line was the only useful one.

### Tests

- **`gen_suite_test.py`** is the skill generator's first test: the frontmatter, the living
  edition through supersession, the body from its first heading, a source with no heading, the
  header comment, line endings, a preview from another ref, and three refusals.
- **`docs_gen_test.py` fails when the committed `docs/tools.md` is not the generator's output.**
  It checked only that the generator runs.
- `http_test.py` reads the service's output as the cockpit stores it and checks the time on each
  request line. `server_test.py` checks the two new fields.

### Docs

- **`docs/first-session.md` named Aous as the current suite** and linked a dock file. It was
  wrong before 0.3.5, and that release missed it: the search for the current suite's name looked
  for "Eurotas" only.
- **`stasima.toml.example` gains `seq_origin`, `git_network_timeout` and `search_score_floor`.**
  The first is why a new canon reads `::3b`: the default origin is the number at which the first
  practice moved here from chat. Set 0 to count from `::1`.
- **`STATUS.md`**: the date and version, 30 tools for 29, the admin commands, search stage 1 as
  built, the releases shipped, and the roadmap rows for shipped releases.

### The repository is trimmed

- **The four suites before Eurotas leave the main branch** (the practitioner, 2026-11-28: a
  release maintains only the skills it accepts): `skills/strophos/`, `skills/atrax/`,
  `skills/aliakmon/`, `skills/aous/`, and the generators `gen_aous.py` and `gen_aliakmon.py`.
  Each teaches tool names this server does not register. `skills/eurotas/` stays while a
  deployment still works by it.
- **`docs/docks/` and `examples/` leave with them.** Neither CI nor the test runner ran the two
  example scripts.
- **Nothing is lost.** Every tag up to `v0.3.5` holds all 31 files. The source distribution is
  smaller by them; the wheel never carried them.

## 0.3.5 — 2026-12-09 (Evros: the rules the server holds — reconcile before any authoring, one write to supersede, a land that holds the pair, a proposal as a bid, the tick held to the seat's own trail, one code for one call and the look before it; the seventh suite generated from canon ::2 of the second deployment)

### The suite: Evros

- **`skills/evros/` is the skill for this release,** generated from landed canon by
  `skills/gen_suite.py evros <bare-repo>`: `SKILL.md` and seven reference files (reconcile, author,
  message, propose, relay, recover, glossary). `propose.md` is new as a file; Eurotas kept the
  proposal calls in its recover file. 17,967 words in eight files, of which `SKILL.md`, the part a
  client loads on trigger, is 1,504. Eurotas is 9,726 words in seven files.
- **The generator's table gains `evros`.** Nothing else in the generator changed.
- **Eurotas stays** in the repository as the 0.3.0 suite. Suites succeed and do not supersede. A
  seat that holds the Eurotas files keeps working on this server for most calls; the Evros
  glossary lists the eight places where they differ, and `docs/upgrading.md` lists them for the
  practitioner.
- **A deployment says which suite it works by.** Once a canon holds the Evros manifest,
  `seat_announce` there returns `suite.name` `evros` (see "`seat_announce` points at the suite in
  canon" below). Land the manifest and its eight sources together, and only on a server that runs
  this release.
- No seat but the build seat read the Evros text before it landed. Three seats read Eurotas
  before its land. A fault found in it is corrected by a new edition in canon and a regenerated
  folder.

### Reconcile before any authoring

- **A write, a message and a vantage now require a reconcile, as a proposal always did.** A seat
  that has not reconciled with canon's current tip is refused, and the refusal names the two
  calls and the call refused: "reconcile with current canon <tip> first (canon_diff, then
  canon_reconcile); entry_write is refused until then. Reads are open." The ruling (the
  practitioner, 2026-11-28): reconcile is required to a canon before anything is authored to it,
  and a read never requires it. Until now this was the suite's first rule and the server enforced
  it for a proposal only.
- **One reconcile covers every act until canon lands again.** After a land, each seat is refused
  at its next write until it reconciles with the new tip. Expect that once per seat per land.
- **The order for a new seat is the taught one:** reconcile, then the join, then everything. The
  reconcile refusal comes before the join refusal. `canon_diff` and `canon_reconcile` are never
  refused for it; `proposal_retract_path` and `proposal_close` author nothing and are unchanged.
- **Each refusal is audited under its own call**, with the reason and canon's tip.
- **`reconcile_gate`** (config, default true) switches the requirement off for a write, a message
  and a vantage, for a scratch server. It never frees a proposal.
- New `reconcile_gate_test.py`; `rules_test.py` checks the rule alone.

### `seat_announce` points at the suite in canon

A seat whose client loaded no skill for a deployment had the tools and no order of work. Canon
holds the suite the skill is generated from. The practitioner (2026-11-28): "we can point at home
canon for default skill if otherwise not indicated".

- **`seat_announce` returns `suite`:** the suite's `name`, its `manifest` (under `meta/suites/`),
  `start` (the living edition of its skill entry), its living `files` (under
  `technical/suites/<name>/`), and a `note` that says to read `start` when no skill is loaded, and
  that a loaded skill naming another suite teaches another contract.
- **The suite is the one that entered canon last.** Suites succeed and do not supersede, so an
  earlier suite's manifest stays living; the order in which the suites first landed tells them
  apart. A later edition of an older suite's manifest does not make that suite the newest.
- **`suite`** (config) names the suite when that is not the one meant. A name canon holds no living
  manifest for is said in the answer.
- A canon with no manifest gives no pointer.
- New `arrival_pointer_test.py`.

### `canon_diff` shows a retirement as one line

`canon_diff` returned every changed entry as a pointer, a retired one among them, so a returning
seat read a retirement as one more changed entry. The request Cairn carried, taken by the
practitioner as designed (2026-11-28):

- **An entry retired since the seat's last reconcile comes as one line** in `retired`: its `path`
  and `superseded_by`. It has no pointer in `changed`. The line is computed from git over the range
  the call already diffs, so it covers every retirement ever landed, and nothing is stored for it.
- **A first pull leaves retired entries out and counts them** (`superseded_left_out`). A read of
  one follows it to its living edition. The exception is a retired entry the seat holds a live copy
  of on its own perspective: that retirement comes as a line, because it makes the copy stale.
- **`include_superseded=true` returns every pointer,** as before.
- **A cursor that canon's history does not hold is answered as a first pull,** and the note says
  so. It answered an empty diff before.
- An entry that was already retired at the seat's cursor and changed again comes as a full
  pointer. A land must never make that change; the diff shows it if one ever did.
- New `diff_retirements_test.py`.

### A land holds the pair: two rules at the stage and at the land

In the first deployment's canon one retirement landed six lands after its successor; for those six
canon states a read of the old entry returned it as live. And once a retirement also changed 13
lines of the entry's body, which the console's preview showed the same way as any retirement. The
practitioner's rule (2026-11-21, taken as designed on 2026-11-28): an entry is retired in the same
land as its successor. Two rules now run on the tree a land would make, at the stage before a code
is used and again inside the land, for both ways to land.

- **Rule A, the pair, in both directions.** For every edge that touches a path the land adds or
  changes: a `supersedes` edge between two entries is answered by the old entry's `superseded_by`,
  which holds exactly that one path; an entry the land retires names exactly one successor, an
  entry in the land whose `supersedes` names it; following `superseded_by` from it reaches a living
  entry and meets no path twice; and no entry names itself.
- **Rule B, nothing else changes.** A path canon holds is the same, byte for byte, in the tree the
  land would make. The one exception is a retirement: two envelope lines, as `retires` writes them.
  An entry canon holds as retired never changes again.
- **A land adds no entry under `messages/` or `vantages/`.**
- **What this closes:** a successor that lands without its retirement; a second living successor
  of one entry; a retirement that names an entry which does not supersede it, or two entries, or a
  chain that leads nowhere; a body changed at a held path; an envelope rebuilt by the two-write
  form; a retirement undone.
- **`proposal_append_entry` refuses an append at a path canon holds,** with the fix: the new
  edition goes to a new path with `retires`. So the two-write form ends inside a proposal; it
  still works on a seat's own perspective. It also refuses the domains `messages/` and `vantages/`.
- **Both previews run the rules.** `proposal_preview` and the console's preview return
  `would_refuse` (each refusal with its fix), `retires` (each retirement, with the retired entry's
  author and the seat that proposes it), and `open_supersedes` (each `supersedes` edge the land
  adds to a path that is not there: outside rule A, and permanent once landed). The console prints
  "retires X, superseded by Y" with both names, and does not offer a land the rules refuse. When
  the merge conflicts the rules are not run.
- **A land prepared on an earlier canon is refused first,** as "canon moved since this land was
  prepared": every other check reads the candidate against canon's tip.
- The rules bind new lands. An entry pair that landed before them is not checked again unless a
  land touches it.
- A proposal open when this ships that carries a two-append retirement is refused at the stage,
  with the fix; its seat retracts the old path and appends the successor again with `retires`.
- New `land_rules_test.py`; `rules_test.py` checks the append rule alone (twenty-one rules now).

### One write supersedes whole: `retires`

To supersede an entry a seat made two writes: the new entry, then the old entry sent again with
`status='superseded'`. The second write rebuilt the old entry's envelope from the call. A field the
seat did not send again fell to its default, and the server's pins were stamped again: every
retirement in the first deployment's canon changed them, and one lost its tags, its references and
its `supersedes`. The practitioner (2026-11-21, 2026-11-28): one operation, "kind of like author
and vantage in one operation".

- **`entry_write` and `proposal_append_entry` take `retires`:** the paths of the entries this one
  retires. One commit writes the new entry, adds each path to its `supersedes`, and retires each
  old entry. The seat does not send an old body, so an old entry cannot change in its hands.
- **A retirement changes two envelope lines and nothing else.** The `status` line reads
  `status: superseded`, and one line `superseded_by: [<the new path>]` is added after `supersedes`
  (after `references` when there is none). Every other line stays, the server's pins and a state
  update's `tick` among them, and every byte after the envelope is the same. The server reads the
  result back before it writes it.
- **On a perspective it retires the seat's own copy.** Canon's entry is retired at a land: the seat
  passes `retires` again when it appends to a proposal. A path that is not on the perspective is
  refused, with that fix.
- **In a proposal it acts on an entry canon holds, or one the proposal added.** For an entry canon
  holds, canon's copy must be the one the proposal was cut from; if it landed or changed since, the
  refusal says to open a new proposal. A seat may retire an entry another seat wrote: no body is
  sent, and the practitioner sees the retirement at the land (ruled 2026-11-28).
- **An entry is retired once.** Naming an entry that is already superseded by another is refused,
  with the way to its living edition. The same pair sent again leaves the old entry as it is.
- Refused in form: the entry's own path, a path under `messages/` or `vantages/`, a path that holds
  a comma, a bracket or `---`, and `retires` on a proposal's narrative.
- The two-write form still works. The next change makes a land refuse it.
- **The refusals name `retires`.** A changed body at a written path, and a `status` that is not one of
  the two, were refused with the two-write form as the fix. Both now give `retires`.
- New `retires_test.py`; `rules_test.py` checks the rules alone (twenty now).

### A proposal is a bid for one number

Until now a seat typed its log entry's number twice, as the file's name and as `seq`. When another
proposal landed first the number was stale, and the seat had three steps: reconcile, retract the
old log entry, and append a new one with the narrative sent again. The practitioner's rulings
(2026-11-28 and 2026-11-29): the server writes the number; a proposal is a bid for it; and a bid
that lost is offered again only after its seat has read what landed, with a note.

- **The server names and numbers a proposal's narrative.** Append it with `domain='meta/log'` and
  `slug=''`: it is written at `meta/log/<next_seq>.md` with that `seq`. A `slug` or `seq` the seat
  sends is not used, and the answer says so when it differed. So a client on the earlier skill,
  which sends both, keeps working, and can no longer send a wrong number.
- **A proposal holds one narrative.** Appending it again replaces it in the same commit.
- **The narrative is the proposal's bid** for that number. `proposal_list` returns each open
  proposal's `bid` (the number, the narrative's path, the proposal's hash, and `stale`), `bids`
  (the open proposals grouped by number) and `next_seq`. `proposal_preview` returns `bid` too.
- **A bid is stale when another proposal lands at its number.** A stale bid is not staged, as
  before: the stage refuses it before a code is used. A plain append of its narrative is refused
  too, with the fix.
- **New call, `proposal_rebid(proposal_id, note)`: a stale bid is offered again.** The server moves
  the narrative to canon's next number as it is; nothing is typed again. It needs a reconcile with
  canon's tip, the proposal's creator, and a note that says what the seat read and whether the
  proposal changed. The note is kept on the narrative's envelope as `offered_again`, so it lands in
  canon with the log entry; the preview and the stage's answer show it. This is the 30th tool.
- **`proposal_preview` gives a stale bid's creator what to read first,** as `since_bid`: the canon
  the bid was made against, canon now, each land in between with its log entry and the place of
  the creator's own reconcile report for it, and the entries those lands changed that the proposal
  also touches.
- **The proposal keeps its name.** The hash is the identity of the bid where the gate acts: a stage
  pins one commit, and the land names it by its hash, as before.
- A proposal from before this rule that holds a hand-numbered log entry, or two, is brought to one
  narrative at canon's next number by `proposal_rebid`.
- The switch that frees a scratch server from the reconcile requirement never frees a re-bid.
- New `bids_test.py`; `rules_test.py` checks the rules alone (nineteen now).

### A seat's tick: declared once, and the next number is expected

A seat declares its own clock and the server never moves it. Until now the server checked a tick's
form and nothing else. It now holds a new tick to the seat's own declared trail (the practitioner's
rulings, 2026-11-28 and 2026-11-29). The conventions' clause 4, "the server surfaces and never
validates", takes a new edition with the next suite. No call changes its shape.

- **A number the seat has declared is refused.** "::2 is already declared, at state/second.md. A
  seat never declares a number twice: a correction is declared forward ...". Sending it again
  frees nothing. This is the one hard rule.
- **The next number is expected; any other is warned about once.** The next number is the first
  one after the seat's last tick that it has not declared. Another number is refused the first
  time, with the last and the next in the refusal: "::5 is not your next number. Your last tick is
  ::2 (state/second.md), so the next is ::3. Send tick='3'. To declare ::5 on purpose, send the
  same call again: this warning is given once." The same number sent again is accepted. The server
  never picks the number.
- **The warning is a row in the audit log** (`tick_warning`), and the seat's most recent one is
  what the server remembers. It frees that number against that last tick, and nothing else: a
  warning about another number, or a new tick in between, and the seat is warned again. A server
  with no audit log remembers nothing and gives no warning.
- **"Last" is the tick declared most recently, not the highest.** A seat that declared a wrong
  number is warned once on the way back, not at every tick after it. After a deliberate step back,
  the next number follows the step.
- **A tick belongs to the first write of its entry.** A path written again keeps the tick it has,
  when the call gives none: a retirement sends the body again, and until now it dropped the number
  unless the seat sent it too. A call that gives another tick for a written entry, or a first tick
  for one written without, is refused (the conventions' "no back-fill").
- **The server reads the `tick` field only.** A label declared in prose is not seen. A seat with no
  tick in the field has no last and is held to nothing; a seat whose field is behind its prose
  is warned once. The join still holds a new seat's first tick to 1.
- **`seat_state` returns the standing:** `last_tick` (the tick and its entry), `next_tick`, and
  `state_line`, the line a seat ends its turns with, filled in from the field, the perspective's
  tip and the canon the seat reconciled with. A state update's answer carries the same three.
  Before a seat's first tick the line is the canon clock alone.
- **One stored form for a tick:** lower-case hex with no `::` and no leading zero. `0x1a`, `1_0`
  and a signed number were accepted before and are refused now.
- A reconcile report never carries a tick. Each refusal is audited with its reason, and a tick
  that came through after its warning is recorded with the tick it left.
- New `tick_rule_test.py`; `rules_test.py` checks the rule alone (eighteen rules now).

### The unstage has an owner

- **A stage records the seat that relayed it.** `proposal_stage` takes an optional `seat`, the
  relaying seat's own name. The stage's audit row and its answer carry it as `relayed_by`. The
  practitioner is still the actor of the stage: the code is theirs.
- **Only that seat, or the practitioner's console, unstages it.** Another seat's
  `proposal_unstage` is refused: "p-1 was staged through r2. Only r2, or the practitioner at the
  console, unstages it ...". The suite's relay file has always said this; the server could not
  enforce it, because the stage call carried no seat. The refused attempt is audited as
  `airlock_revert_denied`, and the stage stands.
- **Unstaging stays free.** It needs no code, for the seat that owns it.
- **A stage that names no seat behaves as before:** any seat may unstage it. So a client on the
  earlier skill, which calls `proposal_stage(proposal_id, code)`, is unaffected.
- **The name must be a seat that is here, in its exact casing.** A near miss or an unknown name
  is refused before the airlock is asked, so the practitioner's code is not spent.
- **The name is under the binding guard.** The two relay calls carried no identity parameter, on
  purpose: they sat outside the guard by shape. The land still carries none. The stage's `seat`
  is optional, and when it is given on a process bound to a seat it must be the bound seat
  (strict: refused, the code not spent; witness: recorded). Nothing is learned from it: a relay
  never binds a process. With binding off, the name is recorded as claimed, like every seat name
  there. The practitioner's ruling, 2026-11-29; `binding_test.py` pins the new shape.
- New `unstage_authority_test.py`; `rules_test.py` checks the name rule alone.

### The look before the first code

The first code froze a proposal the practitioner had not yet been read, and since the code is
checked first, a stage the server refused spent the code. The practitioner's design (2026-11-30):
the proposal is looked at as it sits in the airlock with the outer door still open, with no code;
the first code closes the outer door, and is spent then.

- **`proposal_preview` is the look.** It gains `stage_would_refuse`: every reason a stage would be
  refused now (the proposal is staged already, it conflicts, it would remove a canon path, its
  log entry or its bid is wrong, the land rules refuse it, the relay is closed). When the list is
  empty, a stage needs only a right code. The reasons come from the stage's own check, so the
  look and the stage cannot disagree.
- **`tree` binds the look to the stage.** The preview returns `tree`, the name of exactly what a
  land would hold as the proposal stands; the same contents always give the same value.
  `proposal_stage` takes it as `tree`, freezes that and nothing else, and is refused when the
  proposal or canon changed since the look: "what p-7 holds now is not what was looked at". That
  refusal spends the code, as every stage does.
- **`tree` is optional for now.** A stage without it works as before. The stage's audit row
  records `looked`, so the practitioner can see when every seat gives it; it is to be required
  later.
- **The look freezes nothing and needs no code.** The proposal can still change while the door is
  open; the stage freezes it.
- `proposal_stage` also returns `tree`, what it froze.
- `stage_answer_test.py` checks the look and the bound stage; `code_guard_test.py` checks that a
  closed relay is one of the reasons.

### The stage answers with what it froze

A seat that relayed a stage read back the staged oid, the changed paths and the log number, and had
to make a second call, `proposal_preview`, to learn what the land retires. The practitioner's rulings
(2026-11-30): the stage's own answer carries those lines; the seat reads the same lines the console's
preview shows; and it reads them in full.

- **`proposal_stage` also returns `adds`, `modifies`, `attributions`, `retires` and
  `open_supersedes`,** as `proposal_preview` gives them for the proposal it has just frozen. `retires`
  has both names: who wrote the entry and who proposes to retire it. Each field is always there; an
  empty one means there is none.
- Nothing else in the answer changes, and nothing is checked that was not checked before.
- New `stage_answer_test.py`.

### One call for each code, and a limit on wrong codes at the relay

The two relay calls had no limit on wrong codes. A call refused before its code was checked left
the code good for another call, and one code could stage one proposal and land another. The
practitioner's rules (2026-11-30): a code is good for one action; the server checks the code
first; a fail is a code the server checked and found wrong; fails are counted at canon's clock.

- **A code is good for one call.** The server remembers every code that reaches `proposal_stage`
  or `proposal_land` for 120 seconds (`guard_window_s`; a code lives 90) and refuses it inside that
  time, whatever the first call did: "This code reached the server 14 s ago, and a code is good for
  one call." After the window the value is forgotten, and the same six digits are a new code.
- **The code is checked first.** Until now the proposal was checked first, so a stale bid, a
  proposal that could not be staged, a land before the review floor and a mistyped seat name were
  refused "before the code is used". Now the code of every call that reaches the relay is spent,
  and the refusal for a mistyped seat name says so. A call the binding refuses (a process bound to
  another seat) never reaches the relay, and its code is not recorded, as before.
- **A fail is a call whose code the server checked and found wrong.** Nothing else counts: not a
  call that carried no six digits, not a code sent twice, not a right code whose action was refused
  or failed, not a call the server never answered.
- **Two limits, at canon's clock.** Five fails from one seat (`guard_seat_limit`), or 25 from all
  callers (`guard_canon_limit`), close the relay at this canon clock. While it is closed no code is
  checked, so a caller that guesses learns nothing more. A land moves the clock and opens it; so
  does `stasima-admin guard --clear`. `proposal_unstage` needs no code and is never closed.
- **The seat's limit counts only a caller the server can check:** the seat a process is bound to.
  A shared http service runs with binding off and resolves no caller, so there only the canon's
  limit applies. A name a call claims is never counted, so no caller closes the relay for another
  seat.
- **Each call leaves one row in an operational table** (`guard.sqlite`, beside the audit log; no
  backup or mirror carries it): when it arrived, which call, the caller, the canon and its clock,
  and three marks the server sets in turn. `is_code`: six digits arrived. `valid`: the code was
  right; empty means the code was never checked. `done`: the action succeeded; empty means the
  server gave no answer. `valid` is written in the same transaction as the check, before the server
  answers or acts, so a caller that drops the call after the check cannot hide a wrong guess.
- **The table holds labels, not names, and no code.** The seat, the canon and the clock are keyed
  hashes: the built-in key gives the same label on every server, and `guard_label_key` sets your
  own. The code is a value keyed with the airlock's secret, erased when its window has passed.
- **`practitioner_attention` counts a closed relay** as one item, until the practitioner opens it.
- **The audit log** keeps a `totp_reject` row for each wrong code, as before, now with the count;
  `relay_closed` when a limit is reached; `relay_cleared` for the console's clear.
- **The airlock: a window it accepted is used once, to stage or to land.** It was once for each
  purpose, so the window that staged one proposal could land another. Not changed: a code the
  sign-in page accepted is still good at the airlock for the rest of its 90 seconds (the page
  already refuses a code the airlock accepted). Sign-in is to have its own generator.
- **Console:** `stasima-admin guard` shows the limits, the count and the last calls; `guard --clear`
  opens a closed relay.
- New `code_guard_test.py`. Three tests held the earlier order and change with it:
  `airlock_test.py` (the content-binding check has its own fresh code), `unstage_authority_test.py`
  and `rules_test.py` (a mistyped seat name spends the code).

### An entry's type and status

Both were free text. Measured on the first deployment (2,198 entries, 2026-11-29): 197 of 211
hand-written entries under `state/` were typed `kno`, and 13 of 95 entries under `argot/` were typed
`kno` and so were missing from the dictionary. Every `status` was `active` or `superseded`.

- **The path decides the type where it can.** Under `state/` the type is `state`, under `argot/`
  it is `arg`, under `meta/log/` it is `log`, and under the orientation folder it is `ori`. The
  server sets it and the call's value is not asked for (the practitioner's ruling, 2026-11-28).
  A proposal's log entry no longer needs `type='log'`.
- **Elsewhere a given type must be one the deployment has:** `kno`, `ref`, `map`, any type one of
  its entries already carries, and any the practitioner lists in the config (`entry_types`). A
  mistyped type is refused with the list; before, it made a new type in silence. Leaving `type`
  out still gives `kno`.
- **A type that a path decides or a tool writes is refused anywhere else:** `arg` outside
  `argot/`, `msg` by hand, and so on. A copy from another canon keeps its source's type.
- **`status` is `active` or `superseded`.** Any other word is refused, with the way to retire an
  entry. Search returns only `active` and a read follows only `superseded`, so another word hid an
  entry from both.
- Entries already written keep the type and status they have.
- New `type_and_status_test.py`; `rules_test.py` checks both rules alone.

### A pointer that does not resolve is written, and said

- **A write reports the pointers it could not resolve.** `entry_write` and `proposal_append_entry`
  return `unresolved_references` and `unresolved_supersedes`; `message_send` returns
  `unresolved_coordinates`. Each is {pointer: what the server found}, and is absent when every
  pointer resolves. Before, any string was accepted in silence, and a mistyped one was found by the
  first reader to follow it. An envelope cannot be changed afterwards, so the writer is told at once.
- **Nothing is refused for it.** A proposal may name an entry it has not appended yet.
- **The finding says where the path is held, when it is held somewhere:** on another seat's
  perspective ("a bare path names your own entry or canon's, never another seat's"), or in a canon
  this deployment copies from, with the address to use.
- **An address is checked where the server can check it.** `<Source>[/<Seat>][@<commit>]:<path>`
  is resolved on this deployment, or on a copy source. An address the server cannot check says so.
- **`proposal_preview` lists what a land would hold unresolved:** `unresolved_references` and
  `unresolved_supersedes`, by entry, against the proposal as it stands and canon.
- New `unresolved_report_test.py`; `rules_test.py` checks the rule alone.

### A message's header is checked at the send

Two conventions the server accepted in silence are now rules.

- **A recipient is an exact seat name.** A name that differs from a seat's only in case or by
  spaces around it is refused, and the refusal gives the name as the seat holds it: "recipient
  'tilth' is not a seat here, and 'Tilth' is ... send to 'Tilth'." Before, the message was sent to
  an inbox nobody reads.
- **A name no seat holds is sent, and said.** A message may wait for a seat that has not arrived,
  so it is not refused; the answer carries `no_seat` with those names and a `note`. The
  practitioner's inbox is a known name. An empty list of recipients is refused.
- **`supersedes` retires only the sender's own earlier message.** A path that is another sender's
  message, no message at all, or the message itself is refused. Before, it was accepted and then
  ignored at every read, so the sender never learned the edge did nothing.
- A refusal writes nothing and is audited. New `message_checks_test.py`; `rules_test.py` checks
  both rules alone.

### Inside the server: storage separated from the rules (no behaviour changes)

The back end was one function that held the rules and the storage steps together. This begins
to separate them, so that how an entry is stored can change in one place.

- **One module knows how an entry is stored.** `stasima/entry_store.py` is the only server module
  that calls the entry serialization. Every other module asks it for an entry and is given the
  envelope and the body, or hands it entries and it makes the files.
- **Storage is one object.** `EntryStore` holds the git store, the map index and the audit log.
  The helpers that read at a commit, write the audit row, index a row, pin an envelope and commit
  under compare-and-swap moved to it from the back end's one function.
- **One place commits and indexes a write.** `EntryStore.write` commits entries and then indexes
  them. The five handlers that write hand it entries as (path, envelope, body). The audit row is
  still each handler's, written after the write returns: git, then the map, then the audit log.
- **`layering_test.py` holds these lines.** It fails if another server module reads or makes the
  stored form, or if the back end commits or indexes for itself.
- One difference in order, with no effect a caller can see: a write that carries a vantage
  indexed the vantage after its audit row; both entries are now indexed before it.
- **The rules are a module of their own.** `stasima/rules.py` holds what a call must pass before
  storage is asked for anything: the authorization check, the name that differs only in case, the
  thread's form, the join, reconcile before a proposal, the body that never changes, a proposal's
  staged and closed states, the tick's form, a log entry's number and name, attribution for
  another seat's work, and whose entry a vantage is on. Each is one named piece that returns or
  refuses with the fix. They moved unchanged from the back end's one function, which is now
  1,164 lines from 1,417.
- **`rules_test.py` checks each rule alone**, with no server, no git and no client. The handlers'
  tests still reach the same rules through tool calls.

## 0.3.4 — 2026-11-28 (a vantage belongs to its author's own entry; the server fills in what the path decides; one form for a seq; with copy with lineage, the word search and the land fixes, none of which had a version)

*0.3.1 to 0.3.3 were not used. Three changes went into the main branch after 0.3.0 with no release:
the land fixes, the word search, and copy with lineage. The numbers are left for them.*

### Vantages

- **A vantage is its author's, on its author's own entry.** `vantage_write` refuses either `kind`
  on an entry another seat wrote. Before, `kind='reconstructed'` was accepted there. The ruling
  (the practitioner, 2026-11-28): a vantage is the writer's look inward, joined to the entry the
  writer sent, and it is worth something only beside that entry. A seat has authority over its own
  branch, and that includes the vantages on its entries. To take a position on another seat's
  entry, write an entry of your own that references it and give that entry its vantage; to change
  the author's mind, send a message. The refusal says this. `kind='reconstructed'` stays for a
  seat's later reading of its own older entry.
- **An entry's read shows its author's vantages only.** `entry_read(with_vantages=true)` listed
  every vantage that named the path. A path names one entry per seat (every join that takes the
  taught slug is `state/first-standing.md`), so one seat's join listed another seat's vantage as
  confirmed on it (Tilth's finding, as the second seat on a new deployment). Now a read of a
  perspective shows that seat's vantages, and a read of canon or of a proposal shows those of the
  entry's author.
- **`vantage_list` says whose entry.** Each row gains `entry_ref`: the seat whose entry the vantage
  is on, or `canon`. `entry` with `author` lists one entry's vantages. A vantage written on another
  seat's entry before this version stays on its author's branch and lists there, with an empty
  `entry_ref`; it no longer shows on that entry's read.
- **The Eurotas skill text is behind on this.** Its `author.md` and `recover.md` still offer
  `kind='reconstructed'` on another seat's entry. A seat that follows them is refused, and the
  refusal carries the fix. The next suite corrects the text.

### Changed

- **Under `state/` the server sets `type` to `state`.** The join call as taught carries no `type`,
  so a join written by it was type `kno` (Tilth's finding). Where the path decides a field, the
  server fills it in (the practitioner's ruling, 2026-11-28). Entries already written keep the type
  they have.
- **A seq prints in lower case everywhere.** `canon_state`'s `display`, a land's `display`, the
  admin `status` and the cockpit menu printed `::3B`, while `seq`, `next_seq`, the log path and the
  state tag were lower case (Sounding's finding). All are lower case now: `::3b`.
- **A miss names a copy source that holds the path.** `entry_read` on a path this deployment does
  not hold now adds where a configured copy source holds it, in its canon or on a seat's
  perspective there, as a `copy_from` address. "Held in the source" no longer reads as "does not
  exist" (Tilth's finding). A source that cannot be read names nothing.
- **`SETUP.md` pointed a client at the wrong skill.** It named Eurotas as current and then gave
  `skills/aous/` as the folder; it gives `skills/eurotas/` (Sounding's finding). The count of test
  files, which had gone stale, is removed.
- **An audit append waits longer for another process's lock.** The service, the cockpit and the
  admin command open one audit file. A writer waited 5 seconds for the lock and then failed with
  "database is locked". The wait is not a queue, so writers that keep taking the lock can hold
  one off: measured, a single append waited 1.9 s with three processes writing and 4.97 s with
  eight, and a CI runner failed at three. An append follows its write into git, so a failed
  append is a write git holds and no row records. The wait is now 30 seconds. A new test holds
  the lock for 6.5 s from another process and requires the append to wait and succeed.

### Copy with lineage

- **A write can copy a body from another canon.** `entry_write` and `proposal_append_entry` gain
  `copy_from`: `<Source>:<path>` for a canon entry, `<Source>/<Seat>:<path>` for an entry on a
  seat's perspective. The call sends `body=''`. The server reads the body from the source
  repository, so the text does not pass through a seat and cannot change on the way. A deployment
  names its sources in the config (`copy_sources = ["Rehearsal=C:/path/rehearsal.git"]`) and only
  reads them. The title and tags come from the source entry when the call leaves them empty, and
  the type when the call leaves it at its default; `references` and `thread` never do, because
  they name things in the source. No tool is added: the wire stays 29 tools. A source's canon is
  read at `refs/heads/main`.
- **Only a living entry is copied.** A retired entry is refused and the refusal names its living
  edition. A message, a vantage or a reconcile report is refused: each is the server's record of
  an act and stays where the act happened. A proposal's log entry is never a copy, and neither is
  a state update (`copy_from` is refused under `state/`): each is a statement made for its moment.
- **The body is the source's body exactly.** The first line's indentation is kept (an ordinary
  read strips it, and an indented first line is a code block). A source file that is not valid
  UTF-8 is refused, not altered. A byte-order mark does not hide the envelope, and a file with no
  envelope is refused.
- **`provenance`: a new envelope field that the server writes.** No call can supply it. It is a
  path, read like an AS path: the canon where the text began, then each canon it was copied from
  in turn. Each item is one hop, `<Source>@<commit>` (or `<Source>/<Seat>@<commit>` for a seat's
  perspective), with the full commit id of that ref when the copy was made from it: a pin, never
  a range. The first hop, the origin, always carries the entry's path there. A later hop carries
  a path only when the entry's name changed there; with none, the name is the one before it. A
  copy adds one hop to the end of the path its source carried and changes nothing else. So every
  hop holds the entry's body exactly, and the sourcing holds through any number of copies.

  ```
  provenance: [Rehearsal@9b9c767c…:technical/orientation/syntax-v4.md, Debut@4f1d2a7b…:technical/orientation/syntax.md, Third@77aa01c3…]
  ```

  That text began in Rehearsal as `syntax-v4.md`, was `syntax.md` in Debut, and kept that name in
  Third. What the entry replaced at its source is not listed: a retirement is an act in a canon
  and its record stays there, one read from the last hop. (A first form listed those editions
  too, with a depth and a relation on each item. A reader given no rule took every item as a
  statement about the entry itself. The path holds only hops, of which that is true.)
- **No path means original.** An entry with no `provenance` was written in the canon that holds
  it. The field appears as the consequence of the first copy, and a canon joins an entry's path
  only when the entry is copied from it.
- **The default is no name change.** With `copy_from`, an empty `domain` and `slug` keep the
  source's path, so a name never changes by a slip in retyping it. Giving both renames the copy,
  and the rename shows in the path when the entry is copied onward.
- **The true author travels with the text.** The server writes `origin_author` from the source's
  record: the seat for a perspective; for canon, the seat on the commit that first wrote that body
  at that path (git's author field; an entry seeded at the bootstrap is the practitioner's); and
  for a copy of a copy, the author the first copy recorded. Where the source names no author,
  none is written. No call can set the author of a copy: an `origin_author` that differs from the
  record is refused.
- **Inside a deployment the lineage follows the text.** A body the deployment already holds as a
  copy keeps that copy's `provenance` and `origin_author` when it is written again without
  `copy_from`: a retirement at the same path (a re-write builds its envelope again from the call),
  or a seat proposing what it first copied to its own perspective. A copy can also be retired with
  `copy_from` again in place of the body.
- **A replay reports the first write.** A call repeated with the same `op_id` returns what git
  holds and does not read the source again, which may have moved or retired the entry since.
- **The source shows at the gate.** The practitioner's `preview` (the admin CLI and the cockpit)
  lists each copied entry with its source and author under `copies`. `proposal_preview` gives
  `copy_of` beside the names in `attributions`; `canon_state` lists `copy_sources` when the
  deployment has any.

### Search

- **Search finds an entry by its name.** `entry_search` gains a word leg: a full-text index (SQLite
  FTS5, `stasima/lexical.py`) kept inside the map index. The query found as a phrase in a title, a
  tag, or a path ranks first (`match: "name"`), then entries holding every word, then any word, each
  ranked with a word in a name-bearing field above the same word in a body. From Repose's fresh-seat
  finding (2026-11, Rehearsal ::21): under the stub embedder, none of seven name queries returned the
  named entry. On a copy of that index the same queries now return it at ranks 1 to 4, in about
  30 ms. The stub embedder no longer ranks when the word index exists; it was a 64-bucket word match
  with no notion of a rare word.
- **The meaning leg merges by rank.** With a real model configured (`embed_backend =
  "local-server"`), hits from both legs are fused by reciprocal rank (`stasima/search.py`), so no
  score floor has to separate them; a name match still leads. The floor (`search_score_floor`,
  `below_floor`, `include_weak`) is now the meaning leg's alone. The response says which legs ran:
  `mode` is `words`, `words+meaning`, `meaning`, or `approximate` (no FTS5 and no model).
- **One entry is one result.** An entry is a body at a path. Held on several refs, it returns
  once, canon's row standing for it, with `holders`. The same body at another path is another
  entry and keeps its own name. An entry canon has retired no longer returns through an unflipped
  copy on a perspective unless `include_superseded=true`; an entry moved by supersession is found
  at its live path; and when every match was withheld this way, the answer's note says so.
- **A full answer.** Copies and retired editions leave the answer after the legs return, so the
  legs are asked again, for more, until the answer holds `limit` results or neither leg has more.
- **Additive on the wire.** `entry_search` takes `tags` (entries carrying every tag; with no
  `query`, a listing) and `query` becomes optional; an empty question and an unknown `scope` are
  refused with the fix. Each result gains `match`, `holders` when more than one ref holds the
  entry, and `similarity` when the meaning leg scored it. For a word match `preview` is the
  passage that matched; for a meaning, tag, or approximate match it is the entry's opening.
  `score` is now the fused rank value. The order of the list is the ranking (a name first);
  `score` compares results of the same `match` in one list and means nothing across lists.
- **The index keeps itself.** Three triggers on `map_entries` mirror every write into the word
  index, so a process running older code still feeds it; every start levels the two tables. An
  index from before this change fills on first open (0.6 s for 2,177 rows) with no `reindex`.
  `map_entries` gains `body_hash`; a row written by older code lacks it, and the next search fills
  it, so both entry rules hold without a restart.
- **A tag in any script.** Tags are stored in their own letters, so a tag is a name whatever its
  script, and the `tags` filter matches a tag that JSON would escape (a non-ASCII letter, a quote,
  a backslash). Rows older code wrote with `\uXXXX` escapes filter at once and are rewritten at the
  next start. A query is read as the tokenizer reads an entry: decomposed accents and a capital
  such as `İ` no longer split a word.
- Test: `search_test.py` (Repose's table as the fixture; the merge; a full answer; upkeep; two
  searches at once; the wire). `audit_test.py` and `map_index_test.py` each run two readers at once.

### Fixed

Defects in 0.3.0, found while reviewing the search work and then this fix. None was triggered on
the live deployment; each is reproduced by a test (`land_resilience_test.py`, `audit_test.py`,
`map_index_test.py`).

**The land**

- **A land that has moved canon is never reported as failed.** The land routine had no handler
  after the merge. When a later step raised, canon had moved and the state tag was set, but no
  audit anchor was written and the caller was told "not landed". Now everything before the merge
  may refuse a land and nothing after it may: the audit row, the state tag, the index and the
  anchor each run on their own, and a step that fails is named in `warnings` on the land's
  result, in the cockpit, and on stderr. The store no longer raises while describing a merge it
  has already made, and a closed stderr no longer turns a warning into an error. `OPERATIONS.md`
  says what to do for each step.
- **The audit row of a land is tried three times.** It is the one record of who approved a land,
  and nothing rebuilds it from git.
- **A missing state tag stops the next land instead of letting it rewrite history.** If the tag
  step fails, canon's seq does not advance. The next proposal could then land at the same seq
  and replace the earlier land's log entry. The validator now refuses a log entry at a path canon
  already holds, and the warning carries the `git tag` command that repairs it.
- **A diff that git could not make is a named failure of the index step**, not a land that
  changed nothing.

**The envelope**

- **A title or a subject that begins `[` and ends `]`.** The parser read every bracketed value
  back as a list, for any field. `[draft] A rule [v2]` was accepted at the write, made the land's
  index step raise, and stopped every later `reindex` at that entry with the index already
  cleared. Only the list fields (`entries.LIST_KEYS`) read back as lists now.
- **A value that holds `---`.** The parser cut the front matter at the first `---` anywhere, so
  a title `Before --- after` (or a slug `a---b` used as the title) lost every field after it,
  the status among them, and the body began inside the envelope. The front matter now closes at
  a line that is `---`. All 2,202 entries of the live deployment parse as before.

**Paths**

- **A path that holds a space.** The store split git's list of changed paths on whitespace, so
  `technical/two words.md` became two paths that do not exist and the land's index step raised.
- **A path outside ASCII.** git quotes such a path unless asked not to. A land indexed
  `technical/café.md`, and the next `reindex` skipped it without a word. Every listing of paths
  now reads git's NUL-separated form (`changed_paths`, `list_paths`, `list_tree`, the merge
  preview's added and modified lists).
- **A name that holds a newline put the blob reader out of step.** The reader keeps one
  `git cat-file --batch` child and sends one request per line. A slug with a newline was two
  requests for one answer, and every read after it returned the answer before it — another
  entry's body — until the process restarted. Such a name no longer rides that child.

**The index and the audit log**

- **`reindex` sets one entry aside instead of stopping.** An entry the index cannot take is named
  and every other entry is indexed; the command then exits non-zero. Before, the rebuild cleared
  the index and stopped at the first such entry. It also asks the embedder one question before it
  clears, so an embedder that is down leaves the index as it was.
- **Two reads at the same moment could exchange rows.** The map index and the audit log each
  share one SQLite connection across handler threads. Python's statement cache is keyed by SQL
  text, so two threads asking the same question shared one prepared statement: one could be
  handed the other's rows (in the audit log, another seat's canon cursor) or an error. Both
  connections now open with `cached_statements=0`. Measured before the fix, with two threads
  released together: 189 of 2,000 paired reads wrong or failed on the audit log, 2,815 of 4,000
  on the inbox.
- **Two processes appending to the audit log could take the same seq.** The service, the cockpit
  and the admin CLI open one file; the tail read and the insert were not one transaction, so the
  later insert failed (`UNIQUE constraint failed: audit_events.seq`) on a write that had already
  reached git. An append is now one transaction that takes the write lock first.
- **`message_inbox` for a seat whose name JSON escapes** (a non-ASCII letter, a quote). The
  SQL prefilter looked for the raw name in the escaped column and never matched.
- **The cockpit's land line** prints the anchor's head, or `NOT anchored`; it printed the start
  of a Python dict.

**Found beside the copy work, by its review**

- **A commit's trailers could be written by a caller.** An `op_id` that held a line break put
  lines of the caller's choosing into the commit message, an `instance-id` naming another seat
  among them, and the trailer reader returned the first match. An `op_id` must now be one line,
  and a trailer is read from the end of the message, where the server writes its own.
- **A path was read as a pattern in an entry's history.** The history of `technical/v[12].md`
  also carried the commits of `technical/v1.md`, so the index could credit one entry to the
  author of another. The path is now taken literally.
- **The proposal's log checks were keyed on `domain`.** `domain='meta'` with `slug='log/1'` is
  the same path as `domain='meta/log'` with `slug='1'` and skipped the seq and slug checks until
  the land. They are keyed on the path.

## 0.3.0 — 2026-09-05 (Eurotas: the plain-language contract and register — every tool renamed into `<family>_<verb>`, `instance_id` → `seat`, a class on every tool, the sixth suite generated from canon ::20; reviewed by Tessera, Lintel, and Hesper before landing)

### Added after the try-on, before the tag

- **The service keeps a log.** The cockpit's `s` now sends the service's stdout and stderr to
  `<http toml>.log` beside its config (appended, one start marker per launch) instead of DEVNULL.
  Found the hard way: a write that got no response for four minutes on the live fleet left nothing
  to read — same process throughout, no audit row, no commit, no git call in the ledger. The next
  one leaves its trace.

- **The join gate** (the practitioner's rule, 2026-09-06): a seat's first write to its perspective
  is its ::1 state update. Until it is written, `entry_write` (to any other domain, or to `state/`
  without `tick='1'`), `message_send`, `vantage_write`, and `proposal_append_entry` are refused, and
  every refusal carries the join call; reads, `canon_diff`, and `canon_reconcile` stay open. The new
  ability first, then the rest. `seat_announce` returns `joined`, and for a seat that has not joined a
  `note` with the call. A seat with entries from before the gate is never gated. Config: `join_gate`
  (default true; off only for a scratch server). Doctrine: the reconcile still never ticks; the join is
  the seat's own state update, written as one. Test: `join_test.py`.
- **`seat_whoami` reports the surface**: `tools` carries the count and names this server offers,
  so a seat whose client dropped a tool can tell a client gap from a build gap and report it as a
  finding (parallax's fresh-seat arrival, 2026-09-06: a ghost connector in the desktop client hid
  the two tool names Aous and Eurotas share). Additive; no other field changes.


### What Eurotas is

The sixth river. Every surface a model reads is rewritten into the plain register (MOE100), and
the argot becomes an enrichment layer that points at it. The ruling record is the Eurotas
glossary (canon-bound, `technical/suites/eurotas/glossary.md`); `docs/upgrading.md` carries the
full name map.

- **Tool names.** `<family>_<verb>` for an act, `<family>_<view>` for a named read, snake_case:
  `seat_*`, `canon_*`, `entry_*`, `vantage_*`, `message_*`, `proposal_*`, `thread_list`,
  `term_list`, `server_stats`. The protocol prefixes (`kip_`, `imp_`, `vap_`, `sup_`, `map_`) and
  the scry verbs leave the wire; each becomes an argot pointer at the plain name.
- **Seat and instance are two terms.** A seat is the reserved name with its history and entries
  (a role over time); an instance is the model occupying it for a session. The wire names the
  seat: `instance_id` → `seat` everywhere; `list_instances` → `seat_list`; `bound_instance` →
  `bound_seat`; `instance`/`instances` → `seat`/`seats` in responses. The `sender` twin on
  `message_send` is gone.
- **Vantage means one thing.** `entry_write(vantage=, vantage_title=)` replaces `horizon=`;
  `vantage_write(entry=, body=)` replaces `binds=`/`horizon=`; the vantage's kind returns as
  `kind`, never as `vantage`; `vantage_list` returns `entry`, `entry_status`, and (`detail='full'`)
  `body`. `coordinates` stays: it is a stored envelope key.
- **Every tool states its class** — `replica` (a read any replica can answer, later, elsewhere),
  `process` (this server process only), `origin` (mutates a ref or the audit log; needs a live
  lane to origin), `relay` (origin plus the practitioner's code: `proposal_stage` and `proposal_land`,
  exactly the two calls that take a code; `proposal_unstage` is `origin` — it takes no code, takes
  `seat`, and records who called it, per Lintel's review). The class is the last sentence of
  each description, an MCP annotation (`read_only_hint`/`idempotent_hint`), and `meta.class`; the
  registrar carries it (`@op("replica")`, `Stacks.classes`).
- **Descriptions are Tier-1.** Third person, what and when, ≤ ~75 tokens each: the 29 fall from
  about 2,800 to about 1,850 tokens per session (chars/4 proxy); the deep teaching lives in the
  docks. Refusal texts keep naming the fix and drop the argot.
- **`docs/tools.md`** groups by family, opens with the four classes and an index table
  (tool | class | first sentence), and titles each tool with its class.
- **The review round's amendments** (Tessera, Lintel, Hesper, Vesper; 2026-09-05): `seat_whoami`'s
  description states the three binding states (`match` true / false / null); the vantage
  descriptions no longer say "context" (the collision the glossary itself flags); `proposal_unstage`
  takes `seat` and is attributable in the audit log (`airlock_revert` rows carry the caller).
- **Audit op names follow the wire** for rows written from this release; earlier rows keep the
  Aous names; the readers filter on neither set.
- Unchanged: config keys, env vars, the admin CLI, the cockpit, the store's commit format, the
  envelope keys, the entry types, the domains. `skills/aous` and `docs/docks/` stay as the Aous
  river's record; the Eurotas skill is generated from its own canon docks.

## 0.2.1 — 2026-09-05 (the suite: parallel, measured, shared helpers; CI on every push, both platforms, Node 24 actions)

- **Measured on three machines.** The same suite at `-j 4`: the build laptop (Windows) 183 s wall
  for 694 s of test time; GitHub's Windows runner 57 s / 213 s; GitHub's Ubuntu runner 12 s /
  39 s. Same tests, same parallelism — the spread is git subprocess spawn cost and nothing else,
  roughly eighteen to one between the laptop and Linux. Recorded so nobody optimizes the store for
  a cost that Linux does not pay.

- **The suite runs in parallel, times itself, and takes filters.** `run_tests.py` runs the 24
  standalone tests four at a time by default (`-j N`; `--serial` is the old behavior) and prints
  each test's wall time plus the three slowest: on the build machine 183 s of wall for 694 s of
  test time, against ten-plus minutes serial. `-k <substring>` (repeatable) runs one test or one
  family. The measurement it produced: the cost is git subprocess spawns — the three slowest tests
  are the ones that commit most — at roughly a quarter second per spawn on Windows, which is a
  store-level fact for a later window, not a suite one.

- **`_testkit.py` — the suite's shared helpers.** The result reader (`payload`), the refusal
  readers (`is_err`, `err_text`, `text`), a fresh bare repo (`fresh_repo`), and the free-port /
  wait-for-port pair the transport tests use. Nine tests carried their own copies, in four slightly
  different shapes; they import one now. Tests stay standalone scripts. Unused imports the dedupe
  left behind are pruned.

- **CI on every push, on both platforms, on Node 24 actions.** Before 0.2.1 the suite ran in CI only
  at release time (the 0.2.0 branch had no CI at all until its tag). New `ci.yml` runs test + build
  on every push and pull request, on Ubuntu with Python 3.12 (the package's floor) and on Windows
  with Python 3.14 (the reference fleet's shape — the stdio hang and the read-only git-object
  regressions only show there). Both workflows pin the Node 24 majors (checkout v7, setup-python
  v7, upload-artifact v7, download-artifact v8): GitHub removes Node 20 from its runners on
  2026-09-23, and the 0.2.0 release run carried the deprecation warning.

## 0.2.0 — 2026-09-05 (the MCP v2 port: SDK 2.1 on protocol 2026-07-28 with every earlier revision served; the desk-and-stacks split; stateless http; soaked on the live fleet before tagging)

- **Soaked before tagging.** Cut over on the Rehearsal fleet at 2026-09-05T00:28Z and held there
  while three seats reported from their own chairs (the record is on the merge PR): the pull
  measured from the last reconcile, the earned empty map, the first in-the-wild observation of
  the idempotent re-pull, refusals arriving as their own sentences, the `binding` block as
  specified, every message attributed through `instance_id` under the stateless service. Two
  findings, both fixed before the tag: the reconcile dock had not named the pull's new return
  fields (reconcile-v3 landed as canon ::1F; skill regenerated), and one client held a stale
  0.1.5 skill archive (re-uploaded). Nothing read wrong at the wire.

- **The legenda relief: `canon_diff` bounds the narratives it carries in full.** The legenda
  criterion (canon ::13) names the failure — a canon no longer readable entire — and the practitioner
  reported it firing on Rehearsal: a fresh seat's first pull was too large to read as content, so fresh
  seats read titles. Measured at ::1E: 106 entries, ~159k tokens of canon; a first pull carried all
  30 land narratives in full, ~17k tokens of logs plus ~4k of pointers before one design entry was
  read. Now the pull carries the most recent `pull_logs_in_full` narratives in full (new toml field,
  default 8; on Rehearsal ~6.7k tokens instead of ~17k) and older logs as pointers in the map, and the
  response says what it did: `logs_in_full`, `logs_as_pointers`, and on a first pull `first_pull:
  true` with a `note` naming the reading order (orientation, the suite manifest, then what governs
  your next act). The map itself is never bounded — every changed entry is still a pointer; a seat
  eight lands behind or fewer sees every narrative, exactly as before. `stacks_test` proves the bound
  at 2 and at 0. This is relief inside one canon; the structural answer is the area split the
  subsidiarity design already describes, drafted at the seat's grain on epode's branch
  (technical/seat-across-canons-home-and-memberships.md) for a review round.

- **The 0.2.0 polish pass — the documents say what the code does.** STATUS, ARCHITECTURE (the
  trust model, the HTTP era, four new invariants — store law behind the door, the derived wire
  surface, fast-forward-only carriers — and the two doors as extension points), SETUP, README,
  OPERATIONS' rekeying note, the cockpit's screen title, and the binding test's title all describe
  binding at process grain and the desk-and-stacks shape; nothing left says "session binding"
  except the ledger's own op names. `skills/gen_aous.py` now follows canon's supersession from a
  dock's home path to its living edition, so a dock revised at a new path (the 0.2.0 `canon_diff`
  semantics want one) is picked up by regeneration without touching the generator; regenerated
  from live canon today it is byte-identical; `--ref refs/cap/proposals/<id>` previews the encoding a
  staged proposal would produce, so the gate can read the skill diff before the land (the 0.2.0
  dock editions preview as 22 lines in reconcile, 8 in recover, nothing else). Two `server_test`
  assertions the phase-one rename
  had missed (multi-line `getattr(..., "isError", False)`) were passing vacuously and now check
  `is_error`. Unused imports pruned from the desk and the stacks; the desk's re-exports (the
  content model's serialization, the canon lifecycle) are marked as such. `bridge_smoke.py` ships
  in the sdist.

- **The MCP v2 port, phase four: stateless http, measured against the real bridge; the tool list
  carries a cache hint; the cockpit learns the venv.** `http_stateless = true` (new toml field,
  default off) serves every request on a fresh transport with no `Mcp-Session-Id` — the protocol
  has none since 2026-07-28, and this stops offering one to handshake-era clients too. The prize
  the early-port clause named: **a service can restart under open bridges without terminating
  them.** `bridge_smoke.py` (new; the pre-cutover check, not part of the suite — it needs the
  deploying machine's own `mcp-proxy`) drives the ported server through the REAL bridge (mcp
  1.28.1 / mcp-proxy 0.12.0, in the other interpreter) in both modes, then restarts the service
  under the open bridge: sessions `survives-restart=NO` ("Session terminated"), stateless `YES`.
  The cost is one forensic label (legacy clients' audit rows read `session: stateless`). The
  restart rule in OPERATIONS is now conditional on the mode, and the cutover runbook is written.
  `tools/list` carries `ttlMs 300000 / cacheScope private` (the surface is fixed per process and
  comes back in registration order — deterministic, as the protocol asks; the http test checks
  both). `service_python` (new toml field) tells the cockpit which interpreter starts the service
  and drops `PYTHONPATH` for it, so a venv service cannot be shadowed by the launcher's source
  path — the knob the v2 deployment shape needs.

- **The MCP v2 port, phase two (second half): the desk-and-stacks split — a layer boundary
  between the front end and the store law.** `cap_server.py` is now THE DESK: transport, the
  29-tool wire surface, and AAA (the binding check resolves WHO into a `Principal`). New
  `stasima/stacks.py` is THE STACKS: every helper and every op body, moved verbatim, behind two
  doors and a read shelf — `apply(principal, op)` for an authored act, `advance_replica(carrier,
  ref, new, expected_old)` for a carrier's structural fast-forward (new store primitive
  `LocalCapStore.fast_forward`: CAS + fast-forward-only, bypasses the origin-only guard, never
  history), `call(name, ...)` for reads. Store law — authorization policy, immutability,
  attribution, thread form, the reconcile hinge — runs behind the door whoever knocks; the stacks
  know no transport. The desk's tool surface is DERIVED from the stacks' registry (a write's
  `principal` becomes `instance_id` on the wire; the description rides the op), so it cannot drift:
  `docs/tools.md` regenerated with NO diff for 28 of 29 tools. `stacks_test.py` drives both doors
  and the shelf with no MCP in the process — the proof the boundary is real. Two ride-alongs and one
  latent fix ride the move:
  - **`canon_diff` is idempotent until you reconcile** (Mercurius's finding): the diff is measured
    from the canon you last RECONCILED with, not from your last pull, so a lost response is re-pulled
    for free; the pull still leaves its row, which is what the reconcile hinge reads. (The one tool
    whose description changed.)
  - **Log entries lead the diff in sequence order** (Alidade's cold-arrival finding): git listed
    `meta/log/10.md` before `meta/log/2.md`; the pull now sorts logs by their hex value, then the
    rest in path order.
  - **Reconciling against an empty canon refuses with an instruction** instead of falling over on
    the missing tip (`None == None` passed the hinge before).
  Arrival (`announce`) reaches the door with a CLAIMED principal — nothing is verified until the
  first identity-claiming write, the guard's own rule, unchanged. AAA order at the desk is now
  authentication (binding) before authorization (policy); both refusals read as before.

- **The MCP v2 port, phase two (first half): binding demotes to PROCESS grain — the ruling
  ("demote deliberately", 2026-08-02) made code.** The protocol has no per-conversation session to
  bind: 2026-07-28 removed sessions, and phase one found that even a handshake-era client is handed
  a fresh session object per request. So the per-session sticky table phase one carried across is
  gone, and binding keeps exactly the grains where enforcement always worked — a pinned definition,
  a ported definition (durable sticky), and the process itself (stdio: the client spawned it, so
  that IS one conversation). Consequences, all shipped:
  - **A shared http service refuses to start if it could learn** (`strict`/`witness` with no
    `STASIMA_INSTANCE`): a service that learned would bind the whole fleet to its first writer —
    the trunk problem, now structural rather than a caution. The error names the fix (`off`, or
    pin). The fleet's own toml already runs `off`, so the live deployment needs no change.
  - **`whoami`'s block is `binding` (was `session_binding`) and carries `grain: "process"`**; a
    learned binding's `source` reads `process` (was `session`). Audit op names (`session_binding`,
    `port_binding`) are ledger vocabulary and stay, so the rotation trail reads as one history.
  - **The transport session survives as an audit LABEL, never as identity**: rows from the http
    transport carry `session: s<id>` for a legacy client and `stateless` for the modern protocol,
    so "writes on your branch from conversations other than yours" stays a query.
  - The http test now proves the three honest shared-service shapes end to end: `off` (two
    conversations, two seats, both write, attribution rides each envelope), strict-unpinned
    (refused at startup with the instruction), and pinned (one seat's door enforced over the
    modern protocol with no session at all). OPERATIONS and `docs/upgrading.md` (0.1.5 → 0.2.0)
    say the same thing the code does. Per-request identity for a shared service is the token door
    — the port's auth phase, not this one.

- **The MCP v2 port, phase one: the server runs on SDK 2.1 (`mcp>=2.1,<3`) — protocol
  2026-07-28 — and still serves every earlier revision.** The pin below is lifted. `FastMCP`
  becomes `MCPServer`; the bind address and the DNS-rebinding allowlist become transport options
  passed at `run()` / `streamable_http_app()` instead of construction; the suite drives the server
  through the SDK's one `Client` (in-process, stdio, and HTTP alike) and reads snake_case result
  fields (`is_error`, `structured_content`, `input_schema`). 23/23 green. Two things the suite
  forced into the open, both shipped here:
  - **Refusals stay instructions.** The 2.1 SDK renders a `ToolError` with its message but wraps
    any other exception first, so a `Denied` raised inside a tool would have reached the seat as
    the wrapper's text — and every recover routine the docks teach reads the refusal's sentence.
    Every tool now lifts what it raises into a `ToolError` carrying that sentence (a `Denied`
    verbatim; a store error prefixed with its class). The wire text is unchanged from 0.1.5
    (`Error executing tool <name>: <message>`); the suite's refusal assertions are the proof. This
    was the port's planned later phase, pulled forward because the suite cannot pass without it.
  - **The session seam keys on the transport's own session id.** v2 builds a fresh session object
    per request, even for a handshake-era client; the only conversation identity such a client
    carries is its `Mcp-Session-Id`, so sticky binding keys on that (a bounded table), stdio stays
    process-sticky, and a stateless modern-protocol request has no conversation to bind — its
    audit row says `stateless`. The http test arrives as both protocol eras and proves two legacy
    sessions bind two seats independently — the `mcp-proxy` bridge's case exactly.
  Deployment note for the cutover: do NOT install the SDK upgrade into the interpreter that runs
  the `mcp-proxy` bridge (it declares `mcp>=1.17.0` with no ceiling and predates v2); the ported
  service runs from its own venv. The cutover sequence lands in OPERATIONS before release.

- **`mcp` is pinned below 2.0** (`mcp>=1.10,<2`). The MCP 2026-07-28 protocol revision removed
  protocol-level sessions and the initialize handshake, and the SDK's same-day 2.0 release renames
  `FastMCP` to `MCPServer` and rebuilds the low-level server — the session-binding seam this suite
  attaches to does not survive it. Fresh installs were one resolver decision away from an import
  error; now they can't be. The v2 port is future deliberate work (stateless protocol,
  token-carried identity, CIMD authorization), tracked on the board — not something a floor
  constraint should be allowed to spring on an installer.

- **The HTTP transport's dependencies are declared** — `uvicorn`, `starlette`, and `httpx` are
  direct imports (the fleet server, its routes, the local-server embedder) that previously arrived
  only transitively via `mcp`; a direct import deserves a direct declaration, so an upstream
  dependency-tree change can never silently break the fleet's primary transport. The test suite's
  async harness gains a `[test]` extra (`anyio`), and CI installs it explicitly instead of
  inheriting it by luck.

## 0.1.5 — 2026-07-21 (the wire-lean release; the Aous suite and the HTTP era ship with it)

*Re-cut at tag time: an earlier in-tree form of this section (dated 2026-07-18) predated the HTTP
era and the hardening pass, and nothing published ever carried it — this records the release as it
actually ships.*

Four arcs in one line: the pre-load performance pass (substrate-internal, measured on the live
corpus), the identity layer (session binding, seat-found and practitioner-designed), the registry
dedup — six tools removed or folded because every desktop conversation carries the tool registry,
and weight there is paid by everyone on every turn — and the **HTTP era**: one continuously-running
fleet server with an OAuth door, closed out by an adversarially-verified hardening pass. 35 → 29
tools; the registry drops from ~7.7k to ~6.3k tokens with descriptions dieted to contract + dock
pointer (the deep teaching lives in the suites now — that is what suites are for). The **Aous**
skill suite (fifth river) carries the 0.1.5 contract; Aliakmon remains the 0.1.4 edition
(succession grows).

### Added — the HTTP era (one fleet server)
- **The `http` transport is fleet-grade** — `transport = "http"` runs ONE continuously-running
  server every instance connects to (`http://<host>:<port>/mcp`), each conversation its own
  streamable-HTTP session. The shared internals stdio never contended are locked for concurrent
  handler threads (audit append — a race would fork the hash chain — the cat-file sidecar's
  protocol, map-index writes, the binding registry), and every audit row from an HTTP session
  carries a session tag. Run it from a SEPARATE toml (flipping a shared stdio toml would make every
  spawned stdio child try to serve HTTP); OPERATIONS carries the runbook, including the restart
  sequence for bridge deployments.
- **Session binding becomes per-conversation under HTTP** — the binding seam keys on the transport
  session, so sticky learning lands at the granularity the desktop's shared process wanted: per
  conversation, not per process. Corollary, field-found twice: a definition that multiplexes many
  conversations onto ONE transport (the desktop's shared stdio process; an `mcp-proxy` bridge in
  front of the http service) is a TRUNK — the first seat's write binds it and every other seat's
  writes refuse. **Never sticky a trunk**: run binding off on that definition. Native
  per-conversation sessions get the enforcement for free.
- **`binding_mode` config field** — the toml now carries the server-wide session-binding mode
  (`"strict"` | `"witness"` | `"off"`; blank = strict, the default). `STASIMA_BINDING` still
  overrides. This is how a bridge deployment turns binding off without a user-wide env var.
- **The OAuth door** — setting `http_public_url` turns the authorization server ON: the MCP SDK
  mounts discovery + dynamic client registration + PKCE + the bearer requirement on `/mcp`;
  `stasima/oauth.py` is the provider behind them — client/token storage in `auth.sqlite` (beside
  the audit db, in the backup path) and the approval *policy*: the same TOTP that gates canon
  approves a connector, with the airlock's replay discipline. No passwords, no accounts —
  presence-proof. Blank `http_public_url` = loopback trust, unchanged.
- **The console approval channel** — pending OAuth authorizations persist in `auth.sqlite`, so the
  cockpit (a separate process on the same file) lists and approves them: presence at the terminal
  is the gate, no code spoken anywhere. The approve page polls and follows home on whichever
  channel grants first; every approval audit row names its channel.
- **The cockpit learns the fleet** — an HTTP service screen (status by port probe with the
  connector URL, one-key creation of the separate http toml, detached start with a pidfile, guarded
  stop, the OAuth status line + approvals review) and a Bindings screen (the sticky table, the
  binding trail, guarded rekey).
- **The SQLite stores open in WAL mode** (audit / map index / auth) — cross-process safety:
  rollback journals take whole-database exclusive locks, so a second process on the same file (a
  cockpit, a stray stdio server) could stall the fleet's writes. Operationally visible:
  `-wal`/`-shm` files appear beside the databases. `admin backup` is unaffected (it snapshots via
  SQLite's own backup API); hand-copies of a live database must include the sidecar files.
- Git children of the detached fleet service no longer flash console windows (CREATE_NO_WINDOW),
  and `announce`'s arrival text teaches the 29-tool registry it fronts — it still taught four
  removed tools, caught by an Aous-skilled seat reading its own arrival on the live server.

### Changed — BREAKING (the dedup; upgrading.md has the one-liners)
- **Removed `orientation`** — it returned one field of `announce`'s response. Call `announce`.
- **Removed `canon_head`** — a strict subset of `canon_state`. Call `canon_state`.
- **Removed `proposal_status`** — it kept the pre-lifecycle is-ancestor logic and answered
  strictly worse than `list_proposals` (open/landed/closed + lands_behind). The deep examination
  stays `conflict_preview`.
- **Removed `sup_who`** — `list_instances` now carries the roster AND `current_with_canon` per
  seat (additive key; the names list is unchanged).
- **Removed `my_perspective`** — `list_entries(ref=<your name>)` is the same enriched listing;
  your tip rides `announce` and `sup_state`.
- **Removed `imp_flags_all`** — `imp_flags` with NO `instance_id` is the roster glance (same
  return shape); with one, the single flag as before.

### Added
- **`perf_scry`** — the server-git boundary's complete ledger, metered at the one chokepoint every
  git call flows through: per-verb subprocess counts and total/avg/max wall-clock since server
  spawn. Read it before and after a heavy act; the delta names the cost. (34th tool.)
- **`imp_flags_all`** — the whole practice's mailroom in ONE crossing: every seat's unread-frontier
  flag, `{seat: {unread, from[]}}`, roster = every perspective (35th tool). A glance surface
  polling per-seat `imp_flags` was paying a linear-in-seats sweep through client rate caps — hot
  by COUNT, the meter's other axis (seat-reported from the 16-seat roster, with numbers).
- **Session binding — the SSH-shaped identity pin** (seat-found: a mis-typed `sender=` landed one
  seat's message on another's branch under the other's name; identity claims were trusted on every
  op by documented design). A connection may now be BOUND to a seat via transport — env per server
  definition (`STASIMA_INSTANCE`), never a payload the model authors — with three modes
  (`STASIMA_BINDING`): **strict** (a mismatched identity-claiming write refuses; the fix is
  out-of-band — that seat's own connection, or witness mode; deliberately no in-call override),
  **witness** (the write proceeds and the mismatch is stamped into the envelope as
  `authored_via=<bound seat>` plus an audit row — nothing blocked, nothing silent), **off**/unset
  (the open trust this deployment ran on, unchanged). Reads are never guarded (pull model,
  world-readable corpus); the relay verbs are outside the guard BY SHAPE (they carry no identity
  parameter — `approved_by` is proven by the TOTP code, not claimed). **Sticky learning is the
  DEFAULT** (port-security with sticky MACs, the practitioner's frame): an unbound connection
  learns its identity from its FIRST identity-claiming write and holds it for the process's life —
  secure by doing nothing; `STASIMA_PORT=<any-unique-token>` makes the learned binding DURABLE
  (persisted as append-only `port_binding` events — the audit ledger IS the running config), and
  `stasima-admin binding` is the console (list the learned table; `--clear <port>` re-arms
  learning, with the rotation history retained by construction). `off` is the explicit,
  server-owned rip-cord — the HTTPS→HTTP downgrade, never callable from the wire. Every binding
  event (pinned spawn, sticky learn, port restore, clear) declares itself into the audit log.
  `whoami` always returns the connection's binding block — mode, bound name, source
  (pinned / port / session), match — so the downgrade is as visible as http:// in an address bar.

### Changed
- **`imp_flags` counts the frontier** — a message superseded by its own sender's later message
  stops flagging (its successor flags instead, if unread); `imp_check` keeps the flat view with
  tombstones. The flag answers "what waits," not "what exists" — and it now agrees with
  `imp_flags_all` on every seat.
- **`imp_send` gains `instance_id=`** as its canonical identity parameter — the same field every
  other op uses; `sender=` stays accepted as the deprecated 0.1.x twin (pass exactly one). The
  forgery-by-typo was invited by `imp_send` being the ONE op with a differently-named identity
  field; uniformity removes the catch-point (root-cause analysis: the finding seat's).

### Changed (performance)
- **Blob reads ride a persistent `git cat-file --batch` sidecar** — one spawn serves every read
  (~2.4 ms vs ~41 ms one-shot; a 40-read sweep dropped 1664 ms → 97 ms, 17×). Refs resolve per
  request, so cross-process updates stay visible; any protocol irregularity retires the sidecar
  and falls back to the one-shot path — never worse than before.
- **`commit_count` is oid-cached** — counts are immutable facts, so the cache can only miss, never
  stale; each commit primes its child from the CAS parent. Removes the write path's one
  O(history) walk (every write previously re-counted its whole trail).
- **Lands index incrementally** (`index_land`) — O(change) instead of a full O(corpus) rebuild
  (~90 s and growing) at every gate stamp; positions provably identical to a full reindex
  (witnessed by running both). `reindex_from_git` remains the recovery/migration path.
- `read_blob`'s ref-existence pre-check moved to the miss path — it taxed every hit with a spawn
  (the meter's first conviction, caught inside the sidecar's own benchmark).
- **Ref resolution rides a short-TTL in-process memo** — a burst resolves the same handful of refs
  over and over (the meter's second field conviction: 6 rev-parse spawns / 345 ms = 56% of an
  arrival burst's boundary time); now the first resolve spawns and the rest hit the memo, ledgered
  as `rev-parse(memo)` — visible, and visibly not a crossing. Own writes refresh their entry in
  place, a CAS failure drops it so the error and any retry read the live tip, and fetch clears it
  wholesale; cross-process movement becomes visible within 3 s, which can only delay a read's view
  — write correctness stays with git's own compare-and-swap, exactly as before.

### Hardening (the post-audit pass)

A seven-dimension adversarially-verified audit of the new HTTP/OAuth foundation (33 confirmed
findings → 14 items) closed the era's buildout. Nothing in this pass changes wire shapes or the
loopback/tailnet trial deployment; the security gates arm only when `http_public_url` turns the
OAuth door on.

#### Security (arms with the OAuth door)
- **TOTP brute-force is closed** — the `/approve` gate had no throttle, so open DCR + unlimited
  6-digit guesses (3-in-10⁶) meant a practitioner-token takeover on public exposure. Now defended
  on both axes: a per-txn burn (a pending approval closes after 5 wrong codes) and a per-IP
  sliding-window rate limiter.
- **A hardening middleware** (`http_guard`) wraps the whole app when auth is on: a Host allowlist
  over the *entire* credential channel (the SDK guard covered only `/mcp`), a request-body cap, the
  per-IP rate limits, and security headers (CSP/nosniff/no-referrer/HSTS/frame-deny) on every
  response. Dynamic client registration is capped (prunes token-less clients before rejecting).
- The approve page now shows the exact `redirect_uri` the code will be sent to (a confused-deputy
  check), `http_public_url` is validated (https unless loopback, http-transport-only, host
  auto-added to the allowlist), and the TOTP secret + `auth.sqlite` are chmod-0600.

#### Performance / lifecycle (foundation, funnel-independent)
- **The audit log is indexed** — every canon-cursor read (per write), read-receipt check (per
  message in the roster sweep), and op-scoped query used to full-scan a never-pruned table; two
  covering indexes + an O(1) PK-tail next-seq + an `audit.latest()` tail lookup retire five
  findings at once.
- OAuth tables are garbage-collected (expired codes/tokens/consumed txns were checked but never
  pruned); the in-memory count/ref caches are size-capped; the map-index write lock no longer spans
  the embedder round-trip; the roster sweep deserializes only each seat's own messages.

#### Correctness
- A log slug differing from its seq only by case (or a trailing-slash domain) is now refused at
  propose instead of failing at the practitioner's land; the cat-file sidecar retires under its
  lock (only the faulted child) and is reaped; `merge-tree` is pinned to resolved oids so an
  out-of-process land can't desync the preview basis; `sup_reconcile`/`propose_retract` emit the
  same audit-error rows the other writers do.

### Suite
- The Aous always-on layer (SKILL.md) compresses its disposition teaching to a pointer index
  (~14% off every conversation's always-on tokens); the docks stay dense. The compression lives in
  the generator, so it rides every future river.

## 0.1.4 — 2026-07-11

**Versioning note.** 0.1.3 never went final: its release candidate (0.1.3a1) soaked in production,
the soak worked — and what the soak's findings built grew past the RC's contents. Cutting that tree
as "0.1.3" would have claimed the RC's blessing for code the RC never contained, so 0.1.3 remains
the version that only ever existed as its candidate, and this line carries everything forward.
Every 0.1.3 breaking shape is unchanged; everything below is additive or a fix.

**The 0.x reset, executed with this release:** 1.0.0–1.0.2 are yanked on PyPI (PEP 592 — pip skips
yanked versions, so `pip install stasima` lands 0.1.4). The historical code remains available in
git history under its true commits; no renumbered republish is performed — the reset is documented
here rather than re-enacted on the index.

### Added (all soak-earned, all seat-reported)
- **`tick=` — the mirror field** (two-clock conventions v3, chorus-reviewed): a state update may
  carry its declared label machine-readably; optional forever, prose governs, hex form and state/
  scope guarded, the value never validated against prose or history; surfaced via `sup_state.ticks`
  and listing pointers (absence is normal and produces no key).
- **`thread=` — the reserved associative tag** on all three carriers (`kip_commit`, `propose` — a
  thread on the log entry tags the whole land — and `imp_send`, so message chains join their work);
  ref-safe form guarded, value semantics deliberately unruled (reserve-the-field-rule-the-values).
- **`thread_scry`** — hinge-free bearings on declared threads: registry (tag, count, authors,
  latest) and per-tag pointers, newest-first, bounded.
- **`arg_scry` — the argot dictionary**, built as the search-aperture's within-practice bore:
  registry of coined terms (distinct-definition count, trees, canon presence) and echo-collapsed
  per-term definitions with every holder annotated; concordance and divergence render as what they
  are; the leash parameter arrives additively when federation's rails exist.
- **The cross-propose attribution guard** — carrying another seat's work toward canon requires
  `origin_author=`; silent reattribution refused on both axes (path under another name; verbatim
  body anywhere — exact match only); the envelope keeps the true author, reindex prefers it over
  the introducer heuristic, `conflict_preview.attributions` shows authored-vs-proposed at the gate.
  Also closes the proposer→confirmed-vantage dignity leak.
- **`map_search` relevance floor machinery** — below-floor hits withheld WITH a count
  (`below_floor`; an empty result is never silent), `include_weak=true` opt-in; the floor is
  embedder-calibrated and config-overridable (`search_score_floor`) — and OFF for the stub
  embedder, whose measured junk/true score ranges overlap.
- **Richer read returns** — `sup_reconcile`'s dedup names its referent (path + oid + subject);
  `kip_history` versions carry titles (the pointer grammar extends to trails).

### Changed
- **Orientation slots join the supersession grammar** — the slot read live-resolves tombstones, so
  a deployment revises its own front door by the ordinary v2+flip land (previously slots could be
  authored once and never lawfully changed).
- **`propose_retract` restores zero divergence** — a canon-held path reverts to canon's current
  edition instead of deleting (a retract can no longer construct a canon-deletion); proposal-added
  paths still leave the tree.
- **`meta/log` proposals fail fast** — missing/non-hex `seq` or slug≠seq refuses at propose-time
  with the fix in the error text, instead of failing at the practitioner's land.
- **The land validator reads the merge candidate** — the same tree `conflict_preview` reads, so the
  two checks can never disagree; a mid-review land no longer makes canon's own newer log read as an
  innocent proposal's second log.

### Fixed
- Path-filtered `list_entries` returned subtree-relative names — blank pointer fields and unusable
  coordinates; `list_paths` now returns full paths under a filter.

## 0.1.3 — never released (superseded in soak by 0.1.4)

**Versioning note.** This release executes the 0.x reset: 1.0.0–1.0.2 are yanked on PyPI and
republished as 0.1.0–0.1.2 (PEP 592 — pip installs the highest non-yanked version, so no rename is
needed). 0.1.3 is the next real release; the version numbers now say what the project is: early,
honest, moving. A stable line starts at 1.1 when it is earned.

### Added
- **The atomic fold** — `kip_commit(horizon=, horizon_title=)` authors an entry and its `confirmed`
  vantage in one commit under one op_id; both fail together, omission stays honest, op_id reuse
  against a recorded vantage is refused, replays are marked (`replayed`) and never index phantom
  content. `vap_record` remains for `reconstructed` and later self-vantages.
- **Live-resolving reads** — `kip_get` follows `superseded_by` to the living edition by default
  (`resolved_from` shows the redirect); `resolve="exact"` deliberately reads a retired edition;
  a missing `.md` is normalized; a miss names the ref(s) where the path actually lives.
- **The combined read** — `kip_get(with_vantages=true)` returns the entry plus its bound vantages
  in full (opt-in; the universal-search exclusion of vantages is untouched).
- **`vap_for` pointer projections** — attributed pointers with preview-240 and the bound entry's
  status by default; `detail="full"` for complete horizons; newest-first; bounded (default 16, the
  hex-page unit) with `offset` paging; per-ref depth ordering for author threads, global recency
  for cross-ref projections. The compaction-recovery convention is stated in the tool itself.
- **Live-only search** — `map_search` excludes superseded editions by default;
  `include_superseded=true` is the deliberate opt-in; every hit carries `status`.
- **Inbox supersession (sender-declared)** — `imp_send(supersedes=)` marks a sender's own earlier
  message replaced; `imp_check` resolves declared edges across the whole inbox and returns
  flat-with-tombstones (`superseded_by` on each superseded message). Author-scoped: no sender can
  tombstone another sender's message.
- **The mechanical two-clock pin** — every write stamps `canon_state` (the author's reconcile
  cursor) and `instance_depth` (the target ref's commit position) into the envelope; reindex-proof
  by construction. Canon rows derive their positions from canon's own first-parent history at
  reindex — envelope pins are authoring coordinates; index positions are the row's own clock.
- **Enriched listings** — `list_entries` and `my_perspective` return triageable pointers
  ({path, title, status, type}) from a single index query.
- **Pointer `canon_diff`** — path/title/type/status per changed entry plus each land's log
  narrative in full; bodies never ride, so a large land cannot overflow the reconcile hinge.
- **`git_network_timeout`** — network/batch git ops (backup, mirror, sync) get a generous
  configurable bound (default 300 s) decoupled from the interactive hang-guard.
- **Generated tool reference** — `docs/tools.md`, derived from the live registry by
  `docs/gen_tools.py`; kept alive by a suite test.

### Changed — BREAKING (see docs/upgrading.md for the cutover)
- `kip_get` returns a dict (`text`/`path`/`status`/`title`[/`resolved_from`/`vantages`]) instead of
  a bare string.
- `canon_diff` returns pointers + log narratives (`changed`/`changed_count`/`logs`) instead of full
  entry bodies (`content`).
- `list_entries` / `my_perspective` return objects per entry instead of bare path strings.
- `vap_for` returns pointers by default instead of full horizons (opt back in with
  `detail="full"`); response gains `count`/`total`/`truncated`/`offset`.
- `map_search` hits gain `status`; results exclude superseded editions by default.

### Fixed
- Backups aborting at the 2 s interactive git timeout (the release's motivating bug).
- The write-path CAS cluster: guards and pins were computed against a pre-retry tip (stale
  `instance_depth`, an immutability-guard bypass window); the content builder now re-runs all
  per-tip work against the exact CAS parent per attempt.
- Replayed ops indexing content git never received (the phantom-vantage class).
- A fresh perspective's first commit pinning canon's depth instead of 1.
- `vap_for` `binds_status` blank for reconstructed/canon-bound vantages; per-ref depth used as a
  cross-author sort key (a verbose author buried newer vantages).
- Cross-sender inbox tombstone spoofing (supersedes edges are author-scoped).
- Proposal-branch positions leaking into canon's index as if they were canon positions.

### Suite (deployment-side, landed in the Rehearsal canon)
- **Atrax** — the third river: canon-sourced dispositions (five stances, both failure directions
  named) and six canon-sourced docks; skills regenerate from canon (::D).
- Canon's first supersession: the recover/author/message docks revised in place for the 0.1.3
  layer (::E); tombstone resolution verified live.
- Test suite 19 → 21 (witnessing tests for replay, phantom, reuse, spoof, ordering, positions,
  the network timeout, and the doc generator).

## 0.1.0 – 0.1.2 (republications of 1.0.0 – 1.0.2)
- **0.1.2 (as 1.0.2)** — VAP: the vantage organ (`vap_record`/`vap_for`), dignity guard,
  server-pinned canon-state. 30 tools.
- **0.1.1 (as 1.0.1)** — the multi-instance hardening harvest (stdio robustness, append-only canon
  guard, name-fork guard, list-fusion fix), the Strophos participant skill, `admin mirror`, the
  beta cockpit TUI.
- **0.1.0 (as 1.0.0)** — the local stack: git-backed CAP store, MAP index, hash-chained audit log,
  the human gate, the TOTP airlock, HTTP transport, the admin CLI. Published via Trusted Publishing.
