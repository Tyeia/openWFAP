from dataclasses import dataclass
from typing import Any

from Options import Choice, DeathLink, DefaultOnToggle, OptionDict, OptionGroup, PerGameCommonOptions, Range, Toggle

from .game_data import QUESTS, STARTING_DEFAULTS, slugify, starting_candidates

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

    Off: a planet is unlocked by its own Junction Activation, or by the activation of a junction leading on from it.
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
    The segments that Vor's Prize and The Teacher give are only items with Skip Tutorial on.
    """

    display_name = "Orbiter Segments"


class ArchimedeaChecks(DefaultOnToggle):
    """
    Finishing all three missions of Deep Archimedea, Temporal Archimedea and their Elite versions are each a location.
    """

    display_name = "Archimedea Checks"


class RailjackChecks(DefaultOnToggle):
    """
    Clearing a Railjack mission (the Proxima nodes) is a location. Earth to Veil Proxima need Rising Tide and, with
    Quest Rewards on, the Railjack item. Uranus Proxima needs Jade Shadows: Constellations.
    """

    display_name = "Railjack Checks"


class EarlyModSegment(Choice):
    """
    Try to place the Mod Segment, which lets you install mods, in an early sphere.

    Off: it can be anywhere.
    Anywhere: early, in any world of the multiworld.
    Local: early, in your own world.

    Does nothing if the Mod Segment is not in the item pool.
    """

    display_name = "Early Mod Segment"
    option_off = 0
    option_anywhere = 1
    option_local = 2
    default = option_off


class QuestRewards(DefaultOnToggle):
    """
    Items that quests give (for example Broken War from The Second Dream, or a Warframe's blueprint) become locations.
    The vanilla reward is not given; the item is in the pool instead.
    Vor's Prize and The Teacher are too scripted, so their items are given as usual, except the mods in The Teacher's closing message, which are checks.
    """

    display_name = "Quest Rewards"


class QuestUnlocks(DefaultOnToggle):
    """
    Unlocking a quest is a location, whether you would get it from an NPC, a shop or a pickup in the world, or by
    completing another quest (for example The Teacher, after Vor's Prize). You do not get the quest itself that way;
    you need its access item. Completing a quest found in the world also sends its unlock, if you have not already.
    """

    display_name = "Quest Unlocks"


class JunctionChallenges(DefaultOnToggle):
    """
    Claiming the reward of a junction task is a location, and the junction shows the multiworld item. These locations
    never hold progression items. The blueprints and weapons for completing a junction are not given either.
    """

    display_name = "Junction Challenges"


class TutorialChecks(DefaultOnToggle):
    """
    The weapons the tutorial (Awakening) hands out, a primary, a secondary and a melee weapon, become locations.
    Picking them up in the tutorial sends the checks. If you skip the tutorial (Skip Tutorial), the server sends them
    for you.
    """

    display_name = "Tutorial Checks"


def _unique_slugs(names: list[str]) -> dict[str, str]:
    """A YAML-safe option name for each item name, made unique if two names would collapse to the same slug."""
    slugs: dict[str, str] = {}
    used = {"default", "any", "none"}
    for name in names:
        slug = slugify(name) or "item"
        candidate, counter = slug, 2
        while candidate in used:
            candidate, counter = f"{slug}_{counter}", counter + 1
        used.add(candidate)
        slugs[name] = candidate
    return slugs


# Which item each starting gear option value stands for: STARTING_CHOICES[slot][value] -> item name.
STARTING_CHOICES: dict[str, dict[int, str]] = {}
_FIRST_NAMED_VALUE = 3

# Values shared by the four starting gear options; the named items come after these.
STARTING_DEFAULT, STARTING_ANY, STARTING_NONE = 0, 1, 2

_STARTING_GEAR_HELP = """
    default: the tutorial's gear ({default}).
    any: one picked at random from all of them.
    none: nothing.
    Anything else is that exact item. Writing "random" picks one of all the options, including none.
    """


class StartingWarframe(Choice):
    __doc__ = (
        "The Warframe you start with, given to you by the multiworld when you connect. The tutorial's own gear is not "
        "given out (see Tutorial Checks), so without starting gear you would have nothing to play with."
        + _STARTING_GEAR_HELP.format(default=STARTING_DEFAULTS["warframe"])
    )
    display_name = "Starting Warframe"
    option_default = STARTING_DEFAULT
    option_any = STARTING_ANY
    option_none = STARTING_NONE
    default = option_default
    _names = starting_candidates("warframe")
    for _value, (_name, _slug) in enumerate(_unique_slugs(_names).items(), start=_FIRST_NAMED_VALUE):
        vars()[f"option_{_slug}"] = _value
    STARTING_CHOICES["warframe"] = {_i: _n for _i, _n in enumerate(_names, start=_FIRST_NAMED_VALUE)}
    del _names, _value, _name, _slug


class StartingPrimary(Choice):
    __doc__ = "The primary weapon you start with." + _STARTING_GEAR_HELP.format(default=STARTING_DEFAULTS["primary"])
    display_name = "Starting Primary Weapon"
    option_default = STARTING_DEFAULT
    option_any = STARTING_ANY
    option_none = STARTING_NONE
    default = option_default
    _names = starting_candidates("primary")
    for _value, (_name, _slug) in enumerate(_unique_slugs(_names).items(), start=_FIRST_NAMED_VALUE):
        vars()[f"option_{_slug}"] = _value
    STARTING_CHOICES["primary"] = {_i: _n for _i, _n in enumerate(_names, start=_FIRST_NAMED_VALUE)}
    del _names, _value, _name, _slug


class StartingSecondary(Choice):
    __doc__ = "The secondary weapon you start with." + _STARTING_GEAR_HELP.format(
        default=STARTING_DEFAULTS["secondary"]
    )
    display_name = "Starting Secondary Weapon"
    option_default = STARTING_DEFAULT
    option_any = STARTING_ANY
    option_none = STARTING_NONE
    default = option_default
    _names = starting_candidates("secondary")
    for _value, (_name, _slug) in enumerate(_unique_slugs(_names).items(), start=_FIRST_NAMED_VALUE):
        vars()[f"option_{_slug}"] = _value
    STARTING_CHOICES["secondary"] = {_i: _n for _i, _n in enumerate(_names, start=_FIRST_NAMED_VALUE)}
    del _names, _value, _name, _slug


class StartingMelee(Choice):
    __doc__ = "The melee weapon you start with." + _STARTING_GEAR_HELP.format(default=STARTING_DEFAULTS["melee"])
    display_name = "Starting Melee Weapon"
    option_default = STARTING_DEFAULT
    option_any = STARTING_ANY
    option_none = STARTING_NONE
    default = option_default
    _names = starting_candidates("melee")
    for _value, (_name, _slug) in enumerate(_unique_slugs(_names).items(), start=_FIRST_NAMED_VALUE):
        vars()[f"option_{_slug}"] = _value
    STARTING_CHOICES["melee"] = {_i: _n for _i, _n in enumerate(_names, start=_FIRST_NAMED_VALUE)}
    del _names, _value, _name, _slug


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


class FormaAndPotatoFiller(DefaultOnToggle):
    """Include Forma, Orokin Reactors and Orokin Catalysts as filler."""

    display_name = "Forma and Potato Filler"


class SyndicateMedallionFiller(DefaultOnToggle):
    """Include syndicate medallion bundles (one per syndicate) as filler. Medallions give syndicate standing."""

    display_name = "Syndicate Medallion Filler"


class SkipTutorial(Toggle):
    """
    Sets SpaceNinjaServer's skipTutorial: the opening tutorial, Vor's Prize and The Teacher are skipped.
    You start with the Arsenal. The other segments those quests give (Comms, Foundry, Mods and Mercury navigation) are
    items if Orbiter Segments is on, and are yours from the start if it is off.
    The Thornbak and the Stormbringer, Cryo Rounds and Vitality mods from The Teacher are always items.
    With this off, you play the quests and they give all of these as usual.
    """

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
    early_mod_segment: EarlyModSegment
    tutorial_checks: TutorialChecks
    archimedea_checks: ArchimedeaChecks
    starting_warframe: StartingWarframe
    starting_primary: StartingPrimary
    starting_secondary: StartingSecondary
    starting_melee: StartingMelee
    railjack_checks: RailjackChecks
    quest_rewards: QuestRewards
    quest_unlocks: QuestUnlocks
    junction_challenges: JunctionChallenges
    warframe_share: WarframeShare
    filler_percentage: FillerPercentage
    resource_bundle_filler: ResourceBundleFiller
    endo_bundle_filler: EndoBundleFiller
    forma_and_potato_filler: FormaAndPotatoFiller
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
    OptionGroup("Locations", [TutorialChecks, ArchimedeaChecks, QuestRewards, QuestUnlocks]),
    OptionGroup("Starting Gear", [StartingWarframe, StartingPrimary, StartingSecondary, StartingMelee]),
    OptionGroup(
        "Item Pool",
        [
            WarframeItems,
            WeaponItems,
            ComponentBlueprints,
            OrbiterSegments,
            EarlyModSegment,
            WarframeShare,
            FillerPercentage,
            ResourceBundleFiller,
            EndoBundleFiller,
            FormaAndPotatoFiller,
            SyndicateMedallionFiller,
        ],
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

option_presets: dict[str, dict[str, Any]] = {}
