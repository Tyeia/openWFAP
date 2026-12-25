"""
One custom item per location, so the game can show what a check found on the end-of-mission screen.

The Bootstrapper reads these definitions from <Warframe>/OpenWF/Metadata Patches. Inside the .apopenwf they are stored
base64 encoded, so opening the patch does not show what is where. The installed file is plain text.
"""
from __future__ import annotations

import base64
import re
from typing import Iterable

PATCH_ENTRY = "metadata_patch.b64"
INSTALLED_NAME = "Archipelago.txt"

ITEM_PARENT = "/Lotus/Types/Items/MiscItems/KelaArenaToken"
STORE_PARENT = "/Lotus/Types/Game/StoreItemSpecializations/MiscItemBaseStoreItem"
ICON = "/Lotus/Interface/Icons/StoreIcons/Resources/CraftingComponents/Tellurium.png"


def type_name(seed_name: str, location_id: int) -> str:
    """Unique per seed, so an item left over from an earlier seed does not count as this one."""
    return f"APItem{re.sub(r'[^A-Za-z0-9]', '', seed_name)}L{location_id}"


def type_path(seed_name: str, location_id: int) -> str:
    return f"/Lotus/Types/Items/MiscItems/{type_name(seed_name, location_id)}"


def clean(text: str) -> str:
    """Item and player names come from other games: keep them to one harmless line."""
    return " ".join(re.sub(r"[\x00-\x1f{}\[\]|$]", " ", text).split())


def build(seed_name: str, entries: Iterable[tuple[int, str, str]]) -> str:
    """`entries` is (location id, item name, owner name or "" for your own item)."""
    blocks: list[str] = []
    manifest = [">/Lotus/Types/Game/Store/ProductsManifest"]
    for location_id, item, player in sorted(entries):
        name = type_name(seed_name, location_id)
        label = clean(f"{item} ({player})" if player else item)
        item_path = type_path(seed_name, location_id)
        store_path = f"/Lotus/StoreItems/Types/Items/MiscItems/{name}"
        text = f"    ProductCategory=MiscItems\n    Icon={ICON}\n    LocalizeTag={label}\n    LocalizeDescTag={label}"
        blocks.append(f"+{item_path}|{ITEM_PARENT}\n{text}")
        blocks.append(f"+{store_path}|{STORE_PARENT}\n{text}\n    TypeName={item_path}")
        manifest.append(f"    a|StoreItems|{store_path}")
    return "\n\n".join([*blocks, "\n".join(manifest)]) + "\n"


def encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def decode(text: str) -> str:
    return base64.b64decode(text).decode("utf-8")
