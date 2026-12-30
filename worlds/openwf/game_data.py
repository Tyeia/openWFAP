"""Static game data (starchart, gear, quests) loaded from the generated JSON files in ./data."""
from __future__ import annotations

import json
import pkgutil
import re
from typing import Any, NamedTuple


def _load(name: str) -> Any:
    raw = pkgutil.get_data(__package__, f"data/{name}")
    if raw is None:
        raise FileNotFoundError(f"OpenWF data file missing: data/{name}")
    return json.loads(raw.decode("utf-8"))


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower().replace("'", "").replace("’", "")).strip("_")


class Planet(NamedTuple):
    name: str
    host: str | None  # the planet whose junction leads here; None for the starting planet
    junction_item: str | None  # name of the junction activation item, None for the starting planet
    required_items: tuple[str, ...]  # names of items that must be in the pool to reach this planet


class Node(NamedTuple):
    name: str  # full location name, e.g. "Earth: Lith"
    id: int
    region: str  # a planet name, or the name of an area such as "Void (Teshub)"
    system: str  # the starchart system the node is shown in, e.g. "Void"
    key: str  # SolNode key as used by SpaceNinjaServer
    mission_type: str
    mastery_req: int
    quest_reqs: tuple[str, ...]  # names of quests that must be unlocked to play this node


class Archimedea(NamedTuple):
    name: str
    id: int
    type: str  # "lab" (Deep) or "hex" (Temporal)
    elite: bool
    region: str
    quest_reqs: tuple[str, ...]


class Area(NamedTuple):
    """A group of nodes outside the junction planets that unlock together (a Void branch, Lua, Zariman, ...)."""

    name: str
    system: str
    entries: tuple[tuple[str, str], ...]  # (planet, node key on that planet) pairs; completing the node opens the area
    sources: tuple[str, ...] = ()  # Proxima only: the Proxima regions that lead here
    planet: str | None = None  # Proxima only: the planet that has to be open as well
    needs_railjack: bool = False  # Proxima only: the player needs their own Railjack


class Gear(NamedTuple):
    key: str
    name: str
    id: int
    category: str  # "Warframe", or the weapon category
    blueprint: tuple[str, int]  # (item name, id) of the main blueprint
    parts: tuple[tuple[str, int], ...]  # (item name, id) of each component blueprint


class QuestReward(NamedTuple):
    """An item a quest gives. Completing the quest (or reaching the stage) is a check; the vanilla item is suppressed."""

    name: str  # location name, e.g. "The Second Dream: Broken War"
    id: int
    quest: str
    item: str  # name of the item that replaces it in the pool
    item_type: str  # SNS item type, so the server knows what to suppress
    trigger: str  # "completion" or "stage:N"


class JunctionChallenge(NamedTuple):
    """A junction task. Claiming its reward is a check; the vanilla reward is suppressed."""

    name: str
    id: int
    planet: str  # the planet the junction leads to
    challenge: str  # challenge type path
    reward: str  # the vanilla StoreItem, which the metadata patch swaps for the multiworld item
    quest: str | None  # quest the task asks you to complete
    node: str | None  # node the task has to be done on


class QuestUnlock(NamedTuple):
    """Completing the source quests would unlock `target` in the vanilla game. That unlock is a check."""

    name: str
    id: int
    target: str
    sources: tuple[str, ...]


class Quest(NamedTuple):
    key: str
    name: str
    prerequisites: tuple[str, ...]  # hand-written prerequisites plus the quests whose completion unlocks this one
    requires_planets: tuple[str, ...]
    requires_segments: tuple[str, ...]  # names of Orbiter segment items needed to start the quest
    access_item: str
    access_id: int


START_PLANET = "Earth"

_planets_raw = _load("planets.json")
_nodes_raw = _load("nodes.json")
_items_raw = _load("items.json")
_quests_raw = _load("quests.json")
_areas_raw = _load("areas.json")
_rewards_raw = _load("quest_rewards.json")
_junction_challenges_raw = _load("junction_challenges.json")

EXPORT_VERSION: str = _items_raw["export_version"]

_junction_items = {j["planet"]: (j["name"], j["id"]) for j in _items_raw["junctions"]}

PLANETS: dict[str, Planet] = {
    p["name"]: Planet(
        p["name"], 
        p["host"], 
        _junction_items[p["name"]][0] if p["name"] in _junction_items else None,
        tuple(p.get("required_items", []))
        )
    for p in _planets_raw
}

_quest_name_by_key = {q["key"]: q["name"] for q in _quests_raw}

AREAS: dict[str, Area] = {
    a["name"]: Area(
        a["name"],
        a["system"],
        tuple((e["planet"], e["node"]) for e in a["entries"]),
        tuple(a.get("sources", ())),
        a.get("planet"),
        a.get("needs_railjack", False),
    )
    for a in _areas_raw
}

NODES: list[Node] = [
    Node(
        f"{n['system']}: {n['name']}",
        n["id"],
        n["planet"],
        n["system"],
        n["key"],
        n["mission_type"],
        n["mastery_req"],
        tuple(_quest_name_by_key[k] for k in n["quest_reqs"]),
    )
    for n in _nodes_raw
]

# The quest reward item that Proxima missions need when quest rewards are randomized.
RAILJACK_ITEM = "Railjack"

ARCHIMEDEAS: list[Archimedea] = [
    Archimedea(
        a["name"],
        a["id"],
        a["type"],
        a["elite"],
        a["region"],
        tuple(_quest_name_by_key[k] for k in a["quest_reqs"]),
    )
    for a in _load("archimedeas.json")
]

def enabled_nodes(railjack: object) -> list[Node]:
    """The node locations of a world: all of them, or all but the Railjack missions."""
    return [node for node in NODES if railjack or node.mission_type != "MT_RAILJACK"]


REGION_NAMES: list[str] = [*PLANETS, *AREAS]
NODES_BY_REGION: dict[str, list[Node]] = {name: [] for name in REGION_NAMES}
for _node in NODES:
    NODES_BY_REGION[_node.region].append(_node)


def _gear(raw: dict[str, Any]) -> Gear:
    return Gear(
        raw["key"],
        raw["name"],
        raw["id"],
        raw.get("category", "Warframe"),
        (raw["blueprint"]["name"], raw["blueprint"]["id"]),
        tuple((p["name"], p["id"]) for p in raw["parts"]),
    )


FRAMES: list[Gear] = [_gear(f) for f in _items_raw["frames"]]
WEAPONS: list[Gear] = [_gear(w) for w in _items_raw["weapons"]]

# Quests that are never in the pool and that every player is assumed to have done by the time anything depends on them.
# Awakening is the tutorial: it is not a quest with an access item, and what it gives is covered by the tutorial checks.
ASSUMED_COMPLETE_QUESTS = frozenset({"Awakening"})

QUESTS: dict[str, Quest] = {
    q["name"]: Quest(
        q["key"],
        q["name"],
        tuple(
            name
            for name in dict.fromkeys([*q.get("prerequisites", []), *q.get("unlocked_by", [])])
            if name not in ASSUMED_COMPLETE_QUESTS
        ),
        tuple(q.get("requires_planets", [])),
        tuple(q.get("requires_segments", [])),
        q["access_item"],
        q["access_id"],
    )
    for q in _quests_raw
}

# Filler that is a single game item. The server decides the contents of the other kinds (the bundles).
FILLER_ITEM_TYPES: dict[str, str] = {
    "forma": "/Lotus/Types/Items/MiscItems/Forma",
    "orokin_reactor": "/Lotus/Types/Items/MiscItems/OrokinReactor",
    "orokin_catalyst": "/Lotus/Types/Items/MiscItems/OrokinCatalyst",
}
FILLER: dict[str, tuple[str, int]] = {f["key"]: (f["name"], f["id"]) for f in _items_raw["filler"]}

_quest_name_by_key = {q["key"]: q["name"] for q in _quests_raw}

# Quests whose own items are left vanilla: they are not locations, so the server gives them as usual. Vor's Prize is too
# scripted for its items to be randomized. Completing it can still be a check (a quest unlock). The Teacher is scripted
# too, except for the mods in its closing message, which are its completion rewards.
VANILLA_REWARD_QUESTS = frozenset({"Vor's Prize", "The Teacher"})
QUEST_REWARDS: list[QuestReward] = [
    QuestReward(r["name"], r["id"], _quest_name_by_key[r["quest"]], r["item"], r["item_type"], r["trigger"])
    for r in _rewards_raw["rewards"]
    if _quest_name_by_key[r["quest"]] not in VANILLA_REWARD_QUESTS
    or (_quest_name_by_key[r["quest"]] == "The Teacher" and r["trigger"] == "completion")
]
JUNCTION_CHALLENGES: list[JunctionChallenge] = [
    JunctionChallenge(c["name"], c["id"], c["planet"], c["challenge"], c["reward"], c.get("quest"), c.get("node"))
    for c in _junction_challenges_raw
]

QUEST_UNLOCKS: list[QuestUnlock] = [
    QuestUnlock(u["name"], u["id"], _quest_name_by_key[u["target"]], tuple(_quest_name_by_key[k] for k in u["sources"]))
    for u in _rewards_raw["unlocks"]
]


class TutorialPickup(NamedTuple):
    """A weapon the tutorial hands out. Picking it up (or skipping the tutorial) is a check."""

    name: str
    id: int
    slot: str  # "LongGuns", "Pistols" or "Melee": which of the tutorial's weapons


TUTORIAL: list[TutorialPickup] = [
    TutorialPickup(t["name"], t["id"], t["slot"]) for t in _rewards_raw.get("tutorial", [])
]

# What a player starts with when the tutorial's gear is theirs from the beginning (the starting_* options).
STARTING_DEFAULTS = {"warframe": "Excalibur", "primary": "Braton", "secondary": "Lato", "melee": "Skana"}
STARTING_WEAPON_CATEGORIES = {"primary": "LongGuns", "secondary": "Pistols", "melee": "Melee"}

QUEST_REWARD_ITEMS: dict[str, int] = {i["name"]: i["id"] for i in _items_raw["quest_reward_items"]}

SEGMENTS: dict[str, tuple[int, str]] = {s["name"]: (s["id"], s["key"]) for s in _items_raw["segments"]}

# The Orbiter segments that Vor's Prize and The Teacher give. With the tutorial skipped they are not played, so these
# are randomized, except for the ones the game cannot be played without, which the server gives at the start.
TUTORIAL_QUESTS = frozenset({"Vor's Prize", "The Teacher"})
TUTORIAL_SEGMENTS = (
    "Arsenal Segment",
    "Comms Segment",
    "Foundry Segment",
    "Galleon Nav Coordinates",  # Mercury's navigation segment
    "Mod Segment",
)
# The other things The Teacher gives. Like the segments, they are items only when the tutorial is skipped.
TEACHER_WEAPON = "Thornbak"
TEACHER_MODS = ("Stormbringer", "Cryo Rounds", "Vitality")
# Without the Arsenal you cannot equip anything you receive.
ESSENTIAL_SEGMENTS = frozenset({"Arsenal Segment"})
# Every SpaceNinjaServer ship has this one from the start, so it is never an item.
OWNED_SEGMENTS = frozenset({"Earth Nav Segment"})
# Segments that logic depends on when they are randomized.
FOUNDRY_SEGMENT = "Foundry Segment"
PLANET_SEGMENTS = {"Mercury": "Galleon Nav Coordinates"}

MEDALLION_BUNDLES: dict[str, int] = {b["name"]: b["id"] for b in _items_raw["medallion_bundles"]}

JUNCTION_ITEM_IDS: dict[str, int] = {name: item_id for name, item_id in _junction_items.values()}


def descendants(planet: str) -> list[str]:
    """All planets that are (transitively) reached through `planet`'s junction chain, excluding `planet` itself."""
    result: list[str] = []
    frontier = [planet]
    while frontier:
        current = frontier.pop()
        for other in PLANETS.values():
            if other.host == current:
                result.append(other.name)
                frontier.append(other.name)
    return sorted(result)


def required_quests(goal_quest: str) -> list[str]:
    """The goal quest plus all of its prerequisites (transitively), prerequisites first."""
    ordered: list[str] = []

    def visit(name: str, stack: tuple[str, ...]) -> None:
        if name in ordered:
            return
        if name in stack:
            raise ValueError(f"Quest prerequisite cycle: {' -> '.join(stack + (name,))}")
        if name not in QUESTS:
            raise KeyError(f"Unknown quest '{name}' in quests.json")
        for prereq in QUESTS[name].prerequisites:
            visit(prereq, stack + (name,))
        ordered.append(name)

    visit(goal_quest, ())
    return ordered


# ---------------------------------------------------------------------------------------------------------------------
# What the server needs to know about each item and location. These go into the .apopenwf patch file, so that the
# server never has to ship this world's data itself.

def _build_grants() -> dict[str, dict[str, Any]]:
    grants: dict[str, dict[str, Any]] = {}
    junction_keys = {p["name"]: p["junction_key"] for p in _planets_raw}
    for planet in PLANETS.values():
        if planet.junction_item is not None:
            # SNS records a completed junction as a completed "mission" with the junction's key as its tag.
            grants[planet.junction_item] = {"kind": "junction", "planet": planet.name, "node": junction_keys[planet.name]}
    for quest in QUESTS.values():
        grants[quest.access_item] = {"kind": "quest_access", "quest": quest.key}
    for raw_list in (_items_raw["frames"], _items_raw["weapons"]):
        for raw in raw_list:
            grants[raw["name"]] = {"kind": "item", "type": raw["key"], "category": raw.get("category", "Warframe")}
            grants[raw["blueprint"]["name"]] = {"kind": "item", "type": raw["blueprint"]["key"]}
            for part in raw["parts"]:
                grants[part["name"]] = {"kind": "item", "type": part["key"]}
    for segment in _items_raw["segments"]:
        grants[segment["name"]] = {"kind": "ship_feature", "type": segment["key"]}
    for bundle in _items_raw["medallion_bundles"]:
        grants[bundle["name"]] = {
            "kind": "medallion_bundle",
            "syndicate": bundle["syndicate"],
            "types": bundle["medallion_types"],
        }
    for filler in _items_raw["filler"]:
        item_type = FILLER_ITEM_TYPES.get(filler["key"])
        grants[filler["name"]] = (
            {"kind": "item", "type": item_type} if item_type else {"kind": "filler", "filler": filler["key"]}
        )
    for reward_item in _items_raw["quest_reward_items"]:
        grants[reward_item["name"]] = {"kind": "item", "type": reward_item["key"]}
    return grants


def _build_triggers() -> dict[str, dict[str, Any]]:
    triggers: dict[str, dict[str, Any]] = {}
    for node in NODES:
        triggers[node.name] = {"kind": "node", "node": node.key, "region": node.region}
    for reward in QUEST_REWARDS:
        triggers[reward.name] = {
            "kind": "quest_reward",
            "quest": QUESTS[reward.quest].key,
            "type": reward.item_type,
            "trigger": reward.trigger,
        }
    for archimedea in ARCHIMEDEAS:
        triggers[archimedea.name] = {"kind": "archimedea", "type": archimedea.type, "elite": archimedea.elite}
    for pickup in TUTORIAL:
        triggers[pickup.name] = {"kind": "tutorial_gear", "slot": pickup.slot}
    for challenge in JUNCTION_CHALLENGES:
        triggers[challenge.name] = {"kind": "junction_challenge", "challenge": challenge.challenge.rsplit("/", 1)[1]}
    for unlock in QUEST_UNLOCKS:
        triggers[unlock.name] = {
            "kind": "quest_unlock",
            "target": QUESTS[unlock.target].key,
            "sources": [QUESTS[source].key for source in unlock.sources],
        }
    return triggers


ITEM_GRANTS: dict[str, dict[str, Any]] = _build_grants()
LOCATION_TRIGGERS: dict[str, dict[str, Any]] = _build_triggers()


def starting_candidates(slot: str) -> list[str]:
    """Names that can be chosen as the starting Warframe or the starting primary, secondary or melee weapon."""
    if slot == "warframe":
        return [frame.name for frame in FRAMES if "EntratiMech" not in frame.key]
    return [weapon.name for weapon in WEAPONS if weapon.category == STARTING_WEAPON_CATEGORIES[slot]]


def _validate() -> None:
    """Hand-edited data (data/quests.json) is checked as a whole, so one run reports every mistake."""
    problems: list[str] = []
    for quest in QUESTS.values():
        for name in quest.prerequisites:
            if name not in QUESTS:
                problems.append(f"{quest.name}: prerequisite '{name}' is not a quest")
        for region in quest.requires_planets:
            if region not in REGION_NAMES:
                problems.append(f"{quest.name}: requires_planets '{region}' is not a planet or area")
        for segment in quest.requires_segments:
            if segment not in SEGMENTS:
                problems.append(f"{quest.name}: requires_segments '{segment}' is not an Orbiter segment")
    for slot, category in STARTING_WEAPON_CATEGORIES.items():
        if STARTING_DEFAULTS[slot] not in starting_candidates(slot):
            problems.append(f"default {slot} weapon '{STARTING_DEFAULTS[slot]}' is not in the {category} list")
    if STARTING_DEFAULTS["warframe"] not in starting_candidates("warframe"):
        problems.append(f"default Warframe '{STARTING_DEFAULTS['warframe']}' is not in the Warframe list")
    if problems:
        raise ValueError("OpenWF data problems:\n  " + "\n  ".join(problems))


_validate()
