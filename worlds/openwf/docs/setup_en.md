# OpenWF Setup Guide

## Requirements

- Archipelago 0.6.7 or newer
- A SpaceNinjaServer instance with the Archipelago integration (work in progress)

## Installing the apworld

1. Download `openwf.apworld`.
2. Place it in the `custom_worlds` folder of your Archipelago installation (or double-click it).
3. Generate a YAML with the Options Creator and run your multiworld.

## The patch file

Generation writes a patch file for each OpenWF slot, `AP_<seed>_P<slot>_<name>.apopenwf`, into the generated archive.
It is to the server what a ROM patch is to an emulator: SpaceNinjaServer reads it to learn how to play your slot. It is a
zip with:

- `config.json`: the SpaceNinjaServer config for your slot. It starts from SNS's own `config-vanilla.json`, applies the
  fixed settings every slot gets (fully stocked vendors, Baro always available and fully stocked) and the
  **Server Settings** from your YAML (skip tutorial, disable the web UI, boosts, and any other setting through
  `server_config_overrides` with dotted keys), and fills in the `archipelago` block with your slot name. You still need to
  add the room's address (and password).
- `slot.json`: your slot name, the seed, and the slot data.
- `items.json`: every item your slot can receive, and what to do with each (unlock a junction, give an item, ...).
- `locations.json`: every location in your slot, which game event completes it, and what is in it.

The file contains where items are, as ROM patches for other games do, so do not open it before you play if you want to
avoid spoilers.

**Using your own SNS version as the base:** in `host.yaml` (the Archipelago generator's settings), set

```yaml
openwf_options:
  sns_path: "path/to/SpaceNinjaServer"
```

The generator then reads `config-vanilla.json` from that folder. With the setting empty it uses the copy that is
bundled with the world.

## Notes

Quest prerequisites are not part of the public game data. They are listed in `data/quests.json` inside the world:

- `prerequisites`: names of quests that must be completed first (exactly as in the `name` field). Quests that another
  quest unlocks also get that quest as a prerequisite automatically (`unlocked_by`, computed by the generator).
- `requires_planets`: planets or areas (see `data/planets.json` and `data/areas.json`) you have to reach to complete the
  quest. Anything that depends on the quest, such as quest-gated nodes, needs them too.
- `requires_segments`: names of Orbiter segment items needed to start the quest.

`data/quest_rewards_manual.json` holds rewards and unlock rules that SpaceNinjaServer implements in code and the public
game data lacks (Broken War from The Second Dream, for example). Add to it by hand; the generator never overwrites it.

## Quality of life

Every OpenWF slot also gets these cheats turned on for the account that plays it, so nobody has to deal with the
game's daily limits: infinite platinum, infinite Regal Aya, no daily standing limits, no daily Focus limit, and no
Argon Crystal decay. The server applies them when it starts; they are listed as `account_cheats` in the slot data.
