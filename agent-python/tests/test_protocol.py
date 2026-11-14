"""Round-trip tests for the bridge/agent wire protocol (stdlib only)."""

import base64
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import protocol  # noqa: E402


class TestProtocol(unittest.TestCase):
    def test_text_event_roundtrip(self):
        ev = protocol.Event(
            id="123", timestamp=1700000000000,
            from_user=protocol.User(id="wxid_abc", username="Alice", remark="A"),
            chat=protocol.Chat(id="wxid_me", type=protocol.CHAT_PRIVATE),
            type=protocol.EVENT_TEXT, content="hallo",
            mentions=["wxid_x"])
        msg = protocol.Message(type=protocol.MSG_REQUEST, mxid="@u:h", data=protocol.Request(
            type=protocol.REQ_EVENT, data=ev))
        parsed = protocol.Message.from_json(msg.to_json())
        self.assertEqual(parsed.type, protocol.MSG_REQUEST)
        self.assertEqual(parsed.mxid, "@u:h")
        pev = parsed.data.data
        self.assertIsInstance(pev, protocol.Event)
        self.assertEqual(pev.id, "123")
        self.assertEqual(pev.content, "hallo")
        self.assertEqual(pev.mentions, ["wxid_x"])
        self.assertEqual(pev.chat.type, protocol.CHAT_PRIVATE)
        self.assertEqual(pev.from_user.id, "wxid_abc")

    def test_photo_blob_base64(self):
        blob = protocol.BlobData(binary=b"\x89PNG\r\n\x1a\n1234", name="pic.png", mime="image/png")
        ev = protocol.Event(
            id="9", timestamp=1, from_user=protocol.User(id="wxid_a"),
            chat=protocol.Chat(id="wxid_b"), type=protocol.EVENT_PHOTO, data=[blob])
        msg = protocol.Message(type=protocol.MSG_REQUEST, mxid="@u:h", data=protocol.Request(
            type=protocol.REQ_EVENT, data=ev))
        wire = json.loads(msg.to_json())
        self.assertEqual(wire["data"]["type"], protocol.REQ_EVENT)
        self.assertEqual(wire["data"]["data"]["type"], protocol.EVENT_PHOTO)
        parsed = protocol.Message.from_dict(wire)
        pev = parsed.data.data
        self.assertEqual(len(pev.data), 1)
        self.assertEqual(pev.data[0].binary, b"\x89PNG\r\n\x1a\n1234")
        self.assertEqual(pev.data[0].name, "pic.png")

    def test_response_userinfo_list(self):
        info = [protocol.UserInfo(id="wxid_a", name="Alice", remark="Ali")]
        resp = protocol.Response(type=protocol.REQ_GET_FRIEND_LIST, data=info)
        msg = protocol.Message(id=7, mxid="@u:h", type=protocol.MSG_RESPONSE, data=resp)
        parsed = protocol.Message.from_json(msg.to_json())
        self.assertEqual(parsed.id, 7)
        self.assertEqual(parsed.data.data[0].id, "wxid_a")
        self.assertEqual(parsed.data.data[0].remark, "Ali")

    def test_response_error(self):
        resp = protocol.Response(type=protocol.REQ_LOGIN_QR,
                                 error=protocol.ErrorResponse(message="no QR"))
        msg = protocol.Message(id=3, mxid="@u:h", type=protocol.MSG_RESPONSE, data=resp)
        wire = json.loads(msg.to_json())
        self.assertIn("error", wire["data"])
        self.assertEqual(wire["data"]["error"]["message"], "no QR")
        parsed = protocol.Message.from_dict(wire)
        self.assertIsInstance(parsed.data.error, protocol.ErrorResponse)

    def test_login_qr_response_base64_roundtrip(self):
        png = b"\x89PNG\r\n\x1a\nqr"
        resp = protocol.Response(type=protocol.REQ_LOGIN_QR, data=png)
        msg = protocol.Message(id=4, mxid="@u:h", type=protocol.MSG_RESPONSE, data=resp)
        wire = json.loads(msg.to_json())
        self.assertEqual(base64.b64decode(wire["data"]["data"]), png)
        parsed = protocol.Message.from_dict(wire)
        self.assertEqual(parsed.data.data, png)

    def test_request_params_passthrough(self):
        msg = protocol.Message(id=2, mxid="@u:h", type=protocol.MSG_REQUEST, data=protocol.Request(
            type=protocol.REQ_GET_GROUP_MEMBER_NICKNAME, data=["room@chatroom", "wxid_x"]))
        parsed = protocol.Message.from_json(msg.to_json())
        self.assertEqual(parsed.data.data, ["room@chatroom", "wxid_x"])

    def test_reply_info(self):
        ev = protocol.Event(
            id="5", timestamp=1, from_user=protocol.User(id="wxid_a"),
            chat=protocol.Chat(id="wxid_b"), type=protocol.EVENT_TEXT, content="ok",
            reply=protocol.ReplyInfo(id="4", ts=0, sender="wxid_b", content="orig"))
        parsed_ev = protocol.Event.from_dict(ev.to_dict())
        self.assertEqual(parsed_ev.reply.content, "orig")


if __name__ == "__main__":
    unittest.main()
