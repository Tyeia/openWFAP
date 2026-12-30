from BaseClasses import CollectionState

from . import bases
from .. import game_data


class TestQuestLocations(bases.OpenWFTestBase):
    def everything_except(self, *excluded: str) -> CollectionState:
        state = CollectionState(self.multiworld)
        for item in self.multiworld.itempool:
            if item.name not in excluded:
                state.collect(item, prevent_sweep=True)
        return state

    def test_reward_and_unlock_locations_exist(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(1)}
        for reward in game_data.QUEST_REWARDS:
            self.assertIn(reward.name, names)
        for unlock in game_data.QUEST_UNLOCKS:
            self.assertIn(unlock.name, names)

    def test_vors_prize_items_stay_vanilla(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(1)}
        self.assertFalse([name for name in names if name.startswith("Vor's Prize:")])
        self.assertIn("Quest Unlock: The Teacher", names)

    def test_broken_war_comes_from_the_second_dream(self) -> None:
        reward = next(r for r in game_data.QUEST_REWARDS if r.name == "The Second Dream: Broken War")
        self.assertEqual(reward.quest, "The Second Dream")
        self.assertEqual(reward.trigger, "completion")
        access = game_data.QUESTS["The Second Dream"].access_item
        self.assertTrue(self.everything_except().can_reach_location(reward.name, 1))
        self.assertFalse(self.everything_except(access).can_reach_location(reward.name, 1))

    def test_reward_items_are_in_the_pool(self) -> None:
        names = {item.name for item in self.multiworld.itempool}
        for reward in game_data.QUEST_REWARDS:
            if reward.item not in self.world.fixed_segments:
                self.assertIn(reward.item, names, reward.name)

    def test_unlock_needs_every_triggering_quest(self) -> None:
        unlock = next(u for u in game_data.QUEST_UNLOCKS if u.target == "The Hex")
        self.assertEqual(set(unlock.sources), {"The Lotus Eaters", "The Duviri Paradox"})
        self.assertTrue(self.everything_except().can_reach_location(unlock.name, 1))
        for source in unlock.sources:
            state = self.everything_except(game_data.QUESTS[source].access_item)
            self.assertFalse(state.can_reach_location(unlock.name, 1), source)

    def test_unlocked_quests_have_access_items_in_the_pool(self) -> None:
        names = {item.name for item in self.multiworld.itempool}
        for unlock in game_data.QUEST_UNLOCKS:
            self.assertIn(game_data.QUESTS[unlock.target].access_item, names)

    def test_completing_a_quest_unlocks_the_next_as_prerequisite(self) -> None:
        self.assertIn("Vor's Prize", game_data.QUESTS["The Teacher"].prerequisites)


class TestQuestLocationsOff(bases.OpenWFTestBase):
    options = {"quest_rewards": False, "quest_unlocks": False}

    def test_no_quest_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(1)}
        for reward in game_data.QUEST_REWARDS:
            self.assertNotIn(reward.name, names)
        for unlock in game_data.QUEST_UNLOCKS:
            self.assertNotIn(unlock.name, names)


class TestQuestAccessPool(bases.OpenWFTestBase):
    def test_every_quest_has_its_access_item_in_the_pool(self) -> None:
        pool = {item.name for item in self.multiworld.itempool}
        missing = [
            quest.access_item
            for name, quest in game_data.QUESTS.items()
            if name not in self.world.open_quests and quest.access_item not in pool
        ]
        self.assertEqual(missing, [])

    def test_every_quest_unlock_is_a_location(self) -> None:
        targets = {unlock.target for unlock in game_data.QUEST_UNLOCKS}
        self.assertEqual(set(game_data.QUESTS) - targets, {"Vor's Prize"})
