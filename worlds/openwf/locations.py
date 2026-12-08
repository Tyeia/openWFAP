from __future__ import annotations

from typing import TYPE_CHECKING

from BaseClasses import ItemClassification, Location

from . import game_data

if TYPE_CHECKING:
    from .world import OpenWFWorld

LOCATION_NAME_TO_ID: dict[str, int] = {node.name: node.id for node in game_data.NODES}

LOCATION_GROUPS: dict[str, set[str]] = {
    planet: {node.name for node in nodes} for planet, nodes in game_data.NODES_BY_PLANET.items()
}

VICTORY_ITEM = "Victory"


class OpenWFLocation(Location):
    game = "OpenWF"


def create_all_locations(world: OpenWFWorld) -> None:
    create_node_locations(world)
    create_events(world)


def create_node_locations(world: OpenWFWorld) -> None:
    for planet, nodes in game_data.NODES_BY_PLANET.items():
        region = world.get_region(planet)
        region.add_locations({node.name: node.id for node in nodes}, OpenWFLocation)


def goal_location_name(quest_name: str) -> str:
    return f"Complete {quest_name}"


def create_events(world: OpenWFWorld) -> None:
    from .items import OpenWFItem

    menu = world.get_region("Menu")
    goal = OpenWFLocation(world.player, goal_location_name(world.goal_quest), None, menu)
    goal.place_locked_item(OpenWFItem(VICTORY_ITEM, ItemClassification.progression, None, world.player))
    menu.locations.append(goal)
