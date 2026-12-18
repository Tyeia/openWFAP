# The world class lives in world.py. Importing it here is what registers the world with Archipelago.
from .world import OpenWFWorld

__all__ = ["OpenWFWorld"]

from worlds.LauncherComponents import Component, SuffixIdentifier, Type, components, launch  # noqa: E402


def launch_sns_setup(*args: str) -> None:
    from .sns_setup import main

    launch(main, name="OpenWF Server Setup", args=args)


# Opening an .apopenwf patch (or choosing this component and then a patch) sets up and starts SpaceNinjaServer.
components.append(
    Component(
        "OpenWF Server Setup",
        func=launch_sns_setup,
        component_type=Type.CLIENT,
        file_identifier=SuffixIdentifier(".apopenwf"),
    )
)
