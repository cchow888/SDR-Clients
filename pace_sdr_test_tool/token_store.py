"""
Credential storage for the PACE SDR API test tool — macOS Keychain via
the `keyring` library (same underlying store as the `security` CLI
commands used during manual testing, just accessed through a proper
Python library instead of shelling out).

Only ONE thing gets stored here — the refresh token. Everything else
config-related, including the client_secret, lives in .env instead.
That split is deliberate, not an oversight:

- client_secret is a "set once by a human" value, same as every other
  .env value — gitignored, fine to live in a config file.
- The refresh token is a ROTATING runtime value: every time it's used,
  Atlassian issues a brand new one and immediately invalidates the old
  one. A static config file is the wrong home for something this tool
  needs to both read AND rewrite on every single use — that's exactly
  what a credential store like Keychain is for.
"""

from typing import Optional

import keyring
import keyring.errors

from .config import Config


class TokenStoreError(Exception):
    """Raised when a Keychain read/write fails unexpectedly."""


def save_refresh_token(config: Config, refresh_token: str) -> None:
    if not refresh_token:
        raise TokenStoreError(
            "Refused to save an empty refresh token — this would silently "
            "break the next refresh attempt with a confusing error instead "
            "of failing clearly right here."
        )
    keyring.set_password(config.keychain_refresh_token_service, config.client_id, refresh_token)


def load_refresh_token(config: Config) -> Optional[str]:
    """Returns None if nothing is stored yet — NOT an error condition,
    just means the auth flow hasn't run yet (or was cleared)."""
    return keyring.get_password(config.keychain_refresh_token_service, config.client_id)


def clear_refresh_token(config: Config) -> None:
    """Deletes the stored refresh token, forcing a fresh manual auth
    flow on the next command that needs one. Useful after rotating the
    client secret, or when troubleshooting."""
    try:
        keyring.delete_password(config.keychain_refresh_token_service, config.client_id)
    except keyring.errors.PasswordDeleteError:
        pass  # Already empty — not an error for the caller's purposes.
