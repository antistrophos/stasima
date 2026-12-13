# Upgrading

The cutover checklist for a **live deployment** moving between suite versions. Written for the
practitioner running the upgrade; the suite's own discipline applies — trust the process table over
status badges, back up before you touch anything, and prefer boring sequences to clever ones.

## 0.3.5 → 0.3.6 (the fixes from a second reading)

**No step to run by hand, and no stored data changes.** The order is the usual one: back up; move the checkout the service imports to the release; restart the service from the cockpit; relaunch the cockpit. A client need not reconnect: no tool is added and no parameter changes.

**Confirm the restart with one call.** `server_stats` now returns `version` and `started`. After the restart, `version` is this release and `started` is later than the upgrade.

**The service log.** Every line begins with a UTC time, such as `2026-12-12T23:06:41Z`. A script of yours that reads the log by position must expect it. The service starts as before from the cockpit; inside, the server runs uvicorn itself on the SDK's app, which is what the SDK's own `run()` does.

**The skill.** The suite is still Evros. The folder of this release differs from the 0.3.5 folder in `SKILL.md` only, in two places. The description is a quoted value; a client that installed the 0.3.5 folder already holds that line in this form. And the relay floor has one new passage, which joins its five rules with the four that `relay.md` opens with: the skill body's second edition. No rule and no call changes, so a seat on the 0.3.5 folder works correctly; install the new folder when it suits you. A canon that holds Evros takes the second edition by a land of its own: one entry, `technical/suites/evros/skill-v2.md`, which retires the first. `pip install` still does not bring the folder: [SETUP.md](../SETUP.md) section 4 says where it is.

**Paths that left the repository.** `skills/strophos/`, `skills/atrax/`, `skills/aliakmon/`, `skills/aous/`, `docs/docks/` and `examples/`. If a client of yours points at one of the four skill folders, it has been teaching calls this server does not have since 0.3.0: hand it `skills/evros/`. The folders are in every tag up to `v0.3.5`.

## 0.3.0 → 0.3.5 (Evros — the rules the server holds)

0.3.5 is the first release after 0.3.0. The numbers 0.3.1 to 0.3.4 were given to changes on the main branch and never released, so this step carries them all: the sections for 0.3.1 below describe parts of this same step.

**No step to run by hand.** Each change to stored data happens at the first start, as listed here. The order is: back up; move the checkout the service imports to `v0.3.5`; restart the service from the cockpit; relaunch the cockpit; reconnect each client so that it loads the new tool list (one new tool, `proposal_rebid`, and new parameters on several).

**The server and the skill move together, but not in one moment.** A seat on the Eurotas skill keeps working on this server and meets the differences listed below; each refusal carries its fix. The Evros skill (`skills/evros/`) names calls and parameters that 0.3.0 does not have, so hand it to a client only after the server runs this release. A canon takes the Evros suite by a land of its own: the manifest and its eight sources in one proposal. From that land on, `seat_announce` there names Evros as the suite. Until then it names the suite that canon holds.

**Stepping back.** A step back to 0.3.0 from this release has not been tested. The rollback note under 0.3.1 below was true of that step alone.

**Data and index.** Entries already written keep the type and status they have. The land rules bind new lands: a pair that landed before them is not checked again unless a land touches it. A map index from before this release fills its word index on first open, with no `reindex`. `map_entries` gains `body_hash`, which the next search fills for older rows. Tag rows stored with `\uXXXX` escapes are rewritten at the next start. With no FTS5 and no model, search answers with `mode` `approximate`.

**One new file.** `guard.sqlite`, beside the audit log, takes one row for each call that reaches the relay. It holds labels (keyed hashes of the seat, the canon and the clock), not names, and no code. No backup or mirror carries it, and none needs to.

**New config keys.** All are optional.

| key | default | effect |
|---|---|---|
| `reconcile_gate` | `true` | `false` frees a write, a message and a vantage from the reconcile requirement, for a scratch server. It never frees a proposal or a re-bid. |
| `suite` | blank: the suite that entered canon last | Names the suite `seat_announce` points at. |
| `entry_types` | none | Types the deployment accepts besides `kno`, `ref`, `map` and those its entries already carry. |
| `copy_sources` | none | The canons `copy_from` may read, as `["Other=C:/path/other.git"]`. The deployment only reads them. |
| `guard_seat_limit` | `5` | Wrong codes from one seat that close the relay. |
| `guard_canon_limit` | `25` | Wrong codes from all callers that close the relay. |
| `guard_window_s` | `120` | Seconds the relay remembers a code. A code lives 90. |
| `guard_label_key` | blank: a built-in key | Keys the labels in `guard.sqlite`. The built-in key gives the same label on every server. |
| `guard_db` | blank: beside the audit log | Where `guard.sqlite` is kept. |

**Console and audit log.** `stasima-admin guard` shows the limits, the count and the last calls; `stasima-admin guard --clear` opens a closed relay. `reindex` exits non-zero when it set an entry aside. New audit rows: `tick_warning`, `airlock_revert_denied`, `relay_closed`, `relay_cleared`. A `totp_reject` row carries the count, and a stage's row carries `relayed_by` and `looked`.

**For the practitioner at the relay.** These reverse earlier behaviour.

- **A refused call spends its code.** The code is now checked first. Before, a stale bid, a proposal that could not be staged, a land before the review floor and a mistyped seat name were refused before the code was used. The server also refuses any code that reached it in the last 120 seconds. A seat looks with `proposal_preview` first: `stage_would_refuse` costs no code.
- **A stage and a land each need their own code.** The airlock used an accepted window once for each purpose, so the window that staged one proposal could land another. Now it is used once, to stage or to land. Not changed: a code the sign-in page accepted is still good at the airlock for the rest of its 90 seconds.
- **The relay can close,** and then no code is checked until a land or `guard --clear`. `practitioner_attention` counts it as one item. `proposal_unstage` is never closed. The seat's limit counts only the seat a process is bound to; a shared http service runs with binding off, so only the limit for all callers applies there.
- **A land prepared on an earlier canon is refused first,** as "canon moved since this land was prepared".

**For a seat on the Eurotas skill.** Each refusal carries its fix.

- **Reconcile.** `entry_write`, `message_send` and `vantage_write` are refused until the seat has reconciled with canon's current tip (`canon_diff`, then `canon_reconcile`). Reads stay open. After a land, each seat is refused once at its next write. For a new seat the reconcile refusal comes before the join refusal.
- **Vantages.** Eurotas's `author.md` and `recover.md` offer `kind='reconstructed'` on another seat's entry. `vantage_write` now refuses either `kind` there.
- **Retirement.** `proposal_append_entry` refuses an append at a path canon holds: the new edition goes to a new path with `retires`. It also refuses the domains `messages/` and `vantages/`. The two-write form still works on a seat's own perspective. A proposal open at the upgrade that carries a two-append retirement is refused at the stage; its seat retracts the old path and appends the successor again with `retires`.
- **The log entry.** A client that sends `slug` and `seq` keeps working: the server's number is used, and `type='log'` is no longer needed. When a bid is stale, a plain append of the narrative is refused, and the fix is `proposal_rebid`.
- **The stage.** `proposal_stage(proposal_id, code)` with no `seat` and no `tree` works as before, and any seat may unstage that stage. `tree` is to be required later. A `seat` that is mistyped or not here is refused, and the code is spent.
- **Ticks.** A tick that is not the seat's next number is refused once, and accepted when the same call is sent again. A number already declared is always refused; so is another tick for a written entry. The one form is lower-case hex with no `::` and no leading zero.
- **Types and status.** A mistyped type is refused with the list of types the deployment has; before, it made a new type in silence. A `status` other than `active` or `superseded` is refused.
- **Messages.** A recipient that differs from a seat's name only in case or by spaces is refused; before, the message went to an inbox nobody reads. An empty list of recipients is refused. `supersedes` on a path that is not the sender's own earlier message is refused; before, it was accepted and ignored.
- **Other calls.** `entry_search` refuses an empty question and an unknown `scope`. An `op_id` must be one line.

**For a client that reads answers.**

- **`canon_diff`** no longer returns a retired entry in `changed`. Read `retired`, or pass `include_superseded=true` for every pointer, as before.
- **`entry_read(with_vantages=true)`** now shows only the vantages of the entry's author.
- **`entry_search`**: `score` is the fused rank value. It compares results of the same `match` in one list and means nothing across lists.
- **Canon's number prints in lower case everywhere:** `::3b`, where some places printed `::3B`.

## 0.3.0 → 0.3.1 (search by words)

No data migration and nothing to run: on its first start the new service adds a full-text table and one column to `map_index.sqlite` and fills both from the rows already there (measured: 0.6 s for 2,177 rows). `reindex` is not needed. Restart the service from a **relaunched** cockpit (a cockpit runs the launcher code it loaded when it opened).

What a seat sees: `entry_search` finds an entry by its name; results carry `match` and, when an entry is held on several refs, `holders`; `mode` says whether the deployment matches by meaning as well as words; `tags` filters. Two behaviors changed and are worth knowing: `score` is no longer a cosine (it is the fused rank value; the order of the list is the ranking, a name first, and `similarity` carries the cosine when the meaning leg scored the hit), and for a word match `preview` is the passage that matched, not the first 160 characters. The Eurotas skill stays valid as written; nothing it names was renamed or removed.

Rollback: check out `v0.3.0` in the checkout the service imports and restart. The older code ignores the new table and column; the triggers keep feeding the word index meanwhile, so coming forward again needs nothing either.

This version also closes a fault 0.3.0 carries: two reads at the same moment on the service's shared SQLite connections could exchange rows (see the changelog). Nothing to do beyond the restart; a cockpit or admin CLI still on older code is safe beside the new service, and rows it writes are brought level by the next search.

## 0.2.x → 0.3.0 (Eurotas — the plain-language contract)

No data migration: git, the audit log, the map index, and `auth.sqlite` are untouched. What
changes is the **wire contract**: every tool and identity parameter is renamed into the plain
register (the Eurotas suite; its glossary is the ruling record), and a seat's skill must change
with it. A 0.3.0 service serves one name set — the Eurotas names — so the fleet cuts over once.

**The names.** `<family>_<verb>` for an act, `<family>_<view>` for a named read, all snake_case:

| 0.2.x (Aous) | 0.3.0 (Eurotas) | | 0.2.x (Aous) | 0.3.0 (Eurotas) |
|---|---|---|---|---|
| `announce` | `seat_announce` | | `imp_send` | `message_send` |
| `whoami` | `seat_whoami` | | `imp_check` | `message_inbox` |
| `list_instances` | `seat_list` | | `imp_flags` | `message_unread_count` |
| `sup_state` | `seat_state` | | `imp_mark_read` | `message_mark_read` |
| `canon_state` | `canon_state` | | `propose` | `proposal_append_entry` |
| `canon_diff` | `canon_diff` | | `propose_retract` | `proposal_retract_path` |
| `sup_reconcile` | `canon_reconcile` | | `conflict_preview` | `proposal_preview` |
| `kip_commit` | `entry_write` | | `list_proposals` | `proposal_list` |
| `kip_get` | `entry_read` | | `propose_close` | `proposal_close` |
| `list_entries` | `entry_list` | | `stage_approve` | `proposal_stage` |
| `map_search` | `entry_search` | | `land_approve` | `proposal_land` |
| `kip_history` | `entry_history` | | `stage_revert` | `proposal_unstage` |
| `vap_record` | `vantage_write` | | `thread_scry` | `thread_list` |
| `vap_for` | `vantage_list` | | `arg_scry` | `term_list` |
| | | | `perf_scry` | `server_stats` |

**The parameters.** `instance_id` is `seat` on every tool that took it (the value is the seat's
name, as before). `message_send` drops the deprecated `sender` twin. On `entry_write` the fold's
text is `vantage` (+ `vantage_title`), not `horizon`. On `vantage_write` the bound entry is `entry`
and the vantage's text is `body`. Responses follow: `seat`/`seats` for `instance`/`instances`,
`bound_seat` in `seat_whoami`'s binding block, `kind` wherever a vantage's kind was returned under
`vantage`, `entry`/`entry_status`/`body` in `vantage_list`. `coordinates` is unchanged (it is a
stored envelope key). Config keys, env vars, the admin CLI, and the store's commit format are
unchanged.

**Every tool now states its class** in the last sentence of its description — `replica`,
`process`, `origin`, or `relay` — and carries MCP annotations (`read_only_hint`,
`idempotent_hint`) to match; `docs/tools.md` explains the four. `relay` means exactly "a code is
required" (`proposal_stage`, `proposal_land`); `proposal_unstage` is `origin`, takes `seat`, and
records the caller.

**The join gate (0.3.1).** A seat arriving after the upgrade must make its first write a `state/`
entry with `tick='1'` — its ::1 — before any entry, message, vantage, or proposal is accepted; the
refusal and `seat_announce`'s `note` carry the exact call. Seats that already have entries are never
gated. `join_gate = false` in the toml switches it off for a scratch server.

**Audit rows** written by 0.3.0 carry the Eurotas op names; rows written before the cutover keep
the Aous names. The audit's readers filter on neither set (`canon_pull`, `reconcile_report`,
`land_merge`, `read_receipt`), so nothing recomputes differently.

Sequence: install 0.3.0 into the service venv → regenerate and install the **Eurotas skill** in
every client (the Aous skill names tools that no longer exist) → restart the service → bounce the
client → `seat_whoami` answers. Rollback: `git checkout v0.2.1` in the checkout the service venv
imports, restart the service from its cockpit, the Aous skill back in the client, bounce; `git
checkout main` there to come forward again. The 0.1.5 launcher cannot run 0.2.0 or later code and
is not a rollback path.

## 0.1.5 → 0.2.0 (the MCP v2 port — SDK 2.1, protocol 2026-07-28)

No data migration: git, the audit log, the map index, and `auth.sqlite` are untouched, and the
29-tool registry, its parameters, and its refusal texts are unchanged. Every earlier protocol
revision is still served, so existing clients — the desktop app's `mcp-proxy` bridge included —
connect exactly as before. What changes is the server's own environment and one `whoami` field:

- **The SDK floor moves to `mcp>=2.1`.** Install the new version into its **own venv** and run the
  service from there. Do NOT upgrade `mcp` in an interpreter that also runs `mcp-proxy`: the bridge
  declares `mcp>=1.17.0` with no ceiling and predates the v2 SDK, so the resolver would accept the
  upgrade and every seat's connector would break at once.
- **A shared http service must run `binding_mode = "off"`** (or be pinned with `STASIMA_INSTANCE`).
  The protocol has no per-conversation session any more, so the server refuses to start an http
  service that could sticky-learn — the error names the fix. Deployments already running `off`
  behind a bridge (the recommended 0.1.5 shape) need no change.
- **`whoami`'s `session_binding` block is now `binding`**, with a `grain` field (`process`); the
  learned-binding `source` reads `process` where it read `session`. Audit op names are unchanged.

- **Two new toml fields**, both optional: `service_python` (the interpreter the cockpit starts the
  service with — the venv's) and `http_stateless` (no sessions at all; an open bridge survives a
  service restart — measured with `bridge_smoke.py`; audit rows from legacy clients then read
  `session: stateless`).

Sequence (the full runbook is OPERATIONS → "Cutover to the v2 service"): build the venv → give the
new generation its OWN config pair (`<stem>-v2.toml`, `<stem>-v2-http.toml` with `service_python` and
`http_stateless = true`; same data, same port) and its own `cockpit-v2` launcher — never add the v2
fields to the 0.1.5 toml, whose loader refuses unknown keys → run the smoke → back up → stop the
old service from the old cockpit, start the new one from the new cockpit → bounce the client ONE
last time (the old bridges hold sessions the new service does not have) → `whoami` in one
conversation shows `"grain": "process"`. Rollback is two keystrokes: stop the new service from its
cockpit, start the old one from its cockpit, bounce the client; nothing is edited either way.

## 0.1.4 → 0.1.5 (the dedup — six tools removed or folded)

No data migration — but two server-side defaults change underneath you (session binding arms, and
the SQLite stores flip to WAL); read the notes below the table before restarting anything. The
registry slims, and every removal has a drop-in replacement — one line each:

| Called | Call instead |
|---|---|
| `orientation()` | `announce(instance_id=…)` — the orientation rides its response |
| `canon_head()` | `canon_state()` — same facts plus `next_seq`, attention, lands |
| `proposal_status(id)` | `list_proposals()` → `statuses[id]` (richer: open/landed/closed + `lands_behind`); deep look stays `conflict_preview(id)` |
| `sup_who()` | `list_instances()` — now also returns `current_with_canon: {seat: bool}` |
| `my_perspective(instance_id)` | `list_entries(ref=<your name>)`; your tip rides `announce` / `sup_state` |
| `imp_flags_all()` | `imp_flags()` with no `instance_id` (same return shape) |

Sequence: land the Aous dock sources in canon → regenerate/swap the client skills → restart the
servers. Old suites keep working for everything except the six calls above; a seat reaching for a
removed tool gets tool-not-found and should re-read its (refreshed) docks.

**Session binding arms by default in 0.1.5** (strict + sticky: an unbound connection learns its
seat from its first identity-claiming write and refuses mismatched writes after — the anti-forgery
layer; see OPERATIONS "Seat identity"). Per-seat definitions get this for free. But a definition
that trunks many conversations onto ONE transport — the desktop client's shared stdio process, or
an `mcp-proxy` bridge in front of the http service — must run binding off, or the first seat to
write binds the trunk and every other seat's writes refuse: set `binding_mode = "off"` in that
toml (or `STASIMA_BINDING=off` on the definition). Never sticky a trunk.

**The SQLite stores open in WAL mode on first 0.1.5 start** (audit / map index / auth):
`-wal`/`-shm` files appear beside the databases — normal and persistent. `admin backup` is
unaffected (SQLite's own backup API); hand-copies of a live database must include the sidecars.

**If clients reach the http service through a bridge** (`mcp-proxy`), the restart order is a rule:
restart the service first, THEN fully restart the client so it respawns its bridges — a bridge
does not reconnect to a restarted service, and every open seat's next call terminates until the
client restart.

## 1.0.2 → 0.1.3

Yes, the version number goes *down* — this release executes the 0.x reset (see CHANGELOG). pip
installs the highest **non-yanked** version, so once 1.0.0–1.0.2 are yanked, `pip install --upgrade
stasima` lands 0.1.3 correctly.

### What breaks on the wire

Every client re-connects to the new shapes simultaneously at cutover. Skills and any scripted
consumers must expect:

| Tool | Before | After |
|---|---|---|
| `kip_get` | bare string | dict: `text`, `path`, `status`, `title` (+ `resolved_from`, `vantages`) — and it now **follows tombstones by default** (`resolve="exact"` for the old behavior of reading exactly the asked edition) |
| `canon_diff` | full bodies in `changed[].content` | pointers (`path`/`title`/`type`/`status`) + `changed_count` + `logs[]` (land narratives, full) |
| `list_entries`, `my_perspective` | list of path strings | list of `{path, title, status, type}` |
| `vap_for` | every horizon, full, unbounded | pointers + preview by default, bounded 16, `detail="full"` opt-in; adds `binds_status`, `count`, `total`, `truncated`, `offset` |
| `map_search` | all editions, no status | **live-only by default**, `include_superseded=true` opt-in, `status` on every hit |

New optional parameters (non-breaking): `kip_commit(horizon=, horizon_title=)`,
`imp_send(supersedes=)`, `config: git_network_timeout`.

### The sequence

1. **Back up first.** `stasima-admin backup <dest>` — it captures everything that is truth (git
   mirror, audit db, config, TOTP secret). Under 0.1.3 this survives past 2 s; under 1.0.2 run it
   at a quiet moment. The index never needs backing up — it rebuilds from git.
2. **Upgrade the package** (`pip install --upgrade stasima` once the yank/republish is done, or
   `pip install -e .` on a checkout).
3. **Quiesce the old servers.** Each stdio client spawns its own server process, and those
   processes keep the OLD code until they die. Close client sessions / the cockpit, then check the
   process table for lingering `stasima.cap_server` processes and kill any stragglers — trust the
   process table, not the app's connection badge (both directions of that lesson are on the
   record). A session that reconnects spawns a fresh server on the new code automatically.
4. **Let the index migrate, then rebuild it.** New columns are added automatically on first open
   (additive `ALTER TABLE`, no data touched). Then run `stasima-admin reindex` once: canon rows
   gain their derived positions, listings gain their enrichment, and every envelope-pinned field
   flows to its column. The index is a throwaway cache — a reindex is always safe. It prints
   nothing until it finishes — budget ~1.5 minutes per ~600 entries on modest hardware (measured);
   and reads stay serviceable in the window between the upgrade and the reindex (unmigrated rows
   simply read as unpinned until the rebuild fills them).
5. **Redeploy the skills.** Skill files are encodings of canon; regenerate/copy the current
   editions so instances aren't taught the pre-0.1.3 contract (the Atrax encodings regenerate from
   the ::E dock sources; Strophos's update ships with the suite). An instance running an old skill
   against a new server will mis-predict return shapes until its skills are current.
6. **Verify.** `stasima-admin status` (audit chain verifies, canon seq correct), then one
   end-to-end read from a client: `kip_get` on any superseded path should return the living edition
   with `resolved_from` — if it does, the new read layer is serving.

### Realities to know, not fix

- **History is unpinned.** Entries authored before 0.1.3 carry no envelope pins (envelopes are
  immutable — there is no back-pinning). Canon rows still get true positions (derived from canon's
  own history at reindex); perspective history orders by an honest fallback until/unless the
  declared-clock retro map is applied (a deployment-level decision, after each seat verifies its
  extracted history).
- **Backup-during-use contends.** A long backup runs as a second git process against the same
  repository while interactive ops hold a tight timeout; interactive calls during a large backup
  window may see transient `BackendUnavailable`. Schedule long backups at quiet moments.
- **Rollback is safe.** Old code ignores the new index columns and treats envelope pins as inert
  fields; `pip install stasima==<previous>` plus a reindex returns you to the prior behavior.
  Entries written meanwhile keep their pins (harmless to the old reader).

### One-line health check after any upgrade

```
stasima-admin status && stasima-admin verify
```
Audit chain intact + canon seq as expected = the substrate came through whole.
