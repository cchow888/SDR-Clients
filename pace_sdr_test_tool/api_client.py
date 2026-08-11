"""
Authenticated HTTP client for the PACE SDR External Write API.

Every call goes through _call(), which handles attaching a fresh
bearer token (see auth.get_access_token — minted fresh on every call,
not cached/reused across process invocations, by design). Endpoint-
specific methods below are thin wrappers on top — adding a new
endpoint later means adding one small method here, not touching any
auth or transport logic.
"""

from typing import Any, Dict, Optional

import requests

from .config import Config
from . import auth

REQUEST_TIMEOUT_SECONDS = 15


class ApiError(Exception):
    """Raised for any non-2xx response, with the endpoint, status code,
    and response body included so failures are debuggable from the
    error message alone, without needing to re-run with extra logging."""


class ApiClient:
    def __init__(self, config: Config):
        self.config = config

    def _call(self, method: str, path: str, json_body: Optional[dict] = None) -> Dict[str, Any]:
        token = auth.get_access_token(self.config)
        url = f"{self.config.api_base_url}{path}"

        response = requests.request(
            method,
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            json=json_body,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

        if not response.ok:
            raise ApiError(
                f"{method} {path} failed: {response.status_code} — {response.text[:500]}"
            )

        if not response.text:
            return {}
        return response.json()

    def debug_echo(self) -> Dict[str, Any]:
        return self._call("GET", "/debugEcho")

    def update_sdr_record(self, sdr_id: str, fields: Dict[str, Any]) -> Dict[str, Any]:
        """
        fields: dict of SDR_RECORD_COLUMNS-named fields to update, e.g.
        {"finalAuditNotes": "..."}. See the main app's src/sql/schema.js
        for the authoritative column list — deliberately not duplicated
        here, to avoid the two ever silently drifting apart.
        """
        return self._call("PUT", f"/sdrRecords/{sdr_id}", json_body=fields)
