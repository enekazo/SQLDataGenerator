"""Interactive profile selector using questionary."""
from __future__ import annotations

import sys

import questionary

from datagen.profile import list_profiles, load_profile


def pick_profile(prompt: str = "Select a profile") -> dict:
    """
    Show an interactive arrow-key menu of saved profiles.
    Returns the loaded profile dict of the selected profile.
    Exits with a message if no profiles exist.
    """
    names = list_profiles()

    if not names:
        print(
            "No profiles found. Create one first with:\n"
            "  datagen profile add <name>"
        )
        sys.exit(1)

    if len(names) == 1:
        profile = load_profile(names[0])
        print(f"Using profile: {names[0]}")
        return profile

    choices = [
        questionary.Choice(
            title=_entry_label(n),
            value=n,
        )
        for n in names
    ]

    selected = questionary.select(prompt, choices=choices).ask()

    if selected is None:
        # User pressed Ctrl-C
        print("Cancelled.")
        sys.exit(0)

    return load_profile(selected)


def _entry_label(name: str) -> str:
    """Build the display label shown in the picker menu."""
    try:
        p = load_profile(name)
        user = p.get("user", "?")
        host = p.get("host", "?")
        port = p.get("port", 1521)
        svc = p.get("service_name", "?")
        return f"{name}  →  {user}@{host}:{port}/{svc}"
    except Exception:
        return name
