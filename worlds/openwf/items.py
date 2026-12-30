from __future__ import annotations

from typing import TYPE_CHECKING

from BaseClasses import Item, ItemClassification
from Options import OptionError

from . import game_data

if TYPE_CHECKING:
    from .world import OpenWFWorld

ITEM_NAME_TO_ID: dict[str, int] = {}
DEFAULT_CLASSIFICATION: dict[str, ItemClassification] = {}

ITEM_GROUPS: dict[str, set[str]] = {
    "Junction Activations": set(),
    "Quest Access": set(),
    "Warframes": set(),
    "Weapons": set(),
    "Blueprints": set(),
    "Filler": set(),
    "Syndicate Medallion Bundles": set(),
    "Orbiter Segments": set(),
    "Quest Rewards": set(),
}


def _register(name: str, item_id: int, classification: ItemClassification, group: str) -> None:
    if name in ITEM_NAME_TO_ID:
        # Shared component blueprints are listed under several items; anything else is a data error.
        if ITEM_NAME_TO_ID[name] != item_id or group != "Blueprints":
            raise ValueError(f"Duplicate OpenWF item name: {name}")
        return
    ITEM_NAME_TO_ID[name] = item_id
    DEFAULT_CLASSIFICATION[name] = classification
    ITEM_GROUPS[group].add(name)


for _planet in game_data.PLANETS.values():
    if _planet.junction_item is not None:
        _register(
            _planet.junction_item,
            game_data.JUNCTION_ITEM_IDS[_planet.junction_item],
            ItemClassification.progression,
            "Junction Activations",
        )
for _quest in game_data.QUESTS.values():
    _register(_quest.access_item, _quest.access_id, ItemClassification.progression, "Quest Access")
for _gear_list, _group in ((game_data.FRAMES, "Warframes"), (game_data.WEAPONS, "Weapons")):
    for _gear in _gear_list:
        _register(_gear.name, _gear.id, ItemClassification.useful, _group)
        _register(_gear.blueprint[0], _gear.blueprint[1], ItemClassification.useful, "Blueprints")
        for _part_name, _part_id in _gear.parts:
            _register(_part_name, _part_id, ItemClassification.useful, "Blueprints")
for _filler_name, _filler_id in game_data.FILLER.values():
    _register(_filler_name, _filler_id, ItemClassification.filler, "Filler")


# Segments that a quest needs are progression items; the rest are merely useful.
_LOGIC_SEGMENTS = {name for quest in game_data.QUESTS.values() for name in quest.requires_segments}
_LOGIC_SEGMENTS |= {game_data.FOUNDRY_SEGMENT, *game_data.PLANET_SEGMENTS.values()}
for _segment_name, (_segment_id, _segment_key) in game_data.SEGMENTS.items():
    _register(
        _segment_name,
        _segment_id,
        ItemClassification.progression if _segment_name in _LOGIC_SEGMENTS else ItemClassification.useful,
        "Orbiter Segments",
    )
for _reward_name, _reward_id in game_data.QUEST_REWARD_ITEMS.items():
    _classification = (
        ItemClassification.progression if _reward_name == game_data.RAILJACK_ITEM else ItemClassification.useful
    )
    _register(_reward_name, _reward_id, _classification, "Quest Rewards")
for _bundle_name, _bundle_id in game_data.MEDALLION_BUNDLES.items():
    _register(_bundle_name, _bundle_id, ItemClassification.filler, "Syndicate Medallion Bundles")
    ITEM_GROUPS["Filler"].add(_bundle_name)


class OpenWFItem(Item):
    game = "OpenWF"


def create_item_with_correct_classification(world: OpenWFWorld, name: str) -> OpenWFItem:
    return OpenWFItem(name, DEFAULT_CLASSIFICATION[name], ITEM_NAME_TO_ID[name], world.player)


def enabled_filler_categories(world: OpenWFWorld) -> list[list[str]]:
    """Each enabled kind of filler as a list of names. Small bundles are weighted three times as heavily as large ones."""
    categories: list[list[str]] = []
    if world.options.resource_bundle_filler:
        categories.append([game_data.FILLER["resource_small"][0]] * 3 + [game_data.FILLER["resource_large"][0]])
    if world.options.endo_bundle_filler:
        categories.append([game_data.FILLER["endo_small"][0]] * 3 + [game_data.FILLER["endo_large"][0]])
    if world.options.forma_and_potato_filler:
        categories.append([game_data.FILLER[key][0] for key in game_data.FILLER_ITEM_TYPES])
    if world.options.syndicate_medallion_filler and game_data.MEDALLION_BUNDLES:
        categories.append(sorted(game_data.MEDALLION_BUNDLES))
    return categories


def get_random_filler_item_name(world: OpenWFWorld) -> str:
    # Pick the kind first so that the many syndicate bundles do not crowd out resources and Endo.
    return world.random.choice(world.random.choice(enabled_filler_categories(world)))


def required_item_names(world: OpenWFWorld) -> list[str]:
    """Items that logic depends on: every junction activation, plus the access items of the goal quest chain and of
    every quest that gates a node (with their prerequisites)."""
    names = [p.junction_item for p in game_data.PLANETS.values() if p.junction_item is not None]
    for quest_name in world.gating_quests:
        quest = game_data.QUESTS[quest_name]
        if quest_name not in world.open_quests:
            names.append(quest.access_item)
        
    # Segments that are never items come from the server or the tutorial quests.
    names += [s for s in quest.requires_segments if s not in names and s not in world.fixed_segments]
    if world.options.railjack_checks and world.options.quest_rewards:
        names.append(game_data.RAILJACK_ITEM)
    # Items that nodes need, unless the player starts with them.
    if world.options.quest_unlocks:
        # Completing a quest no longer unlocks the next one, so the access items of those quests must be in the pool.
        for unlock in game_data.QUEST_UNLOCKS:
            access = game_data.QUESTS[unlock.target].access_item
            if unlock.target not in world.open_quests and access not in names:
                names.append(access)
    # Randomized tutorial segments that logic depends on.
    logic = {game_data.FOUNDRY_SEGMENT, *game_data.PLANET_SEGMENTS.values()}
    names += [name for name in game_data.TUTORIAL_SEGMENTS if name in logic and name in world.random_tutorial_segments]
    # With The Teacher skipped, what it gives comes from the multiworld instead.
    if world.options.skip_tutorial:
        if game_data.TEACHER_WEAPON not in world.starting_items:
            names.append(game_data.TEACHER_WEAPON)
            if world.options.component_blueprints:
                thornbak = next(gear for gear in game_data.WEAPONS if gear.name == game_data.TEACHER_WEAPON)
                names += [thornbak.blueprint[0], *(part_name for part_name, _ in thornbak.parts)]
        names += game_data.TEACHER_MODS
    return names


def _packages(world: OpenWFWorld, gear_list: list[game_data.Gear]) -> list[list[str]]:
    """Randomly ordered bundles of items: the finished item, plus its blueprints when those are enabled."""
    packages = []
    for gear in gear_list:
        package = [gear.name]
        if world.options.component_blueprints:
            package.append(gear.blueprint[0])
            package += [part_name for part_name, _ in gear.parts]
        packages.append(package)
    world.random.shuffle(packages)
    return packages


def _take(packages: list[list[str]], budget: int, have: set[str]) -> list[str]:
    """Take whole packages until the budget is used, leaving out anything the pool already has."""
    chosen: list[str] = []
    for package in packages:
        new = [name for name in package if name not in have and name not in chosen]
        if len(chosen) + len(new) <= budget:
            chosen += new
    return chosen


def create_all_items(world: OpenWFWorld) -> None:
    unfilled = len(world.multiworld.get_unfilled_locations(world.player))
    required = required_item_names(world)
    if len(required) > unfilled:
        raise OptionError(f"OpenWF: {world.player_name} has {unfilled} locations but {len(required)} required items.")

    itempool = [world.create_item(name) for name in required]
    remaining = unfilled - len(required)

    # Orbiter segments: all of them if they fit (random ones otherwise), before Warframes and weapons.
    if world.options.orbiter_segments:
        segments = [name for name in game_data.SEGMENTS if name not in required and name not in world.fixed_segments]
        world.random.shuffle(segments)
        segments = segments[:remaining]
        itempool += [world.create_item(name) for name in segments]
        remaining -= len(segments)

    # Items that quest rewards stand in for. A reward that is a finished Warframe or weapon brings its blueprints along
    # when component blueprints are on, like any other Warframe or weapon in the pool.
    if world.options.quest_rewards:
        in_pool = {item.name for item in itempool} | set(world.starting_items) | world.fixed_segments
        gear_by_name = {gear.name: gear for gear in [*game_data.FRAMES, *game_data.WEAPONS]}
        for reward in game_data.QUEST_REWARDS:
            wanted = [reward.item]
            gear = gear_by_name.get(reward.item)
            if gear is not None and world.options.component_blueprints:
                wanted += [gear.blueprint[0], *(part_name for part_name, _ in gear.parts)]
            for name in wanted:
                if name not in in_pool and remaining > 0:
                    itempool.append(world.create_item(name))
                    in_pool.add(name)
                    remaining -= 1

    gear_budget = remaining - round(remaining * world.options.filler_percentage / 100)
    frames_on, weapons_on = bool(world.options.warframe_items), bool(world.options.weapon_items)
    if frames_on and weapons_on:
        frame_budget = round(gear_budget * world.options.warframe_share / 100)
        weapon_budget = gear_budget - frame_budget
    else:
        frame_budget = gear_budget if frames_on else 0
        weapon_budget = gear_budget if weapons_on else 0

    quest_given = set() if world.options.skip_tutorial else {game_data.TEACHER_WEAPON}
    chosen: list[str] = []
    if frame_budget:
        chosen += _take(
            _packages(world, game_data.FRAMES),
            frame_budget,
            {item.name for item in itempool} | set(world.starting_items),
        )
    if weapon_budget:
        chosen += _take(_packages(world, game_data.WEAPONS), weapon_budget, {item.name for item in itempool} | set(chosen) | set(world.starting_items) | quest_given,
        )
    itempool += [world.create_item(name) for name in chosen]

    # Everything left over (reserved filler plus any unused gear budget) is filler.
    if not enabled_filler_categories(world):
        raise OptionError(
            "OpenWF: at least one of Resource Bundle, Endo Bundle, Forma and Potato, or Syndicate Medallion Filler must be enabled."
        )
    itempool += [world.create_filler() for _ in range(unfilled - len(itempool))]
    world.multiworld.itempool += itempool
