import json
import pkgutil
import unittest
from unittest import mock

from BaseClasses import CollectionState
from test.general import setup_multiworld

from . import bases
from .. import game_data
from ..world import OpenWFWorld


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

    def test_every_quest_gated_node_needs_each_of_its_quests(self) -> None:
        # Covers prerequisites too: without any one quest in the chain, the node has to stay out of logic.
        gated: dict[str, list[str]] = {}
        for node in game_data.NODES:
            for quest in node.quest_reqs:
                for needed in game_data.required_quests(quest):
                    gated.setdefault(needed, []).append(node.name)
        for quest, node_names in gated.items():
            state = self.everything_except(game_data.QUESTS[quest].access_item)
            for name in node_names:
                self.assertFalse(state.can_reach_location(name, 1), f"{name} is open without {quest}")

    def test_hand_added_node_locks_are_in_the_node_data(self) -> None:
        raw = pkgutil.get_data("worlds.openwf", "data/node_quests_manual.json")
        assert raw is not None
        nodes = {node.key: node for node in game_data.NODES}
        for key, quest_keys in json.loads(raw).items():
            if key.startswith("_"):
                continue
            names = {game_data.QUESTS[q].key for q in nodes[key].quest_reqs}
            self.assertTrue(set(quest_keys) <= names, key)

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


class TestQuestPlanets(unittest.TestCase):
    """requires_planets lists the places a quest sends you to. Anything that depends on the quest needs them too."""

    def test_planets_needed_during_a_quest_gate_what_depends_on_it(self) -> None:
        node = next(n for n in game_data.NODES if n.name == "Lua: Plato")
        quest_name = node.quest_reqs[0]
        patched = game_data.QUESTS[quest_name]._replace(requires_planets=("Venus",))
        with mock.patch.dict(game_data.QUESTS, {quest_name: patched}):
            multiworld = setup_multiworld(OpenWFWorld)
            venus_item = game_data.PLANETS["Venus"].junction_item

            def state_without(*excluded: str) -> CollectionState:
                state = CollectionState(multiworld)
                for item in multiworld.itempool:
                    if item.name not in excluded:
                        state.collect(item, prevent_sweep=True)
                return state

            self.assertTrue(state_without().can_reach_location("Lua: Plato", 1))
            # Mercury's junction starts on Venus, so its activation opens Venus too.
            without_venus = state_without(venus_item, game_data.PLANETS["Mercury"].junction_item)
            self.assertTrue(without_venus.can_reach_region("Lua", 1))
            self.assertFalse(without_venus.can_reach_location("Lua: Plato", 1))


class TestNodeItemRequirement(bases.OpenWFTestBase):
    options = {"warframe_items": False}

    def test_the_guilty_needs_uriel(self) -> None:
        location = "Dark Refractory, Deimos: The Guilty"
        self.collect_all_but(["Uriel"])
        self.assertFalse(self.can_reach_location(location))
        self.collect_by_name("Uriel")
        self.assertTrue(self.can_reach_location(location))


class TestStartingWithNodeItem(bases.OpenWFTestBase):
    options = {"starting_warframe": "uriel"}

    def test_uriel_is_not_required_again(self) -> None:
        self.collect_all_but(["Uriel"])
        self.assertTrue(self.can_reach_location("Dark Refractory, Deimos: The Guilty"))


class TestNoArchimedeas(bases.OpenWFTestBase):
    options = {"archimedea_checks": False}

    def test_no_archimedea_locations(self) -> None:
        names = {location.name for location in self.multiworld.get_locations(self.player)}
        self.assertFalse(names & {entry.name for entry in game_data.ARCHIMEDEAS})
