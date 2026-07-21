#!/usr/bin/env python3
"""[RETIRED 2026-07-21] UDP wake-catcher + relay for the Factorio server.

Replaced by kernel-level nftables DNAT (factorio-nat.nft) + wake-watch.sh:
the single-threaded Python data relay capped the map download at ~1 MB/s on
the Celeron. Kept here for reference only; the service is disabled.

ORIGINAL DOC:
UDP wake-catcher + relay for the Factorio server.

HPBigBoy sleeps. A sleeping machine answers nothing, so something always-on
has to notice that someone is trying to join. This is the UDP equivalent of
the nginx-proxy cold-wake that already fronts Jellyfin.

Flow:
  friend's client -> this relay (always-on) -> HPBigBoy:34197
  On any packet, fire the HA webhook (rate-limited) -> HA presses WoL.
  While HPBigBoy is down the forwarded packets simply drop; the client times
  out, the friend waits ~10 min and reconnects to a running server.

WARNING -- read before adding any monitoring to this service:
Never health-check this by SENDING A PACKET to port 34197. Any packet fires
the wake webhook, so an HTTP/UDP probe on a timer would wake HPBigBoy forever
and it would never sleep again. Check the systemd unit or a TCP port instead.
This exact mistake was already made once with the Jellyfin nginx probe.
"""

import logging
import os
import socket
import threading
import time
import urllib.request

LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "34197"))
SERVER_HOST = os.environ.get("SERVER_HOST", "192.168.0.41")
SERVER_PORT = int(os.environ.get("SERVER_PORT", "34197"))

HA_WEBHOOK_URL = os.environ["HA_WEBHOOK_URL"]
WAKE_COOLDOWN = int(os.environ.get("WAKE_COOLDOWN", "300"))  # 5 min between wakes
SESSION_TIMEOUT = 120  # forget an idle client after this long

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("wake-catcher")

_last_wake = 0.0
_wake_lock = threading.Lock()


def fire_wake() -> None:
    """POST the HA webhook, at most once per WAKE_COOLDOWN.

    Rate limiting matters: a connecting Factorio client retries several times
    per second. Without the cooldown one join attempt would hammer HA with
    hundreds of webhook calls.
    """
    global _last_wake
    with _wake_lock:
        now = time.time()
        if now - _last_wake < WAKE_COOLDOWN:
            return
        _last_wake = now

    try:
        req = urllib.request.Request(HA_WEBHOOK_URL, data=b"{}", method="POST")
        req.add_header("Content-Type", "application/json")
        urllib.request.urlopen(req, timeout=10).close()
        log.info("wake webhook fired")
    except Exception as exc:
        log.error("wake webhook FAILED: %s", exc)


class Session:
    """One client's private upstream socket, so replies route back correctly."""

    def __init__(self, client_addr, listen_sock):
        self.client_addr = client_addr
        self.listen_sock = listen_sock
        self.upstream = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.upstream.settimeout(1.0)
        self.last_seen = time.time()
        self.alive = True
        threading.Thread(target=self._pump_replies, daemon=True).start()

    def send_upstream(self, data: bytes) -> None:
        self.last_seen = time.time()
        try:
            self.upstream.sendto(data, (SERVER_HOST, SERVER_PORT))
        except OSError:
            pass  # server asleep — expected, the wake is already in flight

    def _pump_replies(self) -> None:
        while self.alive:
            try:
                data, _ = self.upstream.recvfrom(65535)
            except socket.timeout:
                if time.time() - self.last_seen > SESSION_TIMEOUT:
                    self.alive = False
                continue
            except OSError:
                self.alive = False
                continue
            self.last_seen = time.time()
            self.listen_sock.sendto(data, self.client_addr)
        self.upstream.close()


def main() -> None:
    listen_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    listen_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listen_sock.bind(("0.0.0.0", LISTEN_PORT))
    log.info("relaying udp/%d -> %s:%d", LISTEN_PORT, SERVER_HOST, SERVER_PORT)

    sessions: dict[tuple, Session] = {}

    while True:
        data, client_addr = listen_sock.recvfrom(65535)
        fire_wake()

        session = sessions.get(client_addr)
        if session is None or not session.alive:
            session = Session(client_addr, listen_sock)
            sessions[client_addr] = session
        session.send_upstream(data)

        # Reap dead sessions so a long-running relay does not leak sockets.
        if len(sessions) > 16:
            for addr in [a for a, s in sessions.items() if not s.alive]:
                sessions.pop(addr, None)


if __name__ == "__main__":
    main()
