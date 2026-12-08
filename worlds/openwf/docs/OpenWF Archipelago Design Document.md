# OpenWF Archipelago: Design Document

## 1. Overview

This document describes an Archipelago (AP) randomizer for Warframe running on the OpenWF / SpaceNinjaServer (SNS) emulator. Progress in the game (mission clears, crafts, purchases, quests) sends checks to the multiworld, and items from the multiworld are written into the player’s account. Every location group, item group, goal and trap is optional and can be switched on or off in the player’s YAML.

Design principles:

- **Server-authoritative.** SNS holds inventory, progression and mission results, so it acts as the AP client and the source of truth.
- **Thin client layer.** Client-side scripting is allowed, but only for what the server cannot do: showing real item names and reacting to in-mission events.
- **Everything optional.** Every location group, item group, goal and trap is a toggle.
- **Verify before promising.** Several features depend on how SNS and the Warframe client behave. These are listed in section 10 and checked once a fork exists.

## 2. Architecture

Components:

- **apworld (Python):** defines items, locations, regions, rules, options, goals and slot data. Runs on the AP generator side.
- **SNS integration (server side, TypeScript):** an AP client embedded in the server. It detects location checks from game events, receives items and writes them to the player’s inventory, enforces gates by controlling unlock state, and handles goal completion and DeathLink.
- **Client layer (optional, client side):** displays names for AP-linked rewards and reports in-mission events. It is built on OpenWF’s scripting support, which may also bridge to an Archipelago client (to be evaluated in the fork).

Data flow:

1. The player plays normally against their SNS instance.
2. SNS detects an event (node cleared, item crafted, vendor purchase), maps it to an AP location ID, suppresses the vanilla reward when that location group is configured to do so, and sends the check.
3. The AP server routes items to recipients. SNS receives its own items and applies them to the inventory.

Integration rules:

- **Idempotent grants.** Each received item is applied once, keyed by its AP item index, so reconnects and resyncs never duplicate rewards.
- **Persistent state.** SNS stores the last applied item index and the set of sent checks per player.
- **Offline safe.** Checks made while disconnected are queued and sent on reconnect.
- **One slot per account.** Each player runs their own SNS instance; there is no shared randomizer server.

## 3. Goals

One goal is chosen per slot.

| Goal | Condition | Options |
| --- | --- | --- |
| Quest completion | Complete a specific quest | Which quest (separate option) |
| Starchart completion | Complete a percentage of planets | Percentage; a planet is complete when all its nodes and its junction are cleared |
| Steel Path starchart completion | Complete a percentage of planets on the Steel Path | Percentage; same planet definition as above, with Steel Path nodes; requires Steel Path access |
| Craft item | Craft one target item | Mode: injected recipe with randomized ingredients, or a random existing item |
| Mastery | Reach a target Mastery Rank | Target rank |

Notes:

- **Craft item, injected recipe mode:** the seed generates a recipe whose ingredients are drawn from obtainable resources and items. Logic requires access to every ingredient.
- **Craft item, random item mode:** the target is chosen from craftable items, and its component requirements are included in logic.
- **Mastery goal** is independent of the mastering-items location group. A high target rank is the player’s own risk, and the YAML description will say it can be very grindy.
- Goal completion is reported to the AP server when SNS sees the condition met.

## 4. Locations

Every group is independently toggleable. Groups marked with \* suppress the vanilla reward.

1. **Planet nodes:** clearing each starchart node.
2. **Steel Path nodes:** separate checks behind their own toggle, requiring Steel Path access.
3. **Blueprint drops and purchases**\*: acquiring a blueprint by drop or by buying it. The blueprint itself is not granted.
4. **Junction rewards:** completing a junction.
5. **First mod drops\*:** the first time each mod drops. The mod is not granted on that first drop. Once the check is sent, the mod drops normally from then on, and mods also arrive as multiworld items. If the server cannot suppress a first drop, the mod is still granted and the check is sent anyway.
6. **Quest unlocks**\*: the moment each quest would normally become available in the vanilla game. The vanilla unlock is suppressed, and the quest opens only when its quest access item is received (section 6.2).
7. **Quest completion:** finishing each quest.
8. **Crafting**\*: building an item in the foundry (the main blueprint build). The finished item is not granted. Component parts remain required to build it.
9. **Mastering items:** ranking an item to its mastery-granting level.
10. **Mastery tests:** passing each rank-up test.
11. **Syndicate shops\*:** purchases and rewards across syndicates, including Steel Path and Arbitrations offerings. Each augment mod, blueprint and weapon offering is a location, and those augment mods, blueprints and weapons also exist as items. Purchases are suppressed: the purchased item is not granted.
12. **Focus school node upgrades:** unlocking each node.

**Location density controls.** Some groups are very large (mod first drops, nodes, Steel Path). Options should let each group be reduced through a percentage of locations used and an exclusion list, so the item pool and location count stay balanced.

## 5. Items

Every group is independently toggleable.

1. **Warframes:** the finished frame is granted.
2. **Weapons:** the finished weapon is granted.
3. **Component blueprints and parts:** for every frame and weapon in the pool, its component blueprints and parts are also added if not already present. They are not redundant, because crafting the main blueprint is a location check and the parts are needed to reach it.
4. **Companions.**
5. **Archwings** and their weapons and similar gear.
6. **Blueprints** (general).
7. **Mods.**
8. **Resource bundles:** small bundles that make crafting easier.
9. **Endo bundles.**
10. **Focus school node upgrades.**
11. **Junction activations:** one per junction (section 6).
12. **Quest access:** one per quest (section 6).
13. **Steel Path access.**
14. **Traps:** Stalker, Zanuka and G3, with a frequency option. Each trap spawns the assassin in the current mission; where the server cannot spawn it instantly, the trap is flagged to trigger on the next mission.

**Filler.** Resource bundles and endo bundles are the default filler, used as needed. Mods are granted as rank 0 copies, and the endo bundles in the pool let players rank them. Extra filler (credits, small consumables) can be added if the pool runs short.

**Crafting locations disabled.** When the crafting locations group is off, component items unlock no check, so the generator skips them or treats them as filler.

## 6. Gating and logic

### 6.1 Junction activations

Receiving a junction activation grants access to the planet behind it. Open point: whether it also unlocks earlier planets, or whether earlier planets need their own activation. The design uses explicit per-planet items, with an option to imply earlier planets, depending on how the game handles unlock state (to verify).

### 6.2 Quest access

A quest is available only after its quest access item is received and its prerequisite quests are logically complete. Non-quest prerequisites (for example the node clear required to start Chains of Harrow) are ignored in logic. The server or client layer must bypass them in-game. If one cannot be bypassed, it is modelled in logic for that quest only. Areas gated by a quest, such as Zariman after Angels of the Zariman, require that quest’s completion. The quest unlock location fires when the vanilla game would make a quest available, and the vanilla unlock is suppressed so that only the quest access item opens it.

### 6.3 Resource limits

Resource availability follows from planet and quest access. Logic treats a resource as obtainable once at least one region that supplies it is reachable. Crafting locations and the craft-item goal require their ingredients under this rule.

### 6.4 Difficulty logic

Reachability alone does not mean a player can survive the content. A difficulty strictness option covers this:

- **Off:** access only (junctions and quests).
- **Basic:** late and endgame content requires a minimum amount of gear, such as a number of frames and weapons received.
- **Strict:** content tiers require gear and mod thresholds. For example, Eidolon hunts require their access quests plus gear and mod minimums, not merely access to the operator.

Mechanically, tiers map to thresholds on counts of received items per category (frames, weapons, mods), evaluated through AP state counting. Thresholds are data driven so they can be tuned without code changes. Steel Path nodes sit in a stricter tier by default.

### 6.5 Enforcement

Gates are enforced by controlling what the account has unlocked: the account starts with a minimal starchart and quest state, and unlocks are written when the item arrives. If SNS or the client does not allow gating by unlock state alone, the server blocks the mission or the client layer hides the content (to verify).

## 7. YAML options (summary)

- Goal selection and its sub-options
- Per-group toggles for all location groups and item groups
- Location density per group
- Difficulty strictness
- Trap frequency and trap type toggles
- Junction activation implies earlier planets (on/off)
- Starting inventory
- DeathLink options (section 8)
- Warning text on the mastery goal in the option description

## 8. DeathLink

Because of revives, a down is not a death, so the trigger must be defined.

**Outgoing (this player dies).** Trigger options: mission failure only, each down with a cooldown, or bleedout after the revive window.

**Incoming (another player died).**

- With the client layer: abort the current mission immediately.
- Server-only fallback: the server probably sees only mission-end reports, so the penalty applies at mission end (the mission fails and its rewards are forfeited).
- When not in a mission: no effect by default, with an option for a smaller penalty.

A cooldown and a short grace period after mission start prevent chains of failures.

## 9. Client layer

**Purpose:** show real item names and recipients for rewards linked to a location (shop entries, drops, foundry results), and report in-mission events (down, death) to the server for DeathLink.

**Principles:** thin, replaceable, no game logic. The layer uses OpenWF’s scripting support for injection, which must stay stable across game updates. Without this layer, the randomizer still works, with generic placeholder names and mission-end DeathLink.

## 10. Feasibility checks

To verify once a fork exists:

1. How SNS stores starchart, junction and quest unlock state, and whether it can be written and enforced on the server.
2. Which hooks exist for mission completion, rewards, shop purchases, crafting and focus unlocks, and whether vanilla rewards can be suppressed.
3. How blueprint and mod drops are generated, and whether first drops can be detected reliably and the dropped mod suppressed (if not, the fallback in section 4 applies).
4. Whether non-quest quest prerequisites can be bypassed.
5. Which in-mission events reach the server.
6. A suitable JS/TS Archipelago client library, or whether a minimal protocol client is needed.
7. Which Warframe client version the fork targets.
8. What OpenWF scripting can hook for the client layer, and whether it can bridge to an AP client.

## 11. Build phases

- **Phase 1, vertical slice:** planet nodes, junction activations, frames and weapons with their components, goal of completing a quest. This proves the full round trip: generate, connect, check, receive.
- **Phase 2:** quests and quest access, blueprints, crafting and mastering locations.
- **Phase 3:** mods and first drops, syndicates, focus, and the remaining goals.
- **Phase 4:** traps, DeathLink, difficulty strictness, the client display layer, and density options.

**Testing:** apworld unit tests (generation, fill, logic, and option combinations with every toggle on and off), server-side mock tests for check detection and idempotent grants, and manual runs against a real game with logs fed back for debugging.

## 12. Open questions

1. **Junction activation:** does the game unlock earlier planets implicitly? To be tested in the game; the design supports either result (section 6.1).

## 13. Inputs needed to start building

- Fork or repo link for SNS and the Warframe client version it targets
- AP version and dev setup
- Answer to the open question in section 12 (it does not block phase 1)
