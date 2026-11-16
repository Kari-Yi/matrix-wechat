#!/usr/bin/env python3
"""Mock-Agent fuer den Bridge-Integrationstest (ohne WeChat/wcferry).

Verbindet sich wie der echte Agent per WebSocket (Authorization: Basic <secret>)
mit der Bridge, beantwortet Requests (connect/is_login/get_self/...) und pusht
danach ein simuliertes WeChat-Text-Event. Damit laesst sich die komplette
Kette Agent->Bridge->Synapse->Matrix testen (inkl. MXID-Event-Routing).

Aufruf:  python3 mock_agent.py <LISTEN_SECRET> [EMIT_DELAY]
"""
import asyncio
import json
import sys
import time

import websockets

SECRET = sys.argv[1]
EMIT_DELAY = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
URL = "ws://127.0.0.1:20002"

SELF = "wxid_mockself"
PEER = "wxid_mockpeer"

state = {"mxid": "", "emitted": False}


def text_event():
    return {
        "id": "mockmsg-1",
        "timestamp": int(time.time() * 1000),
        "from": {"id": PEER, "username": "Mock Peer"},
        "chat": {"id": SELF, "type": 0},
        "type": 0,
        "content": "Hallo aus dem Mock-Agent (Bridge-Pipeline-Test)",
    }


async def emit(ws):
    if EMIT_DELAY <= 0:
        return
    await asyncio.sleep(EMIT_DELAY)
    out = {
        "id": 0,
        "mxid": state["mxid"],
        "type": 0,
        "data": {"type": 0, "data": text_event()},
    }
    await ws.send(json.dumps(out))
    state["emitted"] = True
    print("event emitted for mxid=%s" % state["mxid"], flush=True)


async def handle_request(ws, msg):
    req = msg.get("data") or {}
    t = req.get("type")
    if msg.get("mxid"):
        state["mxid"] = msg["mxid"]
    if t == 0:   # event: bridge asks us to send something to WeChat
        ev = req.get("data") or {}
        print("SEND_EVENT type=%s chat=%s content=%r" %
              (ev.get("type"), (ev.get("chat") or {}).get("id"), ev.get("content")), flush=True)
        resp = {"type": t, "data": {
            "id": "mocksent-1", "timestamp": int(time.time() * 1000),
            "from": {"id": SELF}, "chat": ev.get("chat") or {"id": SELF, "type": 0},
            "type": ev.get("type", 0), "content": ev.get("content", "")}}
    elif t == 1:   # connect
        resp = {"type": t}
    elif t == 4:  # is_login
        resp = {"type": t, "data": True}
    elif t == 5:  # get_self
        resp = {"type": t, "data": {"id": SELF, "name": "Mock Self", "avatar": ""}}
    elif t == 6:  # get_user_info
        resp = {"type": t, "data": {"id": PEER, "name": "Mock Peer", "avatar": ""}}
    elif t == 7:  # get_group_info
        gid = (req.get("data") or [""])[0]
        resp = {"type": t, "data": {"id": gid, "name": "Mock Group", "members": [SELF, PEER]}}
    elif t == 8:  # get_group_members
        resp = {"type": t, "data": [SELF, PEER]}
    elif t == 9:  # get_group_member_nickname
        resp = {"type": t, "data": "Nick"}
    elif t == 10:  # get_friend_list
        resp = {"type": t, "data": [{"id": PEER, "name": "Mock Peer", "avatar": ""}]}
    elif t == 11:  # get_group_list
        resp = {"type": t, "data": []}
    else:
        resp = {"type": t}
    out = {"id": msg.get("id"), "mxid": msg.get("mxid", ""), "type": 1, "data": resp}
    await ws.send(json.dumps(out))


async def main():
    async with websockets.connect(URL, additional_headers={"Authorization": "Basic " + SECRET}) as ws:
        print("mock agent connected", flush=True)
        asyncio.create_task(emit(ws))
        try:
            async for raw in ws:
                msg = json.loads(raw)
                if msg.get("type") == 0:
                    await handle_request(ws, msg)
        except websockets.ConnectionClosed:
            print("connection closed", flush=True)
        print("emitted=%s mxid=%s" % (state["emitted"], state["mxid"]), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
