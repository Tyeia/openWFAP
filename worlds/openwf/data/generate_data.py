"""
Generates the static data files used by the OpenWF apworld from the public export data that SpaceNinjaServer
itself uses (the `warframe-public-export-plus` npm package).

Usage (from anywhere):
    npm install warframe-public-export-plus          # in any scratch folder
    python generate_data.py <path to node_modules/warframe-public-export-plus> [output dir]

Output files (all written next to this script by default):
    planets.json  - planets reachable through junctions plus the starting planet and the junction graph
    nodes.json    - regular and Dark Sector starchart nodes with their region and quest requirements (the location set)
    areas.json    - groups of nodes outside the junction planets (Void branches, Deimos, Lua, ...) and how to enter them
                    `quest_reqs` of nodes already in the file are preserved on re-runs.
    node_quests_manual.json is hand-maintained input: quest locks the export does not list
    archimedeas_manual.json is hand-maintained input: the Archimedea checks, which are not starchart nodes
    archimedeas.json - the Archimedea checks with their ids
    items.json    - frames, weapons and their component blueprints
    quests.json   - quests; `prerequisites`, `requires_planets` and `requires_segments` are hand-curated and preserved
                    on re-runs. `unlocked_by` is computed.
    quest_rewards.json  - items quests give (a check each) and quest unlocks that completing quests triggers
    ids.json      - append-only registry of AP ids. Existing ids are never changed or reused.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

ITEM_ID_BASE = 7_000_000
LOCATION_ID_BASE = 7_000_000

START_PLANET = "Earth"
# Railjack. Proxima nodes are MT_RAILJACK and form one region per system, keyed here by system index. `sources` are the
# Proxima regions that lead in (from the nodes' nextNodes links); `planet` must be reachable too.
VEIL_SYSTEM = 20
PROXIMA_NAMES = {VEIL_SYSTEM: "Veil Proxima"}
RAILJACK_QUEST = "/Lotus/Types/Keys/RailJackBuildQuest/RailjackBuildQuestKeyChain"  # Rising Tide
# Uranus Proxima has no links to the other Proximas. It opens with Jade Shadows: Constellations and lends a Railjack.
URANUS_NODES = ("CrewBattleNode560", "CrewBattleNode561")
URANUS_QUESTS = (
    "/Lotus/Types/Keys/JadeShadows/JadeShadowQuestKeyChain",
    "/Lotus/Types/Keys/JadeShadowsPart2Constellations/JadeShadowsPart2QuestKeyChain",
)
# Not locations: free flight. The Lich, Sister and Coda showdowns are hidden in the export.
EXCLUDED_NODES = {"CrewBattleNode556"}
# Node types in ExportRegions.json: 0 = regular mission node. Others are junctions, relays, dojo nodes, etc.
EXCLUDED_MISSION_TYPES = {"MT_RAILJACK", "MT_LANDSCAPE", "MT_OFFERING", "MT_PVP", "MT_PVPVE", "MT_JUNCTION"}
# Hidden nodes that players can still play.
PLAYABLE_HIDDEN_NODES = {
    "SolNode720",  # Testudo (Netracells)
    "SolNode723",  # Brutus, after Jade Shadows
    "SolNode761",  # The Index: Endurance, low, medium and high risk
    "SolNode762",
    "SolNode763",
    "SolNode801",  # Sanctuary Onslaught and Elite Sanctuary Onslaught
    "SolNode802",
}
WEAPON_CATEGORIES = {"Pistols", "Melee", "LongGuns"}
PART_RENAMES = {"Helmet": "Neuroptics"}
# Filler is defined here (not derived from the export). The server decides the actual contents of each bundle.
SEGMENT_PREFIX = "/Lotus/Types/Items/ShipFeatureItems/"
# The weapons the tutorial (Awakening) hands out. SNS gives them in addStartingGear(); each becomes a check.
TUTORIAL_PICKUPS = (("LongGuns", "Primary"), ("Pistols", "Secondary"), ("Melee", "Melee"))
# Quest requirements that are not quests or planets and are not in the game data. Applied the first time a quest is
# written to quests.json; after that, quests.json is the source of truth and edits to it are preserved.
DEFAULT_QUEST_SEGMENTS = {"Apostasy Prologue": ["Personal Quarters Segment"]}
FILLER_ITEMS = [
    ("resource_small", "Small Resource Bundle"),
    ("resource_large", "Large Resource Bundle"),
    ("endo_small", "Small Endo Bundle"),
    ("endo_large", "Large Endo Bundle"),
    ("forma", "Forma"),
    ("orokin_reactor", "Orokin Reactor"),
    ("orokin_catalyst", "Orokin Catalyst"),
]
# Filler that is a single game item, also used when a quest gives that item.
FILLER_ITEM_TYPES = {
    "/Lotus/Types/Items/MiscItems/Forma": "Forma",
    "/Lotus/Types/Items/MiscItems/OrokinReactor": "Orokin Reactor",
    "/Lotus/Types/Items/MiscItems/OrokinCatalyst": "Orokin Catalyst",
}
# Cosmetics stay vanilla: they are neither checks nor items.
COSMETIC_PATHS = ("/Upgrades/Skins/", "/ShipDecos/", "/PhotoboothTile")


def load(export_dir: Path, name: str):
    with open(export_dir / name, encoding="utf-8") as f:
        return json.load(f)


def last_camel_word(token: str) -> str:
    match = re.search(r"[A-Z][a-z0-9]*$", token)
    return match.group(0) if match else token


def part_name(component_type: str) -> str:
    token = component_type.rsplit("/", 1)[-1]
    if token.endswith("Component"):
        token = token[: -len("Component")]
    word = last_camel_word(token)
    return PART_RENAMES.get(word, word)


class Registry:
    """Append-only id registry so ids stay stable when the export data changes."""

    def __init__(self, path: Path):
        self.path = path
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = {}
        self.items: dict[str, int] = data.get("items", {})
        self.locations: dict[str, int] = data.get("locations", {})
        self.next_item = data.get("next_item_id", ITEM_ID_BASE + 1)
        self.next_location = data.get("next_location_id", LOCATION_ID_BASE + 1)

    def item(self, key: str) -> int:
        if key not in self.items:
            self.items[key] = self.next_item
            self.next_item += 1
        return self.items[key]

    def location(self, key: str) -> int:
        if key not in self.locations:
            self.locations[key] = self.next_location
            self.next_location += 1
        return self.locations[key]

    def save(self) -> None:
        out = {
            "next_item_id": self.next_item,
            "next_location_id": self.next_location,
            "items": dict(sorted(self.items.items(), key=lambda kv: kv[1])),
            "locations": dict(sorted(self.locations.items(), key=lambda kv: kv[1])),
        }
        dump(self.path, out)


def dump(path: Path, data) -> None:
    """Writes `data`, leaving the file (and its hand formatting) alone when the content has not changed."""
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) == data:
        return
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    export_dir = Path(sys.argv[1])
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent
    pkg = json.loads((export_dir / "package.json").read_text(encoding="utf-8"))
    names = load(export_dir, "dict.en.json")
    regions = load(export_dir, "ExportRegions.json")
    systems = load(export_dir, "ExportSystems.json")
    keys = load(export_dir, "ExportKeys.json")
    syndicates = load(export_dir, "ExportSyndicates.json")
    resources = load(export_dir, "ExportResources.json")
    warframes = load(export_dir, "ExportWarframes.json")
    weapons = load(export_dir, "ExportWeapons.json")
    recipes = load(export_dir, "ExportRecipes.json")
    registry = Registry(out_dir / "ids.json")

    def tr(key: str) -> str:
        return names.get(key, key)

    system_names = {s["index"]: tr(s["name"]) for s in systems}
    recipe_by_result: dict[str, list[str]] = collections.defaultdict(list)
    for rkey, rec in recipes.items():
        recipe_by_result[rec["resultType"]].append(rkey)

    # ---------------------------------------------------------------- planets & junction graph
    planets = {START_PLANET: {"name": START_PLANET, "host": None, "junction_key": None, "required_items": []}}
    for key, region in regions.items():
        match = re.fullmatch(r"([A-Za-z]+)To([A-Za-z]+)Junction", key)
        if match and region.get("missionType") == "MT_JUNCTION":
            host, target = match.groups()
            planets[target] = {"name": target, "host": host, "junction_key": key, "required_items": ["Galleon Nav Coordinates"]}
    name_to_index = {n: i for i, n in system_names.items()}
    for planet in planets.values():
        planet["system_index"] = name_to_index[planet["name"]]
        if planet["host"] is not None and planet["host"] not in planets:
            raise SystemExit(f"junction host {planet['host']} is not a known planet")
    planet_list = sorted(planets.values(), key=lambda p: p["system_index"])
    dump(out_dir / "planets.json", planet_list)

    # ---------------------------------------------------------------- nodes & areas
    # Every system except the dojo (13) is covered; Railjack is handled separately below. Planets behind a junction become one
    # region each. Everything else (Void, Deimos, Lua, ...) is split into "areas": groups of nodes that unlock together.
    # An area is entered either through a node on a junction planet (e.g. Phobos: Stickney unlocks Void: Teshub) or
    # directly through a quest (node-level `questReqs`). Both facts come straight from ExportRegions.json.
    skipped_systems = {13, VEIL_SYSTEM}
    index_to_planet = {p["system_index"]: p["name"] for p in planet_list}
    preds: dict[str, set[str]] = collections.defaultdict(set)
    for key, region in regions.items():
        for nxt in region["nextNodes"]:
            if nxt in regions:
                preds[nxt].add(key)

    def is_location(key: str) -> bool:
        region = regions[key]
        # Dark Sector nodes have their own key prefix and node type (4).
        dark_sector = key.startswith("ClanNode") and region["nodeType"] == 4
        regular = key.startswith(("SolNode", "SettlementNode")) and region["nodeType"] == 0
        return (
            (regular or dark_sector or key in PLAYABLE_HIDDEN_NODES)
            and region["missionType"] not in EXCLUDED_MISSION_TYPES
            and (not region.get("hidden") or key in PLAYABLE_HIDDEN_NODES)
            and region["systemIndex"] not in skipped_systems
        )

    gates_path = out_dir / "node_quests_manual.json"
    manual_gates = json.loads(gates_path.read_text(encoding="utf-8")) if gates_path.exists() else {}
    nodes_path = out_dir / "nodes.json"
    old_reqs: dict[str, list[str]] = {}
    if nodes_path.exists():
        old_reqs = {n["key"]: n["quest_reqs"] for n in json.loads(nodes_path.read_text(encoding="utf-8"))}
    quest_memo: dict[str, frozenset[str]] = {}

    def quest_reqs(key: str, stack: tuple[str, ...] = ()) -> frozenset[str]:
        """Quests needed for a node. A node already in nodes.json keeps what it has there (plus any manual lock). A new
        node gets its own requirements plus those every predecessor in the same system needs."""
        if key in quest_memo:
            return quest_memo[key]
        if key in stack:
            return frozenset()
        if key in old_reqs:
            quest_memo[key] = frozenset(old_reqs[key]) | frozenset(manual_gates.get(key, []))
            return quest_memo[key]
        region = regions[key]
        own = frozenset(region.get("questReqs") or ([region["questReq"]] if "questReq" in region else []))
        own |= frozenset(manual_gates.get(key, []))
        parents = [q for q in preds[key] if regions[q]["systemIndex"] == region["systemIndex"]]
        inherited = (
            frozenset.intersection(*(quest_reqs(q, stack + (key,)) for q in parents)) if parents else frozenset()
        )
        quest_memo[key] = own | inherited
        return quest_memo[key]

    # connected components of each non-junction system (over all node types, so hubs and landscapes connect things)
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for key, region in regions.items():
        if region["systemIndex"] in skipped_systems or region["systemIndex"] in index_to_planet:
            continue
        find(key)
        for nxt in region["nextNodes"]:
            if nxt in regions and regions[nxt]["systemIndex"] == region["systemIndex"]:
                parent[find(nxt)] = find(key)
    components: dict[str, list[str]] = collections.defaultdict(list)
    for key in list(parent):
        components[find(key)].append(key)

    nodes = []
    areas = []
    unassigned = []

    def add_node(key: str, system: str, region_name: str, extra: tuple[str, ...] = ()) -> None:
        region = regions[key]
        reqs, old = quest_reqs(key) | frozenset(extra), old_reqs.get(key)
        nodes.append(
            {
                "key": key,
                "planet": region_name,
                "system": system,
                # The Index risk levels are all capitals in the game data.
                "name": tr(region["name"]).title() if tr(region["name"]).isupper() else tr(region["name"]),
                "mission_type": region["missionType"],
                "mastery_req": region.get("masteryReq", 0),
                "quest_reqs": old if old is not None and set(old) == reqs else sorted(reqs),
            }
        )

    for key, region in regions.items():  # junction planets
        if region["systemIndex"] in index_to_planet and is_location(key):
            add_node(key, index_to_planet[region["systemIndex"]], index_to_planet[region["systemIndex"]])

    by_system: dict[int, list[list[str]]] = collections.defaultdict(list)
    for members in components.values():
        by_system[regions[members[0]]["systemIndex"]].append(sorted(members))
    for system_index in sorted(by_system):
        system = system_names[system_index]
        comps = sorted(by_system[system_index], key=lambda c: c[0])
        entry_areas, quest_only = [], []  # (members, entries)
        for members in comps:
            located = [k for k in members if is_location(k)]
            if not located:
                continue
            entries = []
            for k in members:
                for src in sorted(preds[k]):
                    if regions[src]["systemIndex"] != system_index:
                        if regions[src]["systemIndex"] not in index_to_planet or not is_location(src):
                            raise SystemExit(f"unsupported entry {src} -> {k} into {system}")
                        entries.append({"planet": index_to_planet[regions[src]["systemIndex"]], "node": src})
            if entries:
                entry_areas.append((members, entries))
            elif all(quest_reqs(k) for k in located):
                quest_only.append((members, []))
            else:
                unassigned += [f"{system}: {tr(regions[k]['name'])}" for k in located if not quest_reqs(k)]
        # Components that are only reachable through quests (no entry node) are one area per system.
        groups = [(m, e) for m, e in entry_areas]
        if quest_only:
            groups.append((sorted(k for m, _ in quest_only for k in m), []))
        for members, entries in groups:
            roots = sorted(k for k in members if not any(regions[q]["systemIndex"] == system_index for q in preds[k]))
            if len(groups) == 1:
                area_name = system
            elif entries:
                area_name = f"{system} ({tr(regions[roots[0]]['name'])})"
            else:
                area_name = f"{system} (quest-gated)"
            areas.append({"name": area_name, "system": system, "entries": entries})
            for k in members:
                if is_location(k):
                    add_node(k, system, area_name)

    # ---------------------------------------------------------------- Railjack
    proxima: dict[str, list[str]] = collections.defaultdict(list)  # region name -> node keys
    proxima_of: dict[str, str] = {}
    proxima_planet: dict[str, str] = {}
    for key, region in regions.items():
        if region["missionType"] != "MT_RAILJACK" or region.get("hidden") or key in EXCLUDED_NODES:
            continue
        index = region["systemIndex"]
        planet = "Uranus" if key in URANUS_NODES else index_to_planet.get(index)
        name = f"{planet} Proxima" if planet else PROXIMA_NAMES[index]
        proxima[name].append(key)
        proxima_of[key] = name
        if planet:
            proxima_planet[name] = planet
    for name, members in proxima.items():
        sources = sorted(
            {proxima_of[src] for k in members for src in preds[k] if src in proxima_of and proxima_of[src] != name}
        )
        area = {"name": name, "system": name, "entries": [], "sources": sources}
        if name in proxima_planet:
            area["planet"] = proxima_planet[name]
        uranus = name == "Uranus Proxima"
        if not uranus:
            area["needs_railjack"] = True
        areas.append(area)
        for key in members:
            add_node(key, name, name, URANUS_QUESTS if uranus else (RAILJACK_QUEST,))

    nodes.sort(key=lambda n: (n["planet"], n["name"], n["key"]))
    seen = set()
    for node in nodes:
        full = f"{node['system']}: {node['name']}"
        if full in seen:
            raise SystemExit(f"duplicate node name {full}")
        seen.add(full)
        node["id"] = registry.location(f"node:{node['key']}")
    area_names = [a["name"] for a in areas]
    if len(area_names) != len(set(area_names)) or set(area_names) & set(index_to_planet.values()) & {a["name"] for a in areas if False}:
        raise SystemExit("duplicate area names")
    dump(out_dir / "areas.json", sorted(areas, key=lambda a: a["name"]))
    if unassigned:
        print("Skipped nodes with no way in (no entry node, no quest requirement):", ", ".join(unassigned))

    # ---------------------------------------------------------------- frames & weapons
    used_names: set[str] = set()

    def unique(name: str, key: str) -> str:
        if name in used_names:
            name = f"{name} ({key.rsplit('/', 1)[-1]})"
        used_names.add(name)
        return name

    def main_recipe(result: str, prefix: str) -> str:
        options = recipe_by_result[result]
        preferred = [r for r in options if r.startswith(prefix)]
        return sorted(preferred or options)[0]

    parts_by_key: dict[str, dict] = {}

    def make_parts(rkey: str, owner_name: str, owner_key: str, predicate) -> list[dict]:
        # A few recipes share a component blueprint with another item (e.g. Pride and Wrath blades). Such a blueprint
        # is a single item that is named after the first item that uses it and listed under every item that needs it.
        parts, seen_part_names = [], collections.Counter()
        for ingredient in recipes[rkey]["ingredients"]:
            itype = ingredient["ItemType"]
            if itype not in recipe_by_result or not predicate(itype):
                continue
            pname = part_name(itype)
            seen_part_names[pname] += 1
            suffix = "" if seen_part_names[pname] == 1 else f" {seen_part_names[pname]}"
            bp_key = sorted(recipe_by_result[itype])[0]
            if bp_key not in parts_by_key:
                name = unique(f"{owner_name} {pname}{suffix} Blueprint", bp_key)
                parts_by_key[bp_key] = {"key": bp_key, "name": name, "id": registry.item(f"part:{bp_key}")}
            parts.append(parts_by_key[bp_key])
        return parts

    frames = []
    for key, frame in warframes.items():
        if not key.startswith("/Lotus/Powersuits/") or "Archwing" in key or frame.get("codexSecret"):
            continue
        if key not in recipe_by_result or frame["name"] not in names:
            continue
        frames.append((key, tr(frame["name"])))
    frame_out = []
    for key, name in sorted(frames, key=lambda kv: kv[1]):
        name = unique(name, key)
        rkey = main_recipe(key, "/Lotus/Types/Recipes/WarframeRecipes/")
        frame_out.append(
            {
                "key": key,
                "name": name,
                "id": registry.item(f"frame:{key}"),
                "blueprint": {
                    "key": rkey,
                    "name": unique(f"{name} Blueprint", rkey),
                    "id": registry.item(f"bp:{rkey}"),
                },
                "parts": make_parts(rkey, name, key, lambda t: t.startswith("/Lotus/Types/Recipes/WarframeRecipes/")),
            }
        )

    weapon_out = []
    candidates = []
    for key, weapon in weapons.items():
        if weapon.get("codexSecret") or weapon.get("excludeFromCodex"):
            continue
        if weapon.get("productCategory") not in WEAPON_CATEGORIES or key not in recipe_by_result:
            continue
        if weapon.get("totalDamage", 1) == 0:
            continue  # modular parts (Zaw and Kitgun parts, amp parts, hoverboard and companion parts), not weapons
        if weapon["name"] not in names:
            continue
        candidates.append((key, tr(weapon["name"]), weapon["productCategory"]))
    for key, name, category in sorted(candidates, key=lambda c: (c[1], c[0])):
        name = unique(name, key)
        rkey = main_recipe(key, "/Lotus/Types/Recipes/Weapons/")
        weapon_out.append(
            {
                "key": key,
                "name": name,
                "category": category,
                "id": registry.item(f"weapon:{key}"),
                "blueprint": {
                    "key": rkey,
                    "name": unique(f"{name} Blueprint", rkey),
                    "id": registry.item(f"bp:{rkey}"),
                },
                "parts": make_parts(rkey, name, key, lambda t: t.startswith("/Lotus/Types/Recipes/Weapons/WeaponParts/")),
            }
        )

    dump(nodes_path, nodes)

    # ---------------------------------------------------------------- Archimedeas
    archimedea_path = out_dir / "archimedeas_manual.json"
    archimedeas = json.loads(archimedea_path.read_text(encoding="utf-8")) if archimedea_path.exists() else []
    region_names = {p["name"] for p in planet_list} | set(area_names)
    for entry in archimedeas:
        if entry["region"] not in region_names:
            raise SystemExit(f"{entry['name']}: unknown region {entry['region']}")
        entry["id"] = registry.location(f"archimedea:{entry['type']}:{'elite' if entry['elite'] else 'normal'}")
    dump(out_dir / "archimedeas.json", archimedeas)

    # ---------------------------------------------------------------- planets' junction items
    junction_items = []
    for planet in planet_list:
        if planet["junction_key"] is None:
            continue
        junction_items.append(
            {
                "planet": planet["name"],
                "name": unique(f"{planet['name']} Junction Activation", planet["name"]),
                "id": registry.item(f"junction:{planet['name']}"),
            }
        )

    # ---------------------------------------------------------------- orbiter segments ("ship features")
    # These are what SpaceNinjaServer stores in Ship.Features and unlocks with unlockShipFeature(). Railjack parts and
    # the abstract base item are not Orbiter segments.
    segments = []
    for key, res in sorted(resources.items()):
        if not key.startswith(SEGMENT_PREFIX):
            continue
        rest = key[len(SEGMENT_PREFIX):]
        if "/" in rest or rest == "ShipFeatureItem" or rest.startswith("Railjack") or res.get("name") not in names:
            continue
        seg_name = tr(res["name"])
        if seg_name.isupper():
            seg_name = seg_name.title()
        segments.append({"key": key, "name": unique(seg_name, key), "id": registry.item(f"segment:{key}")})
    segment_names = {seg["name"] for seg in segments}

    # ---------------------------------------------------------------- quests (hand-curated fields preserved)
    quest_path = out_dir / "quests.json"
    existing = {q["key"]: q for q in json.loads(quest_path.read_text(encoding="utf-8"))} if quest_path.exists() else {}
    quests = []
    for key, chain in sorted(keys.items(), key=lambda kv: tr(kv[1]["name"]) if "name" in kv[1] else kv[0]):
        if not chain.get("parentName", "").endswith("KeyChainItem") or not chain.get("chainStages"):
            continue
        if chain.get("excludeFromCodex"):
            continue
        old = existing.get(key, {})
        qname = tr(chain["name"])
        quests.append(
            {
                "key": key,
                "name": qname,
                "prerequisites": old.get("prerequisites", []),
                "requires_planets": old.get("requires_planets", []),
                **(
                    {"requires_segments": old.get("requires_segments", DEFAULT_QUEST_SEGMENTS.get(qname))}
                    if "requires_segments" in old or qname in DEFAULT_QUEST_SEGMENTS
                    else {}
                ),
                "access_item": unique(f"{qname} Quest Access", key),
                "access_id": registry.item(f"quest_access:{key}"),
            }
        )
    for quest in quests:
        unknown = [n for n in quest.get("requires_segments", []) if n not in segment_names]
        if unknown:
            raise SystemExit(f"{quest['name']} requires unknown Orbiter segments: {unknown}")
    quest_keys = {q["key"] for q in quests}
    missing = sorted({k for n in nodes for k in n["quest_reqs"]} - quest_keys)
    if missing:
        raise SystemExit(f"nodes require quests missing from quests.json: {missing}")

    filler = []
    for key, name in FILLER_ITEMS:
        filler.append({"key": key, "name": unique(name, key), "id": registry.item(f"filler:{key}")})

    # ---------------------------------------------------------------- quest rewards and quest unlocks
    # Sources, in the order SpaceNinjaServer applies them: items given at chain stages (ExportKeys), the quest's
    # completion rewards (SNS's questCompletionRewards.json when it has an entry for the quest, otherwise the export's
    # `rewards`), and extra rewards and unlock rules that SNS implements in code (quest_rewards_manual.json).
    completion_path = out_dir / "sns_quest_completion_rewards.json"
    sns_completion = json.loads(completion_path.read_text(encoding="utf-8")) if completion_path.exists() else {}
    manual_path = out_dir / "quest_rewards_manual.json"
    manual = json.loads(manual_path.read_text(encoding="utf-8")) if manual_path.exists() else {"rewards": [], "unlocks": []}

    def clean(text: str) -> str:
        text = re.sub(r"<[^>]*>\s*", "", text)
        return text.title() if text.isupper() else text

    type_names: dict[str, str] = {}
    for export_name in (
        "ExportWarframes", "ExportWeapons", "ExportResources", "ExportGear", "ExportUpgrades", "ExportKeys",
        "ExportCustoms", "ExportSentinels", "ExportFlavour", "ExportRailjackWeapons", "ExportRelics",
    ):
        for tkey, entry in load(export_dir, f"{export_name}.json").items():
            if isinstance(entry, dict) and entry.get("name") in names:
                type_names.setdefault(tkey, clean(names[entry["name"]]))

    def normalize(item_type: str) -> str:
        return item_type.replace("/Lotus/StoreItems/", "/Lotus/", 1)

    def reward_name(item_type: str) -> str | None:
        if item_type in type_names:
            return type_names[item_type]
        if item_type in recipes and recipes[item_type]["resultType"] in type_names:
            return f"{type_names[recipes[item_type]['resultType']]} Blueprint"
        return None

    quest_by_key = {q["key"]: q for q in quests}
    quest_by_name = {q["name"]: q for q in quests}
    chains_by_dir: dict[str, list[str]] = collections.defaultdict(list)
    for qkey in quest_by_key:
        chains_by_dir[qkey.rsplit("/", 1)[0]].append(qkey)

    def unlock_target(item_type: str) -> str | None:
        """The quest that receiving `item_type` unlocks: a quest key chain, or the email that announces one."""
        if item_type in quest_by_key:
            return item_type
        if item_type.endswith("EmailItem"):
            same_dir = chains_by_dir.get(item_type.rsplit("/", 1)[0], [])
            if len(same_dir) == 1:
                return same_dir[0]
        return None

    raw_rewards: list[tuple[str, str, str]] = []  # (quest key, item type, trigger)
    for qkey in quest_by_key:
        chain = keys[qkey]
        for index, stage in enumerate(chain["chainStages"]):
            for item in stage.get("itemsToGiveWhenTriggered", []):
                raw_rewards.append((qkey, normalize(item), f"stage:{index}"))
        if qkey in sns_completion:
            raw_rewards += [(qkey, entry["ItemType"], "completion") for entry in sns_completion[qkey]]
        else:
            for reward in chain.get("rewards") or []:
                if reward.get("rewardType") in ("RT_STORE_ITEM", "RT_RESOURCE", "RT_RECIPE") and "itemType" in reward:
                    raw_rewards.append((qkey, normalize(reward["itemType"]), "completion"))
    # The quest's last two inbox messages (the finale and the wrap-up) carry rewards. Earlier ones mostly carry tools the
    # quest needs to continue, so they stay vanilla. Only blueprints, Warframes, weapons, mods and quest keys count;
    # the server strips what is pooled from the message, so they are completion rewards.
    reward_types = {
        *load(export_dir, "ExportWarframes.json"),
        *load(export_dir, "ExportWeapons.json"),
        *(k for k in load(export_dir, "ExportUpgrades.json") if "FusionBundle" not in k),
        *recipes,
        *FILLER_ITEM_TYPES,
    }
    for qkey in quest_by_key:
        stages = keys[qkey]["chainStages"]
        for stage in stages[-2:]:
            message = stage.get("messageToSendWhenTriggered") or {}
            for item in map(normalize, message.get("attachments") or []):
                if item in reward_types or unlock_target(item) is not None:
                    raw_rewards.append((qkey, item, "completion"))
    for entry in manual["rewards"]:
        raw_rewards.append((quest_by_name[entry["quest"]]["key"], entry["item_type"], entry["trigger"]))

    unlock_sources: dict[str, dict[str, str]] = collections.defaultdict(dict)  # target key -> {source key: trigger}
    for entry in manual["unlocks"]:
        for source in entry["sources"]:
            unlock_sources[quest_by_name[entry["target"]]["key"]][quest_by_name[source]["key"]] = "completion"

    main_blueprints = {}
    for gear in [*frame_out, *weapon_out]:
        main_blueprints[gear["blueprint"]["key"]] = gear["blueprint"]["name"]
    segment_by_key = {seg["key"]: seg["name"] for seg in segments}
    gear_by_key = {g["key"]: g["name"] for g in [*frame_out, *weapon_out]}
    gear_names = set(gear_by_key.values())

    reward_items: list[dict] = []
    reward_item_names: dict[str, str] = {}
    quest_rewards: list[dict] = []
    seen_rewards: set[tuple[str, str]] = set()
    skipped_rewards: list[str] = []
    location_names_used: set[str] = set()
    for qkey, item_type, trigger in raw_rewards:
        if (qkey, item_type) in seen_rewards:
            continue
        seen_rewards.add((qkey, item_type))
        if any(path in item_type for path in COSMETIC_PATHS):
            continue
        target = unlock_target(item_type)
        if target is not None:
            if target != qkey:
                unlock_sources[target].setdefault(qkey, trigger)
            continue
        if item_type in FILLER_ITEM_TYPES:
            item_name = FILLER_ITEM_TYPES[item_type]
        elif item_type in segment_by_key:
            item_name = segment_by_key[item_type]
        elif item_type in main_blueprints:
            item_name = main_blueprints[item_type]
        elif item_type in gear_by_key:
            item_name = gear_by_key[item_type]
        elif reward_name(item_type) in gear_names:
            # the same player-facing Warframe or weapon under another internal type (e.g. a quest version)
            item_name = reward_name(item_type)
        else:
            if item_type not in reward_item_names:
                base = reward_name(item_type)
                if base is None:
                    skipped_rewards.append(f"{quest_by_key[qkey]['name']}: {item_type.rsplit('/', 1)[-1]}")
                    continue
                name = unique(base, item_type)
                reward_item_names[item_type] = name
                reward_items.append({"key": item_type, "name": name, "id": registry.item(f"reward_item:{item_type}")})
            item_name = reward_item_names[item_type]
        loc_name = f"{quest_by_key[qkey]['name']}: {item_name}"
        while loc_name in location_names_used:
            loc_name += " (2)"
        location_names_used.add(loc_name)
        quest_rewards.append(
            {
                "id": registry.location(f"quest_reward:{qkey}:{item_type}"),
                "name": loc_name,
                "quest": qkey,
                "item_type": item_type,
                "item": item_name,
                "trigger": trigger,
            }
        )
    # Every other quest is unlocked somewhere in the world (an NPC, a shop, a pickup), which is a check too. These have
    # no sources. Vor's Prize is already under way on a new account.
    for qkey in quest_by_key:
        if quest_by_key[qkey]["name"] != "Vor's Prize":
            unlock_sources[qkey]  # creates the empty entry

    quest_unlocks = []
    for target, sources in sorted(unlock_sources.items(), key=lambda kv: quest_by_key[kv[0]]["name"]):
        quest_unlocks.append(
            {
                "id": registry.location(f"quest_unlock:{target}"),
                "name": f"Quest Unlock: {quest_by_key[target]['name']}",
                "target": target,
                "sources": sorted(sources),
                "triggers": {s: t for s, t in sorted(sources.items())},
            }
        )
    unlocked_by = {u["target"]: [quest_by_key[s]["name"] for s in u["sources"]] for u in quest_unlocks}
    for quest in quests:
        quest["unlocked_by"] = unlocked_by.get(quest["key"], [])
    dump(quest_path, quests)
    tutorial = [
        {"id": registry.location(f"tutorial:{slot}"), "name": f"Awakening: {label} Weapon", "slot": slot}
        for slot, label in TUTORIAL_PICKUPS
    ]
    dump(out_dir / "quest_rewards.json", {"rewards": quest_rewards, "unlocks": quest_unlocks, "tutorial": tutorial})
    if skipped_rewards:
        print("Skipped rewards without a usable item name:", ", ".join(skipped_rewards))

    # One bundle per syndicate that has medallions. Nightwave seasons are excluded (their "medallions" are not standing
    # items players can use). The server decides the amount; `medallions` lists the item types a bundle may contain.
    medallion_bundles = []
    for skey, syndicate in sorted(syndicates.items(), key=lambda kv: tr(kv[1]["name"])):
        if skey.startswith("RadioLegion") or not syndicate.get("medallions"):
            continue
        medallion_bundles.append(
            {
                "syndicate": skey,
                "name": unique(f"{tr(syndicate['name'])} Medallion Bundle", skey),
                "id": registry.item(f"medallion:{skey}"),
                "medallion_types": [m["itemType"] for m in syndicate["medallions"]],
            }
        )

    items_out = {
        "export_version": pkg["version"],
        "frames": frame_out,
        "weapons": weapon_out,
        "junctions": junction_items,
        "filler": filler,
        "medallion_bundles": medallion_bundles,
        "segments": segments,
        "quest_reward_items": reward_items,
    }
    dump(out_dir / "items.json", items_out)
    registry.save()
    print(
        f"nodes={len(nodes)} planets={len(planet_list)} frames={len(frame_out)} weapons={len(weapon_out)} "
        f"quests={len(quests)} export={pkg['version']}"
    )


if __name__ == "__main__":
    main()
