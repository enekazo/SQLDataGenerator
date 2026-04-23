"""Click CLI entrypoint for the Oracle Dummy Data Generator."""
from __future__ import annotations

import json
import sys

import click

from datagen import profile as prof_mod
from datagen import schema as schema_mod
from datagen import service as svc_mod
from datagen.selector import pick_profile


# ---------------------------------------------------------------------------
# Root group
# ---------------------------------------------------------------------------

@click.group()
def cli():
    """Oracle Dummy Data Generator — generate realistic DML against an Oracle DB."""


# ===========================================================================
# profile commands
# ===========================================================================

@cli.group("profile")
def profile_group():
    """Manage database connection profiles."""


@profile_group.command("add")
@click.argument("name")
def profile_add(name: str):
    """Create a new connection profile."""
    if name in prof_mod.list_profiles():
        overwrite = click.confirm(f"Profile '{name}' already exists. Overwrite?", default=False)
        if not overwrite:
            return

    click.echo(f"Creating profile: {name}")
    host = click.prompt("Host", default="localhost")
    port = click.prompt("Port", default=1521, type=int)
    service_name = click.prompt("Service name", default="FREEPDB1")
    schema = click.prompt("Schema / Owner")
    user = click.prompt("Username")
    password = click.prompt("Password", hide_input=True)
    cpm = click.prompt("Changes per minute", default=60, type=int)

    data = {
        "name": name,
        "host": host,
        "port": port,
        "service_name": service_name,
        "schema": schema.upper(),
        "user": user,
        "password": password,
        "changes_per_minute": cpm,
        "dml_weights": {"insert": 0.5, "update": 0.3, "delete": 0.2},
    }
    prof_mod.save_profile(data)
    click.echo(f"Profile '{name}' saved.")


@profile_group.command("list")
def profile_list():
    """List all saved profiles."""
    names = prof_mod.list_profiles()
    if not names:
        click.echo("No profiles found. Create one with: datagen profile add <name>")
        return
    for n in names:
        p = prof_mod.load_profile(n)
        click.echo(f"  {n}  →  {p['user']}@{p['host']}:{p['port']}/{p['service_name']}")


@profile_group.command("show")
@click.argument("name", required=False)
def profile_show(name: str):
    """Show details of a profile (omit NAME to pick interactively)."""
    profile = _resolve_profile(name)
    display = {k: v for k, v in profile.items() if k != "password"}
    display["password"] = "***"
    click.echo(json.dumps(display, indent=2))


@profile_group.command("test")
@click.argument("name", required=False)
def profile_test(name: str):
    """Test Oracle connection for a profile."""
    profile = _resolve_profile(name)
    click.echo(f"Testing connection for '{profile['name']}'…")
    ok, msg = prof_mod.test_connection(profile)
    symbol = "✓" if ok else "✗"
    click.echo(f"  {symbol}  {msg}")
    sys.exit(0 if ok else 1)


@profile_group.command("delete")
@click.argument("name", required=False)
def profile_delete(name: str):
    """Delete a saved profile."""
    profile = _resolve_profile(name)
    if click.confirm(f"Delete profile '{profile['name']}'?", default=False):
        prof_mod.delete_profile(profile["name"])
        click.echo(f"Profile '{profile['name']}' deleted.")


# ===========================================================================
# schema commands
# ===========================================================================

@cli.group("schema")
def schema_group():
    """Extract and inspect the Oracle schema for a profile."""


@schema_group.command("extract")
@click.argument("name", required=False)
def schema_extract(name: str):
    """Connect to Oracle and extract the schema (saves to schema.json)."""
    profile = _resolve_profile(name)
    click.echo(f"Extracting schema for '{profile['name']}' (schema={profile['schema']})…")
    try:
        data = schema_mod.extract_schema(profile)
        n_tables = len(data.get("tables", {}))
        click.echo(f"  ✓  Extracted {n_tables} table(s).  Saved to profiles/{profile['name']}/schema.json")
    except Exception as exc:
        click.echo(f"  ✗  {exc}", err=True)
        sys.exit(1)


@schema_group.command("show")
@click.argument("name", required=False)
def schema_show(name: str):
    """Pretty-print the extracted schema for a profile."""
    profile = _resolve_profile(name)
    data = prof_mod.load_schema(profile["name"])
    if not data:
        click.echo(f"No schema found for '{profile['name']}'. Run: datagen schema extract", err=True)
        sys.exit(1)

    tables = data.get("tables", {})
    click.echo(f"Schema: {data.get('owner')}   (extracted {data.get('extracted_at', '?')})\n")
    for tbl, meta in tables.items():
        pk_str = ", ".join(meta.get("primary_keys", [])) or "(none)"
        click.echo(f"  TABLE {tbl}  — PK: {pk_str}")
        for col in meta.get("columns", []):
            nullable = "" if col["nullable"] else " NOT NULL"
            prec = f"({col['precision']},{col['scale']})" if col.get("precision") else \
                   f"({col['length']})" if col.get("length") else ""
            click.echo(f"      {col['name']:<30} {col['type']}{prec}{nullable}")
        fks = meta.get("foreign_keys", [])
        for fk in fks:
            click.echo(f"      FK: {fk['column']} → {fk['references_table']}.{fk['references_column']}")
        click.echo()


# ===========================================================================
# service commands
# ===========================================================================

@cli.command("start")
@click.argument("name", required=False)
def start(name: str):
    """Start the background DML worker (omit NAME to pick interactively)."""
    profile = _resolve_profile(name)
    svc_mod.start(profile)


@cli.command("stop")
def stop():
    """Stop the running DML worker."""
    svc_mod.stop()


@cli.command("status")
def status():
    """Show whether the worker is running."""
    svc_mod.status()


# ===========================================================================
# config commands
# ===========================================================================

@cli.group("config")
def config_group():
    """Adjust runtime configuration for a profile."""


@config_group.command("set-rate")
@click.argument("rate", type=int)
@click.argument("name", required=False)
def config_set_rate(rate: int, name: str):
    """Set changes per minute for a profile (omit NAME to pick interactively)."""
    profile = _resolve_profile(name)
    profile["changes_per_minute"] = rate
    prof_mod.save_profile(profile)
    click.echo(f"Rate updated: {profile['name']} → {rate} changes/min")


@config_group.command("set-weights")
@click.option("--insert", "insert_w", type=float, default=0.5, show_default=True)
@click.option("--update", "update_w", type=float, default=0.3, show_default=True)
@click.option("--delete", "delete_w", type=float, default=0.2, show_default=True)
@click.argument("name", required=False)
def config_set_weights(insert_w: float, update_w: float, delete_w: float, name: str):
    """Set INSERT/UPDATE/DELETE probability weights for a profile."""
    profile = _resolve_profile(name)
    total = insert_w + update_w + delete_w
    profile["dml_weights"] = {
        "insert": round(insert_w / total, 4),
        "update": round(update_w / total, 4),
        "delete": round(delete_w / total, 4),
    }
    prof_mod.save_profile(profile)
    click.echo(f"Weights updated for '{profile['name']}': {profile['dml_weights']}")


# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------

def _resolve_profile(name: str | None) -> dict:
    """Load profile by name, or show picker if name is None."""
    if name:
        return prof_mod.load_profile(name)
    return pick_profile()


if __name__ == "__main__":
    cli()
