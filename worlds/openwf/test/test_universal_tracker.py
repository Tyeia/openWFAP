from test.general import gen_steps, setup_multiworld
from worlds.AutoWorld import call_all

from . import bases
from .. import game_data
from ..world import OpenWFWorld, SLOT_OPTION_NAMES


class TestUniversalTrackerHooks(bases.OpenWFTestBase):
    options = {"goal_quest": 3, "junction_unlocks_previous": True, "component_blueprints": True}

    def test_flag_is_set(self) -> None:
        self.assertTrue(OpenWFWorld.ut_can_gen_without_yaml)

    def test_interpret_slot_data_is_static_and_passes_data_through(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual(OpenWFWorld.interpret_slot_data(slot_data), slot_data)
        self.assertEqual(self.world.interpret_slot_data(slot_data), slot_data)

    def test_slot_data_restores_options(self) -> None:
        slot_data = dict(self.world.fill_slot_data())
        # Reset to different values, then restore from slot data the way generate_early does for Universal Tracker.
        self.world.options.goal_quest.value = 0
        self.world.options.junction_unlocks_previous.value = 0
        self.world.options.component_blueprints.value = 0
        self.world.apply_slot_data(slot_data)
        for name in SLOT_OPTION_NAMES:
            self.assertEqual(getattr(self.world.options, name).value, slot_data[name], name)

    def test_regeneration_gives_identical_locations(self) -> None:
        slot_data = dict(self.world.fill_slot_data())
        self.assertEqual(slot_data["goal_quest_key"], game_data.QUESTS[self.world.goal_quest].key)
        location_names = {loc.name for loc in self.multiworld.get_locations(1)}
        # Universal Tracker only needs the location set and rules to match, not the shuffled item pool.
        self.assertEqual(location_names, set(OpenWFWorld.location_name_to_id) | {f"Complete {self.world.goal_quest}"})


class TestUniversalTrackerRegeneration(bases.OpenWFTestBase):
    auto_construct = False

    def test_regeneration_from_slot_data_alone(self) -> None:
        # The "real" game: non-default options.
        real = setup_multiworld(
            OpenWFWorld, options={"goal_quest": 5, "junction_unlocks_previous": True, "component_blueprints": True}
        )
        slot_data = real.worlds[1].interpret_slot_data(real.worlds[1].fill_slot_data())

        # What Universal Tracker does: default options, but with the slot data attached before generation.
        regenerated = setup_multiworld(OpenWFWorld, steps=())
        regenerated.re_gen_passthrough = {OpenWFWorld.game: slot_data}
        for step in gen_steps:
            call_all(regenerated, step)

        original, copy = real.worlds[1], regenerated.worlds[1]
        self.assertEqual(copy.goal_quest, original.goal_quest)
        self.assertTrue(copy.options.junction_unlocks_previous)
        self.assertTrue(copy.options.component_blueprints)
        self.assertEqual({loc.name for loc in real.get_locations(1)}, {loc.name for loc in regenerated.get_locations(1)})
        # Same logic: a state holding only the neptune activation reaches the same regions in both.
        for multiworld in (real, regenerated):
            state = multiworld.state
            state.collect(next(i for i in multiworld.itempool if i.name == "Neptune Junction Activation"), True)
            self.assertTrue(state.can_reach_region("Mars", 1))
