# OpenWF
 
## What does randomization do to this game?
 
Warframe is played on an OpenWF emulator server (SpaceNinjaServer). Clearing starchart nodes sends checks to the
multiworld. Planets stay locked until you receive a Junction Activation for a junction that touches them: each one opens
both the planet its junction leads to and the planet it starts from. Warframes and weapons are handed out by
the multiworld instead of being earned or crafted.
 
## What is the goal?
 
Currently: complete the quest chosen with the **Goal Quest** option. More goals are planned.
 
## What items and locations can be randomized?
 
Version 0.1.0 (Phase 1):
 
- **Locations:** every regular starchart node, including:
  - the planets behind junctions (Earth, Mercury, Venus, Mars, Phobos, Ceres, Jupiter, Europa, Saturn, Uranus,
    Neptune, Pluto, Eris, Sedna),
  - the four Void branches (Teshub from Phobos, Tiwaz from Europa, Ukko from Neptune, Aten from Sedna),
  - Deimos (from Mars), Lua (from Earth), Kuva Fortress, Zariman, Duviri, Hollvania and Dark Refractory.
- **Railjack:** the Proxima missions (can be turned off). Earth to Veil Proxima need Rising Tide and, with quest
  rewards on, the Railjack item. Each follows the Proxima before it and needs its planet open (Veil has none). Uranus
  Proxima needs Jade Shadows: Constellations instead.
- **Tutorial checks:** the weapons the tutorial (Awakening) hands out, a primary, a secondary and a melee weapon.
  Picking them up sends the checks. If you skip the tutorial, the server sends them for you.
- **Quest rewards:** items that quests give, on completion or at a stage (Broken War from The Second Dream, Warframe
  blueprints, Orbiter segments, and so on). The vanilla item is not granted; it is an item in the pool instead.
  Vor's Prize and The Teacher are too scripted, so their items are given as usual, except the mods in The Teacher's closing message, which are checks.
- **Quest unlocks:** quests that completing another quest would unlock (for example The Teacher after Vor's Prize).
  The unlock is a check, and you need the unlocked quest's access item to play it.
- **Starting gear:** the tutorial's own gear is not given out, so the multiworld gives you a starting Warframe and a
  primary, secondary and melee weapon on your new account. By default that is Excalibur, Braton, Lato and Skana. Each of
  the four can be set to any Warframe or weapon of that kind, to a random one (`any`), or to nothing.
- **Items:** Junction Activations, quest access items for every quest that gates a node (and for the goal quest),
  Warframes, weapons, optional blueprints, and resource, Endo and syndicate medallion bundles, Forma, Orokin Reactors and Orokin Catalysts as filler.
  Cosmetics are not randomized.
- **Gating:** planets need their Junction Activation. Void branches, Deimos and Lua open by completing a node on
  the planet they start from. Quest-gated nodes also need that quest's access item.
 
See the design document for the full planned scope.
 
## What happens when I receive an item?
 
The server writes the item into your account immediately. Warframes and weapons arrive finished.