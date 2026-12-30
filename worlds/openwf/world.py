from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar

from Options import Choice, OptionError
from worlds.AutoWorld import World

from . import display_items, game_data, items, locations, patch, regions, rules, server_config, web_world
from . import options as openwf_options
from .world_settings import OpenWFSettings, configured_sns_path

# Options that are copied into slot data. The server integration reads them, and Universal Tracker uses them to
# regenerate the same world without the player's YAML.
SLOT_OPTION_NAMES = (
    "goal",
    "goal_quest",
    "junction_unlocks_previous",
    "warframe_items",
    "weapon_items",
    "component_blueprints",
    "orbiter_segments",
    "tutorial_checks",
    "archimedea_checks",
    "skip_tutorial",
    "railjack_checks",
    "quest_rewards",
    "quest_unlocks",
    "junction_challenges",
    "death_link",
)


class OpenWFWorld(World):
    """
    Warframe running on an OpenWF emulator server. Clearing starchart nodes sends checks, and the multiworld
    unlocks junctions and hands out Warframes and weapons.
    """

    game = "OpenWF"
    web = web_world.OpenWFWebWorld()

    options_dataclass = openwf_options.OpenWFOptions
    options: openwf_options.OpenWFOptions
    settings_key = "openwf_options"
    settings: ClassVar[OpenWFSettings]

    location_name_to_id = locations.LOCATION_NAME_TO_ID
    item_name_to_id = items.ITEM_NAME_TO_ID
    item_name_groups = items.ITEM_GROUPS
    location_name_groups = locations.LOCATION_GROUPS

    origin_region_name = "Menu"

    # Universal Tracker: allows the tracker to generate this world from slot data alone, without a YAML.
    ut_can_gen_without_yaml: ClassVar[bool] = True

    goal_quest: str
    goal_quest_chain: list[str]
    starting_items: list[str]  # granted through the config's inventoryDefaults, not sent as items
    gating_quests: list[str]  # every quest logic depends on: the goal chain plus node gates
    open_quests: frozenset[str]  # quests that need no access item
    random_tutorial_segments: frozenset[str]  # tutorial segments that are items
    fixed_segments: frozenset[str]  # segments that are never items

    def generate_early(self) -> None:
        # Universal Tracker passes the slot data of the real game back through this attribute when it regenerates.
        passthrough = getattr(self.multiworld, "re_gen_passthrough", None)
        if passthrough and self.game in passthrough:
            self.apply_slot_data(passthrough[self.game])

        quest_names = sorted(game_data.QUESTS)
        self.goal_quest = quest_names[self.options.goal_quest.value]
        self.goal_quest_chain = game_data.required_quests(self.goal_quest)

        skip = bool(self.options.skip_tutorial)
        if skip and self.goal_quest in game_data.TUTORIAL_QUESTS:
            raise OptionError(
                f"OpenWF: {self.player_name}'s goal quest {self.goal_quest} is already complete with Skip Tutorial on."
            )
        # Vor's Prize is under way on a new account. With the tutorial skipped, both tutorial quests are complete.
        self.open_quests = game_data.TUTORIAL_QUESTS if skip else frozenset({"Vor's Prize"})
        randomized = skip and bool(self.options.orbiter_segments)
        self.random_tutorial_segments = frozenset(
            name for name in game_data.TUTORIAL_SEGMENTS if randomized and name not in game_data.ESSENTIAL_SEGMENTS
        )
        self.fixed_segments = (
            game_data.OWNED_SEGMENTS | frozenset(game_data.TUTORIAL_SEGMENTS)
        ) - self.random_tutorial_segments
        self.starting_items = [
            name
            for name in (
                self.pick_starting_item("warframe", self.options.starting_warframe),
                self.pick_starting_item("primary", self.options.starting_primary),
                self.pick_starting_item("secondary", self.options.starting_secondary),
                self.pick_starting_item("melee", self.options.starting_melee),
            )
            if name is not None
        ]

        # Every quest that logic needs completed, with its prerequisites: the goal, quest-gated nodes, and the quests
        # whose rewards or unlocks are locations. Their access items must be in the pool.
        needed = [*self.goal_quest_chain]
        for node in game_data.enabled_nodes(self.options.railjack_checks):
            needed += node.quest_reqs
        if self.options.archimedea_checks:
            for entry in game_data.ARCHIMEDEAS:
                needed += entry.quest_reqs
        if self.options.quest_rewards:
            needed += [reward.quest for reward in game_data.QUEST_REWARDS]
        if self.options.quest_unlocks:
            for unlock in game_data.QUEST_UNLOCKS:
                needed += unlock.sources
        self.gating_quests = []
        for quest_name in needed:
            for name in game_data.required_quests(quest_name):
                if name not in self.gating_quests:
                    self.gating_quests.append(name)

        # The fill treats these as a preference, and ignores them if the item is not in the pool.
        if self.options.early_mod_segment == openwf_options.EarlyModSegment.option_anywhere:
            self.multiworld.early_items[self.player]["Mod Segment"] = 1
        elif self.options.early_mod_segment == openwf_options.EarlyModSegment.option_local:
            self.multiworld.local_early_items[self.player]["Mod Segment"] = 1

    def pick_starting_item(self, slot: str, option: Choice) -> str | None:
        """The item for a starting gear option: the tutorial's, a random one, none, or the one that was chosen."""
        if option.value == openwf_options.STARTING_NONE:
            return None
        if option.value == openwf_options.STARTING_ANY:
            return self.random.choice(game_data.starting_candidates(slot))
        if option.value == openwf_options.STARTING_DEFAULT:
            return game_data.STARTING_DEFAULTS[slot]
        return openwf_options.STARTING_CHOICES[slot][option.value]

    def apply_slot_data(self, slot_data: Mapping[str, Any]) -> None:
        for name in SLOT_OPTION_NAMES:
            if name in slot_data:
                getattr(self.options, name).value = slot_data[name]

    @staticmethod
    def interpret_slot_data(slot_data: Mapping[str, Any]) -> Mapping[str, Any]:
        """Called by Universal Tracker with the slot data of the connected slot. Whatever is returned is handed
        back to `generate_early` as `multiworld.re_gen_passthrough[game]`."""
        return slot_data

    def create_regions(self) -> None:
        regions.create_and_connect_regions(self)
        locations.create_all_locations(self)

    def set_rules(self) -> None:
        rules.set_all_rules(self)

    def create_items(self) -> None:
        items.create_all_items(self)

    def create_item(self, name: str) -> items.OpenWFItem:
        return items.create_item_with_correct_classification(self, name)

    def get_filler_item_name(self) -> str:
        return items.get_random_filler_item_name(self)

    def generate_output(self, output_directory: str) -> None:
        """Writes the .apopenwf patch file that the SpaceNinjaServer uses to play this slot."""
        sns_path = configured_sns_path(self.settings.sns_path)
        base, _source = server_config.load_base_config(sns_path)
        config = server_config.build_config(base, server_config.build_overrides(self), self.player_name)

        player_names = self.multiworld.player_name
        received: dict[int, dict[str, Any]] = {}
        locations: dict[int, dict[str, Any]] = {}
        display: list[tuple[int, str, str, int]] = []
        for location in self.multiworld.get_locations(self.player):
            if location.address is None:
                continue
            item = location.item
            assert item is not None
            locations[location.address] = {
                "name": location.name,
                "trigger": game_data.LOCATION_TRIGGERS[location.name],
                "display_type": display_items.type_path(self.multiworld.seed_name, location.address),
                # Base64, so that opening the patch does not show what is where.
                "hidden": True,
                "item": {
                    "name": display_items.encode(item.name),
                    "player": display_items.encode(player_names[item.player]),
                    "game": item.game,
                    "classification": int(item.classification),
                },
            }
            display.append((location.address, item.name, player_names[item.player], int(item.classification)))
        for location in self.multiworld.get_filled_locations():
            item = location.item
            if item is not None and item.player == self.player and item.code is not None:
                received[item.code] = {"name": item.name, "grant": game_data.ITEM_GRANTS[item.name]}
        for item in self.multiworld.precollected_items[self.player]:
            if item.code is not None:
                received[item.code] = {"name": item.name, "grant": game_data.ITEM_GRANTS[item.name]}

        junctions = [
            (challenge.id, challenge.challenge, challenge.reward)
            for challenge in game_data.JUNCTION_CHALLENGES
            if challenge.id in locations
        ]

        slot = {
            "format": patch.PATCH_FORMAT_VERSION,
            "game": self.game,
            "world_version": "0.1.0",
            "seed_name": self.multiworld.seed_name,
            "player": self.player,
            "slot_name": self.player_name,
            "slot_data": self.fill_slot_data(),
        }
        files = {
            "config.json": json.dumps(config, indent=2) + "\n",
            "slot.json": json.dumps(slot, indent=1) + "\n",
            "items.json": json.dumps(received, indent=1) + "\n",
            "locations.json": json.dumps(locations, indent=1) + "\n",
            display_items.PATCH_ENTRY: display_items.encode(display_items.build(self.multiworld.seed_name, display, junctions)),
        }
        file_name = self.multiworld.get_out_file_name_base(self.player) + patch.OpenWFPatch.patch_file_ending
        out_path = Path(output_directory) / file_name
        patch.OpenWFPatch(
            path=str(out_path), player=self.player, player_name=self.player_name, files=files
        ).write()

    def fill_slot_data(self) -> Mapping[str, Any]:
        slot_data: dict[str, Any] = self.options.as_dict(*SLOT_OPTION_NAMES)
        slot_data["goal_quest_key"] = game_data.QUESTS[self.goal_quest].key
        slot_data["required_quest_keys"] = [game_data.QUESTS[q].key for q in self.goal_quest_chain]
        # With the tutorial skipped, the server gives the tutorial segments that are not items.
        slot_data["start_ship_features"] = [
            game_data.SEGMENTS[name][1]
            for name in game_data.TUTORIAL_SEGMENTS
            if self.options.skip_tutorial and name not in self.random_tutorial_segments
        ]
        slot_data["account_cheats"] = list(server_config.ACCOUNT_CHEATS)
        slot_data["server_config_overrides"] = server_config.build_overrides(self)
        slot_data["slot_name"] = self.player_name
        slot_data["data_version"] = game_data.EXPORT_VERSION
        slot_data["world_version"] = "0.1.0"
        return slot_data
