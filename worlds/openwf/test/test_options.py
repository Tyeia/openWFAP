import unittest

from BaseClasses import CollectionState
from Options import OptionError
from test.general import setup_multiworld

from . import bases
from .. import game_data, items
from ..world import OpenWFWorld


class TestImpliedJunctions(bases.OpenWFTestBase):
    options = {"junction_unlocks_previous": True}

    def test_later_activation_unlocks_earlier_planets(self) -> None:
        state = self.multiworld.state
        self.assertFalse(state.can_reach_region("Mars", 1))
        state.collect(self.get_item_by_name("Neptune Junction Activation"), prevent_sweep=True)
        # Neptune sits behind Uranus <- Saturn <- Jupiter <- Ceres <- Mars, so all of those unlock with it.
        for planet in ("Mars", "Ceres", "Jupiter", "Saturn", "Uranus", "Neptune"):
            self.assertTrue(state.can_reach_region(planet, 1), planet)
        self.assertFalse(state.can_reach_region("Pluto", 1))
        self.assertFalse(state.can_reach_region("Venus", 1))
        self.assertFalse(state.can_reach_region("Europa", 1))  # a sibling branch, not on the way to Neptune


class TestJunctionOpensBothSides(bases.OpenWFTestBase):
    def test_activation_opens_both_planets_of_its_junction(self) -> None:
        state = self.multiworld.state
        state.collect(self.get_item_by_name("Jupiter Junction Activation"), prevent_sweep=True)
        for planet in ("Ceres", "Jupiter"):
            self.assertTrue(state.can_reach_region(planet, 1), planet)
        for planet in ("Mars", "Saturn", "Europa"):
            self.assertFalse(state.can_reach_region(planet, 1), planet)


class TestComponentBlueprints(bases.OpenWFTestBase):
    options = {"component_blueprints": True}

    def test_blueprints_come_with_gear(self) -> None:
        names = {item.name for item in self.multiworld.itempool}
        for gear in game_data.FRAMES + game_data.WEAPONS:
            if gear.name in names:
                self.assertIn(gear.blueprint[0], names)
                for part_name, _ in gear.parts:
                    self.assertIn(part_name, names)


class TestFramesOnly(bases.OpenWFTestBase):
    options = {"weapon_items": False, "filler_percentage": 0}

    def test_no_weapons_in_pool(self) -> None:
        # Weapons that quests give (Broken War, ...) are the exception: they replace the vanilla reward.
        weapons = {w.name for w in game_data.WEAPONS} - {r.item for r in game_data.QUEST_REWARDS}
        self.assertFalse(any(item.name in weapons for item in self.multiworld.itempool))


class TestWeaponsOnly(bases.OpenWFTestBase):
    options = {"warframe_items": False}

    def test_no_frames_in_pool(self) -> None:
        frames = {f.name for f in game_data.FRAMES} - {r.item for r in game_data.QUEST_REWARDS}
        self.assertFalse(any(item.name in frames for item in self.multiworld.itempool))


class TestFillerOnly(bases.OpenWFTestBase):
    options = {
        "warframe_items": False,
        "weapon_items": False,
        "orbiter_segments": False,
        "quest_rewards": False,
        "quest_unlocks": False,
        "endo_bundle_filler": False,
        "forma_and_potato_filler": False, "syndicate_medallion_filler": False,
    }

    def test_only_resource_filler(self) -> None:
        allowed = {game_data.FILLER["resource_small"][0], game_data.FILLER["resource_large"][0]}
        required = set(items.required_item_names(self.world))
        for item in self.multiworld.itempool:
            if item.name not in required:
                self.assertIn(item.name, allowed)


class TestMedallionFillerOnly(bases.OpenWFTestBase):
    options = {
        "warframe_items": False,
        "weapon_items": False,
        "orbiter_segments": False,
        "quest_rewards": False,
        "quest_unlocks": False,
        "resource_bundle_filler": False,
        "endo_bundle_filler": False,
        "forma_and_potato_filler": False,
        "filler_percentage": 100,
    }

    def test_medallion_bundles_fill_the_pool(self) -> None:
        bundles = set(game_data.MEDALLION_BUNDLES)
        self.assertTrue(bundles)
        names = [item.name for item in self.multiworld.itempool]
        self.assertTrue(bundles & set(names))
        required = set(items.required_item_names(self.world))
        for name in names:
            self.assertTrue(name in bundles or name in required, name)


class TestMedallionsOffByDefaultMix(bases.OpenWFTestBase):
    """With every filler kind on, all three kinds appear in a default-sized pool."""

    options = {
        "warframe_items": False,
        "weapon_items": False,
        "orbiter_segments": False,
        "quest_rewards": False,
        "quest_unlocks": False,
        "filler_percentage": 100,
    }

    def test_all_kinds_present(self) -> None:
        names = {item.name for item in self.multiworld.itempool}
        self.assertTrue(names & set(game_data.MEDALLION_BUNDLES))
        self.assertIn(game_data.FILLER["resource_small"][0], names)
        self.assertIn(game_data.FILLER["endo_small"][0], names)


class TestOrbiterSegments(bases.OpenWFTestBase):
    def test_every_segment_is_in_the_pool(self) -> None:
        names = {item.name for item in self.multiworld.itempool}
        self.assertTrue(game_data.SEGMENTS)
        self.assertEqual(set(game_data.SEGMENTS) - names, set(self.world.fixed_segments))


class TestOrbiterSegmentsOff(bases.OpenWFTestBase):
    options = {"orbiter_segments": False}

    def test_no_segments_unless_a_quest_needs_them(self) -> None:
        # Segments that quests give are the exception: they replace the vanilla reward.
        needed = {s for q in self.world.gating_quests for s in game_data.QUESTS[q].requires_segments}
        needed |= {r.item for r in game_data.QUEST_REWARDS if r.item in game_data.SEGMENTS}
        needed -= self.world.fixed_segments
        in_pool = {item.name for item in self.multiworld.itempool} & set(game_data.SEGMENTS)
        self.assertEqual(in_pool, needed)


class TestQuestNeedingASegment(bases.OpenWFTestBase):
    """Apostasy Prologue needs the Personal Quarters Segment. It is in the pool and required even with segments off."""

    options = {"goal_quest": sorted(game_data.QUESTS).index("Apostasy Prologue"), "orbiter_segments": False}

    def test_segment_is_required_for_the_goal(self) -> None:
        self.assertEqual(game_data.QUESTS["Apostasy Prologue"].requires_segments, ("Personal Quarters Segment", "Comms Segment"))
        names = {item.name for item in self.multiworld.itempool}
        self.assertIn("Personal Quarters Segment", names)
        state = CollectionState(self.multiworld)
        for item in self.multiworld.itempool:
            if item.name != "Personal Quarters Segment":
                state.collect(item, prevent_sweep=True)
        state.sweep_for_advancements()
        self.assertFalse(self.multiworld.can_beat_game(state))
        state.collect(self.get_item_by_name("Personal Quarters Segment"))
        state.sweep_for_advancements()
        self.assertTrue(self.multiworld.can_beat_game(state))

    def test_segment_is_progression(self) -> None:
        self.assertTrue(self.get_item_by_name("Personal Quarters Segment").advancement)


class TestEveryQuestAsGoal(unittest.TestCase):
    """Generating with each quest as the goal catches broken quest data."""

    def test_all_goal_quests_generate_and_are_beatable(self) -> None:
        names = sorted(game_data.QUESTS)
        for index, name in enumerate(names):
            with self.subTest(quest=name):
                multiworld = setup_multiworld(OpenWFWorld, options={"goal_quest": index})
                self.assertEqual(multiworld.worlds[1].goal_quest, name)
                self.assertTrue(multiworld.can_beat_game(multiworld.get_all_state(False)))


class TestNoFillerAllowed(bases.OpenWFTestBase):
    options = {"resource_bundle_filler": False, "endo_bundle_filler": False, "forma_and_potato_filler": False, "syndicate_medallion_filler": False}
    auto_construct = False

    def test_requires_a_filler_type(self) -> None:
        with self.assertRaises(OptionError):
            self.world_setup()
