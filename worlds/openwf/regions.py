from __future__ import annotations

from typing import TYPE_CHECKING

from BaseClasses import Region

from . import game_data

if TYPE_CHECKING:
    from .world import OpenWFWorld


def create_and_connect_regions(world: OpenWFWorld) -> None:
    menu = Region("Menu", world.player, world.multiworld)
    planet_regions = {name: Region(name, world.player, world.multiworld) for name in game_data.PLANETS}
    world.multiworld.regions += [menu, *planet_regions.values()]

    menu.connect(planet_regions[game_data.START_PLANET], f"Menu to {game_data.START_PLANET}")
    for planet in game_data.PLANETS.values():
        if planet.host is not None:
            planet_regions[planet.host].connect(planet_regions[planet.name], entrance_name(planet.host, planet.name))


def entrance_name(host: str, planet: str) -> str:
    return f"{host} to {planet}"
