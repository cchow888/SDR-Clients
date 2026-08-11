"""
Unit tests for config.py — validates fail-fast behavior and value
parsing. No real .env, network call, or Keychain access — everything
here is isolated via monkeypatched environment variables.
"""

import pytest

from pace_sdr_test_tool.config import load_config, ConfigError, REQUIRED_VARS


REQUIRED_ENV = {
    "FORGE_CLIENT_ID": "test-client-id",
    "FORGE_CLIENT_SECRET": "test-secret",
    "FORGE_SITE": "example.atlassian.net",
    "FORGE_CLOUD_ID": "cloud-id-123",
    "FORGE_APP_ID": "app-id-123",
    "FORGE_ENV_ID": "env-id-123",
    "FORGE_REDIRECT_URI": "https://localhost/callback",
    "FORGE_SCOPES": "read:sdr_record:custom,write:sdr_record:custom",
}


@pytest.fixture
def clean_env(monkeypatch):
    """Ensures no leftover FORGE_* values from a real .env or shell
    environment leak into these tests."""
    for var in REQUIRED_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("KEYCHAIN_SERVICE_PREFIX", raising=False)
    yield monkeypatch


def _load_with_no_real_dotenv_file(tmp_path):
    """Points load_config at a path that doesn't exist, so it never
    reads a real .env — isolates these tests to only the monkeypatched
    env vars set within each test."""
    return str(tmp_path / "nonexistent.env")


def test_loads_successfully_with_all_required_vars(clean_env, tmp_path):
    for key, value in REQUIRED_ENV.items():
        clean_env.setenv(key, value)

    config = load_config(env_path=_load_with_no_real_dotenv_file(tmp_path))

    assert config.client_id == "test-client-id"
    assert config.scopes == ["read:sdr_record:custom", "write:sdr_record:custom"]


def test_raises_with_all_missing_vars_named(clean_env, tmp_path):
    with pytest.raises(ConfigError) as exc_info:
        load_config(env_path=_load_with_no_real_dotenv_file(tmp_path))

    for var in REQUIRED_VARS:
        assert var in str(exc_info.value)


def test_raises_on_partial_config_naming_only_whats_missing(clean_env, tmp_path):
    clean_env.setenv("FORGE_CLIENT_ID", "test-client-id")
    clean_env.setenv("FORGE_SITE", "example.atlassian.net")

    with pytest.raises(ConfigError) as exc_info:
        load_config(env_path=_load_with_no_real_dotenv_file(tmp_path))

    message = str(exc_info.value)
    assert "FORGE_CLIENT_SECRET" in message
    assert "FORGE_CLIENT_ID" not in message  # was set — shouldn't be flagged as missing


def test_api_base_url_is_site_form(clean_env, tmp_path):
    for key, value in REQUIRED_ENV.items():
        clean_env.setenv(key, value)

    config = load_config(env_path=_load_with_no_real_dotenv_file(tmp_path))

    assert config.api_base_url == (
        "https://example.atlassian.net/gateway/api/svc/confluence/apps/app-id-123_env-id-123"
    )


def test_scope_string_is_space_joined(clean_env, tmp_path):
    for key, value in REQUIRED_ENV.items():
        clean_env.setenv(key, value)

    config = load_config(env_path=_load_with_no_real_dotenv_file(tmp_path))

    assert config.scope_string == "read:sdr_record:custom write:sdr_record:custom"


def test_scopes_with_extra_whitespace_are_trimmed(clean_env, tmp_path):
    for key, value in REQUIRED_ENV.items():
        clean_env.setenv(key, value)
    clean_env.setenv("FORGE_SCOPES", " read:sdr_record:custom , write:sdr_record:custom ")

    config = load_config(env_path=_load_with_no_real_dotenv_file(tmp_path))

    assert config.scopes == ["read:sdr_record:custom", "write:sdr_record:custom"]


def test_keychain_service_prefix_defaults_when_not_set(clean_env, tmp_path):
    for key, value in REQUIRED_ENV.items():
        clean_env.setenv(key, value)

    config = load_config(env_path=_load_with_no_real_dotenv_file(tmp_path))

    assert config.keychain_service_prefix == "pace-sdr-test-tool"
