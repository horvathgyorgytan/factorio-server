# Experiments — parked, NOT installed

Nothing in this folder runs anywhere. It is kept deliberately outside `mods/` so that no
build script, deploy step or mod-directory scan can pick it up by accident.

**Rule: nothing here goes into the game without an explicit decision to un-park it.**

---

## `quality-scaling-research` — parked 2026-07-26

Built and tested, then **rejected** — Gyuri decided he does not want it in the game.
Kept only in case it is useful or worth refining later.

### What it does

Six technologies that make the vanilla quality modules progressively stronger: each level adds
20% of the module's base effect, so fully researched gives **Q1 +2.2% / Q2 +4.4% / Q3 +5.5%**
(vanilla: 1.0 / 2.0 / 2.5). The −5% speed penalty is unchanged at every level. Only machines
that actually contain quality modules benefit. Science cost ramps from automation+logistic at
level 1 to the full promethium list at level 6, count 300 → 2300.

### The engine constraint that shaped it

Module effect values are **startup prototype data**, and `LuaEntity::effects` is **read-only**
(confirmed in the 2.1 changelog: `base_effect` moved onto `EffectReceiverPrototype`, and
`LuaEntity::effects` is read-only). **A running save can never change what a `quality-module-3`
does.** There is also no technology modifier for quality or module effectiveness anywhere in the
vanilla modifier list. The only runtime knob the engine offers is `LuaSurface::global_effect`,
which is flat and surface-wide — it ignores modules entirely, so it could not express
"modules get better".

So this mod ships **hidden, stronger copies** of each quality module and a script swaps the
copies into machines as research completes. The player never sees it: the machine GUI still
reads "Quality module 3", just with a bigger number.

Consequences that had to be handled, and are handled in the code:

- Loose items are converted **back** to the real module (mining buffer, player inventories,
  chests) — a hidden variant outside a machine would not stack with real ones and could not be
  used as a crafting ingredient.
- Blueprints taken off an upgraded machine are rewritten back to the real module. Without that,
  the ghost requests an item that has **no recipe** and is unbuildable forever. The 2.0 format
  was confirmed from a live dump: `items = {{id = {name = "..."}, items = {in_inventory = {...}}}}`.
- Bots and module-inserter mods put modules into machines with **no event at all**, so a
  60-second rolling background sweep is the only thing that catches them.

### Verification status (all passed, 2026-07-26)

Run with the real Factorio binary against the actual 20-mod set, in an isolated config dir.

| Check | Result |
|---|---|
| 4× Q3, no research | quality 0.10, speed −0.20 |
| after level 1 | 0.12 |
| after level 6 | 0.22 |
| legendary Q3 ×4 | 0.25 → 0.55, legendary tier preserved |
| mining drill, Q1 ×3 | 0.03 → 0.066 |
| un-researching | reverts correctly |
| full 20-mod load | clean, no errors |

**Known untested:** the blueprint *hook* itself could not be exercised without a connected
player. The rewrite logic and the blueprint format are verified; the event wiring
(`on_player_setup_blueprint`) is reviewed only. Check it by copying an upgraded machine and
inspecting the ghost's module request before ever trusting this in a real save.

### How it was tested (reproducible)

Isolated config so the live game is never touched:

```bash
SP=/tmp/qsr
mkdir -p $SP/fw
printf '[path]\nread-data=__PATH__executable__/../../data\nwrite-data=%s/fw\n' "$SP" > $SP/config.ini
mkdir -p $SP/mods && cp -r experiments/quality-scaling-research $SP/mods/quality-scaling-research_0.1.0
FACTORIO=~/.steam/steam/steamapps/common/Factorio/bin/x64/factorio
$FACTORIO --config $SP/config.ini --mod-directory $SP/mods --create $SP/test.zip
```

A headless server is **not** usable for this: it auto-pauses with no players connected, so
`on_nth_tick` never fires and nothing appears to work. Use a test scenario in
`$SP/fw/scenarios/` plus `--scenario2map` and `--benchmark`, which tick properly and print
`log()` output to stdout.

### If it is ever un-parked

1. Move the folder back under `mods/`.
2. Rebuild the zip — the directory name inside the zip must match `version` in `info.json`.
3. Add the `mod-list.json` entry.
4. **Every client needs the identical zip.** It is not on the mod portal, so nothing
   auto-downloads it and a client without it cannot join at all.
5. Install on the server only while **nobody is online**: `docker compose stop` first (the
   container rewrites `mod-list.json` from memory on shutdown), drop the zip in `data/mods/`,
   merge the list entry, then `up -d`.
6. Do **not** stage the zip on the LXC ahead of time. HPBigBoy's sleep/wake cycle restarts the
   container on its own and Factorio auto-enables any new mod it finds — a staged zip would
   silently activate itself on the next wake and lock everyone out of the save.
