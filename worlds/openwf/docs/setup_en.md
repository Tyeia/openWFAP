# OpenWF Setup Guide

## Requirements

- Archipelago 0.6.7 or newer
- A SpaceNinjaServer instance with the Archipelago integration (work in progress)

## Installing the apworld

1. Download `openwf.apworld`.
2. Place it in the `custom_worlds` folder of your Archipelago installation (or double-click it).
3. Generate a YAML with the Options Creator and run your multiworld.

## Notes

Quest prerequisites are not part of the public game data. They are listed in `data/quests.json` inside the world:

- `prerequisites`: names of quests that must be completed first (exactly as in the `name` field).
- `requires_planets`: planets or areas (see `data/planets.json` and `data/areas.json`) you have to reach to complete the
  quest. Anything that depends on the quest, such as quest-gated nodes, needs them too.
- `requires_segments`: names of Orbiter segment items needed to start the quest.
