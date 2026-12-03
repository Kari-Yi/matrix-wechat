#!/usr/bin/env python3
"""Verifiziert, ob das Mock-Agent-Event in Matrix angekommen ist."""
import json
import sys
import urllib.request

HS = "http://127.0.0.1:8008"
if len(sys.argv) < 2:
    sys.exit("usage: verify_mock.py <ADMIN_PASSWORD>")
PASS = sys.argv[1]


def req(method, path, token=None, body=None):
    r = urllib.request.Request(HS + path, method=method)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", "Bearer " + token)
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(r, data=data, timeout=60) as resp:
        raw = resp.read().decode()
        return json.loads(raw) if raw else {}


tok = req("POST", "/_matrix/client/v3/login", None, {
    "type": "m.login.password",
    "identifier": {"type": "m.id.user", "user": "admin"},
    "password": PASS,
    "initial_device_display_name": "mock-verify",
})["access_token"]
print("login ok")

s = req("GET", "/_matrix/client/v3/sync?timeout=15000&filter={\"room\":{\"timeline\":{\"limit\":10}}}", tok)
found = False
for room_id, room in (s.get("rooms", {}).get("join", {}) or {}).items():
    events = room.get("timeline", {}).get("events", [])
    msgs = [e for e in events if e.get("type") == "m.room.message"]
    if not msgs:
        continue
    print("ROOM", room_id, "messages:", len(msgs))
    for ev in msgs[-3:]:
        body = (ev.get("content") or {}).get("body", "")
        print("   ", ev.get("sender"), "->", repr(body)[:120])
        if "Mock-Agent" in body:
            found = True
print("MOCK_MESSAGE_FOUND" if found else "MOCK_MESSAGE_NOT_FOUND")
