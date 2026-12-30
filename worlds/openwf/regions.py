from __future__ import annotations

from typing import TYPE_CHECKING

from BaseClasses import Region

from . import game_data

if TYPE_CHECKING:
    from .world import OpenWFWorld


def create_and_connect_regions(world: OpenWFWorld) -> None:
    menu = Region("Menu", world.player, world.multiworld)
    planet_regions = {name: Region(name, world.player, world.multiworld) for name in game_data.PLANETS}
    area_regions = {name: Region(name, world.player, world.multiworld) for name in game_data.AREAS}
    world.multiworld.regions += [menu, *planet_regions.values(), *area_regions.values()]

    menu.connect(planet_regions[game_data.START_PLANET], f"Menu to {game_data.START_PLANET}")
    for planet in game_data.PLANETS.values():
        # Not connected through the host planet: an activation alone opens both planets its junction joins.
        if planet.junction_item is not None:
            menu.connect(planet_regions[planet.name], entrance_name("Menu", planet.name))

    # Areas are opened by completing a node on a junction planet (all four Void branches work this way). Areas that
    # have no such node are only gated by quests, which the node rules handle, so they hang off the start.
    for area in game_data.AREAS.values():
        origins = sorted({planet for planet, _ in area.entries}) or list(area.sources) or ["Menu"]
        for origin in origins:
            source = menu if origin == "Menu" else {**planet_regions, **area_regions}[origin]
            source.connect(area_regions[area.name], entrance_name(origin, area.name))


def entrance_name(host: str, planet: str) -> str:
    return f"{host} to {planet}"
