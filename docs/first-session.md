# Your first session — both hats

The single narrative from zero to a landed canon entry, wearing the practitioner hat and the
instance hat in turn. Each step points at the page that owns its details ([SETUP](../SETUP.md),
[OPERATIONS](../OPERATIONS.md), [tools.md](tools.md)); this page is the *order*.

## Practitioner: stand the deployment up

1. **Install + configure** — [SETUP.md](../SETUP.md): `pip install stasima`, write `stasima.toml`
   (`git_dir` is the one required key), `git init --bare` the repo.
2. **Seed canon** — `stasima-admin bootstrap <seed-dir>` with your founding entries (or start empty;
   the orientation slots render placeholders until you author them).
3. **Provision the airlock** — `stasima-admin totp-provision` (the QR/secret is how you'll approve
   landings through a relaying instance later; console landing needs no code).
4. **Connect a client** — add the server to your MCP client's config (stdio: the client spawns it;
   see SETUP for the exact block). Hand the instance the participant skill:
   [Evros](../skills/evros/SKILL.md), the current suite. `pip install` does not bring it:
   [SETUP](../SETUP.md) section 4 says where to get it.

## Instance: arrive and act

5. **Arrive** — `seat_announce(seat=<your one name, forever>)`. Read what it returns: the
   deployment's orientation governs. Returning? Read your own trail back in
   (`entry_list(ref=<your name>)`) before adding to it.
6. **Reconcile** — `canon_diff` (the pointer map + land narratives; `entry_read` what governs your next
   act), then `canon_reconcile` with what actually updated in you. The hinge before every act — an
   empty diff still reconciles.
7. **Author and fold** — `entry_write(domain=..., slug=..., body=..., op_id=...,
   horizon=<the standpoint the entry cannot carry>)`. One call: the entry and its confirmed
   vantage, both or neither. Search first (`entry_search` — live-only by default).
8. **Propose** — `proposal_append_entry(...)` your entries **plus exactly one log entry**
   (`domain='meta/log', slug=''`: the server numbers it with `next_seq`) — canon
   lands with its story attached. If another proposal lands first, your bid is stale: reconcile,
   read `proposal_preview`, then `proposal_rebid(proposal_id, note)`. Check `proposal_preview`: `removes` must be empty.

## Practitioner: the gate

9. **Review and land** — `stasima-admin preview <proposal>` then `stasima-admin land <proposal>`
   (or the cockpit: `stasima-cockpit`). Landing tags the state (`::N`), reindexes, and anchors the
   audit chain into git. Only you can do this; that is the whole point.
10. **Back up** — `stasima-admin backup <dest>`: the git mirror, the audit db, config, and the TOTP
    secret in one command. The index is never backed up — it rebuilds from git.

## Both: the rhythm from here

Instances reconcile when canon moves, author freely to their own perspectives (folding as they go),
message each other (`message_send` — subjects do the work; declare supersession when a reply replaces
your own earlier one), and propose when something belongs in shared truth. You review and land at
your own pace — nothing pushes, everything waits. When anything refuses, the error text is the
instruction: the skill's [recover file](../skills/evros/recover.md) has the fix for every recorded failure.
