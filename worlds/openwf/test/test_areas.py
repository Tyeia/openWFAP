from BaseClasses import CollectionState

from . import bases
from .. import game_data


class TestAreas(bases.OpenWFTestBase):
    def state_with(self, *item_names: str, without: tuple[str, ...] = ()) -> CollectionState:
        state = CollectionState(self.multiworld)
        for item in self.multiworld.itempool:
            if item.name in item_names:
                state.collect(item, prevent_sweep=True)
        return state

    def everything_except(self, *excluded: str) -> CollectionState:
        state = CollectionState(self.multiworld)
        for item in self.multiworld.itempool:
            if item.name not in excluded:
                state.collect(item, prevent_sweep=True)
        return state

    def junctions(self, *planets: str) -> list[str]:
        return [game_data.PLANETS[p].junction_item for p in planets]

    def test_void_has_four_branches_with_distinct_origins(self) -> None:
        branches = {name: area for name, area in game_data.AREAS.items() if area.system == "Void"}
        self.assertEqual(len(branches), 4)
        origins = {planet for area in branches.values() for planet, _ in area.entries}
        self.assertEqual(origins, {"Phobos", "Europa", "Neptune", "Sedna"})
        for area in branches.values():
            self.assertEqual(len(area.entries), 1)

    def test_void_branch_follows_its_own_origin_planet(self) -> None:
        # Phobos is Earth -> Mars -> Phobos; Europa is Earth -> Mars -> Ceres -> Jupiter -> Europa.
        state = self.state_with(*self.junctions("Mars", "Phobos"))
        self.assertTrue(state.can_reach_region("Void (Teshub)", 1))
        self.assertFalse(state.can_reach_region("Void (Tiwaz)", 1))
        self.assertTrue(state.can_reach_location("Void: Teshub", 1))
        self.assertFalse(state.can_reach_location("Void: Tiwaz", 1))

        state = self.state_with(*self.junctions("Mars", "Ceres", "Jupiter", "Europa"))
        self.assertTrue(state.can_reach_region("Void (Tiwaz)", 1))
        self.assertFalse(state.can_reach_region("Void (Teshub)", 1))

    def test_every_void_branch_reachable_with_everything(self) -> None:
        state = self.multiworld.get_all_state(False)
        for name, area in game_data.AREAS.items():
            if area.system == "Void":
                self.assertTrue(state.can_reach_region(name, 1), name)

    def test_lua_needs_earth_and_its_quest(self) -> None:
        state = self.everything_except(game_data.QUESTS["The War Within"].access_item)
        self.assertTrue(state.can_reach_region("Lua", 1))
        self.assertTrue(state.can_reach_location("Lua: Plato", 1))  # Plato needs the Lua quest, not The War Within
        self.assertFalse(state.can_reach_location("Lua: Apollo", 1))  # Apollo also needs The War Within

    def test_quest_gated_node_needs_access_item(self) -> None:
        node = next(n for n in game_data.NODES if n.name == "Lua: Plato")
        self.assertTrue(node.quest_reqs)
        state = self.everything_except(*(game_data.QUESTS[q].access_item for q in node.quest_reqs))
        self.assertTrue(state.can_reach_region("Lua", 1))
        self.assertFalse(state.can_reach_location("Lua: Plato", 1))

    def test_quest_only_areas_hang_off_the_start(self) -> None:
        for name, area in game_data.AREAS.items():
            if not area.entries:
                self.assertTrue(self.multiworld.state.can_reach_region(name, 1), name)
                for node in game_data.NODES_BY_REGION[name]:
                    self.assertTrue(node.quest_reqs, f"{node.name} would be open from the start")

    def test_gating_quest_items_are_in_the_pool(self) -> None:
        names = {item.name for item in self.multiworld.itempool}
        for node in game_data.NODES:
            for quest in node.quest_reqs:
                self.assertIn(game_data.QUESTS[quest].access_item, names)
