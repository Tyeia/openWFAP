import unittest

from .. import game_data, items, locations
from ..world import OpenWFWorld


class TestStaticData(unittest.TestCase):
    def test_ids_unique(self) -> None:
        self.assertEqual(len(items.ITEM_NAME_TO_ID), len(set(items.ITEM_NAME_TO_ID.values())))
        self.assertEqual(len(locations.LOCATION_NAME_TO_ID), len(set(locations.LOCATION_NAME_TO_ID.values())))

    def test_start_planet_is_the_only_unhosted_planet(self) -> None:
        unhosted = [p.name for p in game_data.PLANETS.values() if p.host is None]
        self.assertEqual(unhosted, [game_data.START_PLANET])

    def test_every_planet_has_nodes(self) -> None:
        for planet, nodes in game_data.NODES_BY_REGION.items():
            self.assertTrue(nodes, f"{planet} has no nodes")

    def test_quest_prerequisites_resolve(self) -> None:
        for name in game_data.QUESTS:
            game_data.required_quests(name)

    def test_world_registers_all_names(self) -> None:
        self.assertEqual(OpenWFWorld.item_name_to_id, items.ITEM_NAME_TO_ID)
        self.assertEqual(OpenWFWorld.location_name_to_id, locations.LOCATION_NAME_TO_ID)

    def test_quest_planets_are_real_regions(self) -> None:
        for quest in game_data.QUESTS.values():
            for region in quest.requires_planets:
                self.assertIn(region, game_data.REGION_NAMES, f"{quest.name}: unknown region '{region}'")


class TestNodeCoverage(unittest.TestCase):
    def test_dark_sectors_and_brutus_are_locations(self) -> None:
        keys = {node.key for node in game_data.NODES}
        self.assertLessEqual({f"ClanNode{i}" for i in range(26)}, keys)
        self.assertIn("SolNode723", keys)

    def test_dark_refractory_needs_the_old_peace(self) -> None:
        nodes = {node.key: node for node in game_data.NODES}
        for key in ("SolNode254", "SolNode255", "SolNode256", "SolNode257"):
            self.assertIn("The Old Peace", nodes[key].quest_reqs)
        self.assertEqual(nodes["SolNode257"].requires_items, ("Uriel",))

    def test_extra_activities(self) -> None:
        keys = {node.key for node in game_data.NODES}
        self.assertLessEqual({f"SolNode{i}" for i in (720, 761, 762, 763, 801, 802)}, keys)
        self.assertEqual(len(game_data.ARCHIMEDEAS), 4)
