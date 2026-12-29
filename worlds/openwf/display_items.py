"""
One custom item per location, so the game can show what a check found on the end-of-mission screen.

The Bootstrapper reads these definitions from <Warframe>/OpenWF/Metadata Patches. Inside the .apopenwf they are stored
base64 encoded, so opening the patch does not show what is where. The installed file is plain text.
"""
from __future__ import annotations

import base64
import re
from collections import Counter
from typing import Iterable

PATCH_ENTRY = "metadata_patch.b64"
INSTALLED_NAME = "Archipelago.txt"

ITEM_PARENT = "/Lotus/Types/Items/MiscItems/KelaArenaToken"
STORE_PARENT = "/Lotus/StoreItems/Types/Items/MiscItems/KelaArenaToken"
ICON = "/Lotus/Interface/Icons/Player/DrippyGlyph.png"
# Per category, so each can get its own picture later.
STORE_ICONS = {
    "Progression": "/Lotus/Interface/Icons/Player/DrippyGlyph.png",
    "QoL": "/Lotus/Interface/Icons/Player/DrippyGlyph.png",
    "Junk": "/Lotus/Interface/Icons/Player/DrippyGlyph.png",
    "Trap": "/Lotus/Interface/Icons/Player/DrippyGlyph.png",
}


def category(classification: int) -> str:
    """Archipelago's classification flags: 1 progression, 2 useful, 4 trap."""
    if classification & 4:
        return "Trap"
    if classification & 1:
        return "Progression"
    return "QoL" if classification & 2 else "Junk"


def type_name(seed_name: str, location_id: int) -> str:
    """Unique per seed, so an item left over from an earlier seed does not count as this one."""
    return f"APItem{re.sub(r'[^A-Za-z0-9]', '', seed_name)}L{location_id}"


def type_path(seed_name: str, location_id: int) -> str:
    return f"/Lotus/Types/Items/MiscItems/{type_name(seed_name, location_id)}"


def clean(text: str) -> str:
    """Item and player names come from other games: keep them to one harmless line."""
    return " ".join(re.sub(r"[\x00-\x1f{}\[\]|$]", " ", text).split())


def reward_swap(seed_name: str, location_id: int, challenge: str, reward: str, shared: bool) -> str:
    """A substitution that shows the location's item as a challenge's reward. A reward several challenges share is only
    replaced after the challenge's own name."""
    tail = re.sub(r"^/Lotus/(StoreItems/)?", "", reward)
    scope = rf"Challenge=[^\r\n,}}]*{challenge.rsplit('/', 1)[1]}\b(?:(?!Challenge=).)*?" if shared else ""
    store_path = f"/Lotus/StoreItems/Types/Items/MiscItems/{type_name(seed_name, location_id)}"
    return rf"s|(?s)({scope}=)/Lotus/(?:StoreItems/)?{tail}(?![A-Za-z0-9_])|$1{store_path}"


def build(
    seed_name: str, entries: Iterable[tuple[int, str, str, int]], rewards: Iterable[tuple[int, str, str]] = ()
) -> str:
    """`rewards` is (location id, challenge path, vanilla StoreItem) for the junction challenges.

    `entries` is (location id, item name, owner's slot name, classification flags)."""
    blocks: list[str] = []
    manifest = [">/Lotus/Types/Game/Store/ProductsManifest"]
    for location_id, item, slot, classification in sorted(entries):
        name = type_name(seed_name, location_id)
        kind = category(classification)
        label = clean(f"{slot}: {item}")
        item_path = type_path(seed_name, location_id)
        store_path = f"/Lotus/StoreItems/Types/Items/MiscItems/{name}"
        text = f"    ProductCategory=MiscItems\n    LocalizeTag={label}\n    LocalizeDescTag={kind} item"
        blocks.append(f"+{item_path}|{ITEM_PARENT}\n{text}\n    Icon={ICON}")
        blocks.append(f"+{store_path}|{STORE_PARENT}\n{text}\n    TypeName={item_path}\n    Icon={STORE_ICONS[kind]}")
        manifest.append(f"    a|StoreItems|{store_path}")
    sections = [*blocks, "\n".join(manifest)]
    rewards = sorted(rewards)
    if rewards:
        uses = Counter(reward for _, _, reward in rewards)
        swaps = [reward_swap(seed_name, *entry, shared=uses[entry[2]] > 1) for entry in rewards]
        sections.append("\n".join([">/Lotus/Types/Challenges/PrimaryChallengeManifest", *swaps]))
    body = "\n\n".join(sections)
    return f"$if can_add_new_types()\n{body}\n$endif\n"


def encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def decode(text: str) -> str:
    return base64.b64decode(text).decode("utf-8")
