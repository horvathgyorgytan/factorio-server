# Factorio Server — Space Age co-op

Private 2-player Factorio **2.1.14** (experimental) + Space Age server for the Kóka homelab.

> ## ⚠️ ÁTKÖLTÖZÖTT — 2026-08-20
> A szerver a **HPBigBoyról a G6-ra** került (HP EliteDesk 805 G6, Ryzen 3 PRO 4350GE, 64 GB).
> Az IP **változatlan** (`192.168.0.41`), a Tailscale-azonosság is (`100.94.194.113`), tehát
> a játékostársaknak nincs teendőjük.
>
> **Az alábbi „Wake / sleep flow" szakasz TÖRTÉNELEM, nem a jelenlegi működés.** A G6 mindig fut,
> tehát nincs mit ébreszteni: a `factorio-wake-watch.service` **letiltva**. A `factorio-nat`
> (kernel-DNAT a játékportra) továbbra is aktív és kell.
>
> ⚠️ Aki innen telepít újra: a konténer NUMA-rögzítést hozott a BigBoyról
> (`lxc.cgroup2.cpuset.cpus: 0-3,16-19`), amitől a 8 magos G6-on **el sem indult**
> (`Failed to set cpuset.cpus`). Törölni kell, és a `cores`-t 8-ról 4-re vinni.

> ## 💤 Üresjárati leállítás + ébresztés csatlakozásra — 2026-12-11
> A HA (`game_servers_idle_stop`, `ha-config/packages/factorio.yaml`) **30 perc 0 játékos után leállítja**
> a konténert (MQTT `stop` → `docker compose stop`, SIGTERM-re ment). **Csatlakozásra feléled:** a játék-LXC-ben
> (CT 141) az `inet facwake` nft-tábla `fjoin` számlálója számolja az udp/34197 csomagokat (LAN és a gateway DNAT-ja
> is), a `factorio-wake.service` (`scripts/wake-local.sh`) pedig `docker start factorio`-t ad, ha nő, miközben a
> konténer áll (180 s türelmi idő a leállítás után). Mérve: csomagtól futásig ~20 s — a barát kliense addig
> időtúllépést mutathat, **újrapróbálásra bejut**. Leállított konténernél a publisher **0** játékost küld (nem
> hallgat). Új MQTT-parancsok: `stop`, `start`. A HA-ban `script.factorio_start` / `script.factorio_stop`.
> ⚠️ Az Uptime Kuma (.15) a 27015-ös RCON-t figyeli → leállított szervernél „down” — pingre kell állítani.

- **Game host:** LXC 141 on **G6** (192.168.0.6) — Ryzen 3 PRO 4350GE, 4c/8t
  _(korábban: LXC 103 a HPBigBoyon, 2× Xeon E5-2630 v3)_
- **Gateway host:** LXC 142 on **G6** — Tailscale subnet router (`192.168.0.0/24`)
  _(korábban: LXC 104 a SmartDigitalon, Tailscale + UDP wake-catcher)_
- **Access:** Tailscale only. No port forward, no change to the Kaon ISP router.

## Repo és tükrözés

- **Forgejo (elsődleges):** `ssh://git@192.168.0.30/gyuri/factorio-server.git`
- **GitHub (tükör, csak lefelé):** `https://github.com/horvathgyorgytan/factorio-server`

A tükör **szerveroldali push-mirror** a Forgejóban, „sync on push"-sal — sosem kell kézzel
GitHubra pusholni, és **soha ne is szerkeszd ott**: a következő Forgejo-push felülírja.

⚠️ 2026-08-20: ez a repo sokáig **kimaradt** mind a `push-all.sh`-ból, mind a tükrözésből
(2026-07-19-én készült, de sosem lett bekötve). Az első tükör SSH-val lett felvéve, ami
`Host key verification failed`-del bukott — a Forgejo konténerében nincs GitHub host-kulcs.
**A működő forma HTTPS + Personal Access Token**, ahogy a másik három repónál is.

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
| Gateway forwarding | **kernel nftables DNAT** (`gateway/factorio-nat.nft`) — line-rate; the old Python relay (`wake-catcher.py`) capped map DL at ~1 MB/s and is retired. Wake now via `wake-watch.sh` (nft counter → HA webhook) |
| Tailscale | `factorio-gw` = `100.94.194.113`, advertising `192.168.0.0/24` |
| Server address for players | the gateway — `192.168.0.42:34197` on LAN, or via Tailscale |
| Saves | `gyuri` (active) and `gaborgyuri` — both ore richness ×1.5, starting area ×1.5 |
| Backups | HPBigBoy's existing `*-*-1/5 04:00` vzdump job is `all 1` + `mode snapshot` — LXC 103 is already covered correctly, no change needed |

### WoL: works after a graceful shutdown

Tested 2026-07-19 with two full shutdown/wake cycles: both direct WoL from
SmartDigital and HA's own button woke the machine in ~102 s. Config is correct
(`ethtool nic0` → `Wake-on: g`, MAC and broadcast both right).

The morning failure happened from a *different* starting state — most likely the
machine had been hard powered off and the NIC had no standby power. **There is no
UPS on HPBigBoy**, so a power blip produces exactly that state: WoL cannot wake it,
and the nightly backup wake silently no-ops with no alert. That is the real
argument for the deferred UPS purchase.

Verified end to end: node shutdown → container writes the save (`Saving map` →
`Goodbye`) → node boots → LXC and container auto-start healthy.

## Layout

```
config/    server-settings.json, map-gen-settings.json  -> /factorio/config
mods/      mod-list.json (names only; zips are downloaded, never committed)
scripts/   status-publisher (RCON -> MQTT, 60s timer) + command-agent  (game LXC)
gateway/   UDP wake-catcher/relay + systemd unit                       (gateway LXC)
ha/        HA merge instructions + the mobile dashboard section
docs/      mod research notes
```

## Deploy

```bash
# on the game LXC
cd /opt/factorio-server && git pull && docker compose up -d
```

### Creating a new map

```bash
cd /opt/factorio-server
printf 'SAVE_NAME=%s\nGENERATE_NEW_SAVE=true\n' newmapname >> .env
docker compose up -d          # generates, then hosts it
# afterwards remove GENERATE_NEW_SAVE from .env
```

> **Map generation settings are permanent.** They are baked into the save at creation
> and cannot be changed later. Finalise `config/map-gen-settings.json` first.

### Switching saves

Use the HA dashboard selector, or send MQTT directly:
`mosquitto_pub -t factorio/cmd -m "load:gaborgyuri"` (also accepts `restart`).

⚠️ `docker compose up -d` alone will NOT switch saves — see the comments in
`scripts/command-agent.py`. Both `--force-recreate` and a sanitised environment
are required, and getting either wrong fails *silently*.

## Secrets

Nothing secret is in this repo. `.env` lives on each host at mode 600 and is gitignored:

- game LXC `/opt/factorio-server/.env` — factorio.com `USERNAME`/`TOKEN`, MQTT creds
- gateway LXC `/opt/factorio-gateway/.env` — HA webhook URL

RCON has no password env var; the image generates `/factorio/config/rconpw` on first
start and the publisher reads that file directly.

## Backups

The LXC is picked up by HPBigBoy's existing `*-*-1/5 04:00` vzdump job, which is
already `all 1` + `mode snapshot` — verified 2026-07-19, nothing to change. (Suspend
mode would have frozen the container mid-game if anyone were playing at 04:45.)

## Migration

Everything except `saves/` and `.env` is in this repo, so moving hosts is:
stop the container **gracefully** (SIGTERM writes the final save — `stop_grace_period`
is 120s for this reason), copy `data/saves/` and `.env`, `git clone`, `docker compose up -d`.

Never copy `saves/` while the server is running; you can capture a half-written autosave.
