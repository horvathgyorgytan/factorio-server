#!/usr/bin/env python3
"""Append/replace the Factorio view on the HA mobile dashboard.

Run after editing dashboard-card.yaml to push the change live:
    python3 ha/add-dashboard-view.py

Goes through HA rather than editing .storage/lovelace.mobile_dashboard directly:
HA keeps lovelace configs in memory and would flush its own copy over a
hand-edited file. This is the same reason the Z2M notes warn against editing
core.entity_registry by hand while HA runs.

Idempotent: if a view with path 'factorio' already exists it is REPLACED, so
re-running never produces duplicates.
"""
import json
import sys
import yaml
import websocket

HA_WS = "ws://192.168.0.7:8123/api/websocket"
DASHBOARD = "mobile-dashboard"
CARD_YAML = "/var/home/gyuri/workspace/factorio-server/ha/dashboard-card.yaml"
BACKUP = "/var/mnt/config/backups/lovelace.mobile_dashboard.bak-20260719-factorio.json"

token = open("/home/gyuri/.config/ha-token").read().strip()
ws = websocket.create_connection(HA_WS, timeout=20)
_id = 0


def call(msg):
    global _id
    _id += 1
    msg["id"] = _id
    ws.send(json.dumps(msg))
    while True:
        resp = json.loads(ws.recv())
        if resp.get("id") == _id and resp.get("type") == "result":
            return resp


# auth handshake
assert json.loads(ws.recv())["type"] == "auth_required"
ws.send(json.dumps({"type": "auth", "access_token": token}))
auth = json.loads(ws.recv())
if auth.get("type") != "auth_ok":
    sys.exit(f"auth failed: {auth}")
print("authenticated")

res = call({"type": "lovelace/config", "url_path": DASHBOARD})
if not res.get("success"):
    sys.exit(f"could not read dashboard: {res.get('error')}")
config = res["result"]
views = config.get("views", [])
print(f"current views: {[v.get('title') or v.get('path') for v in views]}")

with open(BACKUP, "w") as fh:
    json.dump(config, fh, indent=2, ensure_ascii=False)
print(f"backup written: {BACKUP}")

new_view = yaml.safe_load(open(CARD_YAML))
if isinstance(new_view, list):
    new_view = new_view[0]

existing = next((i for i, v in enumerate(views) if v.get("path") == "factorio"), None)
if existing is not None:
    views[existing] = new_view
    print(f"replaced existing 'factorio' view at index {existing}")
else:
    views.append(new_view)
    print(f"appended 'factorio' view at index {len(views) - 1}")

config["views"] = views
res = call({"type": "lovelace/config/save", "url_path": DASHBOARD, "config": config})
if not res.get("success"):
    sys.exit(f"SAVE FAILED: {res.get('error')}")
print("saved")

verify = call({"type": "lovelace/config", "url_path": DASHBOARD})["result"]
titles = [v.get("title") or v.get("path") for v in verify.get("views", [])]
print(f"views now: {titles}")
print("VERIFIED" if any(v.get("path") == "factorio" for v in verify["views"]) else "NOT FOUND")
ws.close()
