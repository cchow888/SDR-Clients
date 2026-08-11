"""
Command-line entry point for the PACE SDR API test tool.

    python -m pace_sdr_test_tool auth
    python -m pace_sdr_test_tool clear-auth
    python -m pace_sdr_test_tool test debug-echo
    python -m pace_sdr_test_tool update-sdr SDR-2026-0051 --field finalAuditNotes "test note"
"""

import json
import sys

import click

from .config import load_config, ConfigError
from .api_client import ApiClient, ApiError
from .auth import AuthError, run_manual_auth_flow
from . import token_store


def _get_config_or_exit():
    try:
        return load_config()
    except ConfigError as e:
        click.echo(f"Configuration error: {e}", err=True)
        sys.exit(1)


@click.group()
def cli():
    """PACE SDR External Write API test tool."""
    pass


@cli.command()
def auth():
    """Run the manual OAuth consent flow and store the refresh token."""
    config = _get_config_or_exit()
    try:
        run_manual_auth_flow(config)
        click.echo("Authorization successful — refresh token stored in Keychain.")
    except AuthError as e:
        click.echo(f"Authorization failed: {e}", err=True)
        sys.exit(1)


@cli.command(name="clear-auth")
def clear_auth():
    """Delete the stored refresh token — forces a fresh manual auth flow next run."""
    config = _get_config_or_exit()
    token_store.clear_refresh_token(config)
    click.echo("Stored refresh token cleared.")


@cli.group(name="test")
def test_group():
    """Test individual endpoints directly."""
    pass


@test_group.command(name="debug-echo")
def test_debug_echo():
    """Call the debugEcho diagnostic endpoint."""
    config = _get_config_or_exit()
    client = ApiClient(config)
    try:
        result = client.debug_echo()
        click.echo(json.dumps(result, indent=2))
    except ApiError as e:
        click.echo(f"debugEcho failed: {e}", err=True)
        sys.exit(1)


@cli.command(name="update-sdr")
@click.argument("sdr_id")
@click.option(
    "--field", "fields", multiple=True, nargs=2, metavar="NAME VALUE",
    help="A field to update, e.g. --field finalAuditNotes \"test note\". "
         "Repeat --field for multiple fields in one call.",
)
def update_sdr(sdr_id, fields):
    """Update one or more fields on an existing SDR record."""
    if not fields:
        click.echo("At least one --field NAME VALUE is required.", err=True)
        sys.exit(1)

    config = _get_config_or_exit()
    client = ApiClient(config)
    payload = dict(fields)

    try:
        result = client.update_sdr_record(sdr_id, payload)
        click.echo(json.dumps(result, indent=2))
    except ApiError as e:
        click.echo(f"update-sdr failed: {e}", err=True)
        sys.exit(1)


def main():
    cli()


if __name__ == "__main__":
    main()
