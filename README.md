# PACE SDR External Write API Test Tool

A small, modular Python CLI for testing the NH PACE SDR Management app's
`apiRoute` + 3LO External Write API — `debugEcho` and `updateSdrRecord`
today, built to extend cleanly to future endpoints (SDR create,
participants) without touching the auth or transport layers.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env` — see the table below for where each value comes from.

Then run the one-time manual OAuth consent flow:

```bash
python -m pace_sdr_test_tool auth
```

This opens a browser (or prints a URL to open manually), you click Accept,
paste the resulting callback URL back into the prompt, and a refresh token
gets stored in macOS Keychain. You shouldn't need to do this again unless
the stored refresh token stops working (see "How authentication works" below).

## Where the `.env` values come from

| Variable | Where to find it |
|---|---|
| `FORGE_CLIENT_ID` / `FORGE_CLIENT_SECRET` | Developer Console → your 3LO app → **Settings** tab |
| `FORGE_SITE` | Your Atlassian site domain, e.g. `cchowdev.atlassian.net` |
| `FORGE_CLOUD_ID` | Site Settings → Connected apps → your app → **Details** tab → "Base URL for this" — the UUID right after `/svc/confluence/` |
| `FORGE_APP_ID` / `FORGE_ENV_ID` | Same Base URL — the two UUIDs joined by `_` after `/apps/` |
| `FORGE_REDIRECT_URI` | Must exactly match a Callback URL registered on the 3LO app's **Authorization** tab. `https://localhost/callback` works fine even with nothing actually listening there |
| `FORGE_SCOPES` | Comma-separated, must match what's actually been granted to the 3LO app in Developer Console → **Permissions** — both the `*:custom` scopes AND the separate `read/write:forge-app:confluence` **Granular** scope. `offline_access` is required or the refresh token won't be issued at all |

## Usage

```bash
# One-time (or after a stored refresh token stops working)
python -m pace_sdr_test_tool auth

# Test the diagnostic endpoint
python -m pace_sdr_test_tool test debug-echo

# Update one field
python -m pace_sdr_test_tool update-sdr SDR-2026-0051 --field finalAuditNotes "test note"

# Update multiple fields in one call
python -m pace_sdr_test_tool update-sdr SDR-2026-0051 \
  --field finalAuditNotes "test note" \
  --field status "In Review"

# Force a fresh manual auth flow (e.g. after rotating the client secret)
python -m pace_sdr_test_tool clear-auth
```

## How authentication works

Every command mints a **fresh access token automatically via the refresh
grant**, every time it runs. You never manually handle or paste an access
token, and there's no "works in one terminal tab but not another" problem
— nothing depends on a shell variable surviving between commands or
process runs.

The refresh token itself lives in macOS Keychain and normally lasts 90
days. It **rotates on every use** — Atlassian issues a new one each time
and invalidates the old one immediately — and this tool saves the new one
automatically every time, so that's handled for you too.

You'll only see the browser consent prompt once, or again later if the
stored refresh token stops working for any reason (expired, revoked, or
the client secret got rotated) — `get_access_token()` detects that
automatically and falls back to the manual flow rather than failing with
a confusing error.

## Project structure

```
pace_sdr_test_tool/
├── config.py       # loads + validates .env — the only place that reads env vars
├── token_store.py  # Keychain-backed refresh token storage
├── auth.py         # authorize URL, code exchange, refresh, self-healing token retrieval
├── api_client.py   # generic authenticated request method + one method per endpoint
└── cli.py          # command-line commands, thin wrappers over api_client
```

## Adding a new endpoint

1. Add a method to `ApiClient` in `api_client.py` — follow the pattern in
   `update_sdr_record`
2. Add a CLI command in `cli.py` that calls it
3. Nothing else needs to change — `auth.py`, `token_store.py`, and
   `config.py` are endpoint-agnostic by design

## Running tests

```bash
pip install -r requirements-dev.txt
pytest
```

All tests mock network calls and never touch Keychain — running the test
suite never hits the real Atlassian API or writes real test data to the
dev environment.
