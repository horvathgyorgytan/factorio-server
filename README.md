# Factorio Server — Space Age co-op

Private 2-player Factorio 2.0 + Space Age server for the Kóka homelab.

- **Game host:** new LXC on **HPBigBoy** (192.168.0.5) — 2× Xeon E5-2630 v3
- **Gateway host:** new LXC on **SmartDigital** (192.168.0.3) — Tailscale + UDP wake-catcher
- **Access:** Tailscale only. No port forward, no change to the Kaon ISP router.

## Why this shape

Factorio's UPS is bound to **single-core clock**, not cores or RAM. Measured options:

| Host | CPU | Single-thread | Verdict |
|---|---|---|---|
| SmartDigital | Celeron N2930 @ 1.83 GHz | ~600 | Too slow for a big base |
| Lenovo | i3-4130T @ 2.9 GHz | ~1750 | Fast enough, but only **2 physical cores** and it hosts the HA VM |
| **HPBigBoy** | **2× Xeon E5-2630 v3 @ 2.4/3.2 GHz** | **~1650** | Same speed as Lenovo, 16 cores of headroom, quad-channel DDR4 |

HPBigBoy wins because it matches Lenovo's per-core speed with none of the contention
risk against Home Assistant, which runs the house.

The cost is that HPBigBoy **sleeps on a schedule**. That is handled by extending the
existing power automation rather than fighting it — see `ha/factorio-ha-additions.yaml`.

## Wake / sleep flow

1. Friend's client sends UDP to the **gateway** (always-on, Tailscale-reachable).
2. Gateway fires the HA webhook `factorio_cold_wake` → HA presses WoL.
3. `input_boolean.hpbigboy_factorio_wake_window` opens for **15 min**, protecting the
   boot from the shutdown automation's `/30` self-heal tick.
4. HPBigBoy boots, the container starts, the friend reconnects (~10 min in practice).
5. `factorio/players_online` on MQTT holds `binary_sensor.hpbigboy_factorio_active` on.
6. Last player leaves → 10 min `delay_off` → 5 min in the existing shutdown automation
   → **shutdown ~15 min after the session ends**, but only if nothing else
   (Jellyfin, torrents, Immich, backup window) also wants the machine awake.

### ⚠️ Never probe port 34197 with a monitoring check

Any packet to that port fires the wake webhook. A health check that sends a packet on a
timer would wake HPBigBoy forever and it would never sleep again. Monitor the systemd
unit instead. This mistake was already made once with the Jellyfin nginx probe.

## Deployed state (2026-07-19)

| Thing | Where |
|---|---|
| Game LXC | **103 on HPBigBoy**, `192.168.0.41`, 4 cores / 8 GB / 20 GB, pinned to NUMA node0 (`lxc.cgroup2.cpuset.cpus: 0-3,16-19`) |
| Gateway LXC | **104 on SmartDigital**, `192.168.0.42`, 1 core / 512 MB / 4 GB, `/dev/net/tun` passed through |
| Tailscale | `factorio-gw` = `100.94.194.113`, advertising `192.168.0.0/24` |
| Server address for players | the gateway — `192.168.0.42:34197` on LAN, or via Tailscale |
| Save | `data/saves/kokafactory.zip` |
| Backups | HPBigBoy's existing `*-*-1/5 04:00` vzdump job is `all 1` + `mode snapshot`, so LXC 103 is already covered correctly |

### ⚠️ WoL is currently broken

HPBigBoy did not respond to Wake-on-LAN on 2026-07-19 (two attempts, ~9 min total);
it had to be powered on by hand. **Until that is fixed the cold-wake half of this
design cannot work** — the server runs fine while the machine is up, but nobody can
wake it remotely. `input_boolean.hpbigboy_manual_override` is currently held ON to
stop the box sleeping and stranding the server. Turn it off once WoL is repaired.

This also means the nightly 03:55 backup wake may have been silently failing — worth
checking `sensor.hpbigboy_last_backup` against the actual files on `/backup-2tb-hdd`.

## Layout

```
config/    server-settings.json, map-gen-settings.json  -> /factorio/config
mods/      mod-list.json (names only; zips are downloaded, never committed)
scripts/   RCON -> MQTT player-count publisher + systemd timer   (game LXC)
gateway/   UDP wake-catcher/relay + systemd unit                 (gateway LXC)
ha/        merge instructions for the Home Assistant side
docs/      mod research notes
```

## Deploy

```bash
# on the game LXC
cd /opt/factorio-server && git pull && docker compose up -d
```

First boot only: set `GENERATE_NEW_SAVE: "true"` in `docker-compose.yml`, start once,
then set it back to `false`.

> **Map generation settings are permanent.** They are baked into the save at creation
> and cannot be changed later. Finalise `config/map-gen-settings.json` before first boot.

## Secrets

Nothing secret is in this repo. `.env` lives on each host at mode 600 and is gitignored:

- game LXC `/opt/factorio-server/.env` — factorio.com `USERNAME`/`TOKEN`, MQTT creds
- gateway LXC `/opt/factorio-gateway/.env` — HA webhook URL

RCON has no password env var; the image generates `/factorio/config/rconpw` on first
start and the publisher reads that file directly.

## Backups

The LXC is picked up by HPBigBoy's existing `*-*-1/5 04:00` vzdump job.
**Set its backup mode to `snapshot`** — the default suspend mode would freeze the
container mid-game if anyone is playing at 04:45.

## Migration

Everything except `saves/` and `.env` is in this repo, so moving hosts is:
stop the container **gracefully** (SIGTERM writes the final save — `stop_grace_period`
is 120s for this reason), copy `data/saves/` and `.env`, `git clone`, `docker compose up -d`.

Never copy `saves/` while the server is running; you can capture a half-written autosave.
