# OpenWF Setup Guide

## Requirements

- Archipelago 0.6.7 or newer
- A SpaceNinjaServer instance with the Archipelago integration (work in progress)

## Installing the apworld

1. Download `openwf.apworld`.
2. Place it in the `custom_worlds` folder of your Archipelago installation (or double-click it).
3. Generate a YAML with the Options Creator and run your multiworld.

## Notes

Quest prerequisites are not part of the public game data. They are listed in `data/quests.json` inside the world,
under `prerequisites` and `requires_planets`. Fill them in to make quest goals depend on other quests and planets.
