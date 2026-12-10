#!/usr/bin/env python3
"""Publish Factorio server status to MQTT for Home Assistant.

Two topics, deliberately separate:

  factorio/players_online  plain int, retained
      Drives binary_sensor.hpbigboy_factorio_active, which gates HPBigBoy's
      shutdown. This topic's contract MUST NOT change -- the power automation
      depends on it.

  factorio/status          JSON, retained
      Dashboard-only extras: current save, available saves, save age,
      container state. Safe to evolve.

Fails CLOSED on the player count: if we cannot reach RCON we publish NOTHING
to players_online, so the retained value goes stale and expires rather than
dropping to a false 0 that would sleep the machine mid-game.
"""

import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

RCON_HOST = os.environ.get("RCON_HOST", "127.0.0.1")
RCON_PORT = int(os.environ.get("RCON_PORT", "27015"))
BASE = Path(os.environ.get("FACTORIO_BASE", "/opt/factorio-server"))
RCON_PW_FILE = BASE / "data/config/rconpw"
SAVES_DIR = BASE / "data/saves"
ENV_FILE = BASE / ".env"

TOPIC_PLAYERS = "factorio/players_online"
TOPIC_STATUS = "factorio/status"

SERVERDATA_AUTH = 3
SERVERDATA_EXECCOMMAND = 2


def rcon_packet(pkt_id: int, pkt_type: int, body: str) -> bytes:
    payload = struct.pack("<ii", pkt_id, pkt_type) + body.encode("utf8") + b"\x00\x00"
    return struct.pack("<i", len(payload)) + payload


def rcon_read(sock: socket.socket) -> tuple[int, int, str]:
    raw_len = sock.recv(4)
    if len(raw_len) < 4:
        raise ConnectionError("short read on packet length")
    (length,) = struct.unpack("<i", raw_len)
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise ConnectionError("connection closed mid-packet")
        data += chunk
    pkt_id, pkt_type = struct.unpack("<ii", data[:8])
    return pkt_id, pkt_type, data[8:-2].decode("utf8", "replace")


def query_player_count() -> int:
    password = RCON_PW_FILE.read_text().strip()
    with socket.create_connection((RCON_HOST, RCON_PORT), timeout=10) as sock:
        sock.sendall(rcon_packet(1, SERVERDATA_AUTH, password))
        pkt_id, _, _ = rcon_read(sock)
        if pkt_id == -1:
            raise PermissionError("RCON auth rejected")
        sock.sendall(rcon_packet(2, SERVERDATA_EXECCOMMAND, "/players online"))
        _, _, body = rcon_read(sock)
    match = re.search(r"\((\d+)\)", body)
    if not match:
        raise ValueError(f"could not parse player count from: {body!r}")
    return int(match.group(1))


def mqtt_pub(topic: str, message: str) -> None:
    subprocess.run(
        [
            "mosquitto_pub",
            "-h", os.environ["MQTT_HOST"],
            "-p", os.environ.get("MQTT_PORT", "1883"),
            "-u", os.environ["MQTT_USER"],
            "-P", os.environ["MQTT_PASSWORD"],
            "-t", topic,
            "-m", message,
            "-r",
        ],
        check=True, capture_output=True, timeout=15,
    )


def current_save() -> str:
    for line in ENV_FILE.read_text().splitlines():
        if line.startswith("SAVE_NAME="):
            return line.split("=", 1)[1].strip()
    return "unknown"


def container_state() -> str:
    try:
        out = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Status}}", "factorio"],
            capture_output=True, text=True, timeout=15,
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def main() -> int:
    rc = 0

    # --- players: fail closed ---
    # 2026-12-11: a STOPPED container (HA idle stop) is not a failure -- nobody
    # can be online, so 0 is the truth. Only a running-but-silent server keeps
    # the fail-closed "publish nothing" behaviour.
    try:
        if container_state() in ("exited", "created"):
            count = 0
        else:
            count = query_player_count()
        mqtt_pub(TOPIC_PLAYERS, str(count))
    except Exception as exc:
        print(f"player count unavailable, publishing nothing: {exc}", file=sys.stderr)
        count = None
        rc = 1

    # --- status: best effort, never blocks the players topic ---
    try:
        saves = sorted(
            p.stem for p in SAVES_DIR.glob("*.zip") if not p.name.startswith("_")
        )
        active = current_save()
        active_path = SAVES_DIR / f"{active}.zip"
        if active_path.exists():
            mtime = active_path.stat().st_mtime
            age = int(time.time() - mtime)
            mtime_iso = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mtime))
        else:
            age, mtime_iso = None, None

        mqtt_pub(TOPIC_STATUS, json.dumps({
            "players": count,
            "current_save": active,
            "saves": saves,
            "save_age_seconds": age,
            "save_modified": mtime_iso,
            "container": container_state(),
        }))
    except Exception as exc:
        print(f"status publish failed: {exc}", file=sys.stderr)
        rc = rc or 2

    return rc


if __name__ == "__main__":
    sys.exit(main())
