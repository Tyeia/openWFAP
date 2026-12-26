import json
import tempfile
import unittest
from pathlib import Path

from test.general import setup_multiworld

from . import bases
from .. import game_data, server_config
from ..world import OpenWFWorld


class TestBaseConfig(unittest.TestCase):
    def test_bundled_base_is_used_without_a_path(self) -> None:
        base, source = server_config.load_base_config(None)
        self.assertEqual(source, "bundled")
        self.assertIn("webui", base)

    def test_sns_folder_is_preferred(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "config-vanilla.json").write_text(json.dumps({"marker": 1, "webui": {"enabled": True}}))
            base, source = server_config.load_base_config(folder)
            self.assertEqual(base["marker"], 1)
            self.assertTrue(source.endswith("config-vanilla.json"))

    def test_missing_file_falls_back_to_bundled(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base, source = server_config.load_base_config(folder)
            self.assertEqual(source, "bundled")

    def test_deep_merge_keeps_unrelated_keys(self) -> None:
        merged = server_config.deep_merge({"a": {"b": 1, "c": 2}, "d": 3}, {"a": {"b": 9}})
        self.assertEqual(merged, {"a": {"b": 9, "c": 2}, "d": 3})

    def test_set_dotted_creates_nesting(self) -> None:
        target: dict = {}
        server_config.set_dotted(target, "worldState.creditBoostMultiplier", 2)
        self.assertEqual(target, {"worldState": {"creditBoostMultiplier": 2}})


class TestDefaultServerConfig(bases.OpenWFTestBase):
    def test_default_overrides_are_the_fixed_settings(self) -> None:
        overrides = server_config.build_overrides(self.world)
        self.assertTrue(overrides["fullyStockedVendors"])
        self.assertTrue(overrides["worldState"]["baroAlwaysAvailable"])
        self.assertTrue(overrides["worldState"]["baroFullyStocked"])
        self.assertEqual(
            overrides["inventoryDefaults"],
            {
                "Suits": [{"ItemType": game_data.ITEM_GRANTS["Excalibur"]["type"]}],
                "LongGuns": [{"ItemType": game_data.ITEM_GRANTS["Braton"]["type"]}],
                "Pistols": [{"ItemType": game_data.ITEM_GRANTS["Lato"]["type"]}],
                "Melee": [{"ItemType": game_data.ITEM_GRANTS["Skana"]["type"]}],
            },
        )
        self.assertNotIn("skipTutorial", overrides)

    def test_config_adds_the_archipelago_block(self) -> None:
        base, _ = server_config.load_base_config(None)
        config = server_config.build_config(base, {}, "Player1")
        self.assertEqual(config["archipelago"]["slotName"], "Player1")
        self.assertEqual(config["httpPort"], base["httpPort"])  # untouched



class TestServerSettingsFromYaml(bases.OpenWFTestBase):
    options = {
        "skip_tutorial": True,
        "disable_webui": True,
        "prohibit_teleport": True,
        "credit_boost": 3,
        "server_config_overrides": {"worldState.baroAlwaysAvailable": True, "tunables.motd": "Hi"},
    }

    def test_overrides(self) -> None:
        overrides = server_config.build_overrides(self.world)
        self.assertEqual(
            overrides,
            {
                "fullyStockedVendors": True,
                "inventoryDefaults": {
                    "Suits": [{"ItemType": game_data.ITEM_GRANTS["Excalibur"]["type"]}],
                    "LongGuns": [{"ItemType": game_data.ITEM_GRANTS["Braton"]["type"]}],
                    "Pistols": [{"ItemType": game_data.ITEM_GRANTS["Lato"]["type"]}],
                    "Melee": [{"ItemType": game_data.ITEM_GRANTS["Skana"]["type"]}],
                },
                "skipTutorial": True,
                "webui": {"enabled": False},
                "tunables": {"prohibitTeleport": True, "motd": "Hi"},
                "worldState": {
                    "resourceBoostAffectsAllPickups": False,
                    "baroAlwaysAvailable": True,
                    "baroFullyStocked": True,
                    "creditBoostMultiplier": 3,
                },
            },
        )

    def test_overrides_are_applied_over_the_base(self) -> None:
        base, _ = server_config.load_base_config(None)
        config = server_config.build_config(base, server_config.build_overrides(self.world), "P")
        self.assertEqual(config["inventoryDefaults"]["Suits"], [{"ItemType": game_data.ITEM_GRANTS["Excalibur"]["type"]}])
        self.assertTrue(config["skipTutorial"])
        self.assertFalse(config["webui"]["enabled"])
        self.assertTrue(config["tunables"]["prohibitTeleport"])
        self.assertFalse(config["tunables"]["prohibitFreecam"])  # left alone
        self.assertEqual(config["worldState"]["creditBoostMultiplier"], 3)
        self.assertEqual(config["worldState"]["affinityBoostMultiplier"], base["worldState"]["affinityBoostMultiplier"])

    def test_slot_data_carries_only_the_changes(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual(slot_data["server_config_overrides"], server_config.build_overrides(self.world))
        self.assertEqual(slot_data["slot_name"], self.multiworld.player_name[1])
        self.assertEqual(slot_data["account_cheats"], list(server_config.ACCOUNT_CHEATS))


class TestStartingInventoryDefaults(bases.OpenWFTestBase):
    options = {
        "starting_warframe": "volt",
        "starting_primary": "none",
        "starting_secondary": "kunai",
        "starting_melee": "none",
    }

    def test_selected_starting_gear_is_put_in_the_matching_inventory_bins(self) -> None:
        self.assertEqual(
            server_config.starting_inventory_defaults(self.world.starting_items),
            {
                "Suits": [{"ItemType": game_data.ITEM_GRANTS["Volt"]["type"]}],
                "LongGuns": [],
                "Pistols": [{"ItemType": game_data.ITEM_GRANTS["Kunai"]["type"]}],
                "Melee": [],
            },
        )
