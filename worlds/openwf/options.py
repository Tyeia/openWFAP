from dataclasses import dataclass

from Options import Choice, DeathLink, DefaultOnToggle, OptionGroup, PerGameCommonOptions, Range, Toggle

from .game_data import QUESTS, slugify

_DEFAULT_QUEST = "The War Within"


class Goal(Choice):
    """
    What you need to do to complete your game.

    Quest Completion: complete the quest chosen with the Goal Quest option.
    (More goals are planned: starchart completion, Steel Path completion, crafting an item, and Mastery Rank.)
    """

    display_name = "Goal"
    option_quest_completion = 0
    default = option_quest_completion


class GoalQuest(Choice):
    """
    The quest you have to complete when your goal is Quest Completion.
    Quests this quest depends on (see worlds/openwf/data/quests.json) also have their access items added to the pool.
    """

    display_name = "Goal Quest"

    # One option per quest. Options are generated from the quest data so that new quests show up automatically.
    for _index, _name in enumerate(sorted(QUESTS)):
        vars()[f"option_{slugify(_name)}"] = _index
    default = sorted(QUESTS).index(_DEFAULT_QUEST) if _DEFAULT_QUEST in QUESTS else 0
    del _index, _name


class JunctionActivationUnlocksPrevious(Toggle):
    """
    Whether receiving a planet's Junction Activation also unlocks every planet before it in the junction chain.

    Off: each planet needs its own Junction Activation and the previous planet must already be reachable.
    On: the activation (or any activation further along the chain) unlocks the planet, which matches a game
    that treats a junction as unlocking everything leading up to it.
    """

    display_name = "Junction Activation Unlocks Previous Planets"


class WarframeItems(DefaultOnToggle):
    """Add Warframes to the item pool. Receiving one gives you the finished Warframe."""

    display_name = "Warframe Items"


class WeaponItems(DefaultOnToggle):
    """Add primary, secondary and melee weapons to the item pool. Receiving one gives you the finished weapon."""

    display_name = "Weapon Items"


class ComponentBlueprints(Toggle):
    """
    Add the main blueprint and component blueprints of each Warframe and weapon in the pool as separate items.
    They are only needed to craft the item yourself, which becomes a location in a later version.
    """

    display_name = "Component Blueprints"


class OrbiterSegments(DefaultOnToggle):
    """
    Add every Orbiter segment (Personal Quarters, Arsenal, the navigation segments, and so on) to the item pool.
    Segments that a quest needs are always in the pool, whatever this option is set to.
    """

    display_name = "Orbiter Segments"


class WarframeShare(Range):
    """
    Of the pool slots used for Warframes and weapons, the percentage given to Warframes.
    Only matters when both Warframe Items and Weapon Items are on.
    """

    display_name = "Warframe Share"
    range_start = 0
    range_end = 100
    default = 25


class FillerPercentage(Range):
    """
    The minimum percentage of the pool (after required items) reserved for filler bundles.
    Any slot not used by Warframes or weapons is filled with filler as well.
    """

    display_name = "Filler Percentage"
    range_start = 0
    range_end = 100
    default = 20


class ResourceBundleFiller(DefaultOnToggle):
    """Include resource bundles as filler."""

    display_name = "Resource Bundle Filler"


class EndoBundleFiller(DefaultOnToggle):
    """Include Endo bundles as filler. Endo is what lets you rank up mods."""

    display_name = "Endo Bundle Filler"


class SyndicateMedallionFiller(DefaultOnToggle):
    """Include syndicate medallion bundles (one per syndicate) as filler. Medallions give syndicate standing."""

    display_name = "Syndicate Medallion Filler"


@dataclass
class OpenWFOptions(PerGameCommonOptions):
    goal: Goal
    goal_quest: GoalQuest
    junction_unlocks_previous: JunctionActivationUnlocksPrevious
    warframe_items: WarframeItems
    weapon_items: WeaponItems
    component_blueprints: ComponentBlueprints
    orbiter_segments: OrbiterSegments
    warframe_share: WarframeShare
    filler_percentage: FillerPercentage
    resource_bundle_filler: ResourceBundleFiller
    endo_bundle_filler: EndoBundleFiller
    syndicate_medallion_filler: SyndicateMedallionFiller
    death_link: DeathLink


option_groups = [
    OptionGroup("Goal", [Goal, GoalQuest]),
    OptionGroup("Logic", [JunctionActivationUnlocksPrevious]),
    OptionGroup(
        "Item Pool",
        [WarframeItems, WeaponItems, ComponentBlueprints, OrbiterSegments, WarframeShare, FillerPercentage, ResourceBundleFiller, EndoBundleFiller, SyndicateMedallionFiller],
    ),
    OptionGroup("Multiworld", [DeathLink]),
]

option_presets: dict = {}
