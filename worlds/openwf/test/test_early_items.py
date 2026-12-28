from BaseClasses import CollectionState
from Fill import distribute_items_restrictive

from .bases import OpenWFTestBase

SEGMENT = "Mod Segment"


class TestEarlyModSegmentOff(OpenWFTestBase):
    def test_not_requested(self) -> None:
        self.assertNotIn(SEGMENT, self.multiworld.early_items[self.player])
        self.assertNotIn(SEGMENT, self.multiworld.local_early_items[self.player])


class TestEarlyModSegmentAnywhere(OpenWFTestBase):
    # The Mod Segment is only an item when the tutorial is skipped.
    options = {"early_mod_segment": "anywhere", "skip_tutorial": True}

    def test_requested(self) -> None:
        self.assertEqual(self.multiworld.early_items[self.player][SEGMENT], 1)


class TestEarlyModSegmentLocal(OpenWFTestBase):
    # The Mod Segment is only an item when the tutorial is skipped.
    options = {"early_mod_segment": "local", "skip_tutorial": True}

    def test_placed_early(self) -> None:
        self.assertEqual(self.multiworld.local_early_items[self.player][SEGMENT], 1)
        distribute_items_restrictive(self.multiworld)
        location = self.multiworld.find_item(SEGMENT, self.player)
        self.assertEqual(location.player, self.player)
        # Early means reachable before collecting anything.
        self.assertTrue(location.can_reach(CollectionState(self.multiworld)))
