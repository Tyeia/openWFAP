# OpenWF Setup Guide

## Requirements

- Archipelago 0.6.7 or newer
- A SpaceNinjaServer instance with the Archipelago integration (work in progress)

## Installing the apworld

1. Download `openwf.apworld`.
2. Place it in the `custom_worlds` folder of your Archipelago installation (or double-click it).
3. Generate a YAML with the Options Creator and run your multiworld.

## Server settings

Generation also writes a SpaceNinjaServer `config.json` for each OpenWF slot, named like
`AP_<seed>_P<slot>_<name>_config.json`, into the generated archive. It starts from SNS's own `config-vanilla.json` and
applies the **Server Settings** from your YAML (skip tutorial, disable the web UI, boosts, and any other setting
through `server_config_overrides` with dotted keys). It also fills in the `archipelago` block with your slot name. You
still need to add the room's address (and password) to it.

Copy that file to your SNS folder as `config.json`, or merge it into your own. If you would rather not overwrite your
own `config.json`, the same changes (only the changes) are in the slot data, so the Archipelago integration in
SpaceNinjaServer can apply them when it connects.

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
