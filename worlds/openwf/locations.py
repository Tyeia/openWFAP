from __future__ import annotations

from typing import TYPE_CHECKING

from BaseClasses import ItemClassification, Location

from . import game_data

if TYPE_CHECKING:
    from .world import OpenWFWorld

LOCATION_NAME_TO_ID: dict[str, int] = {node.name: node.id for node in game_data.NODES}

LOCATION_GROUPS: dict[str, set[str]] = {
    region: {node.name for node in nodes} for region, nodes in game_data.NODES_BY_REGION.items()
}
# Whole systems too, so that e.g. all four Void branches can be addressed as "Void".
for _node in game_data.NODES:
    LOCATION_GROUPS.setdefault(_node.system, set()).add(_node.name)

VICTORY_ITEM = "Victory"


class OpenWFLocation(Location):
    game = "OpenWF"


def create_all_locations(world: OpenWFWorld) -> None:
    create_node_locations(world)
    create_events(world)


def create_node_locations(world: OpenWFWorld) -> None:
    for region_name, nodes in game_data.NODES_BY_REGION.items():
        region = world.get_region(region_name)
        region.add_locations({node.name: node.id for node in nodes}, OpenWFLocation)


def goal_location_name(quest_name: str) -> str:
    return f"Complete {quest_name}"


def create_events(world: OpenWFWorld) -> None:
    from .items import OpenWFItem

    menu = world.get_region("Menu")
    goal = OpenWFLocation(world.player, goal_location_name(world.goal_quest), None, menu)
    goal.place_locked_item(OpenWFItem(VICTORY_ITEM, ItemClassification.progression, None, world.player))
    menu.locations.append(goal)
