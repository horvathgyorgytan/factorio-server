#!/usr/bin/env python3
"""Execute Factorio server commands sent from Home Assistant over MQTT.

Subscribes to factorio/cmd. Accepted payloads:

    restart              restart the container (graceful: SIGTERM saves first)
    load:<savename>      switch the running save

Security: <savename> is validated against a strict allowlist pattern AND must
correspond to a real file in the saves directory. This value ends up in .env
and in a docker command, so an unvalidated name would be a shell/format
injection path. Anyone on the LAN with the MQTT credential can send these, so
the validation is the only thing standing between "convenience" and "arbitrary
container control".
"""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(os.environ.get("FACTORIO_BASE", "/opt/factorio-server"))
SAVES_DIR = BASE / "data/saves"
ENV_FILE = BASE / ".env"

TOPIC_CMD = "factorio/cmd"
SAFE_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def log(msg: str) -> None:
    print(msg, flush=True)


def compose(*args: str, save_name: str | None = None) -> subprocess.CompletedProcess:
    """Run docker compose with a sanitised environment.

    CRITICAL: docker compose gives the process environment PRECEDENCE over the
    .env file. systemd loads .env into this agent via EnvironmentFile, so the
    agent inherits whatever SAVE_NAME was set at service start. Rewriting .env
    then calling compose would therefore keep launching the OLD save -- the
    switch silently no-ops and only the container log reveals it.

    So: drop the inherited values, and pass the intended one explicitly.
    """
    env = os.environ.copy()
    env.pop("SAVE_NAME", None)
    env.pop("GENERATE_NEW_SAVE", None)
    if save_name is not None:
        env["SAVE_NAME"] = save_name
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=BASE, capture_output=True, text=True, timeout=300, env=env,
    )


def set_save(name: str) -> None:
    lines = [
        ln for ln in ENV_FILE.read_text().splitlines()
        if not ln.startswith("SAVE_NAME=")
    ]
    lines.append(f"SAVE_NAME={name}")
    # Write via a temp file + replace so a crash mid-write cannot leave .env
    # truncated, which would strip the MQTT and factorio.com credentials.
    tmp = ENV_FILE.with_suffix(".env.tmp")
    tmp.write_text("\n".join(lines) + "\n")
    tmp.chmod(0o600)
    tmp.replace(ENV_FILE)


def handle(payload: str) -> None:
    payload = payload.strip()

    if payload == "restart":
        log("cmd: restart")
        res = compose("restart")
        log(f"restart rc={res.returncode} {res.stderr.strip()[:200]}")
        return

    # 2026-12-11: idle stop from HA (30 min without players) + manual start.
    # `stop` is graceful (SIGTERM -> Factorio saves; stop_grace_period 120s).
    # The timestamp lets wake-local.sh ignore the leaving clients' last packets.
    # `start` is a plain container start: same environment = same save.
    if payload == "stop":
        log("cmd: stop")
        Path("/run/factorio-stopped-at").write_text(str(int(time.time())))
        res = compose("stop")
        log(f"stop rc={res.returncode} {res.stderr.strip()[:200]}")
        return

    if payload == "start":
        log("cmd: start")
        res = subprocess.run(["docker", "start", "factorio"],
                             capture_output=True, text=True, timeout=120)
        log(f"start rc={res.returncode} {res.stderr.strip()[:200]}")
        return

    if payload.startswith("load:"):
        name = payload[5:].strip()
        if not SAFE_NAME.match(name):
            log(f"REJECTED load: unsafe save name {name!r}")
            return
        if not (SAVES_DIR / f"{name}.zip").exists():
            log(f"REJECTED load: no such save {name!r}")
            return
        log(f"cmd: load {name}")
        set_save(name)
        # Stop first so the CURRENT save is written cleanly before we switch
        # away from it.
        compose("stop")
        # --force-recreate is required, not optional: a plain `up -d` on a
        # stopped container just starts it again with its ORIGINAL environment,
        # so SAVE_NAME changes silently and the old save loads anyway. That
        # failure is invisible unless you read the container log.
        res = compose("up", "-d", "--force-recreate", save_name=name)
        log(f"load rc={res.returncode} {res.stderr.strip()[:200]}")
        return

    log(f"ignored unknown command: {payload!r}")


def main() -> int:
    cmd = [
        "mosquitto_sub",
        "-h", os.environ["MQTT_HOST"],
        "-p", os.environ.get("MQTT_PORT", "1883"),
        "-u", os.environ["MQTT_USER"],
        "-P", os.environ["MQTT_PASSWORD"],
        "-t", TOPIC_CMD,
    ]
    log(f"subscribing to {TOPIC_CMD}")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    assert proc.stdout is not None
    for line in proc.stdout:
        try:
            handle(line)
        except Exception as exc:
            log(f"command failed: {exc}")
    return proc.wait()


if __name__ == "__main__":
    sys.exit(main())
