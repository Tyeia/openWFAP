from __future__ import annotations

from typing import TYPE_CHECKING

from rule_builder.rules import And, CanReachRegion, Has, HasAny, Rule

from . import game_data
from .locations import VICTORY_ITEM, goal_location_name
from .regions import entrance_name

if TYPE_CHECKING:
    from .world import OpenWFWorld


def planet_unlock_rule(world: OpenWFWorld, planet: game_data.Planet) -> Rule:
    """What the junction into `planet` requires, on top of being able to reach the host planet."""
    assert planet.junction_item is not None
    if not world.options.junction_unlocks_previous:
        return Has(planet.junction_item)
    # With "unlocks previous" this planet is also unlocked by the activation of any planet further along the chain.
    items = [planet.junction_item]
    for later in game_data.descendants(planet.name):
        later_item = game_data.PLANETS[later].junction_item
        assert later_item is not None
        items.append(later_item)
    return HasAny(*items)


def set_all_rules(world: OpenWFWorld) -> None:
    set_all_entrance_rules(world)
    set_all_location_rules(world)
    set_completion_condition(world)


def set_all_entrance_rules(world: OpenWFWorld) -> None:
    for planet in game_data.PLANETS.values():
        if planet.host is not None:
            world.set_rule(world.get_entrance(entrance_name(planet.host, planet.name)), planet_unlock_rule(world, planet))


def quest_access_rule(quest_names: tuple[str, ...]) -> Rule:
    """Access items for the quests and all of their prerequisites."""
    needed: list[str] = []
    for quest_name in quest_names:
        for name in game_data.required_quests(quest_name):
            if name not in needed:
                needed.append(name)
    return And(*[Has(game_data.QUESTS[name].access_item) for name in needed])


def set_all_location_rules(world: OpenWFWorld) -> None:
    # Node locations need their region plus, for quest-gated nodes, the access items of those quests.
    for node in game_data.NODES:
        if node.quest_reqs:
            world.set_rule(world.get_location(node.name), quest_access_rule(node.quest_reqs))

    # The goal event needs the goal quest's access item (and those of its prerequisites) plus any planets the
    # quests need to be started.
    rules: list[Rule] = []
    planets: set[str] = set()
    for quest_name in world.goal_quest_chain:
        quest = game_data.QUESTS[quest_name]
        rules.append(Has(quest.access_item))
        planets.update(quest.requires_planets)
    rules += [CanReachRegion(planet) for planet in sorted(planets)]
    world.set_rule(world.get_location(goal_location_name(world.goal_quest)), And(*rules))


def set_completion_condition(world: OpenWFWorld) -> None:
    world.set_completion_rule(Has(VICTORY_ITEM))
