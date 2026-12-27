from __future__ import annotations

from typing import TYPE_CHECKING

from rule_builder.rules import And, CanReachRegion, Has, HasAny, Rule

from . import game_data
from .locations import VICTORY_ITEM, goal_location_name
from .regions import entrance_name

if TYPE_CHECKING:
    from .world import OpenWFWorld


def planet_unlock_rule(world: OpenWFWorld, planet: game_data.Planet) -> Rule:
    """The Junction Activations that open `planet`. A junction opens the nodes on both of its sides, so a planet is
    opened by its own activation and by the activation of any junction that leads on from it."""
    assert planet.junction_item is not None
    if world.options.junction_unlocks_previous:
        # Also opened by the activation of any planet further along the chain.
        others = game_data.descendants(planet.name)
    else:
        others = [other.name for other in game_data.PLANETS.values() if other.host == planet.name]
    items = [planet.junction_item]
    for name in others:
        item = game_data.PLANETS[name].junction_item
        assert item is not None
        items.append(item)
    return HasAny(*items)


def set_all_rules(world: OpenWFWorld) -> None:
    set_all_entrance_rules(world)
    set_all_location_rules(world)
    set_completion_condition(world)


def set_all_entrance_rules(world: OpenWFWorld) -> None:
    for planet in game_data.PLANETS.values():
        if planet.junction_item is not None:
            entrance = world.get_entrance(entrance_name("Menu", planet.name))
            world.set_rule(entrance, planet_unlock_rule(world, planet))
    set_proxima_entrance_rules(world)


def set_proxima_entrance_rules(world: OpenWFWorld) -> None:
    for area in game_data.AREAS.values():
        if area.planet is None and not area.needs_railjack:
            continue
        needed: list[Rule] = []
        if area.planet is not None:
            needed.append(CanReachRegion(area.planet))
        # With quest rewards off, Rising Tide hands out the Railjack as usual and the node rules require that quest.
        if area.needs_railjack and world.options.quest_rewards:
            needed.append(Has(game_data.RAILJACK_ITEM))
        for origin in area.sources or ("Menu",):
            world.set_rule(world.get_entrance(entrance_name(origin, area.name)), And(*needed))


def quest_items(quest_names: tuple[str, ...] | list[str]) -> list[str]:
    """Items needed to start the quests: access items of the quests and all their prerequisites, plus any Orbiter
    segments those quests need."""
    quests: list[str] = []
    for quest_name in quest_names:
        for name in game_data.required_quests(quest_name):
            if name not in quests:
                quests.append(name)
    needed: list[str] = []
    for name in quests:
        quest = game_data.QUESTS[name]
        for item in (quest.access_item, *quest.requires_segments):
            if item not in needed:
                needed.append(item)
    return needed


def quest_planets(quest_names: tuple[str, ...] | list[str]) -> list[str]:
    """Regions you must be able to reach to complete the quests and all of their prerequisites."""
    quests: list[str] = []
    for quest_name in quest_names:
        for name in game_data.required_quests(quest_name):
            if name not in quests:
                quests.append(name)
    regions: list[str] = []
    for name in quests:
        regions += [r for r in game_data.QUESTS[name].requires_planets if r not in regions]
    return regions


def quest_access_rule(quest_names: tuple[str, ...] | list[str]) -> Rule:
    """Everything needed to have *completed* the quests: their access items and segments, and every region they send
    you to. Nodes and quests that depend on a quest need it completed, not merely unlocked."""
    return And(
        *[Has(item) for item in quest_items(quest_names)],
        *[CanReachRegion(region) for region in quest_planets(quest_names)],
    )


def set_all_location_rules(world: OpenWFWorld) -> None:
    # Node locations need their region plus, for quest-gated nodes, the access items of those quests.
    for node in game_data.enabled_nodes(world.options.railjack_checks):
        if node.quest_reqs:
            world.set_rule(world.get_location(node.name), quest_access_rule(node.quest_reqs))

    if world.options.archimedea_checks:
        for entry in game_data.ARCHIMEDEAS:
            world.set_rule(world.get_location(entry.name), quest_access_rule(entry.quest_reqs))

    # Quest rewards need the quest started and its requirements met (conservative for rewards given in early stages);
    # a quest unlock needs every quest that triggers it to be completed.
    if world.options.quest_rewards:
        for reward in game_data.QUEST_REWARDS:
            world.set_rule(world.get_location(reward.name), quest_access_rule((reward.quest,)))
    if world.options.quest_unlocks:
        for unlock in game_data.QUEST_UNLOCKS:
            world.set_rule(world.get_location(unlock.name), quest_access_rule(unlock.sources))

    # The goal event needs the goal quest completed, which includes its prerequisites, segments and planets.
    world.set_rule(world.get_location(goal_location_name(world.goal_quest)), quest_access_rule(world.goal_quest_chain))


def set_completion_condition(world: OpenWFWorld) -> None:
    world.set_completion_rule(Has(VICTORY_ITEM))
