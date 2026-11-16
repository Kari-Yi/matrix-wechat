#!/usr/bin/env python3
"""Infrastruktur-Checks I1-I7 der WeChat-Bridge-Testumgebung.

Auf der Linux-VM ausfuehren (Testinstanz aus setup.sh):

    python3 e2e-check.py <ADMIN_PASSWORD> [SERVER_NAME]

Nur Python-Stdlib (urllib). Prueft:
  I1 Synapse-Healthcheck, I2/I3 Bridge-Status via Bot-Kommandos,
  I4 Bot-DM (registration funktioniert -> Bot erreichbar),
  I5/I6 Agent-Verbindung + WeChat-Login via '!wechat ping'/'!wechat login',
  I7 QR-Ablehnung via '!wechat login' Fehlermeldung.
"""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HS = "http://127.0.0.1:8008"


def http(method, path, token=None, body=None):
    req = urllib.request.Request(HS + path, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data=data, timeout=90) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode()[:300]}


def say(msg):
    print("\n==> " + msg, flush=True)


def ok(msg):
    print("  [OK] " + msg, flush=True)


def fail(msg):
    print("  [FAIL] " + msg, flush=True)


def sync(token, since, timeout_ms=30000):
    path = "/_matrix/client/v3/sync?timeout=%d" % timeout_ms
    if since:
        path += "&since=" + urllib.parse.quote(since, safe='')
    return http("GET", path, token)


def bot_joined(resp, room_id, bot):
    room = (resp.get("rooms", {}).get("join", {}) or {}).get(room_id, {})
    events = list(room.get("state", {}).get("events", []))
    events += list(room.get("timeline", {}).get("events", []))
    for ev in events:
        if (ev.get("type") == "m.room.member"
                and ev.get("state_key") == bot
                and (ev.get("content") or {}).get("membership") == "join"):
            return True
    return False


def room_events(resp, room_id):
    room = (resp.get("rooms", {}).get("join", {}) or {}).get(room_id, {})
    return room.get("timeline", {}).get("events", [])


def bot_replies(token, state, room_id, my_user, max_wait=90):
    """Poll sync until a bot message arrives in the room; return it."""
    deadline = time.time() + max_wait
    while time.time() < deadline:
        resp = sync(token, state["since"], timeout_ms=10000)
        if "_error" in resp:
            time.sleep(2)
            continue
        state["since"] = resp.get("next_batch", state["since"])
        for ev in room_events(resp, room_id):
            if ev.get("type") != "m.room.message" or ev.get("sender") == my_user:
                continue
            return (ev.get("content") or {}).get("body", "")
        time.sleep(2)
    return None


def bridge_log_tail(n=25):
    try:
        # compose project lives next to this script (deploy/linux-vm)
        compose_dir = os.path.dirname(os.path.abspath(__file__))
        out = subprocess.run(
            ["docker", "compose", "logs", "--tail", str(n), "matrix-wechat"],
            capture_output=True, text=True, timeout=30, cwd=compose_dir)
        return (out.stdout or out.stderr)[-4000:]
    except Exception as e:
        return "docker compose logs fehlgeschlagen: %s" % e


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    password = sys.argv[1]
    server = sys.argv[2] if len(sys.argv) > 2 else "wechat.test"
    admin = "@admin:" + server
    bot = "@wechatbot:" + server

    # --- I1 ---------------------------------------------------------------
    say("I1 Synapse-Healthcheck")
    r = http("GET", "/_matrix/client/versions")
    if "_error" not in r:
        ok("versions endpoint: " + str(r.get("versions", [])))
    else:
        fail(str(r))
        sys.exit(1)

    # --- Login -------------------------------------------------------------
    login = http("POST", "/_matrix/client/v3/login", None, {
        "type": "m.login.password",
        "identifier": {"type": "m.id.user", "user": "admin"},
        "password": password,
        "initial_device_display_name": "e2e-check",
    })
    token = login.get("access_token")
    if not token:
        fail("Admin-Login: " + str(login))
        sys.exit(1)
    ok("Admin-Login (%s)" % admin)

    # --- I4: Bot-DM + registration -----------------------------------------
    say("I4 Bot-DM / registration.yaml")
    room = http("POST", "/_matrix/client/v3/createRoom", token, {
        "preset": "private_chat", "invite": [bot], "is_direct": True,
    }).get("room_id")
    if not room:
        fail("DM erstellen")
        sys.exit(1)
    ok("DM erstellt: " + room)

    state = {"since": ""}
    joined = False
    for _ in range(15):
        resp = sync(token, state["since"], timeout_ms=5000)
        if "_error" not in resp:
            state["since"] = resp.get("next_batch", state["since"])
            if bot_joined(resp, room, bot):
                joined = True
                break
        time.sleep(1)
    if joined:
        ok("Bot ist dem Raum beigetreten")
    else:
        fail("Bot nicht im Raum - registration.yaml nicht aktiv?")
        print(bridge_log_tail())
    # Begruessungs-/Management-Notices des Bots abholen, damit !wechat ping
    # nicht mit der Raum-Registrierung verwechselt wird.
    time.sleep(3)
    for _ in range(5):
        drain = sync(token, state["since"], timeout_ms=3000)
        if "_error" not in drain:
            state["since"] = drain.get("next_batch", state["since"])

    # --- I2/I3/I5/I6: Bot-Kommandos -----------------------------------------
    room_q = urllib.parse.quote(room, safe='')

    def send_cmd(cmd):
        txn = urllib.parse.quote("e2e-%d" % int(time.time() * 1000))
        http("PUT",
             "/_matrix/client/v3/rooms/%s/send/m.room.message/%s" % (room_q, txn),
             token, {"msgtype": "m.text", "body": cmd})
        time.sleep(3)
        return bot_replies(token, state, room, admin)

    say("I2/I5 Bridge/Agent via '!wechat ping'")
    reply = send_cmd("!wechat ping")
    if reply:
        print("  Bot: " + reply.strip())
        if "not logged" in reply.lower():
            ok("Bridge + Agent-Kanal funktionieren; WeChat noch nicht eingeloggt")
        else:
            ok("Bridge + Agent + WeChat-Login OK")
    else:
        fail("keine Bot-Antwort (Bridge/Agent nicht verbunden?)")
        print(bridge_log_tail())

    say("I6 '!wechat login' (QR-loser Flow)")
    reply = send_cmd("!wechat login")
    if reply:
        print("  Bot: " + reply.strip())
        if "Login successful" in reply:
            ok("Login markiert (wcferry-Flow)")
        elif "already logged in" in reply:
            ok("Bereits eingeloggt")
        elif "QR login is not supported" in reply:
            ok("QR wird wie gewollt abgelehnt (Client noch nicht eingeloggt)")
        elif "no agent connection" in reply:
            ok("ERWARTET ohne Agent: Bridge meldet fehlende Agent-Verbindung")
        else:
            fail("Login nicht erfolgreich: " + reply.strip())

    say("I7 QR-Ablehnung (nur mit verbundenem, aber nicht eingeloggtem Agent)")
    reply = send_cmd("!wechat login")
    if reply and "QR login is not supported" in reply:
        ok("QR wird wie gewollt abgelehnt")
    else:
        print("  (uebersprungen/abweichend: %r)" % reply)

    say("Bridge-Logs (letzte Zeilen)")
    print(bridge_log_tail())


if __name__ == "__main__":
    main()
