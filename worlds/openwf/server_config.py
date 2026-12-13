"""
Builds the SpaceNinjaServer config.json for a slot.

The base is SNS's own `config-vanilla.json`: read from the SNS folder set in host.yaml (`openwf_options: sns_path`) when
there is one, so it follows your SNS version, and otherwise from the copy bundled with this world. Settings from the
player's YAML are applied on top of it. Only the changes are put into slot data, so a running server can apply them
itself when it connects, even if the player never copies the generated file over.
"""
from __future__ import annotations

import copy
import json
import logging
import pkgutil
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .world import OpenWFWorld

logger = logging.getLogger("OpenWF")

BASE_CONFIG_NAME = "config-vanilla.json"

# Settings every OpenWF slot gets, so that nobody runs into the live-service limits that the game is built around.
FIXED_SETTINGS: dict[str, Any] = {
    "fullyStockedVendors": True,
    "worldState.resourceBoostAffectsAllPickups": False,
    "worldState.baroAlwaysAvailable": True,
    "worldState.baroFullyStocked": True,
}

# Cheats that SNS stores on the account's inventory rather than in config.json (the web UI toggles them). The server
# turns these on for the account that plays the slot; see `account_cheats` in the slot data.
ACCOUNT_CHEATS: tuple[str, ...] = (
    "infinitePlatinum",
    "infiniteRegalAya",
    "noDailyStandingLimits",
    "noDailyFocusLimit",
    "noArgonCrystalDecay",
)

# (option attribute, dotted config key, value to write when the option is on) for the toggles in the YAML.
TOGGLE_SETTINGS: tuple[tuple[str, str, Any], ...] = (
    ("skip_tutorial", "skipTutorial", True),
    ("disable_webui", "webui.enabled", False),
    ("prohibit_freecam", "tunables.prohibitFreecam", True),
    ("prohibit_teleport", "tunables.prohibitTeleport", True),
    ("prohibit_scripts", "tunables.prohibitScripts", True),
)
VALUE_SETTINGS: tuple[tuple[str, str], ...] = (
    ("credit_boost", "worldState.creditBoostMultiplier"),
    ("affinity_boost", "worldState.affinityBoostMultiplier"),
    ("resource_boost", "worldState.resourceBoostMultiplier"),
)


def load_base_config(sns_path: str | None) -> tuple[dict[str, Any], str]:
    """Returns the base config and where it came from."""
    if sns_path:
        candidate = Path(sns_path) / BASE_CONFIG_NAME
        if candidate.is_file():
            return json.loads(candidate.read_text(encoding="utf-8")), str(candidate)
        logger.warning(f"OpenWF: {candidate} not found; using the config-vanilla.json bundled with the world.")
    raw = pkgutil.get_data(__package__, f"data/{BASE_CONFIG_NAME}")
    assert raw is not None
    return json.loads(raw.decode("utf-8")), "bundled"


def set_dotted(target: dict[str, Any], dotted_key: str, value: Any) -> None:
    parts = dotted_key.split(".")
    for part in parts[:-1]:
        child = target.setdefault(part, {})
        if not isinstance(child, dict):
            raise ValueError(f"'{dotted_key}': '{part}' is not an object in the config")
        target = child
    target[parts[-1]] = value


def deep_merge(base: Mapping[str, Any], overrides: Mapping[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(dict(base))
    for key, value in overrides.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def build_overrides(world: OpenWFWorld) -> dict[str, Any]:
    """The config changes this slot's YAML asks for, as a nested dictionary."""
    overrides: dict[str, Any] = {}
    for dotted_key, value in FIXED_SETTINGS.items():
        set_dotted(overrides, dotted_key, value)
    for option_name, dotted_key, value in TOGGLE_SETTINGS:
        if getattr(world.options, option_name):
            set_dotted(overrides, dotted_key, value)
    for option_name, dotted_key in VALUE_SETTINGS:
        value = getattr(world.options, option_name).value
        if value:
            set_dotted(overrides, dotted_key, value)
    # Free-form settings come last so they can override anything above.
    for dotted_key, value in world.options.server_config_overrides.value.items():
        set_dotted(overrides, str(dotted_key), value)
    return overrides


def archipelago_block(slot_name: str) -> dict[str, Any]:
    """Where the server connects. The address and password depend on the room, so they are left for the player."""
    return {"enabled": True, "server": "", "slotName": slot_name, "password": ""}


def build_config(base: Mapping[str, Any], overrides: Mapping[str, Any], slot_name: str) -> dict[str, Any]:
    config = deep_merge(base, overrides)
    config["archipelago"] = {**archipelago_block(slot_name), **config.get("archipelago", {})}
    config["archipelago"]["slotName"] = slot_name
    return config
