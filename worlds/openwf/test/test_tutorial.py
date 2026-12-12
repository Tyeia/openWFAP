import unittest
from unittest import mock

from BaseClasses import CollectionState

from . import bases
from .. import game_data


class TestTutorialChecks(bases.OpenWFTestBase):
    def test_three_weapon_pickups(self) -> None:
        self.assertEqual([t.slot for t in game_data.TUTORIAL], ["LongGuns", "Pistols", "Melee"])
        names = {loc.name for loc in self.multiworld.get_locations(1)}
        for pickup in game_data.TUTORIAL:
            self.assertIn(pickup.name, names)

    def test_reachable_from_the_start_without_items(self) -> None:
        state = CollectionState(self.multiworld)
        for pickup in game_data.TUTORIAL:
            self.assertTrue(state.can_reach_location(pickup.name, 1))

    def test_trigger_names_the_slot(self) -> None:
        trigger = game_data.LOCATION_TRIGGERS["Awakening: Melee Weapon"]
        self.assertEqual(trigger, {"kind": "tutorial_gear", "slot": "Melee"})


class TestTutorialChecksOff(bases.OpenWFTestBase):
    options = {"tutorial_checks": False}

    def test_no_tutorial_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(1)}
        for pickup in game_data.TUTORIAL:
            self.assertNotIn(pickup.name, names)


class TestStartingLoadout(bases.OpenWFTestBase):
    def test_default_is_excalibur_and_the_tutorial_weapons(self) -> None:
        self.assertEqual(self.world.starting_items, ["Excalibur", "Braton", "Lato", "Skana"])
        precollected = {item.name for item in self.multiworld.precollected_items[1]}
        self.assertEqual(precollected, set(self.world.starting_items))

    def test_starting_gear_is_not_also_in_the_pool(self) -> None:
        in_pool = {item.name for item in self.multiworld.itempool}
        self.assertFalse(in_pool & set(self.world.starting_items))


class TestOtherStartingFrames(bases.OpenWFTestBase):
    options = {"starting_loadout": "volt"}

    def test_volt(self) -> None:
        self.assertEqual(self.world.starting_items[0], "Volt")


class TestNoStartingLoadout(bases.OpenWFTestBase):
    options = {"starting_loadout": "none"}

    def test_nothing_is_given(self) -> None:
        self.assertEqual(self.world.starting_items, [])
        self.assertEqual(len(self.multiworld.precollected_items[1]), 0)


class TestQuestDataValidation(unittest.TestCase):
    def test_awakening_is_not_a_quest(self) -> None:
        self.assertNotIn("Awakening", game_data.QUESTS)
        for quest in game_data.QUESTS.values():
            self.assertNotIn("Awakening", quest.prerequisites)

    def test_every_mistake_is_reported_at_once(self) -> None:
        broken = {
            **game_data.QUESTS,
            "Vor's Prize": game_data.QUESTS["Vor's Prize"]._replace(
                prerequisites=("Nonexistent Quest",), requires_planets=("Atlantis",), requires_segments=("Nope",)
            ),
        }
        with mock.patch.object(game_data, "QUESTS", broken):
            with self.assertRaises(ValueError) as raised:
                game_data._validate()
        message = str(raised.exception)
        for fragment in ("Nonexistent Quest", "Atlantis", "Nope"):
            self.assertIn(fragment, message)
