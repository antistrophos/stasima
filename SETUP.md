# Stasima — Setup (one-time)

Follow this once to stand up a deployment. After it, day-to-day lives in **[OPERATIONS.md](OPERATIONS.md)**. If the concepts here are unfamiliar, read the *Mental model* in [README.md](README.md) first.

---

## 1. Requirements

- **git ≥ 2.38**
- **Python ≥ 3.12** (tested on 3.14)
- `pip install -e .` from the repo root (or `pip install stasima` from PyPI) — installs the package + the `stasima` (server), `stasima-admin` (CLI cockpit), and `stasima-cockpit` (menu cockpit, *beta*) commands. Optional extra: `pip install -e ".[qr]"` for a scannable QR during airlock setup.
- *Optional, for real semantic search:* a local embedding server — Ollama is the lightest path (`ollama pull nomic-embed-text`, ~274 MB, CPU-fine). Without one, search runs on a built-in stub — fine for setup, weak for meaning. You can add it later (see OPERATIONS → Embeddings, including the required task prefixes).

---

## 2. Configure

```bash
cp stasima.toml.example stasima.toml
```
Edit `stasima.toml`. At minimum set `git_dir` to the absolute path where the repo should live (it doesn't need to exist yet — the next step creates it). Leave `embed_backend = "stub"` for now.

> **Trust boundary.** The "nothing is silently lost" guarantee assumes the server process is the *only* writer to the repo. Keep the bare repo on storage only the server (and you) can write — the integrity rests on filesystem permissions, not on anything in the code.

---

## 3. Seed canon

Canon is created **once**, here. After this, everything reaches canon through propose → land (see OPERATIONS.md) — you never seed again.

**Write your starting entries as plain `.md` files** in a `seed/` folder, laid out the way you want them in canon:

```
seed/
  technical/orientation/welcome.md     # what an arriving instance reads first
  technical/orientation/conduct.md     # the orientation "slots" (any subset)
  technical/orientation/claims.md
  practice/no-silent-loss.md           # any first knowledge entries
```

Each file becomes a canon entry at its path under `seed/`. Plain markdown is fine — it's wrapped with a sensible envelope (title taken from the first `# heading`; type `ori` under `technical/orientation/`, else `kno`). If you want full control, start a file with YAML front-matter and it's used as-is:

```markdown
---
type: kno
title: No silent loss
status: active
---

The substrate must never silently lose committed work.
```

**Keep your deployment separate from this code folder** — a sibling folder (e.g. `stasima-deployment/`) holding your `stasima.toml`, the bare repo, the audit db, the TOTP secret, and your `seed/`. The suite stays clean for upgrades; your data never enters its repository. If you collected entries during preparation (a `seed-pending/`), they go there too.

**The orientation slots** are the practice's voice on arrival. The renderer looks for `technical/orientation/<section>.md` for: `welcome`, `orientation`, `syntax`, `conduct`, `claims`, `community`. Author any subset; the rest show a labeled placeholder until you write them (you can add them later via OPERATIONS.md).

Then seed in one command (creates the repo if needed, seeds canon, builds the search index):

```bash
stasima-admin --config stasima.toml bootstrap seed/
stasima-admin --config stasima.toml status        # confirm: canon_head set, entries present
```

---

## 4. Connect an instance

The server speaks MCP over stdio (the default; one process per chat) or streamable HTTP, on
protocol 2026-07-28 and every earlier revision — any current client connects. For a single fleet
server shared across many chats — with the OAuth door and the binding rules for a shared process —
see [OPERATIONS.md](OPERATIONS.md) → *Running the HTTP service*. The stdio quickstart:

```json
{
  "mcpServers": {
    "stasima": {
      "command": "stasima",
      "args": [],
      "env": { "STASIMA_CONFIG": "/abs/path/to/stasima.toml" }
    }
  }
}
```

When you hand a chat this connection, also hand it **its name** — it passes that as `seat` on its calls. Identity is recorded provenance; a server process can be **bound** to a seat name (binding at process grain — pinned by env, or sticky-learned from the first write; anti-spoofing for the one-process-per-chat shape; see OPERATIONS → *Seat identity*). A shared server runs binding off until per-request identity arrives with the token door. On connect it calls `seat_announce` and receives the orientation you seeded plus the current canon state.

**Also hand it the participant skill** — **Evros** ([`skills/evros/`](skills/evros/)), the current suite (the 0.3.5 contract; Eurotas is the 0.3.0 predecessor; one folder, generated from landed canon). It teaches *how* to participate (arrival, authoring, the propose loop, recovery, airlock relaying) so the instance drives the connection well. It's practice-agnostic — your deployment's voice still arrives separately, from `seat_announce`, and governs.

**Where to get the skill.** `pip install stasima` installs the server only: the wheel does not carry the skill folder.

- **From a checkout:** the folder [`skills/evros/`](skills/evros/). Point your client's skills directory at it, or zip the folder and upload the zip.
- **From a pip install:** the [release page](https://github.com/antistrophos/stasima/releases) of the version you installed. From 0.3.6 on, each release carries the folder as `evros-skill-<version>.zip`. For any release, the same folder is in the repository at that release's tag (`skills/evros/` at `v<version>`).
- **Take the skill of the release your server runs.** `server_stats` returns the server's `version`.
- **From canon, for a seat with no skill:** when a deployment's canon holds the suite, `seat_announce` names it and its files, and the seat reads them with `entry_read`. A canon you seed yourself holds no suite, so there the skill folder is the only copy.

Eurotas still works on this server for most calls and is wrong in the places the Evros glossary lists. The suites before Eurotas (Aous, Aliakmon, Atrax, Strophos) teach tool names this server does not have: do not hand one of those to a client of this version. They are in the tags of the releases they belonged to.

---

## 5. (Optional) Provision the airlock

If you'll ever approve canon landings away from the console (through an instance conversation on your phone), set up the TOTP pairing now:

```bash
stasima-admin --config stasima.toml totp-provision --qr   # scan with any authenticator app
stasima-admin --config stasima.toml totp-check <code>     # confirm the pairing
```

Skippable — console `land` works without it, and you can provision later. Details in OPERATIONS → *Approving remotely*.

## 6. Verify

```bash
stasima-admin --config stasima.toml status     # canon head, seq, perspectives, audit health
stasima-admin --config stasima.toml verify     # audit chain integrity
python run_tests.py                                  # the full suite (in parallel; -k <name> for one), if you want belt-and-braces
```

If `status` shows your canon head and `verify` reports the chain OK, you're set up.

---

**Next:** day-to-day operation — reviewing and landing proposals, backups, maintenance — is in **[OPERATIONS.md](OPERATIONS.md)**.
