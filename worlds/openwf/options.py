from dataclasses import dataclass

from Options import Choice, DeathLink, DefaultOnToggle, OptionDict, OptionGroup, PerGameCommonOptions, Range, Toggle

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


class QuestRewards(DefaultOnToggle):
    """
    Items that quests give (for example Broken War from The Second Dream, or a Warframe's blueprint) become locations.
    The vanilla reward is not given; the item is in the pool instead.
    """

    display_name = "Quest Rewards"


class QuestUnlocks(DefaultOnToggle):
    """
    Quests that completing another quest would unlock become locations (for example The Teacher, unlocked by
    Vor's Prize). The quest is not unlocked by completing the other quest; you need its access item.
    """

    display_name = "Quest Unlocks"


class TutorialChecks(DefaultOnToggle):
    """
    The weapons the tutorial (Awakening) hands out, a primary, a secondary and a melee weapon, become locations.
    Picking them up in the tutorial sends the checks. If you skip the tutorial (Skip Tutorial), the server sends them
    for you.
    """

    display_name = "Tutorial Checks"


class StartingLoadout(Choice):
    """
    The gear you start with, given to you by the multiworld as soon as you connect. The tutorial's own gear is not
    given out (see Tutorial Checks), so without a starting loadout you would have nothing to play with.

    Excalibur, Mag, Volt: that Warframe, plus the Braton, Lato and Skana.
    None: nothing. You start with whatever your start inventory gives you.
    """

    display_name = "Starting Loadout"
    option_excalibur = 0
    option_mag = 1
    option_volt = 2
    option_none = 3
    default = option_excalibur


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


class SkipTutorial(Toggle):
    """Sets SpaceNinjaServer's skipTutorial: the opening tutorial is skipped."""

    display_name = "Skip Tutorial"


class DisableWebUI(Toggle):
    """
    Turns off SpaceNinjaServer's web interface (webui.enabled). The web UI can add items and complete quests, which
    defeats the randomizer, so turn this on for any run you want to be fair.
    """

    display_name = "Disable Web UI"


class ProhibitFreecam(Toggle):
    """Sets tunables.prohibitFreecam: the game client is told not to allow free camera."""

    display_name = "Prohibit Freecam"


class ProhibitTeleport(Toggle):
    """Sets tunables.prohibitTeleport: the game client is told not to allow teleporting."""

    display_name = "Prohibit Teleport"


class ProhibitScripts(Toggle):
    """
    Sets tunables.prohibitScripts: the game client is told not to run scripts. Leave this off if you use OpenWF scripts
    for the Archipelago client layer.
    """

    display_name = "Prohibit Scripts"


class CreditBoost(Range):
    """worldState.creditBoostMultiplier of SpaceNinjaServer. 0 leaves the server default."""

    display_name = "Credit Boost"
    range_start = 0
    range_end = 100
    default = 0


class AffinityBoost(Range):
    """worldState.affinityBoostMultiplier of SpaceNinjaServer. 0 leaves the server default."""

    display_name = "Affinity Boost"
    range_start = 0
    range_end = 100
    default = 0


class ResourceBoost(Range):
    """worldState.resourceBoostMultiplier of SpaceNinjaServer. 0 leaves the server default."""

    display_name = "Resource Boost"
    range_start = 0
    range_end = 100
    default = 0


class ServerConfigOverrides(OptionDict):
    """
    Any other SpaceNinjaServer config.json setting, as dotted keys. For example:

    server_config_overrides:
      worldState.baroAlwaysAvailable: true
      tunables.motd: "Good luck!"

    These are applied after all the other server settings.
    """

    display_name = "Server Config Overrides"
    default = {}


@dataclass
class OpenWFOptions(PerGameCommonOptions):
    goal: Goal
    goal_quest: GoalQuest
    junction_unlocks_previous: JunctionActivationUnlocksPrevious
    warframe_items: WarframeItems
    weapon_items: WeaponItems
    component_blueprints: ComponentBlueprints
    orbiter_segments: OrbiterSegments
    tutorial_checks: TutorialChecks
    starting_loadout: StartingLoadout
    quest_rewards: QuestRewards
    quest_unlocks: QuestUnlocks
    warframe_share: WarframeShare
    filler_percentage: FillerPercentage
    resource_bundle_filler: ResourceBundleFiller
    endo_bundle_filler: EndoBundleFiller
    syndicate_medallion_filler: SyndicateMedallionFiller
    death_link: DeathLink
    skip_tutorial: SkipTutorial
    disable_webui: DisableWebUI
    prohibit_freecam: ProhibitFreecam
    prohibit_teleport: ProhibitTeleport
    prohibit_scripts: ProhibitScripts
    credit_boost: CreditBoost
    affinity_boost: AffinityBoost
    resource_boost: ResourceBoost
    server_config_overrides: ServerConfigOverrides


option_groups = [
    OptionGroup("Goal", [Goal, GoalQuest]),
    OptionGroup("Logic", [JunctionActivationUnlocksPrevious]),
    OptionGroup("Locations", [TutorialChecks, QuestRewards, QuestUnlocks]),
    OptionGroup("Starting Gear", [StartingLoadout]),
    OptionGroup(
        "Item Pool",
        [WarframeItems, WeaponItems, ComponentBlueprints, OrbiterSegments, WarframeShare, FillerPercentage, ResourceBundleFiller, EndoBundleFiller, SyndicateMedallionFiller],
    ),
    OptionGroup("Multiworld", [DeathLink]),
    OptionGroup(
        "Server Settings",
        [
            SkipTutorial,
            DisableWebUI,
            ProhibitFreecam,
            ProhibitTeleport,
            ProhibitScripts,
            CreditBoost,
            AffinityBoost,
            ResourceBoost,
            ServerConfigOverrides,
        ],
    ),
]

option_presets: dict = {}
