# Mod set — verification notes

> ## ⚠️ FRISSÍTVE 2026-08-20 — a lenti 2.0-s tábla TÖRTÉNELEM
> A szerver **2.1.14 (experimental)** + Space Age, és a modkészlet azóta 2.1-es ágra váltott.
> Az alábbi eredeti jegyzet a 2.0-s stabil ághoz készült; megőrizve, mert a
> névfeloldási és helyettesítési tanulságok továbbra is érvényesek.
>
> ### Jelenleg telepített, ellenőrzött 2.1-es készlet (18)
>
> | Mod | Verzió | | Mod | Verzió |
> |---|---|---|---|---|
> | AutoDeconstruct | 1.1.2 | | flib | 0.17.2 |
> | BottleneckLite | **1.4.1** | | informatron | 0.5.0 |
> | FNEI | 0.4.7 | | jetpack | 0.5.1 |
> | FactorySearch | 1.15.0 | | more-infinite-research | **3.2.11** |
> | Milestones | **1.5.2** | | squeak-through-2 | 0.2.0 |
> | ModuleInserterEx | 7.5.0 | | blueprint-sandboxes | 3.3.0 |
> | Nanobots3 | 5.9.0 | | dqol-resource-monitor | **1.7.2** |
> | RateCalculator | 3.4.1 | | even-distribution | 2.1.0 |
> | factoryplanner | **2.1.11** | | far-reach | 2.1.0 |
>
> ### ⚠️ Hogyan kell frissíteni (és miért NEM az automata frissítővel)
> `UPDATE_MODS_ON_START: "false"` **szándékos**. A beépített frissítő a legújabb
> **dátumú** kiadást húzza, ami a párhuzamos 2.0-s ágat is karbantartó modoknál
> (`dqol-resource-monitor`, `more-infinite-research`) **visszafelé lépteti** a verziót.
>
> A helyes menet: a portál API-jából (`https://mods.factorio.com/api/mods/<name>/full`)
> kiszűrni azokat a kiadásokat, ahol `info_json.factorio_version == "2.1"`, és azok
> közül a legmagasabb verziószámút venni.
>
> ⚠️ **A letöltési URL kiadás-azonosító hasht vár, NEM verziószámot.** A
> `/download/<name>/<verzió>` alak 404-et ad; a helyes út az API `download_url`
> mezőjéből jön: `/download/<name>/6a82838ec213aced43a5d085`. Hitelesítés:
> `?username=<USERNAME>&token=<TOKEN>` a `.env`-ből.
>
> ⚠️ A Milestones 1.5.0 → 1.5.2 után a `milestones_compact_list` beállítás típusa
> megváltozott, ezért az elmentett érték nem tölthető be és alapértelmezettre áll.


Target: **Factorio 2.1.12 headless (experimental)** + Space Age.
Migrated 2026-07-23 from the 2.0.77 stable line, deliberately, for 2.1 features needed on
both existing saves. So the mod tag we need is now `2.1`.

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

---

### 2.1 migration (2026-07-23)

Moved the server from 2.0.77 stable to **2.1.12 experimental** (`factoriotools/factorio:2.1.12`)
for 2.1 features needed on both `gyuri` and `gaborgyuri`. Every mod re-verified against the
mod portal API for 2.1 compatibility.

**✅ DONE & LIVE 2026-07-23.** Server is on 2.1.12, healthy, hosting `gyuri`; both `gyuri` and
`gaborgyuri` were loaded once on 2.1.12 (applying the Space Age `2-1` save migrations) and
re-saved, so both are now permanent 2.1 saves. Pre-migration backups (both saves + the old
`mod-list.json` + `.env`) are on the game LXC under
`/opt/factorio-server/backups-2.1-migration-20260723-*/`.

#### ⚠️ Updater gotcha — why `UPDATE_MODS_ON_START` is now OFF

The image's mod-updater downloads each mod's **newest release by DATE, ignoring
`factorio_version`**. Two of our mods maintain a **parallel 2.0 line published *after* their
2.1 release** — `dqol-resource-monitor` (2.0-line `1.6.5` is newer by date than 2.1 `1.7.1`)
and `more-infinite-research` (2.0-line `2.4.9` newer by date than 2.1 `3.1.9`). With the
updater on, it **downgraded both to their 2.0 zip on every start**, and the server crash-looped
with `Incompatible Factorio version (current: 2.1, required: 2.0)`. It re-clobbered even after
we placed the correct 2.1 zip, because it treats any mismatch-with-newest-by-date as "needs
update".

**Resolution:** `UPDATE_MODS_ON_START` is pinned **`false`** (see `docker-compose.yml`). Mods
are now managed manually — the zips in `data/mods/` are the pinned 2.1 set. To reconcile the
whole set to the correct highest-2.1 release (download missing/wrong, prune old versions), the
method used was: for each enabled non-engine mod, query
`https://mods.factorio.com/api/mods/<name>/full`, pick the highest `version` whose
`info_json.factorio_version == "2.1"`, and download `download_url` with
`?username=&token=` from `.env` **and a real `User-Agent` header** (the portal 403s the
default Python UA). Adding a new mod later = drop its 2.1 zip in `data/mods/` + add it to
`mod-list.json` (with the container stopped), no updater involved.

**Pinned 2.1 versions installed 2026-07-23:** `dqol-resource-monitor 1.7.1`,
`more-infinite-research 3.1.9`, `Nanobots3 5.9.0`, `flib 0.17.2`, `even-distribution 2.1.0`,
`BottleneckLite 1.4.0`, `far-reach 2.1.0`, `AutoDeconstruct 1.1.1`, `textplates 0.8.0`,
`Milestones 1.5.0`, `factoryplanner 2.1.6`, `RateCalculator 3.4.1`, `FactorySearch 1.15.0`,
`informatron 0.5.0`, `blueprint-sandboxes 3.3.0`, `ModuleInserterEx 7.5.0`, `FNEI 0.4.7`,
`squeak-through-2 0.2.0`, `jetpack 0.5.1`.

**Direct-update mods (no action — the updater pulls a 2.1-compatible release on its own):**
`flib`, `even-distribution`, `BottleneckLite`, `far-reach`, `AutoDeconstruct`, `textplates`,
`Milestones`, `factoryplanner`, `RateCalculator`, `FactorySearch`, `informatron`,
`blueprint-sandboxes`, `ModuleInserterEx`, `FNEI`, `squeak-through-2`, `jetpack`, plus the
engine mods `base`/`space-age`/`elevated-rails`/`quality`.

**Swaps (old mod has no 2.1 version → replaced):**

| Old | New | Notes |
|---|---|---|
| `Nanobots2` | `Nanobots3` | "Nanobots: Early Bots 3.0", fv 2.1, deps only `base >= 2.1.0`. Flagged **incompatible** with `Nanobots2` — the two cannot coexist, so the old one must be removed in the same step the new one is added. |
| `YARM` | `dqol-resource-monitor` | "Resource Monitor", fv 2.1, releases in the 1.7.x line. |
| `qol_research` | `more-infinite-research` | "More Infinite Research" (MIR), 3.x line targets 2.1, requires `base >= 2.1.8`. Only 2.1 mod that still provides character crafting-speed and movement/walking-speed bonuses — see the MIR note below, the mechanism is different from `qol_research`. |
| `RecipeBook` | *(dropped, no replacement)* | `FNEI` (already installed, has a 2.1 release) already covers recipe browsing — no gap. |
| `stdlib2` | *(removed, orphaned dep)* | Was only a dependency of `Nanobots2`. `Nanobots3` does not need it, so it is dropped rather than replaced. |

**Dropped — no 2.1 version and no 2.1 alternative:**

- **`bigger-artillery`** ("Bigger Artillery"). Checked `bigger-artillery-balanced`,
  `Make_Artillery_Great_Again`, and `AtomicArtillery2` as possible replacements — all are 2.0
  only. No substitute exists, so it is dropped outright. ⚠️ It adds world entities/items (Big
  Bertha turret + shells) — removing it **deletes any placed or crafted instances on load**,
  on both saves.

#### MIR (`more-infinite-research`) — mechanism note

`qol_research` gave a flat, toggleable setting for crafting-speed / movement-speed bonuses.
MIR does **not** work that way — it delivers the equivalent bonuses as **configurable
repeatable research**, one tech per bonus, each enable/disable-able and tunable (cost,
cap, per-level increment) via startup mod settings.

Plan for parity with the old setup:
1. In mod settings, enable just the two researches we actually want — player **crafting
   speed** and **walking/movement speed**.
2. Optionally disable the megabase-oriented productivity researches we don't need, to keep
   the tech tree/UI clean.
3. Cheapen those two researches (cost/scaling settings) so they're reachable early, similar
   in spirit to how `qol_research`'s bonuses were just "on".
4. Optionally unlock the (now-cheap) researches early on **both** `gyuri` and `gaborgyuri`
   via RCON, the same pattern already used for `jetpack-1` above
   (`/sc game.forces.player.technologies["<tech-name>"].researched = true`).

### Live migration runbook (run when HPBigBoy is awake)

⚠️ This is a save-breaking migration if done carelessly — six mods that only exist on 2.0
auto-disable on 2.1 boot and their content (placed artillery, etc.) is dropped from the
save. Follow this in order, do not skip the backup/test-copy steps.

1. **Wake HPBigBoy** / confirm the game LXC `192.168.0.41` is reachable.
2. **Stop the server:**
   ```bash
   cd /opt/factorio-server && docker compose stop
   ```
   This writes the save and releases `mod-list.json` — never edit that file while the
   server is running, it overwrites your edit on shutdown (see "How to add a mod" above).
3. **Back up BOTH saves first.** Copy `data/saves/gyuri.zip` and `data/saves/gaborgyuri.zip`
   somewhere safe *before touching anything*. These saves are irreplaceable and HPBigBoy has
   no UPS.
4. **Test on a copy first.** Duplicate one save, e.g.:
   ```bash
   cp data/saves/gyuri.zip data/saves/test21.zip
   ```
   Point the server at it (`SAVE_NAME=test21` in `.env`) and bring it up on 2.1.12 with the
   new mod set to confirm it boots clean and the save loads, before touching the real saves.
5. **Merge the live `data/mods/mod-list.json` by hand — never overwrite it with the repo
   copy.** Remove `stdlib2`, `bigger-artillery`, `YARM`, `Nanobots2`, `RecipeBook`,
   `qol_research`; add `more-infinite-research`, `Nanobots3`, `dqol-resource-monitor`. Keep
   `base`/`space-age`/`elevated-rails`/`quality`/`flib` and all the direct-update mods as-is.
6. **Install the pinned 2.1 mod zips** (do NOT rely on the auto-updater — see the "Updater
   gotcha" above; on the 2026-07-23 run it downgraded `dqol-resource-monitor` and
   `more-infinite-research` to their 2.0 zips and crash-looped). Set `UPDATE_MODS_ON_START:
   "false"` and reconcile every enabled non-engine mod to its highest 2.1 release with the
   fetch method documented in the Updater-gotcha section, then start:
   ```bash
   docker compose up -d
   ```
7. **Verify boot:**
   ```bash
   docker compose logs --since 3m factorio | grep -iE "incompatible|missing required|Disabling|error|Loading map|Hosting"
   ```
   Confirm no `Incompatible Factorio version` crash-loop, that the save loads and the server
   reaches `Hosting game`. A missing dependency disables a mod silently without failing the
   boot, so also confirm the three new mods loaded.
8. **Configure MIR:** set the startup mod settings (enable player crafting-speed +
   walking-speed research, cheapen/cap as desired), restart, and optionally unlock those
   researches on both real saves via RCON per the MIR note above.
9. **Once the test copy is confirmed good:** delete `test21.zip` / the test save and restore
   `SAVE_NAME` back to `gyuri` in `.env`.

**⚠️ WARNING:** the plain `git pull && docker compose up -d` deploy one-liner from the
README must **not** be used blindly for this migration. The mod-list surgery, save backup,
and copy-test steps above are mandatory first — on 2.1 the six 2.0-only mods
(`stdlib2`, `bigger-artillery`, `YARM`, `Nanobots2`, `RecipeBook`, `qol_research`)
auto-disable on boot and their content is dropped from the save.

---

### 2.1.13 update (2026-08-05)

Routine patch bump **2.1.12 → 2.1.13** (experimental line; stable is still 2.0.77). Same
branch, so no mod-list surgery and no save migration drama — unlike the 2.0→2.1 move above.

**Server:** `factoriotools/factorio:2.1.13` (image pushed 2026-08-05). Engine mods
`base`/`space-age`/`elevated-rails`/`quality`/`recycler` all report 2.1.13.

**Mods updated** (fetched manually — `UPDATE_MODS_ON_START` stays `false`, see the updater
gotcha above; each downloaded with `?username=&token=` + a real `User-Agent`, **sha1 verified**
against the portal, old zip pruned):

| Mod | Old | New | Note |
|---|---|---|---|
| `AutoDeconstruct` | 1.1.1 | 1.1.2 | |
| `factoryplanner` | 2.1.6 | 2.1.10 | now requires `base >= 2.1.12` — satisfied |
| `more-infinite-research` | 3.1.9 | 3.2.3 | |

The other 16 mods were already on their highest 2.1-compatible release. All 19 verified to
still have a 2.1 release, and **no mod caps `base` below 2.1.13** (highest floor is
factoryplanner's `>= 2.1.12`), which is what made this bump safe.

Verified after: container `healthy`, zero `incompatible`/`missing required`/`Disabling` lines
in the boot log, all 19 mods loaded, `gyuri.zip` loaded (map version `2.1.12-2`, migrates to
2.1.13 on next write), `sensor.factorio_server_status` = `running`.

Backup taken first (both saves + all mod zips + `mod-list.json` + `mod-settings.dat` + `.env`
+ `docker-compose.yml`) at
`/opt/factorio-server/backups-2.1.13-update-20260805-195138/` on the game LXC.
Rollback = restore that dir and re-pin the image to `2.1.12`.

> **`gaborgyuri` was not loaded during this update.** It is still a 2.1.12-era save and will
> apply its `2.1.13` migration the first time it is loaded — normal, but expect a slightly
> longer first load and take the usual care before switching to it.

#### ⚠️ Deploy reality: the game LXC is NOT deployed by `git pull`

Discovered during this update. `/opt/factorio-server` on the game LXC is a git clone still
sitting on the **initial commit** (`0d59278`, "Factorio 2.0 Space Age server setup") with
`docker-compose.yml` **locally modified** and the live `scripts/` files **untracked**. Every
change since has been made **in place on the LXC**, not pulled.

So the README's `git pull && docker compose up -d` one-liner **does not describe reality** and
would, if run today, conflict on `docker-compose.yml` and risk clobbering the working
`command-agent.py` / `status-publisher.py`. This update therefore edited the compose file in
place on the LXC and updated the repo separately as the record of intent.

**Open cleanup (not done here):** reconcile the LXC clone with the repo — commit or discard the
local drift, get the untracked scripts under version control, then fast-forward. Worth doing
before anyone trusts the one-liner.

---

## Parked experiment: `quality-scaling-research`

**NOT INSTALLED. Never deployed. Do not add it to `mod-list.json` without reading this.**

An unfinished local mod that would make the vanilla quality modules scale with research.
Source is parked at `experiments/quality-scaling-research/` — deliberately *outside* `mods/`
so it cannot be picked up by anything that walks the mod directory. Status, design notes and
how to resume it: `experiments/README.md`.

It works and was tested, but Gyuri decided against having it in the game. Leave it parked.
