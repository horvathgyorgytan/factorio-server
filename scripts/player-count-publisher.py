#!/usr/bin/env python3
"""Publish Factorio's online-player count to MQTT for Home Assistant.

HA uses this to decide whether HPBigBoy may go back to sleep. Runs every
60s from a systemd timer. Pure stdlib RCON (the protocol is trivial) so the
LXC needs no pip packages -- only mosquitto-clients for the publish.

Fails CLOSED: if we cannot determine the player count we publish nothing and
exit non-zero, leaving the previous retained value to expire. We never
publish "0" on an error, because a false 0 would let HA shut the machine
down underneath two people who are mid-game.
"""

import os
import re
import socket
import struct
import subprocess
import sys

RCON_HOST = os.environ.get("RCON_HOST", "127.0.0.1")
RCON_PORT = int(os.environ.get("RCON_PORT", "27015"))
RCON_PW_FILE = os.environ.get("RCON_PW_FILE", "/opt/factorio-server/data/config/rconpw")

TOPIC = "factorio/players_online"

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
    with open(RCON_PW_FILE) as fh:
        password = fh.read().strip()

    with socket.create_connection((RCON_HOST, RCON_PORT), timeout=10) as sock:
        sock.sendall(rcon_packet(1, SERVERDATA_AUTH, password))
        pkt_id, _, _ = rcon_read(sock)
        if pkt_id == -1:
            raise PermissionError("RCON auth rejected")

        sock.sendall(rcon_packet(2, SERVERDATA_EXECCOMMAND, "/players online"))
        _, _, body = rcon_read(sock)

    # "Online players (2):" -- the count is authoritative; the name list is not
    # (players with odd characters can break naive line counting).
    match = re.search(r"\((\d+)\)", body)
    if not match:
        raise ValueError(f"could not parse player count from: {body!r}")
    return int(match.group(1))


def publish(count: int) -> None:
    cmd = [
        "mosquitto_pub",
        "-h", os.environ["MQTT_HOST"],
        "-p", os.environ.get("MQTT_PORT", "1883"),
        "-u", os.environ["MQTT_USER"],
        "-P", os.environ["MQTT_PASSWORD"],
        "-t", TOPIC,
        "-m", str(count),
        "-r",  # retained: HA gets the value immediately on restart
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=15)


def main() -> int:
    try:
        count = query_player_count()
    except Exception as exc:
        print(f"player count unavailable, publishing nothing: {exc}", file=sys.stderr)
        return 1

    try:
        publish(count)
    except Exception as exc:
        print(f"MQTT publish failed: {exc}", file=sys.stderr)
        return 2

    print(f"published {TOPIC}={count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
