"""Agent-level tests: event routing uses the bridge user's MXID.

The bridge routes pushed events by the message MXID field (see the bridge's
internal/wechat/service.go). These tests pin that the agent learns the MXID
from incoming requests, echoes it in responses, and attaches it to pushed
events.
"""

import asyncio
import json
import os
import sys
import threading
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# agent.py imports yaml at module level; provide a minimal stub so these
# tests run without PyYAML installed (load_config is not under test here).
if "yaml" not in sys.modules:
    yaml_stub = types.ModuleType("yaml")
    yaml_stub.safe_load = lambda data: {}
    sys.modules["yaml"] = yaml_stub

import protocol  # noqa: E402
import agent  # noqa: E402


class FakeWS:
    def __init__(self):
        self.sent = []

    async def send(self, text):
        self.sent.append(text)


def make_agent():
    return agent.Agent({
        "bridge": {"addr": "ws://127.0.0.1:20002", "secret": "s", "ping_interval": 30},
        "workdir": "./agent-data-test",
        "log_level": "warning",
    })


def make_text_event():
    return protocol.Event(
        id="77", timestamp=1700000000000,
        from_user=protocol.User(id="wxid_peer"),
        chat=protocol.Chat(id="wxid_peer", type=protocol.CHAT_PRIVATE),
        type=protocol.EVENT_TEXT, content="hallo")


class TestAgentMxidRouting(unittest.TestCase):
    def test_render_qr_png(self):
        png = agent.render_qr_png("https://weixin.qq.com/x/example")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(png), 100)

    def test_connect_allows_logged_out_qr_flow(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.is_login.return_value = False
        resp = a.process_request("@admin:wechat.test", protocol.Request(type=protocol.REQ_CONNECT))
        self.assertIsNone(resp.error)

    def test_send_event_response_uses_real_wechat_message_id(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.send_event.return_value = "998877"
        request = protocol.Request(type=protocol.REQ_EVENT, data=make_text_event())

        resp = a.process_request("@admin:wechat.test", request)

        self.assertEqual(resp.data.id, "998877")
        a.backend.send_event.assert_called_once_with(request.data)

    def test_send_event_response_keeps_missing_wechat_id_empty(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.send_event.return_value = ""

        resp = a.process_request(
            "@admin:wechat.test",
            protocol.Request(type=protocol.REQ_EVENT, data=make_text_event()))

        self.assertEqual(resp.data.id, "")

    def test_login_qr_returns_png(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.is_login.return_value = False
        a.backend.get_login_qr.return_value = "https://weixin.qq.com/x/example"
        png = b"\x89PNG\r\n\x1a\nqr"
        with mock.patch.object(agent, "try_resume_saved_login", return_value=False), \
             mock.patch.object(agent, "render_qr_png", return_value=png) as render:
            resp = a.process_request("@admin:wechat.test", protocol.Request(type=protocol.REQ_LOGIN_QR))
        render.assert_called_once_with("https://weixin.qq.com/x/example")
        self.assertEqual(resp.data, png)
        self.assertIsNone(resp.error)

    def test_login_qr_captures_visible_window_when_payload_is_missing(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.is_login.return_value = False
        a.backend.get_login_qr.return_value = ""
        png = b"\x89PNG\r\n\x1a\nwindow"
        with mock.patch.object(agent, "try_resume_saved_login", return_value=False), \
             mock.patch.object(agent, "capture_wechat_login_png", return_value=png) as capture:
            resp = a.process_request("@admin:wechat.test", protocol.Request(type=protocol.REQ_LOGIN_QR))
        capture.assert_called_once_with()
        self.assertEqual(resp.data, png)
        self.assertIsNone(resp.error)

    def test_login_qr_resumes_remembered_account_without_qr(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.get_login_qr.return_value = ""
        a.backend.is_login.side_effect = [False, True]
        with mock.patch.object(agent, "try_resume_saved_login", return_value=True) as resume:
            resp = a.process_request("@admin:wechat.test", protocol.Request(type=protocol.REQ_LOGIN_QR))
        resume.assert_called_once_with()
        a.backend.ensure_receiving.assert_called_once_with()
        self.assertEqual(resp.data, b"")
        self.assertIsNone(resp.error)

    def test_login_qr_explains_phone_confirmation(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.get_login_qr.return_value = ""
        a.backend.is_login.return_value = False
        with mock.patch.object(agent, "try_resume_saved_login", return_value=True), \
             mock.patch.object(agent.time, "sleep", side_effect=AssertionError("blocking login")):
            resp = a.process_request("@admin:wechat.test", protocol.Request(type=protocol.REQ_LOGIN_QR))
        self.assertEqual(resp.error.code, "LOGIN_CONFIRMATION_REQUIRED")
        self.assertIn("Confirm the login on your phone", resp.error.message)
        a.backend.is_login.return_value = True
        with mock.patch.object(agent, "try_resume_saved_login") as resume:
            retry = a.process_request("@admin:wechat.test", protocol.Request(type=protocol.REQ_LOGIN_QR))
        resume.assert_not_called()
        self.assertIsNone(retry.error)
        self.assertEqual(retry.data, b"")
        a.backend.ensure_receiving.assert_called_once_with()

    def test_login_qr_returns_immediately_when_already_logged_in(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.is_login.return_value = True

        resp = a.process_request(
            "@admin:wechat.test", protocol.Request(type=protocol.REQ_LOGIN_QR))

        self.assertEqual(resp.data, b"")
        a.backend.ensure_receiving.assert_called_once_with()
        a.backend.get_login_qr.assert_not_called()

    def test_login_waits_for_identity_and_listener(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.is_login.return_value = True
        a.backend.ensure_receiving.return_value = False
        for request in (protocol.REQ_IS_LOGIN, protocol.REQ_LOGIN_QR):
            for identity, detail in (("", "account ID"), ("wxid_me", "listener")):
                a.backend._self = identity
                response = a.process_request("@me:test", protocol.Request(type=request))
                self.assertEqual(response.error.code, "RECEPTION_PENDING")
                self.assertIn(detail, response.error.message)
                self.assertIsNone(response.data)
        a.backend.ensure_receiving.return_value = True
        response = a.process_request("@me:test", protocol.Request(type=protocol.REQ_IS_LOGIN))
        self.assertTrue(response.data)
        self.assertIsNone(response.error)

    def test_login_status_enables_reception_after_late_login(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.is_login.return_value = True

        resp = a.process_request(
            "@admin:wechat.test", protocol.Request(type=protocol.REQ_IS_LOGIN))

        self.assertTrue(resp.data)
        a.backend.ensure_receiving.assert_called_once_with()

    def test_capture_wechat_login_png_uses_window_rectangle(self):
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"x" * 1000
        image = mock.Mock()
        image.save.side_effect = lambda output, format: output.write(png_bytes)
        image_grab = types.ModuleType("PIL.ImageGrab")
        image_grab.grab = mock.Mock(return_value=image)
        pil = types.ModuleType("PIL")
        pil.ImageGrab = image_grab
        with mock.patch.dict(sys.modules, {"PIL": pil, "PIL.ImageGrab": image_grab}), \
             mock.patch.object(agent, "_find_wechat_window_rect", return_value=(1, 2, 281, 382)):
            png = agent.capture_wechat_login_png()
        self.assertEqual(png, png_bytes)
        image_grab.grab.assert_called_once_with(
            bbox=(1, 2, 281, 382), include_layered_windows=True)

    def test_response_echoes_request_mxid_and_id(self):
        a = make_agent()
        a.backend = mock.Mock()
        a.backend.is_login.return_value = True
        ws = FakeWS()
        req = protocol.Request(type=protocol.REQ_IS_LOGIN)
        msg = protocol.Message(id=7, mxid="@admin:wechat.test",
                               type=protocol.MSG_REQUEST, data=req)
        asyncio.run(a.handle_request(ws, msg))
        self.assertEqual(len(ws.sent), 1)
        out = json.loads(ws.sent[0])
        self.assertEqual(out["id"], 7)
        self.assertEqual(out["mxid"], "@admin:wechat.test")
        self.assertEqual(out["type"], protocol.MSG_RESPONSE)

    def test_push_event_attaches_learned_mxid(self):
        a = make_agent()
        a.mxid = "@admin:wechat.test"
        a.ws = FakeWS()
        loop = asyncio.new_event_loop()
        a.loop = loop
        t = threading.Thread(target=loop.run_forever, daemon=True)
        t.start()
        try:
            with self.assertLogs(agent.log, level="INFO") as logs:
                a.push_event(make_text_event())
            self.assertIn("source=live type=text reply=False", logs.output[0])
            self.assertNotIn("wxid_peer", logs.output[0])
            self.assertEqual(len(a.ws.sent), 1)
            out = json.loads(a.ws.sent[0])
            self.assertEqual(out["mxid"], "@admin:wechat.test")
            self.assertEqual(out["type"], protocol.MSG_REQUEST)
            self.assertEqual(out["data"]["type"], protocol.REQ_EVENT)
            self.assertEqual(out["data"]["data"]["content"], "hallo")
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)
            loop.close()

    def test_history_receipt_round_trip(self):
        a = make_agent()
        a.mxid = "@admin:wechat.test"
        a.ws = FakeWS()
        a.receipts.open(":memory:")
        self.addCleanup(a.receipts.db.close)
        event = make_text_event()
        event.reply = protocol.ReplyInfo(id="42", sender="wxid_peer", content="secret")

        async def replies():
            request = json.loads(a.ws.sent[0])
            self.assertGreater(request["id"], 0)
            yield json.dumps({"id": request["id"], "mxid": request["mxid"],
                              "type": protocol.MSG_RESPONSE,
                              "data": {"type": protocol.REQ_EVENT, "data": {"id": "77"}}})

        async def exchange(message, number, recipient):
            a.loop = asyncio.get_running_loop()
            await asyncio.to_thread(a.push_event, message, number, recipient)
            await a.recv_loop(replies())

        def push(message, number, recipient):
            self.assertEqual((number, recipient), (1, a.mxid))
            asyncio.run(exchange(message, number, recipient))
            return True

        with self.assertLogs(agent.log, level="INFO") as logs:
            self.assertTrue(a.receipts.send("self", a.mxid, event, push))
        self.assertIn("source=history type=text reply=True", logs.output[0])
        self.assertNotIn("secret", logs.output[0])
        self.assertNotIn("wxid_peer", logs.output[0])
        a.receipts.flush()
        self.assertTrue(a.receipts.send("self", a.mxid, event, self.fail))
        self.assertEqual(len(a.ws.sent), 1)

    def test_push_event_dropped_without_mxid(self):
        a = make_agent()
        a.mxid = ""
        a.ws = FakeWS()
        loop = asyncio.new_event_loop()
        a.loop = loop
        t = threading.Thread(target=loop.run_forever, daemon=True)
        t.start()
        try:
            a.push_event(make_text_event())
            self.assertEqual(a.ws.sent, [])
        finally:
            loop.call_soon_threadsafe(loop.stop)
            t.join(timeout=5)
            loop.close()


if __name__ == "__main__":
    unittest.main()
