#!/bin/bash
# Wake-on-join watcher for the kernel-DNAT gateway.
#
# The DNAT rules forward game traffic at line rate, but a DNAT can't wake a
# powered-off server -- packets to a down host are just dropped. This watches
# the nftables `fjoin` counter (which increments on every packet to udp/34197,
# BEFORE the drop) and, when it grows while the game server is unreachable,
# fires the HA wake webhook. Decouples throughput (kernel) from wake (poll).
#
# WARNING: never "health-check" this by sending a packet to udp/34197 -- that
# increments the counter and, if the server is down, triggers a wake. Same trap
# the old Python relay carried. Check the systemd unit, not the port.
set -u
[ -r /opt/factorio-gateway/.env ] && . /opt/factorio-gateway/.env
SERVER_HOST="${SERVER_HOST:-192.168.0.41}"
WAKE_COOLDOWN="${WAKE_COOLDOWN:-300}"
POLL="${POLL:-8}"

read_counter() {
    # "packets 123 bytes 4567" -> 123
    nft list counter ip factorionat fjoin 2>/dev/null | awk '/packets/{print $2; exit}'
}

last="$(read_counter)"; last="${last:-0}"
last_wake=0
logger -t factorio-wake-watch "started (server=$SERVER_HOST cooldown=${WAKE_COOLDOWN}s poll=${POLL}s)"

while true; do
    sleep "$POLL"
    cur="$(read_counter)"; cur="${cur:-0}"
    # only act on new join traffic
    [ "$cur" -le "$last" ] && { last="$cur"; continue; }
    last="$cur"
    # server already up? then this is normal gameplay, nothing to do
    ping -c1 -W1 "$SERVER_HOST" >/dev/null 2>&1 && continue
    # server down + fresh traffic = someone is trying to join -> wake it
    now="$(date +%s)"
    [ $((now - last_wake)) -lt "$WAKE_COOLDOWN" ] && continue
    if curl -s -m 10 -X POST -H 'Content-Type: application/json' -d '{}' "$HA_WEBHOOK_URL" >/dev/null; then
        logger -t factorio-wake-watch "join while server down -> wake webhook fired"
        last_wake="$now"
    else
        logger -t factorio-wake-watch "wake webhook POST FAILED"
    fi
done
