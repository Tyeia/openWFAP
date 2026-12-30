from BaseClasses import CollectionState

from . import bases
from .. import game_data

RAILJACK = [node for node in game_data.NODES if node.mission_type == "MT_RAILJACK"]


class TestRailjack(bases.OpenWFTestBase):
    def state_without(self, *excluded: str) -> CollectionState:
        state = CollectionState(self.multiworld)
        for item in self.multiworld.itempool:
            if item.name not in excluded:
                state.collect(item, prevent_sweep=True)
        return state

    def test_railjack_nodes_are_locations(self) -> None:
        keys = {node.key for node in RAILJACK}
        self.assertIn("CrewBattleNode502", keys)
        self.assertIn("CrewBattleNode561", keys)
        self.assertFalse(keys & {"CrewBattleNode556", "CrewBattleNode557", "CrewBattleNode558", "CrewBattleNode559"})
        names = {location.name for location in self.multiworld.get_locations(self.player)}
        self.assertLessEqual({node.name for node in RAILJACK}, names)

    def test_everything_reaches_every_railjack_node(self) -> None:
        state = self.state_without()
        for node in RAILJACK:
            self.assertTrue(state.can_reach_location(node.name, self.player), node.name)

    def test_own_railjack_is_needed_outside_uranus(self) -> None:
        state = self.state_without(game_data.RAILJACK_ITEM)
        for node in RAILJACK:
            self.assertEqual(state.can_reach_location(node.name, self.player), node.region == "Uranus Proxima", node.name)

    def test_proxima_needs_its_planet(self) -> None:
        # Pluto is the end of the junction chain before Sedna and Eris; without any Pluto-opening activation the
        # Pluto Proxima and the Veil Proxima behind it are out of reach.
        excluded = [p.junction_item for p in game_data.PLANETS.values() if p.name == "Pluto" or p.host == "Pluto"]
        state = self.state_without(*excluded)
        for node in RAILJACK:
            if node.region in ("Pluto Proxima", "Veil Proxima"):
                self.assertFalse(state.can_reach_location(node.name, self.player), node.name)


class TestRailjackOff(bases.OpenWFTestBase):
    options = {"railjack_checks": False}

    def test_no_railjack_locations(self) -> None:
        names = {location.name for location in self.multiworld.get_locations(self.player)}
        self.assertFalse(names & {node.name for node in RAILJACK})
