from __future__ import annotations

from typing import TYPE_CHECKING

from BaseClasses import ItemClassification, Location

from . import game_data

if TYPE_CHECKING:
    from .world import OpenWFWorld

LOCATION_NAME_TO_ID: dict[str, int] = {node.name: node.id for node in game_data.NODES}
LOCATION_NAME_TO_ID.update({entry.name: entry.id for entry in game_data.ARCHIMEDEAS})
LOCATION_NAME_TO_ID.update({reward.name: reward.id for reward in game_data.QUEST_REWARDS})
LOCATION_NAME_TO_ID.update({unlock.name: unlock.id for unlock in game_data.QUEST_UNLOCKS})
LOCATION_NAME_TO_ID.update({challenge.name: challenge.id for challenge in game_data.JUNCTION_CHALLENGES})
LOCATION_NAME_TO_ID.update({pickup.name: pickup.id for pickup in game_data.TUTORIAL})

LOCATION_GROUPS: dict[str, set[str]] = {
    region: {node.name for node in nodes} for region, nodes in game_data.NODES_BY_REGION.items()
}
LOCATION_GROUPS["Railjack"] = {node.name for node in game_data.NODES if node.mission_type == "MT_RAILJACK"}
LOCATION_GROUPS["Archimedeas"] = {entry.name for entry in game_data.ARCHIMEDEAS}
LOCATION_GROUPS["Tutorial"] = {pickup.name for pickup in game_data.TUTORIAL}
LOCATION_GROUPS["Quest Rewards"] = {reward.name for reward in game_data.QUEST_REWARDS}
LOCATION_GROUPS["Quest Unlocks"] = {unlock.name for unlock in game_data.QUEST_UNLOCKS}
LOCATION_GROUPS["Junction Challenges"] = {challenge.name for challenge in game_data.JUNCTION_CHALLENGES}
# Whole systems too, so that e.g. all four Void branches can be addressed as "Void".
for _node in game_data.NODES:
    LOCATION_GROUPS.setdefault(_node.system, set()).add(_node.name)

VICTORY_ITEM = "Victory"


class OpenWFLocation(Location):
    game = "OpenWF"


def create_all_locations(world: OpenWFWorld) -> None:
    create_node_locations(world)
    create_archimedea_locations(world)
    create_quest_locations(world)
    create_junction_locations(world)
    create_events(world)


def create_node_locations(world: OpenWFWorld) -> None:
    for node in game_data.enabled_nodes(world.options.railjack_checks):
        world.get_region(node.region).add_locations({node.name: node.id}, OpenWFLocation)


def create_archimedea_locations(world: OpenWFWorld) -> None:
    if world.options.archimedea_checks:
        for entry in game_data.ARCHIMEDEAS:
            world.get_region(entry.region).add_locations({entry.name: entry.id}, OpenWFLocation)


def create_junction_locations(world: OpenWFWorld) -> None:
    if world.options.junction_challenges:
        for challenge in game_data.JUNCTION_CHALLENGES:
            # The tasks are done before the junction, on the planet that hosts it.
            host = game_data.PLANETS[challenge.planet].host
            assert host is not None
            world.get_region(host).add_locations({challenge.name: challenge.id}, OpenWFLocation)


def create_quest_locations(world: OpenWFWorld) -> None:
    menu = world.get_region("Menu")
    if world.options.tutorial_checks:
        menu.add_locations({pickup.name: pickup.id for pickup in game_data.TUTORIAL}, OpenWFLocation)
    if world.options.quest_rewards:
        menu.add_locations({reward.name: reward.id for reward in game_data.QUEST_REWARDS}, OpenWFLocation)
    if world.options.quest_unlocks:
        menu.add_locations({unlock.name: unlock.id for unlock in game_data.QUEST_UNLOCKS}, OpenWFLocation)


def goal_location_name(quest_name: str) -> str:
    return f"Complete {quest_name}"


def create_events(world: OpenWFWorld) -> None:
    from .items import OpenWFItem

    menu = world.get_region("Menu")
    goal = OpenWFLocation(world.player, goal_location_name(world.goal_quest), None, menu)
    goal.place_locked_item(OpenWFItem(VICTORY_ITEM, ItemClassification.progression, None, world.player))
    menu.locations.append(goal)
