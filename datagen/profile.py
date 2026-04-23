"""Profile management — save/load/list connection profiles as JSON."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

PROFILES_DIR = Path(__file__).parent.parent / "profiles"


def profiles_dir() -> Path:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    return PROFILES_DIR


def profile_path(name: str) -> Path:
    return profiles_dir() / name


def profile_json(name: str) -> Path:
    return profile_path(name) / "profile.json"


def schema_json(name: str) -> Path:
    return profile_path(name) / "schema.json"


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def save_profile(data: dict) -> None:
    name = data["name"]
    folder = profile_path(name)
    folder.mkdir(parents=True, exist_ok=True)
    with open(profile_json(name), "w") as f:
        json.dump(data, f, indent=2)


def load_profile(name: str) -> dict:
    path = profile_json(name)
    if not path.exists():
        raise FileNotFoundError(f"Profile '{name}' not found at {path}")
    with open(path) as f:
        return json.load(f)


def list_profiles() -> list[str]:
    d = profiles_dir()
    return sorted(
        p.name for p in d.iterdir()
        if p.is_dir() and (p / "profile.json").exists()
    )


def delete_profile(name: str) -> None:
    import shutil
    folder = profile_path(name)
    if folder.exists():
        shutil.rmtree(folder)


def save_schema(name: str, schema_data: dict) -> None:
    path = schema_json(name)
    with open(path, "w") as f:
        json.dump(schema_data, f, indent=2)


def load_schema(name: str) -> Optional[dict]:
    path = schema_json(name)
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Connection helper
# ---------------------------------------------------------------------------

def make_connection(profile: dict):
    """Return an open oracledb connection for the given profile."""
    import oracledb
    return oracledb.connect(
        user=profile["user"],
        password=profile["password"],
        dsn=f"{profile['host']}:{profile['port']}/{profile['service_name']}",
    )


def test_connection(profile: dict) -> tuple[bool, str]:
    """Test Oracle connection. Returns (success, message)."""
    try:
        conn = make_connection(profile)
        ver = conn.version
        conn.close()
        return True, f"Connected — Oracle {ver}"
    except Exception as exc:
        return False, str(exc)
