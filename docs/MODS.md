# Mod set — verification notes

Target: **Factorio 2.0.77 headless (stable)** + Space Age.
2.1.11 exists but is *experimental*; we pin to stable, so the mod tag we need is `2.0`.

Every name below was resolved against `https://mods.factorio.com/api/mods/<name>` and its
release list inspected for a 2.0-compatible version. Names are the portal's **internal
name**, which frequently differs from the display title — a wrong name makes the server
fail to start.

## ✅ Confirmed 2.0-compatible (16, in `mods/mod-list.json`)

| Internal name | Title | Notes |
|---|---|---|
| `even-distribution` | Even Distribution | |
| `BottleneckLite` | Bottleneck Lite | |
| `far-reach` | Far Reach | |
| `AutoDeconstruct` | Auto Deconstruct | |
| `textplates` | Text Plates | |
| `Milestones` | Milestones | |
| `factoryplanner` | Factory Planner | |
| `RateCalculator` | Rate Calculator | |
| `RecipeBook` | Recipe Book | portal title literally says "(2.0 ONLY)" |
| `FactorySearch` | Factory Search | guessed slug `factory-search` was wrong |
| `informatron` | Informatron | dependency of several others |
| `blueprint-sandboxes` | Blueprint Sandboxes | |
| `ModuleInserterEx` | Module Inserter Extended | **substitute** — see below |
| `bigger-artillery` | Bigger Artillery | |
| `YARM` | YARM - Resource Monitor | 2.0 only, no 2.1 release |
| `Nanobots2` | Nanobots: Early Bots 2.0 | **substitute** — see below |

## 🔁 Substitutions

- **Module Inserter → `ModuleInserterEx`.** The original `ModuleInserter` stops at 1.1.
  `ModuleInserterEx` (Module Inserter Extended) covers 1.1/2.0/2.1 and is the maintained
  successor. `ModuleInserterSimplified` is an equally valid alternative.
- **Nanobots → `Nanobots2`.** Original tops out at 1.1; `Nanobots2` ("Nanobots: Early
  Bots 2.0") is the 2.0 port.

## ❌ Dropped — no 2.0 version exists

- **Train Groups.** Portal title is literally "Train Groups (1.1 ONLY)". This is not
  abandonment: **Factorio 2.0 added train groups to the base game.** The mod is obsolete
  and you already have the feature. Nothing to replace.
- **Squeak Through.** Latest release is 1.1; no 2.0 fork found under any of the obvious
  slugs. 2.0 reworked a lot of collision boxes, so it is less necessary than it was —
  but if you still want it, search the portal UI by hand.

## ❓ Unresolved — need a manual portal search

The portal's search API ignores `q=` entirely (verified: it returns the same
alphabetical page for every query), so these could only be found by guessing slugs, and
every guess missed. Search them in the web UI at mods.factorio.com and send me the exact
internal name from the URL:

- **Todo List**
- **Well Planner** — original `WellPlanner` is 1.1 only; a 2.0 fork may exist
- **Bulk Rail Builder**
- **Automatic Train Painter**

Adding a mod later is safe and easy. **Removing** one mid-save can corrupt the save, so
the bar for adding is "do I actually want this", not "might be nice".

---

## How to add a mod (read this first — there is a trap)

⚠️ **Factorio rewrites `data/mods/mod-list.json` itself.** The running server holds its own
mod list in memory and writes it out on shutdown. So if you copy a new `mod-list.json` onto
the server **while the container is running, your change is silently overwritten** — the file
looks right until the server stops, then reverts. The mod simply never installs, with no error
anywhere.

Always **stop the container first**:

```bash
cd /opt/factorio-server
docker compose stop                      # writes the save, releases mod-list.json
python3 - <<'PY'
import json
p = "data/mods/mod-list.json"
d = json.load(open(p))
if not any(m["name"] == "MODNAME" for m in d["mods"]):
    d["mods"].append({"name": "MODNAME", "enabled": True})
    json.dump(d, open(p, "w"), indent=2)
PY
docker compose up -d                     # UPDATE_MODS_ON_START downloads it
```

Then verify it actually loaded — a missing dependency disables a mod without failing the boot:

```bash
docker compose logs --since 3m factorio | grep -iE "MODNAME|missing required|Disabling"
```

**Merge into the server's file, don't overwrite it with the repo copy.** The game's version
carries `base` / `space-age` / `elevated-rails` / `quality` plus anything added in-game; a
blind overwrite can silently disable things. The repo's `mods/mod-list.json` is the record of
intent, not the live file.

**Check dependencies before installing.** The updater fetches only what is listed, never
transitive deps — that is what crash-looped the first boot (see flib / stdlib2 above).
`https://mods.factorio.com/api/mods/<name>/full` shows the `dependencies` array; entries
prefixed `?` are optional and can be ignored.

**Adding a mod mid-save is safe. Removing one is not** — it can corrupt the save.

### Installed 2026-07-19 (after first play session)

| Mod | Version | Note |
|---|---|---|
| `qol_research` | 3.4.2 | Research-unlocked bonuses: movement speed, mining speed, inventory size, hand-crafting speed, reach. 217k downloads, by Aidiakapi. ⚠️ Its reach bonus **stacks with `far-reach`** — both are adjustable in mod settings if the combined range gets silly. Config tool: qol-research.aidiakapi.com |

### Installed 2026-07-21

| Mod | Version | Note |
|---|---|---|
| `FNEI` | 0.4.6 | Recipe/item browser ("what makes this / what's it used for"). **Pinned to the 2.0 line: 0.4.7 requires `base >= 2.1.0`; the updater correctly picks 0.4.6 for our 2.0.77 server.** 356k downloads. |
| `squeak-through-2` | 0.1.5 | Updated Squeak Through — walk through gaps between buildings. Successor to the original `Squeak Through` (which stalled at 1.1 and was dropped). Deps: `! Squeak Through` (incompatibility flag — we don't have the original) + optional `cargo-ships`. 266k downloads. |

Both apply to **both saves** (`gyuri` + `gaborgyuri`) — mods are server-level, and adding
a mod to an existing save is safe; each save picks them up when loaded.

### Installed 2026-07-21 (jetpack)

| Mod | Version | Note |
|---|---|---|
| `jetpack` | 0.4.17 | Earendel's jetpack (armor-grid equipment, burns fuel to fly). 659k dl. Pinned to 2.0: latest needs `base >= 2.0.58` and we're on 2.0.77, so 0.4.17 is fine. |

**Made available EARLY (both saves):** the mod has no startup setting for tech cost —
gating is the `jetpack-1` research (default ~chemical-science era). So the `jetpack-1`
technology was unlocked via RCON on **both** `gyuri` and `gaborgyuri`
(`/sc game.forces.player.technologies["jetpack-1"].researched = true`). The recipe is
early-craftable: **steel-plate ×10 + electronic-circuit ×10 + pipe ×10**. Tiers
`jetpack-2/3/4` remain normal research upgrades (progression preserved).
Any NEW save would need the same one-line unlock (tech unlock is per-save).
