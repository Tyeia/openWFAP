from BaseClasses import CollectionState

from . import bases
from .. import game_data


class TestDefaultOptions(bases.OpenWFTestBase):
    def test_pool_matches_locations(self) -> None:
        # Nodes, Archimedeas, quest rewards, quest unlocks, junction challenges and tutorial pickups (the locked goal event is not counted).
        expected = (
            len(game_data.NODES)
            + len(game_data.ARCHIMEDEAS)
            + len(game_data.QUEST_REWARDS)
            + len(game_data.QUEST_UNLOCKS)
            + len(game_data.TUTORIAL)
            + len(game_data.JUNCTION_CHALLENGES)
        )
        self.assertEqual(len(self.multiworld.get_unfilled_locations(1)), expected)

    def test_start_planet_needs_no_items(self) -> None:
        self.assertTrue(self.multiworld.state.can_reach_region("Earth", 1))
        self.assertFalse(self.multiworld.state.can_reach_region("Venus", 1))

    def test_junction_gates_chain(self) -> None:
        # Venus is touched by its own junction and by Mercury's, so both activations have to go for it to close.
        state = self.multiworld.get_all_state(False)
        self.assertTrue(state.can_reach_region("Sedna", 1))
        state.remove(self.get_item_by_name("Venus Junction Activation"))
        self.assertTrue(state.can_reach_region("Venus", 1))
        state.remove(self.get_item_by_name("Mercury Junction Activation"))
        self.assertFalse(state.can_reach_region("Venus", 1))
        self.assertFalse(state.can_reach_region("Mercury", 1))
        self.assertTrue(state.can_reach_region("Mars", 1))

    def test_goal_needs_quest_access(self) -> None:
        access_item = game_data.QUESTS[self.world.goal_quest].access_item
        self.assertIn(access_item, {item.name for item in self.multiworld.itempool})
        with_access = CollectionState(self.multiworld)
        without_access = CollectionState(self.multiworld)
        for item in self.multiworld.itempool:
            with_access.collect(item, prevent_sweep=True)
            if item.name != access_item:
                without_access.collect(item, prevent_sweep=True)
        with_access.sweep_for_advancements()
        without_access.sweep_for_advancements()
        self.assertTrue(self.multiworld.can_beat_game(with_access))
        self.assertFalse(self.multiworld.can_beat_game(without_access))

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual(slot_data["goal_quest_key"], game_data.QUESTS[self.world.goal_quest].key)
        for name in ("goal", "goal_quest", "junction_unlocks_previous", "death_link"):
            self.assertIn(name, slot_data)
