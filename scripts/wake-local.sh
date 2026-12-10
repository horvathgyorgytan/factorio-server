#!/bin/bash
# Wake-on-join for the Factorio container (runs on the game LXC, CT 141).
#
# Watches the nft counter `fjoin` (packets to udp/34197). If it grows while
# the container is not running, `docker start factorio`. Cooldown after an
# intentional stop (command-agent writes /run/factorio-stopped-at), because
# the last player's client keeps sending for a while after leaving.
#
# A plain `docker start` keeps the container's environment, i.e. the save that
# was running before the stop -- exactly what we want here.
set -u
POLL="${POLL:-5}"
COOLDOWN="${COOLDOWN:-180}"
CONTAINER="${CONTAINER:-factorio}"

read_counter() {
    nft list counter inet facwake fjoin 2>/dev/null | awk '/packets/{print $2; exit}'
}

last="$(read_counter)"; last="${last:-0}"
logger -t factorio-wake "started (poll=${POLL}s cooldown=${COOLDOWN}s)"

while true; do
    sleep "$POLL"
    cur="$(read_counter)"; cur="${cur:-0}"
    [ "$cur" -le "$last" ] && { last="$cur"; continue; }
    last="$cur"
    st="$(docker inspect -f '{{.State.Status}}' "$CONTAINER" 2>/dev/null)"
    [ "$st" = "running" ] || [ "$st" = "restarting" ] && continue
    stopped_at="$(cat /run/factorio-stopped-at 2>/dev/null || echo 0)"
    [ $(( $(date +%s) - stopped_at )) -lt "$COOLDOWN" ] && continue
    if docker start "$CONTAINER" >/dev/null 2>&1; then
        logger -t factorio-wake "join traffic while stopped -> container started"
    else
        logger -t factorio-wake "docker start FAILED"
    fi
done
