"""
Unit tests for auth.py — URL building, callback parsing, and token
response handling. All network calls are mocked; nothing here hits
Atlassian's real token endpoint or touches Keychain.
"""

from unittest.mock import patch, MagicMock

import pytest

from pace_sdr_test_tool.auth import (
    build_authorize_url,
    extract_code_from_callback,
    exchange_code_for_tokens,
    refresh_access_token,
    AuthError,
)
from pace_sdr_test_tool.config import Config


@pytest.fixture
def sample_config():
    return Config(
        client_id="test-client-id",
        client_secret="test-secret",
        site="example.atlassian.net",
        cloud_id="cloud-123",
        app_id="app-123",
        env_id="env-123",
        redirect_uri="https://localhost/callback",
        scopes=["read:sdr_record:custom", "write:sdr_record:custom", "offline_access"],
        keychain_service_prefix="test-prefix",
    )


def test_build_authorize_url_includes_all_required_params(sample_config):
    url = build_authorize_url(sample_config, state="test-state-123")

    assert "client_id=test-client-id" in url
    assert "state=test-state-123" in url
    assert "prompt=consent" in url
    assert "response_type=code" in url
    assert "sns=app-123.env-123" in url
    # Scopes are space-joined then URL-encoded — check for the encoded form
    assert "read%3Asdr_record%3Acustom" in url


def test_extract_code_from_bare_code():
    assert extract_code_from_callback("abc123code") == "abc123code"


def test_extract_code_from_full_callback_url():
    url = "https://localhost/callback?state=xyz&code=abc123code"
    assert extract_code_from_callback(url) == "abc123code"


def test_extract_code_strips_whitespace():
    assert extract_code_from_callback("  abc123code  \n") == "abc123code"


def test_extract_code_raises_when_missing_from_url():
    url = "https://localhost/callback?state=xyz"
    with pytest.raises(AuthError):
        extract_code_from_callback(url)


@patch("pace_sdr_test_tool.auth.requests.post")
def test_exchange_code_for_tokens_success(mock_post, sample_config):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "access_token": "fake-access-token",
        "refresh_token": "fake-refresh-token",
        "expires_in": 3600,
    }
    mock_post.return_value = mock_response

    result = exchange_code_for_tokens(sample_config, "some-code")

    assert result["access_token"] == "fake-access-token"
    mock_post.assert_called_once()
    sent_body = mock_post.call_args.kwargs["json"]
    assert sent_body["grant_type"] == "authorization_code"
    assert sent_body["code"] == "some-code"
    assert sent_body["client_secret"] == "test-secret"


@patch("pace_sdr_test_tool.auth.requests.post")
def test_refresh_access_token_success(mock_post, sample_config):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "access_token": "new-access-token",
        "refresh_token": "new-refresh-token",
        "expires_in": 3600,
    }
    mock_post.return_value = mock_response

    result = refresh_access_token(sample_config, "old-refresh-token")

    assert result["access_token"] == "new-access-token"
    sent_body = mock_post.call_args.kwargs["json"]
    assert sent_body["grant_type"] == "refresh_token"
    assert sent_body["refresh_token"] == "old-refresh-token"


@patch("pace_sdr_test_tool.auth.requests.post")
def test_refresh_access_token_raises_clear_error_on_invalid_token(mock_post, sample_config):
    mock_response = MagicMock()
    mock_response.status_code = 401
    mock_response.json.return_value = {
        "error": "unauthorized_client",
        "error_description": "refresh_token is invalid",
    }
    mock_post.return_value = mock_response

    with pytest.raises(AuthError) as exc_info:
        refresh_access_token(sample_config, "dead-refresh-token")

    assert "refresh_token is invalid" in str(exc_info.value)


@patch("pace_sdr_test_tool.auth.requests.post")
def test_handles_non_json_response_gracefully(mock_post, sample_config):
    mock_response = MagicMock()
    mock_response.status_code = 502
    mock_response.json.side_effect = ValueError("not json")
    mock_response.text = "<html>Bad Gateway</html>"
    mock_post.return_value = mock_response

    with pytest.raises(AuthError) as exc_info:
        refresh_access_token(sample_config, "some-token")

    assert "502" in str(exc_info.value)
