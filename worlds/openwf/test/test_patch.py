import json
import tempfile
import unittest
from pathlib import Path

from Fill import distribute_items_restrictive
from test.general import setup_multiworld

from .. import display_items, game_data, items, locations
from ..patch import PATCH_FORMAT_VERSION, OpenWFPatch
from ..world import OpenWFWorld


class TestSpecsCoverEverything(unittest.TestCase):
    def test_every_item_has_a_grant(self) -> None:
        missing = set(items.ITEM_NAME_TO_ID) - set(game_data.ITEM_GRANTS)
        self.assertEqual(missing, set())

    def test_every_location_has_a_trigger(self) -> None:
        missing = set(locations.LOCATION_NAME_TO_ID) - set(game_data.LOCATION_TRIGGERS)
        self.assertEqual(missing, set())

    def test_grants_and_triggers_have_known_kinds(self) -> None:
        self.assertLessEqual(
            {g["kind"] for g in game_data.ITEM_GRANTS.values()},
            {"junction", "quest_access", "item", "ship_feature", "medallion_bundle", "filler"},
        )
        self.assertLessEqual(
            {t["kind"] for t in game_data.LOCATION_TRIGGERS.values()},
            {"node", "archimedea", "quest_reward", "quest_unlock", "tutorial_gear", "junction_challenge"},
        )


class TestPatchFile(unittest.TestCase):
    def setUp(self) -> None:
        self.multiworld = setup_multiworld(
            OpenWFWorld, options={"junction_unlocks_previous": True, "skip_tutorial": True}
        )
        self.world = self.multiworld.worlds[1]
        distribute_items_restrictive(self.multiworld)
        self.multiworld.seed_name = "1234567890"
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.world.generate_output(self.folder.name)
        files = list(Path(self.folder.name).glob("*.apopenwf"))
        self.assertEqual(len(files), 1)
        self.path = files[0]
        self.patch = OpenWFPatch()
        self.patch.read(str(self.path))
        self.manifest = {"player": self.patch.player, "player_name": self.patch.player_name}

    def load(self, name: str) -> dict:
        return json.loads(self.patch.files[name])

    def test_file_name_and_manifest(self) -> None:
        self.assertTrue(self.path.name.startswith("AP_1234567890_P1_"))
        self.assertEqual(self.patch.player, 1)
        self.assertEqual(self.patch.player_name, self.multiworld.player_name[1])

    def test_contains_all_files(self) -> None:
        self.assertEqual(set(self.patch.files), {"config.json", "slot.json", "items.json", "locations.json", "metadata_patch.b64"})

    def test_config(self) -> None:
        config = self.load("config.json")
        self.assertTrue(config["skipTutorial"])
        self.assertEqual(config["archipelago"]["slotName"], self.multiworld.player_name[1])

    def test_slot(self) -> None:
        slot = self.load("slot.json")
        self.assertEqual(slot["format"], PATCH_FORMAT_VERSION)
        self.assertEqual(slot["seed_name"], "1234567890")
        self.assertEqual(slot["game"], "OpenWF")
        self.assertTrue(slot["slot_data"]["junction_unlocks_previous"])
        self.assertTrue(slot["slot_data"]["server_config_overrides"]["skipTutorial"])
        self.assertTrue(slot["slot_data"]["server_config_overrides"]["worldState"]["baroAlwaysAvailable"])
        self.assertIn("noDailyStandingLimits", slot["slot_data"]["account_cheats"])

    def test_locations(self) -> None:
        data = self.load("locations.json")
        expected = {loc.address for loc in self.multiworld.get_locations(1) if loc.address is not None}
        self.assertEqual({int(k) for k in data}, expected)
        for entry in data.values():
            self.assertIn(
                entry["trigger"]["kind"],
                {"node", "archimedea", "quest_reward", "quest_unlock", "tutorial_gear", "junction_challenge"},
            )
            self.assertEqual(set(entry["item"]), {"name", "player", "game", "classification"})
            self.assertEqual(entry["item"]["game"], "OpenWF")
        node = next(n for n in game_data.NODES if n.name == "Earth: Lith")
        self.assertEqual(data[str(node.id)]["trigger"], {"kind": "node", "node": node.key, "region": "Earth"})

    def test_display_items(self) -> None:
        text = display_items.decode(self.patch.files[display_items.PATCH_ENTRY])
        for key, entry in self.load("locations.json").items():
            self.assertTrue(entry["hidden"])
            self.assertEqual(entry["display_type"], display_items.type_path("1234567890", int(key)))
            self.assertIn(f"+{entry['display_type']}|", text)
            self.assertNotEqual(entry["item"]["name"], display_items.decode(entry["item"]["name"]))

    def test_items_cover_everything_the_slot_receives(self) -> None:
        data = self.load("items.json")
        received = {
            loc.item.code: loc.item.name
            for loc in self.multiworld.get_filled_locations()
            if loc.item.player == 1 and loc.item.code is not None
        }
        received.update({item.code: item.name for item in self.multiworld.precollected_items[1]})
        self.assertEqual({int(k): v["name"] for k, v in data.items()}, received)
        for entry in data.values():
            self.assertIn("kind", entry["grant"])

    def test_junction_and_quest_access_grants(self) -> None:
        data = self.load("items.json")
        by_name = {v["name"]: v["grant"] for v in data.values()}
        self.assertEqual(
            by_name["Mars Junction Activation"],
            {"kind": "junction", "planet": "Mars", "node": "EarthToMarsJunction"},
        )
        quest = game_data.QUESTS[self.world.goal_quest]
        self.assertEqual(by_name[quest.access_item], {"kind": "quest_access", "quest": quest.key})
