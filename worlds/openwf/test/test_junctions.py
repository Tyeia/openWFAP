import re

from . import bases
from .. import display_items, game_data


class TestJunctionChallenges(bases.OpenWFTestBase):
    def test_every_challenge_is_a_location_without_progression(self) -> None:
        for challenge in game_data.JUNCTION_CHALLENGES:
            location = self.multiworld.get_location(challenge.name, 1)
            self.assertFalse(location.item_rule(self.world.create_item("Mars Junction Activation")), challenge.name)

    def test_reward_swap_only_touches_its_own_challenge(self) -> None:
        rewards = [(c.id, c.challenge, c.reward) for c in game_data.JUNCTION_CHALLENGES]
        text = display_items.build("seed", [], rewards)
        manifest = "".join(f"{{Challenge={c.challenge},StoreItem={c.reward},}}" for c in game_data.JUNCTION_CHALLENGES)
        for line in text.splitlines():
            if line.startswith("s|"):
                _, pattern, replacement = line.split("|")
                manifest, count = re.subn(pattern, replacement.replace("$1", r"\g<1>"), manifest)
                self.assertEqual(count, 1, pattern)
        for challenge in game_data.JUNCTION_CHALLENGES:
            record = f"Challenge={challenge.challenge},StoreItem=/Lotus/StoreItems/Types/Items/MiscItems/"
            self.assertIn(record + display_items.type_name("seed", challenge.id) + ",", manifest)


class TestJunctionChallengesOff(bases.OpenWFTestBase):
    options = {"junction_challenges": False}

    def test_no_challenge_locations(self) -> None:
        names = {location.name for location in self.multiworld.get_locations(1)}
        self.assertFalse(names & {c.name for c in game_data.JUNCTION_CHALLENGES})
