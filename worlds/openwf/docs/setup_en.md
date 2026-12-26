# OpenWF Setup Guide

## Requirements

- Archipelago 0.6.7 or newer
- A SpaceNinjaServer instance with the Archipelago integration (work in progress)

## Installing the apworld

1. Download `openwf.apworld`.
2. Place it in the `custom_worlds` folder of your Archipelago installation (or double-click it).
3. Generate a YAML with the Options Creator and run your multiworld.

## Setting up and starting the server

Open your `.apopenwf` patch file with the Archipelago Launcher (double-click it if your install has the file type
registered, or use **Open Patch** in the Launcher and pick the file, or start **OpenWF Server Setup** from the
Launcher's client list and pick it there). It then:

1. asks where your SpaceNinjaServer folder is, and remembers it in `host.yaml` (`openwf_options: sns_path`);
2. puts the patch's settings into `config.json` in that folder. For a new seed or slot (including the first time) the
   whole file is replaced, the old one is saved as `config.json.bak`, and the server wipes its database when it next
   starts, after saving a copy in `db-backups`. For the same seed it changes only the settings your YAML asked for.
   The seed it is set up for is recorded in `archipelago-seed.json`;
3. copies the patch into the server folder as `archipelago.apopenwf`;
4. asks for the room's address and password if `config.json` has none;
5. installs the server's dependencies the first time, and starts the server (in its own window on Windows, otherwise
   in the background, logging to `openwf-server.log` in the server folder).

The server is not started if the room address is missing, or if the prerequisites below are not installed. In that
case you are told what is missing, and opening the patch again continues from there.

### What you need installed

- **Node.js and npm.** Node.js 22.6 or newer is simplest (the server then runs its TypeScript directly). Older
  versions also work, but the server has to be built first, which the setup does for you.
- **An internet connection the first time.** npm downloads the server's dependencies, and the server downloads its
  embedded MongoDB when it first starts.
- **Nothing else for the server itself.** There is no separate MongoDB to install, unless your `config.json` sets
  `database` to a connection string. Git is only needed for SpaceNinjaServer's own update scripts.
- To actually play, the Warframe client set up for OpenWF (the bootstrapper) as usual. That is not needed to run the
  server.

## The patch file

Generation writes a patch file for each OpenWF slot, `AP_<seed>_P<slot>_<name>.apopenwf`, into the generated archive.
It is to the server what a ROM patch is to an emulator: SpaceNinjaServer reads it to learn how to play your slot. It is a
zip with:

- `config.json`: the SpaceNinjaServer config for your slot. It starts from SNS's own `config-vanilla.json`, applies the
  fixed settings every slot gets (fully stocked vendors, Baro always available and fully stocked) and the
  **Server Settings** from your YAML (skip tutorial, disable the web UI, boosts, and any other setting through
  `server_config_overrides` with dotted keys). Your chosen starting Warframe and weapons are also written to
  `inventoryDefaults`. The `archipelago` block is filled in with your slot name. You still need to add the room's
  address (and password).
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
