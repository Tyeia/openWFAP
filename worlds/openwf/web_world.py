from BaseClasses import Tutorial
from worlds.AutoWorld import WebWorld

from .options import option_groups, option_presets


class OpenWFWebWorld(WebWorld):
    game = "OpenWF"
    theme = "ice"

    setup_en = Tutorial(
        "Multiworld Setup Guide",
        "A guide to setting up OpenWF for Archipelago.",
        "English",
        "setup_en.md",
        "setup/en",
        ["Tyeia"],
    )

    tutorials = [setup_en]
    option_groups = option_groups
    options_presets = option_presets
