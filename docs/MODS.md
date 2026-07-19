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
