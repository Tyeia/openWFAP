import unittest
from unittest import mock

from BaseClasses import CollectionState

from . import bases
from .. import game_data, options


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


class TestDefaultStartingGear(bases.OpenWFTestBase):
    def test_default_is_the_tutorial_gear(self) -> None:
        self.assertEqual(self.world.starting_items, ["Excalibur", "Braton", "Lato", "Skana"])
        self.assertEqual(self.multiworld.precollected_items[1], [])  # the server would deliver these a second time

    def test_starting_gear_is_not_also_in_the_pool(self) -> None:
        in_pool = {item.name for item in self.multiworld.itempool}
        self.assertFalse(in_pool & set(self.world.starting_items))


class TestChosenStartingGear(bases.OpenWFTestBase):
    options = {
        "starting_warframe": "mirage_prime",
        "starting_primary": "soma",
        "starting_secondary": "kunai",
        "starting_melee": "galatine",
    }

    def test_exactly_what_was_chosen(self) -> None:
        self.assertEqual(self.world.starting_items, ["Mirage Prime", "Soma", "Kunai", "Galatine"])
        self.assertEqual(self.multiworld.precollected_items[1], [])  # the server would deliver these a second time


class TestAnyStartingGear(bases.OpenWFTestBase):
    options = {
        "starting_warframe": "any",
        "starting_primary": "any",
        "starting_secondary": "any",
        "starting_melee": "any",
    }

    def test_one_of_each_kind_from_the_right_list(self) -> None:
        frame, primary, secondary, melee = self.world.starting_items
        self.assertIn(frame, game_data.starting_candidates("warframe"))
        self.assertIn(primary, game_data.starting_candidates("primary"))
        self.assertIn(secondary, game_data.starting_candidates("secondary"))
        self.assertIn(melee, game_data.starting_candidates("melee"))


class TestNoStartingGear(bases.OpenWFTestBase):
    options = {
        "starting_warframe": "none",
        "starting_primary": "none",
        "starting_secondary": "none",
        "starting_melee": "none",
    }

    def test_nothing_is_given(self) -> None:
        self.assertEqual(self.world.starting_items, [])
        self.assertEqual(len(self.multiworld.precollected_items[1]), 0)


class TestSomeStartingGear(bases.OpenWFTestBase):
    options = {"starting_warframe": "volt", "starting_primary": "none", "starting_melee": "none"}

    def test_only_the_named_slots(self) -> None:
        self.assertEqual(self.world.starting_items, ["Volt", "Lato"])


class TestStartingGearChoices(unittest.TestCase):
    def test_every_choice_is_an_item_of_the_right_kind(self) -> None:
        for slot, option in (
            ("warframe", options.StartingWarframe),
            ("primary", options.StartingPrimary),
            ("secondary", options.StartingSecondary),
            ("melee", options.StartingMelee),
        ):
            candidates = game_data.starting_candidates(slot)
            self.assertEqual(sorted(options.STARTING_CHOICES[slot].values()), sorted(candidates))
            self.assertEqual(len(option.options), len(candidates) + 3)  # plus default, any and none
            for value, name in options.STARTING_CHOICES[slot].items():
                self.assertEqual(option.from_text(option.name_lookup[value]).value, value)
                self.assertIn(name, candidates)

    def test_the_defaults_can_be_chosen(self) -> None:
        for slot, name in game_data.STARTING_DEFAULTS.items():
            self.assertIn(name, game_data.starting_candidates(slot))

    def test_entrati_mechs_are_not_starting_warframe_choices(self) -> None:
        candidates = game_data.starting_candidates("warframe")
        for frame in game_data.FRAMES:
            if "EntratiMech" in frame.key:
                self.assertNotIn(frame.name, candidates)
        self.assertIn(game_data.STARTING_DEFAULTS["warframe"], candidates)

    def test_a_weapon_is_only_offered_for_its_own_slot(self) -> None:
        self.assertIn("Galatine", game_data.starting_candidates("melee"))
        self.assertNotIn("Galatine", game_data.starting_candidates("primary"))
        self.assertIn("Kunai", game_data.starting_candidates("secondary"))
        self.assertNotIn("Kunai", game_data.starting_candidates("melee"))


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


TUTORIAL_ACCESS = {"Vor's Prize Quest Access", "The Teacher Quest Access"}
RANDOMIZED = {"Comms Segment", "Foundry Segment", "Galleon Nav Coordinates", "Mod Segment"}


class TestSkippedTutorial(bases.OpenWFTestBase):
    options = {"skip_tutorial": True}

    def test_teacher_items_are_in_the_pool_once(self) -> None:
        names = [item.name for item in self.multiworld.itempool]
        for name in (game_data.TEACHER_WEAPON, *game_data.TEACHER_MODS):
            self.assertEqual(names.count(name), 1, name)

    def test_segments(self) -> None:
        in_pool = {item.name for item in self.multiworld.itempool}
        self.assertLessEqual(RANDOMIZED, in_pool)
        self.assertNotIn("Arsenal Segment", in_pool)
        self.assertEqual(
            self.world.fill_slot_data()["start_ship_features"], [game_data.SEGMENTS["Arsenal Segment"][1]]
        )

    def test_no_tutorial_quest_access(self) -> None:
        self.assertFalse(TUTORIAL_ACCESS & {item.name for item in self.multiworld.itempool})

    def test_mercury_needs_its_segment(self) -> None:
        state = self.multiworld.get_all_state(False)
        self.assertTrue(state.can_reach_region("Mercury", 1))
        state.remove(self.get_item_by_name("Galleon Nav Coordinates"))
        self.assertFalse(state.can_reach_region("Mercury", 1))


class TestSkippedTutorialWithoutSegments(bases.OpenWFTestBase):
    options = {"skip_tutorial": True, "orbiter_segments": False}

    def test_all_are_given_at_the_start(self) -> None:
        self.assertFalse(RANDOMIZED & {item.name for item in self.multiworld.itempool})
        self.assertEqual(len(self.world.fill_slot_data()["start_ship_features"]), 5)


class TestPlayedTutorial(bases.OpenWFTestBase):
    options = {"skip_tutorial": False}

    def test_the_quests_give_the_segments(self) -> None:
        in_pool = {item.name for item in self.multiworld.itempool}
        self.assertFalse(in_pool & set(game_data.TUTORIAL_SEGMENTS))
        self.assertEqual(self.world.fill_slot_data()["start_ship_features"], [])
        self.assertNotIn("Vor's Prize Quest Access", in_pool)
        self.assertIn("The Teacher Quest Access", in_pool)
        self.assertFalse(in_pool & {game_data.TEACHER_WEAPON, *game_data.TEACHER_MODS})
