#!/usr/bin/env python3
"""Live-Test des ECHTEN Agenten (agent.py) gegen die echte Bridge.

Ersetzt nur das WeChat-Backend durch einen Fake (wcferry gibt es nur unter
Windows). Damit wird der komplette Agent-Code getestet: Verbindung + Auth,
config, request/response, Event-Push mit MXID und Sendeauftraege.

Aufruf:  python3 fake_agent_live.py <LISTEN_SECRET> [EVENT_DELAY]
"""
import asyncio
import json
import sys
import threading
import time

import protocol
import wc_backend
from agent import Agent

SECRET = sys.argv[1]
EVENT_DELAY = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0

SELF = "wxid_livefake"
PEER = "wxid_livepeer"


class FakeBackend(wc_backend.WcBackend):
    def __init__(self, workdir, on_message):
        super().__init__(workdir, on_message)
        self._self = SELF

    # lifecycle: kein wcferry, kein Pump
    def start(self):
        pass

    def stop(self):
        pass

    def is_login(self):
        return True

    def get_self(self):
        return protocol.UserInfo(id=SELF, name="Live Fake")

    def get_user_info(self, wxid):
        return protocol.UserInfo(id=wxid, name="Live Peer")

    def get_friend_list(self):
        return [protocol.UserInfo(id=PEER, name="Live Peer")]

    def get_group_list(self):
        return []

    def get_group_info(self, wxid):
        return protocol.GroupInfo(id=wxid, members=[SELF, PEER])

    def get_group_members(self, wxid):
        return [SELF, PEER]

    def get_group_member_nickname(self, group, wxid):
        return "Nick"

    def send_event(self, event):
        print("LIVEAGENT_SEND type=%s chat=%s content=%r" %
              (event.type, event.chat.id, event.content), flush=True)


def main():
    cfg = {
        "bridge": {"addr": "ws://127.0.0.1:20002", "secret": SECRET, "ping_interval": 30},
        "workdir": "/tmp/liveagent",
        "log_level": "info",
    }
    a = Agent(cfg)
    a.backend = FakeBackend(cfg["workdir"], a.push_event)

    def pusher():
        time.sleep(EVENT_DELAY)
        ev = protocol.Event(
            id="live-1", timestamp=int(time.time() * 1000),
            from_user=protocol.User(id=PEER, username="Live Peer"),
            chat=protocol.Chat(id=SELF, type=protocol.CHAT_PRIVATE),
            type=protocol.EVENT_TEXT,
            content="Live-Test: Nachricht aus dem echten Agent-Code")
        a.push_event(ev)
        print("LIVEAGENT_PUSHED", flush=True)

    threading.Thread(target=pusher, daemon=True).start()
    asyncio.run(a.connect_loop())


if __name__ == "__main__":
    main()
