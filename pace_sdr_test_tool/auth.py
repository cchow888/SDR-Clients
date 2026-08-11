"""
OAuth 2.0 (3LO) authentication for the PACE SDR API test tool.

DESIGN CHOICE WORTH UNDERSTANDING BEFORE MODIFYING THIS FILE:
get_access_token() mints a FRESH access token via the refresh grant on
every single call, rather than trying to cache and reuse one across
separate command invocations. This is a direct response to real pain
hit during manual testing of the main app (see its
NH_PACE_SDR_Forge_3LO_Auth_Setup_Guide.md): a shell variable holding an
access token doesn't survive across terminal tabs, new windows, or
process restarts, and repeatedly trying to persist/reuse one caused
hours of "the token is empty" and stale-token confusion. A refresh
call is fast, needs no browser interaction, and costs nothing
meaningful to just do on every run — so there's no real reason to
optimize it away and reintroduce that whole failure mode here.

The refresh token itself DOES persist (Keychain, see token_store.py)
and is what makes the above possible without a browser prompt every
time. Manual browser consent (run_manual_auth_flow) is only needed
once, or again later if the stored refresh token is ever lost or
stops working.
"""

import time
import webbrowser
from urllib.parse import urlencode, urlparse, parse_qs

import requests

from .config import Config
from . import token_store

TOKEN_URL = "https://auth.atlassian.com/oauth/token"
AUTHORIZE_URL = "https://auth.atlassian.com/authorize"

REQUEST_TIMEOUT_SECONDS = 15


class AuthError(Exception):
    """Raised for any authentication failure — token exchange, refresh,
    or a malformed callback URL during manual entry."""


def build_authorize_url(config: Config, state: str) -> str:
    params = {
        "audience": "api.atlassian.com",
        "client_id": config.client_id,
        "scope": config.scope_string,
        "redirect_uri": config.redirect_uri,
        "state": state,
        "response_type": "code",
        "prompt": "consent",
        "sns": f"{config.app_id}.{config.env_id}",
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def extract_code_from_callback(callback_input: str) -> str:
    """
    Accepts either a bare authorization code or the full pasted
    callback URL (the address-bar contents after clicking Accept, even
    though the page itself shows a connection error — expected, see
    README). Handles both so the person running this doesn't have to
    manually pick the code out of the URL themselves.
    """
    callback_input = callback_input.strip()
    if callback_input.startswith("http"):
        parsed = urlparse(callback_input)
        query = parse_qs(parsed.query)
        code_values = query.get("code")
        if not code_values:
            raise AuthError("No 'code' parameter found in the pasted callback URL.")
        return code_values[0]
    return callback_input


def run_manual_auth_flow(config: Config) -> dict:
    """
    Prints the authorize URL (and best-effort opens it in a browser),
    prompts for the resulting callback URL or bare code, exchanges it,
    and saves the new refresh token to Keychain. Returns the full token
    response dict.
    """
    # Not a security-critical random value for this local dev tool's
    # CSRF-protection purposes — just needs to not be the literal
    # placeholder text the Developer Console displays by default.
    state = str(int(time.time()))
    url = build_authorize_url(config, state)

    print("\nOpen this URL and click Accept:\n")
    print(url)
    print(
        "\nThe browser will try to load a localhost callback and show a "
        "connection error page afterward — that's expected, nothing is "
        "listening there. The code is in the address bar regardless of "
        "the page failing to load. Copy it (or the whole URL) promptly "
        "— it expires in 5 minutes.\n"
    )
    try:
        webbrowser.open(url)
    except Exception:
        pass  # Best-effort — the printed URL above is the real fallback.

    callback_input = input("Paste the full callback URL (or just the code): ").strip()
    code = extract_code_from_callback(callback_input)

    tokens = exchange_code_for_tokens(config, code)
    token_store.save_refresh_token(config, tokens["refresh_token"])
    return tokens


def exchange_code_for_tokens(config: Config, code: str) -> dict:
    response = requests.post(
        TOKEN_URL,
        headers={"Content-Type": "application/json"},
        json={
            "grant_type": "authorization_code",
            "client_id": config.client_id,
            "client_secret": config.client_secret,
            "code": code,
            "redirect_uri": config.redirect_uri,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    return _handle_token_response(response, context="authorization code exchange")


def refresh_access_token(config: Config, refresh_token: str) -> dict:
    response = requests.post(
        TOKEN_URL,
        headers={"Content-Type": "application/json"},
        json={
            "grant_type": "refresh_token",
            "client_id": config.client_id,
            "client_secret": config.client_secret,
            "refresh_token": refresh_token,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    return _handle_token_response(response, context="token refresh")


def _handle_token_response(response: requests.Response, context: str) -> dict:
    try:
        data = response.json()
    except ValueError:
        raise AuthError(
            f"{context} failed: non-JSON response ({response.status_code}): "
            f"{response.text[:200]}"
        )

    if response.status_code != 200 or "access_token" not in data:
        error = data.get("error", "unknown_error")
        description = data.get("error_description", "no description provided")
        raise AuthError(f"{context} failed: {error} — {description}")

    return data


def get_access_token(config: Config) -> str:
    """
    Main entry point used by everything else in this tool. Always
    returns a fresh, valid access token — self-healing if the stored
    refresh token is missing or has stopped working, by falling back
    to the manual browser flow automatically rather than failing with
    a cryptic downstream 401.
    """
    stored_refresh_token = token_store.load_refresh_token(config)

    if stored_refresh_token:
        try:
            tokens = refresh_access_token(config, stored_refresh_token)
            token_store.save_refresh_token(config, tokens["refresh_token"])
            return tokens["access_token"]
        except AuthError as e:
            print(f"Stored refresh token no longer works ({e}) — falling back to manual re-authorization.")

    tokens = run_manual_auth_flow(config)
    return tokens["access_token"]
