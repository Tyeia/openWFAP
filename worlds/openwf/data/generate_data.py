"""
Generates the static data files used by the OpenWF apworld from the public export data that SpaceNinjaServer
itself uses (the `warframe-public-export-plus` npm package).

Usage (from anywhere):
    npm install warframe-public-export-plus          # in any scratch folder
    python generate_data.py <path to node_modules/warframe-public-export-plus> [output dir]

Output files (all written next to this script by default):
    planets.json  - planets reachable through junctions plus the starting planet and the junction graph
    nodes.json    - regular starchart nodes (the Phase 1 location set)
    items.json    - frames, weapons and their component blueprints
    quests.json   - quests; `prerequisites` and `requires_planets` are hand-curated and preserved on re-runs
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
# Node types in ExportRegions.json: 0 = regular mission node. Others are junctions, relays, dojo nodes, etc.
EXCLUDED_MISSION_TYPES = {"MT_RAILJACK", "MT_LANDSCAPE", "MT_OFFERING", "MT_PVP", "MT_PVPVE", "MT_JUNCTION"}
WEAPON_CATEGORIES = {"Pistols", "Melee", "LongGuns"}
PART_RENAMES = {"Helmet": "Neuroptics"}
# Filler is defined here (not derived from the export). The server decides the actual contents of each bundle.
FILLER_ITEMS = [
    ("resource_small", "Small Resource Bundle"),
    ("resource_large", "Large Resource Bundle"),
    ("endo_small", "Small Endo Bundle"),
    ("endo_large", "Large Endo Bundle"),
]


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
        self.path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def dump(path: Path, data) -> None:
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
    planets = {START_PLANET: {"name": START_PLANET, "host": None, "junction_key": None}}
    for key, region in regions.items():
        match = re.fullmatch(r"([A-Za-z]+)To([A-Za-z]+)Junction", key)
        if match and region.get("missionType") == "MT_JUNCTION":
            host, target = match.groups()
            planets[target] = {"name": target, "host": host, "junction_key": key}
    name_to_index = {n: i for i, n in system_names.items()}
    for planet in planets.values():
        planet["system_index"] = name_to_index[planet["name"]]
        if planet["host"] is not None and planet["host"] not in planets:
            raise SystemExit(f"junction host {planet['host']} is not a known planet")
    planet_list = sorted(planets.values(), key=lambda p: p["system_index"])
    dump(out_dir / "planets.json", planet_list)

    # ---------------------------------------------------------------- nodes
    index_to_planet = {p["system_index"]: p["name"] for p in planet_list}
    nodes = []
    for key, region in regions.items():
        if not key.startswith(("SolNode", "SettlementNode")) or region["nodeType"] != 0:
            continue
        if region["systemIndex"] not in index_to_planet or region["missionType"] in EXCLUDED_MISSION_TYPES:
            continue
        nodes.append(
            {
                "key": key,
                "planet": index_to_planet[region["systemIndex"]],
                "name": tr(region["name"]),
                "mission_type": region["missionType"],
                "mastery_req": region.get("masteryReq", 0),
            }
        )
    nodes.sort(key=lambda n: (n["planet"], n["name"], n["key"]))
    seen = set()
    for node in nodes:
        full = f"{node['planet']}: {node['name']}"
        if full in seen:
            raise SystemExit(f"duplicate node name {full}")
        seen.add(full)
        node["id"] = registry.location(f"node:{node['key']}")
    dump(out_dir / "nodes.json", nodes)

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
                "access_item": unique(f"{qname} Quest Access", key),
                "access_id": registry.item(f"quest_access:{key}"),
            }
        )
    dump(quest_path, quests)

    filler = []
    for key, name in FILLER_ITEMS:
        filler.append({"key": key, "name": unique(name, key), "id": registry.item(f"filler:{key}")})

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
    }
    dump(out_dir / "items.json", items_out)
    registry.save()
    print(
        f"nodes={len(nodes)} planets={len(planet_list)} frames={len(frame_out)} weapons={len(weapon_out)} "
        f"quests={len(quests)} export={pkg['version']}"
    )


if __name__ == "__main__":
    main()
