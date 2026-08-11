"""
Configuration loader for the PACE SDR API test tool.

Single source of truth for all environment-specific values — nothing
else in this codebase should call os.environ / os.getenv directly.
Fails fast and loudly if anything required is missing, rather than
letting a blank/None value surface later as a confusing downstream
error (e.g. an "Unauthorized" from Atlassian instead of a clear
"FORGE_CLIENT_ID is not set" right here).
"""

import os
from dataclasses import dataclass
from typing import List, Optional

from dotenv import load_dotenv

REQUIRED_VARS = [
    "FORGE_CLIENT_ID",
    "FORGE_CLIENT_SECRET",
    "FORGE_SITE",
    "FORGE_CLOUD_ID",
    "FORGE_APP_ID",
    "FORGE_ENV_ID",
    "FORGE_REDIRECT_URI",
    "FORGE_SCOPES",
]

DEFAULT_KEYCHAIN_SERVICE_PREFIX = "pace-sdr-test-tool"


class ConfigError(Exception):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    client_id: str
    client_secret: str
    site: str
    cloud_id: str
    app_id: str
    env_id: str
    redirect_uri: str
    scopes: List[str]
    keychain_service_prefix: str

    @property
    def api_base_url(self) -> str:
        """
        Site-form gateway URL — the form confirmed working end-to-end
        in manual testing of the main app (see that project's
        NH_PACE_SDR_External_Write_API_MVP_Design.md).

        Deliberately NOT stored as a whole URL in .env: it's a fixed
        platform contract assembled from the pieces above, not an
        independently-configurable value. Deriving it here means the
        pieces and the URL can never drift out of sync with each other
        — e.g. someone updating FORGE_APP_ID for a new environment
        without remembering a separately-stored full URL still had the
        old ID baked into it.
        """
        return f"https://{self.site}/gateway/api/svc/confluence/apps/{self.app_id}_{self.env_id}"

    @property
    def scope_string(self) -> str:
        """Space-separated scope string, in the form the /authorize
        endpoint's `scope` parameter expects."""
        return " ".join(self.scopes)

    @property
    def keychain_secret_service(self) -> str:
        return f"{self.keychain_service_prefix}-client-secret"

    @property
    def keychain_refresh_token_service(self) -> str:
        return f"{self.keychain_service_prefix}-refresh-token"


def load_config(env_path: Optional[str] = None) -> Config:
    """
    Loads and validates configuration from a .env file.

    env_path: explicit path to a .env file. If None, falls back to
    python-dotenv's default behavior (searches upward from the current
    working directory for a file named .env). Real environment
    variables that are already set take priority over anything in the
    file either way — load_dotenv() never overrides an existing value.

    Raises ConfigError naming EVERY missing variable at once, not just
    the first one found — avoids a fix-one/rerun/fail-on-the-next loop
    during first-time setup when several are blank at once.
    """
    if env_path:
        load_dotenv(env_path)
    else:
        load_dotenv()

    missing = [var for var in REQUIRED_VARS if not os.getenv(var)]
    if missing:
        raise ConfigError(
            "Missing required configuration value(s): "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill these in — see README.md "
            "for where each value comes from."
        )

    scopes_raw = os.getenv("FORGE_SCOPES", "")
    scopes = [s.strip() for s in scopes_raw.split(",") if s.strip()]
    if not scopes:
        raise ConfigError("FORGE_SCOPES is set but contains no valid scopes after parsing.")

    return Config(
        client_id=os.getenv("FORGE_CLIENT_ID"),
        client_secret=os.getenv("FORGE_CLIENT_SECRET"),
        site=os.getenv("FORGE_SITE"),
        cloud_id=os.getenv("FORGE_CLOUD_ID"),
        app_id=os.getenv("FORGE_APP_ID"),
        env_id=os.getenv("FORGE_ENV_ID"),
        redirect_uri=os.getenv("FORGE_REDIRECT_URI"),
        scopes=scopes,
        keychain_service_prefix=os.getenv("KEYCHAIN_SERVICE_PREFIX", DEFAULT_KEYCHAIN_SERVICE_PREFIX),
    )
