"""Parser/conversion tests for wc_backend (no WeChat/wcferry required).

The expected behavior is pinned to the wcferry v39.5.2 API (WeChat
3.9.12.51): message type numbers from WeChatFerry/spy/message_handler.cpp
and Wcf method semantics from clients/python/wcferry/client.py.
"""

import base64
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import protocol  # noqa: E402
import wc_backend  # noqa: E402


class FakeMsg:
    def __init__(self, type=1, id="42", sender="wxid_other", roomid="", content="",
                 xml="", ts=1700000000, thumb="", extra="", is_self=False):
        self.type = type
        self.id = id
        self.sender = sender
        self.roomid = roomid
        self.content = content
        self.xml = xml
        self.ts = ts
        self.thumb = thumb
        self.extra = extra
        self._is_self = 1 if is_self else 0

    def from_self(self):
        return self._is_self == 1


class TestWinePathMapping(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "Linux Wine path mapping")
    def test_wine_paths_map_to_shared_linux_files(self):
        self.assertEqual(
            wc_backend._wine_to_host_path(r"Z:\work\image.dat", "/wine"),
            "/work/image.dat")
        self.assertEqual(
            wc_backend._wine_to_host_path(r"C:\Users\agent\file.dat", "/wine"),
            "/wine/drive_c/Users/agent/file.dat")

    @unittest.skipIf(os.name == "nt", "Linux Wine path mapping")
    def test_linux_paths_map_back_into_wine(self):
        self.assertEqual(
            wc_backend._host_to_wine_path("/work/image.png", "/wine"),
            r"Z:\work\image.png")
        self.assertEqual(
            wc_backend._host_to_wine_path("/wine/drive_c/tmp/image.png", "/wine"),
            r"C:\tmp\image.png")

    @unittest.skipIf(os.name == "nt", "Linux native client path adapter")
    def test_wine_path_passes_native_client_file_validation(self):
        workdir = tempfile.gettempdir()
        path = os.path.join(workdir, f"wcf_path_{time.time_ns()}.png")
        with open(path, "wb") as handle:
            handle.write(b"PNG")
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))

        class Client:
            def _process_path(self, candidate):
                return -101

        backend = wc_backend.WcBackend(workdir=workdir, on_message=lambda e: None)
        client = Client()
        backend._install_wine_path_adapter(client)
        wine_path = backend._hook_path(path)

        self.assertEqual(client._process_path(wine_path), wine_path)


class FakeBackend(wc_backend.WcBackend):
    """Backend with stubbed media fetch and no wcferry init."""

    def __init__(self):
        super().__init__(workdir=".", on_message=lambda ev: None)
        self._self = "wxid_me"
        self.fetches = {}

    def _tmpfile(self, key, data: bytes, name: str) -> str:
        f = tempfile.NamedTemporaryFile(prefix=key + "_", suffix="_" + name, delete=False)
        f.write(data)
        f.close()
        return f.name

    def _fetch_image(self, msg):
        return self.fetches.get("image")

    def _fetch_video(self, msg):
        return self.fetches.get("video")

    def _fetch_voice(self, msg):
        return self.fetches.get("voice")

    def _fetch_emotion(self, msg):
        return self.fetches.get("emotion")

    def _fetch_file(self, msg):
        return self.fetches.get("file")


class TestParsers(unittest.TestCase):
    def setUp(self):
        self.b = FakeBackend()

    def tearDown(self):
        for p in self.b.fetches.values():
            if p and os.path.isfile(p):
                os.remove(p)

    def test_parse_at_users(self):
        xml = "<msg><atuserlist>wxid_a,wxid_b</atuserlist></msg>"
        self.assertEqual(self.b._parse_at_users(xml), ["wxid_a", "wxid_b"])

    def test_parse_at_users_empty(self):
        self.assertEqual(self.b._parse_at_users("<msg></msg>"), [])

    def test_parse_location(self):
        xml = '<location x="116.397" y="39.908" label="Beijing"/>'
        loc = self.b._parse_location(xml)
        self.assertIsNotNone(loc)
        self.assertAlmostEqual(loc.longitude, 116.397)
        self.assertAlmostEqual(loc.latitude, 39.908)
        self.assertEqual(loc.name, "Beijing")

    def test_parse_location_reversed_attrs(self):
        xml = '<location y="1.5" x="2.5" poiname="X"/>'
        loc = self.b._parse_location(xml)
        self.assertAlmostEqual(loc.longitude, 2.5)
        self.assertAlmostEqual(loc.latitude, 1.5)

    def test_convert_text_with_mentions(self):
        msg = FakeMsg(type=1, content="hi", roomid="room@chatroom",
                      xml="<msg><atuserlist>wxid_me</atuserlist></msg>")
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_TEXT)
        self.assertEqual(ev.content, "hi")
        self.assertEqual(ev.chat.id, "room@chatroom")
        self.assertEqual(ev.chat.type, protocol.CHAT_GROUP)
        self.assertEqual(ev.mentions, ["wxid_me"])

    def test_convert_image_uses_fetch(self):
        self.b.fetches["image"] = self.b._tmpfile("img", b"IMG", "p.jpg")
        msg = FakeMsg(type=3, id="7")
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_PHOTO)
        self.assertEqual(ev.data[0].binary, b"IMG")

    def test_convert_voice_is_mp3_audio(self):
        self.b.fetches["voice"] = self.b._tmpfile("voice", b"MP3DATA", "a.mp3")
        msg = FakeMsg(type=34, id="8")
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_AUDIO)
        self.assertEqual(ev.data.binary, b"MP3DATA")
        self.assertEqual(ev.data.mime, "audio/mpeg")

    def test_convert_video(self):
        self.b.fetches["video"] = self.b._tmpfile("vid", b"MP4", "v.mp4")
        msg = FakeMsg(type=43, id="9")
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_VIDEO)
        self.assertEqual(ev.data.binary, b"MP4")

    def test_convert_app_file(self):
        self.b.fetches["file"] = self.b._tmpfile("file", b"PDF", "doc.pdf")
        xml = '<msg><appmsg type="6"><title>doc.pdf</title></appmsg></msg>'
        msg = FakeMsg(type=0x41000031, id="8", content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_FILE)
        self.assertEqual(ev.data.binary, b"PDF")

    def test_convert_app_file_legacy_type_49(self):
        self.b.fetches["file"] = self.b._tmpfile("file", b"PDF", "doc.pdf")
        xml = '<msg><appmsg type="6"><title>doc.pdf</title></appmsg></msg>'
        msg = FakeMsg(type=49, id="8", content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_FILE)
        self.assertEqual(ev.data.binary, b"PDF")

    def test_convert_quote_prefers_parsable_field(self):
        # The hook can fill both xml and content with *different* documents;
        # concatenating them would break the expat parser.
        content = ('<msg><appmsg><title>Reply text</title><type>57</type>'
                   '<refermsg><displayname>a</displayname><content>quoted</content>'
                   '</refermsg></appmsg></msg>')
        xml_attr = '<msgsource><pua>1</pua></msgsource>'
        msg = FakeMsg(type=49, content=content, xml=xml_attr)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_TEXT)
        self.assertEqual(ev.content, "Reply text")
        self.assertIsNotNone(ev.reply)
        self.assertEqual(ev.reply.content, "quoted")

    def test_convert_quote_with_xml_declaration(self):
        # Real 3.9.12.51 payload: the appmsg lives only in `content`, starts
        # with an XML declaration and the type is a child element.
        xml = ('<?xml version="1.0"?>\n<msg>\n\t<appmsg>\n\t\t<title>Zitat </title>\n'
               '\t\t<action>view</action>\n\t\t<type>57</type>\n'
               '\t\t<refermsg><type>1</type><displayname>l.</displayname>'
               '<content>quoted text</content></refermsg>\n\t</appmsg>\n'
               '\t<fromusername>wxid_peer</fromusername>\n</msg>')
        msg = FakeMsg(type=49, content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_TEXT)
        self.assertEqual(ev.content, "Zitat ")
        self.assertIsNotNone(ev.reply)
        self.assertEqual(ev.reply.content, "quoted text")
        self.assertEqual(ev.reply.sender, "l.")

    def test_fetch_emotion_cdn_fallback(self):
        # Sandboxed CI cannot write into fresh mkdtemp dirs; use the temp root
        # with a unique message id instead.
        workdir = tempfile.gettempdir()
        msgid = str(time.time_ns())[:12]
        b = wc_backend.WcBackend(workdir=workdir, on_message=lambda e: None)
        b._wcf = mock.MagicMock()
        b._download_to = lambda *a, **k: False
        jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 40
        msg = FakeMsg(type=47, id=msgid, extra="",
                      content='<msg><emoji md5="abc" cdnurl="http://cdn/x?a=1&amp;b=2" /></msg>')
        with mock.patch.object(wc_backend, "_http_get", return_value=jpeg) as http:
            path = b._fetch_emotion(msg)
        self.assertTrue(path.endswith(".jpg"))
        self.assertEqual(http.call_args[0][0], "http://cdn/x?a=1&b=2")
        self.addCleanup(lambda: [os.remove(f) for f in (path, os.path.join(workdir, f"sticker_{msgid}.raw")) if os.path.exists(f)])

    def test_fetch_emotion_uses_preview_when_full_asset_fails(self):
        workdir = tempfile.gettempdir()
        msgid = str(time.time_ns())[:12]
        b = wc_backend.WcBackend(workdir=workdir, on_message=lambda e: None)
        b._wcf = mock.MagicMock()
        b._download_to = lambda *a, **k: False
        webp = b"RIFF" + (12).to_bytes(4, "little") + b"WEBPVP8 " + b"preview"
        msg = FakeMsg(
            type=47, id=msgid, extra="",
            content=('<msg><emoji cdnurl="https://cdn/full" '
                     'thumburl="https://cdn/preview" /></msg>'))

        def download(url):
            if url.endswith("/full"):
                raise OSError("full sticker unavailable")
            return webp

        with mock.patch.object(wc_backend, "_http_get", side_effect=download) as http:
            path = b._fetch_emotion(msg)
        self.assertTrue(path.endswith(".webp"))
        self.assertEqual(
            [call.args[0] for call in http.call_args_list],
            ["https://cdn/full", "https://cdn/preview"])
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), webp)
        self.addCleanup(lambda: [os.remove(f) for f in (
            path, os.path.join(workdir, f"sticker_{msgid}.raw"))
            if os.path.exists(f)])

    def test_emoji_urls_accepts_bare_emoji_element(self):
        self.assertEqual(
            wc_backend._emoji_urls(
                '<emoji cdnurl="https://cdn/full" thumburl="https://cdn/preview" />'),
            ["https://cdn/full", "https://cdn/preview"],
        )

    def test_media_types_defined(self):
        # The pump dispatches these to the media worker; a missing constant
        # used to crash the pump thread with a NameError.
        for t in (3, 34, 43, 47, 62):
            self.assertIn(t, wc_backend._MEDIA_TYPES)

    def test_xor_decrypt_jpeg(self):
        # Real 3.9.12.51 files are XORed with a single byte; 0x03 was observed.
        jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 60
        dat = bytes(b ^ 0x03 for b in jpeg)
        src = self.b._tmpfile("dat", dat, "x.dat")
        out = wc_backend._xor_decrypt(src, os.path.dirname(src), "img_test")
        self.assertTrue(out.endswith(".jpg"))
        with open(out, "rb") as f:
            self.assertEqual(f.read(4), jpeg[:4])

    def test_xor_decrypt_unknown_returns_empty(self):
        src = self.b._tmpfile("dat2", b"\x01\x02\x03\x04\x05\x06\x07\x08", "y.dat")
        self.assertEqual(wc_backend._xor_decrypt(src, os.path.dirname(src), "img_none"), "")

    def test_convert_app_quote_inner_type(self):
        xml = ('<msg><appmsg><title>my answer</title><type>57</type>'
               '<refermsg><svrid>778899</svrid><fromusr>wxid_alice</fromusr>'
               '<displayname>Alice</displayname><content>quoted</content>'
               '<createtime>1700000123</createtime></refermsg></appmsg></msg>')
        msg = FakeMsg(type=49, content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_TEXT)
        self.assertEqual(ev.content, "my answer")
        self.assertIsNotNone(ev.reply)
        self.assertEqual(ev.reply.content, "quoted")
        self.assertEqual(ev.reply.id, "778899")
        self.assertEqual(ev.reply.sender, "wxid_alice")
        self.assertEqual(ev.reply.ts, 1700000123)

    def test_convert_app_file_inner_type(self):
        self.b.fetches["file"] = self.b._tmpfile("file", b"PDF", "doc.pdf")
        xml = '<msg><appmsg><title>doc.pdf</title><type>6</type></appmsg></msg>'
        msg = FakeMsg(type=49, id="9", content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_FILE)
        self.assertEqual(ev.data.binary, b"PDF")

    def test_convert_app_reply(self):
        xml = ('<msg><appmsg><title>original question</title>'
               '<refermsg><msgid>112233</msgid><displayname>Alice</displayname>'
               '<content>original question</content></refermsg></appmsg></msg>')
        msg = FakeMsg(type=0x31000031, content="my answer", xml=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_TEXT)
        self.assertEqual(ev.content, "my answer")
        self.assertIsNotNone(ev.reply)
        self.assertEqual(ev.reply.content, "original question")
        self.assertEqual(ev.reply.sender, "Alice")
        self.assertEqual(ev.reply.id, "112233")

    def test_sent_self_echo_returns_real_wechat_message_id(self):
        self.b._wcf = mock.MagicMock()
        self.b._wcf.send_text.return_value = 0
        self.b._receiving_enabled = True
        event = protocol.Event(
            id="$matrix", timestamp=1,
            from_user=protocol.User(id="wxid_me"),
            chat=protocol.Chat(id="wxid_other"),
            type=protocol.EVENT_TEXT, content="outbound")

        timer = threading.Timer(
            0.01,
            lambda: self.b._convert(FakeMsg(
                type=1, id="998877", sender="wxid_me",
                content="outbound", is_self=True)))
        timer.start()
        self.addCleanup(timer.cancel)

        self.assertEqual(self.b.send_event(event), "998877")

    def test_unrelated_self_echo_does_not_claim_pending_text_send(self):
        event = protocol.Event(
            id="$matrix", timestamp=1,
            from_user=protocol.User(id="wxid_me"),
            chat=protocol.Chat(id="wxid_other"),
            type=protocol.EVENT_TEXT, content="expected")
        pending = {"id": "", "ready": threading.Event(), "event": event}
        self.b._pending_send = pending

        self.assertIsNone(self.b._convert(FakeMsg(
            type=1, id="1122", sender="wxid_me",
            content="sent from phone", is_self=True)))
        self.assertEqual(pending["id"], "")
        self.assertFalse(pending["ready"].is_set())

    def test_convert_app_link(self):
        xml = '<msg><appmsg><title>Example Link</title></appmsg></msg>'
        msg = FakeMsg(type=0x1000031, content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_APP)
        self.assertEqual(ev.data.title, "Example Link")

    def test_convert_revoke_type_10002(self):
        xml = "<sysmsg type=\"revokemsg\"><revokemsg><msgid>123456</msgid></revokemsg></sysmsg>"
        msg = FakeMsg(type=10002, content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_REVOKE)
        # The bridge matches the revoke against the original message by the
        # event ID, so it must carry the original msgid.
        self.assertEqual(ev.id, "123456")
        self.assertEqual(ev.reply.id, "123456")

    def test_convert_revoke_legacy_type_10000(self):
        xml = "<sysmsg type=\"revokemsg\"><revokemsg><msgid>654321</msgid></revokemsg></sysmsg>"
        msg = FakeMsg(type=10000, content=xml)
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_REVOKE)
        self.assertEqual(ev.id, "654321")

    def test_convert_system_generic(self):
        msg = FakeMsg(type=10000, content="<sysmsg>other</sysmsg>")
        ev = self.b._convert(msg)
        self.assertEqual(ev.type, protocol.EVENT_SYSTEM)

    def test_dedupe_same_msgid(self):
        msg = FakeMsg(type=1, id="99", content="once")
        self.assertIsNotNone(self.b._convert(msg))
        self.assertIsNone(self.b._convert(msg))

    def test_self_echo_private_dropped(self):
        msg = FakeMsg(type=1, id="100", sender="wxid_me", roomid="", content="echo",
                      is_self=True)
        self.assertIsNone(self.b._convert(msg))

    def test_self_echo_group_dropped(self):
        # wcferry has no IsSendByPhone equivalent -> own messages (including
        # hook-sent group echoes) are dropped to avoid duplicate puppets.
        msg = FakeMsg(type=1, id="101", sender="wxid_me", roomid="room@chatroom",
                      content="echo", is_self=True)
        self.assertIsNone(self.b._convert(msg))

    def test_send_event_text_with_mention(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.send_text.return_value = 0
        ev = protocol.Event(id="1", timestamp=1,
                            from_user=protocol.User(id="wxid_me"),
                            chat=protocol.Chat(id="room@chatroom", type=protocol.CHAT_GROUP),
                            type=protocol.EVENT_TEXT, content="hi @you",
                            mentions=["wxid_x", "wxid_y"])
        b.send_event(ev)
        b.wcf.send_text.assert_called_once_with("hi @you", "room@chatroom", "wxid_x,wxid_y")

    def test_send_event_reply_uses_native_quote_without_at_prefix(self):
        b = FakeBackend()
        b.workdir = tempfile.mkdtemp(prefix="matrix-wechat-quote-")
        self.addCleanup(shutil.rmtree, b.workdir, True)
        b._wcf = mock.MagicMock()
        b._wcf.send_xml.return_value = 0
        b._wcf.get_chatroom_members.return_value = {"wxid_x": "Alice"}
        ev = protocol.Event(
            id="1", timestamp=1,
            from_user=protocol.User(id="wxid_me"),
            chat=protocol.Chat(id="room@chatroom", type=protocol.CHAT_GROUP),
            type=protocol.EVENT_TEXT, content="answer <ok>",
            reply=protocol.ReplyInfo(
                id="123456", ts=1700000000, sender="wxid_x",
                content="question & context"))

        b.send_event(ev)

        b.wcf.send_text.assert_not_called()
        b.wcf.send_xml.assert_called_once()
        receiver, payload, xml_type, thumbnail = b.wcf.send_xml.call_args.args
        self.assertEqual(receiver, "room@chatroom")
        self.assertEqual(xml_type, 49)
        self.assertTrue(os.path.isfile(b._local_path(thumbnail)))
        self.assertTrue(thumbnail.endswith(".matrix-wechat-quote.png"))
        root = wc_backend.ET.fromstring(payload)
        self.assertEqual(root.findtext("appmsg/title"), "answer <ok>")
        self.assertEqual(root.findtext("appmsg/type"), "57")
        self.assertEqual(root.findtext("appmsg/refermsg/svrid"), "123456")
        self.assertEqual(root.findtext("appmsg/refermsg/displayname"), "Alice")
        self.assertEqual(root.findtext("appmsg/refermsg/content"), "question & context")
        self.assertFalse((root.findtext("appmsg/title") or "").startswith("@"))

    def test_send_event_image_saves_blob(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.send_image.return_value = 0
        ev = protocol.Event(id="1", timestamp=1,
                            from_user=protocol.User(id="wxid_me"),
                            chat=protocol.Chat(id="wxid_a"),
                            type=protocol.EVENT_PHOTO,
                            data=[protocol.BlobData(binary=b"PNG", name="p.png")])
        b.send_event(ev)
        b.wcf.send_image.assert_called_once()
        path = b.wcf.send_image.call_args[0][0]
        local_path = b._local_path(path)
        self.assertTrue(os.path.isfile(local_path))
        with open(local_path, "rb") as f:
            self.assertEqual(f.read(), b"PNG")
        os.remove(local_path)

    def test_hook_media_path_is_absolute(self):
        b = FakeBackend()
        path = b._save_blob(
            protocol.BlobData(binary=b"PNG", name="absolute.png"), "img")
        hook_path = b._hook_path(path)
        local_path = b._local_path(hook_path)
        self.assertTrue(os.path.isabs(local_path))
        self.addCleanup(lambda: os.path.exists(local_path) and os.remove(local_path))

    def test_fetch_video_uses_download_attach_with_native_path_translation(self):
        workdir = tempfile.gettempdir()
        msgid = str(time.time_ns())[:12]
        thumb = os.path.join(workdir, f"video_{msgid}.jpg")
        video = os.path.splitext(thumb)[0] + ".mp4"
        b = wc_backend.WcBackend(workdir=workdir, on_message=lambda e: None)
        b._wcf = mock.MagicMock()

        def download_attach(received_id, received_thumb, received_extra):
            self.assertEqual(received_id, int(msgid))
            self.assertEqual(received_thumb, thumb)
            self.assertEqual(received_extra, "")
            with open(video, "wb") as handle:
                handle.write(b"\x00\x00\x00\x18ftypisom")
            return 0

        b._wcf.download_attach.side_effect = download_attach
        msg = FakeMsg(type=43, id=msgid, thumb=thumb)

        self.assertEqual(b._fetch_video(msg), video)
        b._wcf.download_video.assert_not_called()
        self.addCleanup(lambda: os.path.exists(video) and os.remove(video))

    def test_send_event_sticker_uses_native_operation(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.send_emotion.return_value = 0
        ev = protocol.Event(
            id="1", timestamp=1, from_user=protocol.User(id="wxid_me"),
            chat=protocol.Chat(id="wxid_a"), type=protocol.EVENT_STICKER,
            data=protocol.BlobData(binary=b"GIF89a", name="sticker.gif"))

        b.send_event(ev)

        b.wcf.send_emotion.assert_called_once()
        path = b.wcf.send_emotion.call_args[0][0]
        local_path = b._local_path(path)
        self.addCleanup(lambda: os.path.exists(local_path) and os.remove(local_path))

    def test_send_event_reports_media_failure(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.send_file.return_value = -1
        ev = protocol.Event(
            id="1", timestamp=1, from_user=protocol.User(id="wxid_me"),
            chat=protocol.Chat(id="wxid_a"), type=protocol.EVENT_FILE,
            data=protocol.BlobData(binary=b"file", name="file.bin"))

        with self.assertRaisesRegex(RuntimeError, r"send_file failed.*-1"):
            b.send_event(ev)
        path = b.wcf.send_file.call_args[0][0]
        local_path = b._local_path(path)
        self.addCleanup(lambda: os.path.exists(local_path) and os.remove(local_path))

    def test_send_event_video_and_file_use_file_operation(self):
        for event_type, name in (
                (protocol.EVENT_VIDEO, "clip.mp4"),
                (protocol.EVENT_FILE, "document.pdf")):
            with self.subTest(event_type=event_type):
                b = FakeBackend()
                b._wcf = mock.MagicMock()
                b._wcf.send_file.return_value = 0
                ev = protocol.Event(
                    id="1", timestamp=1,
                    from_user=protocol.User(id="wxid_me"),
                    chat=protocol.Chat(id="wxid_a"), type=event_type,
                    data=protocol.BlobData(binary=b"payload", name=name))

                b.send_event(ev)

                b.wcf.send_file.assert_called_once()
                path = b.wcf.send_file.call_args[0][0]
                local_path = b._local_path(path)
                self.assertEqual(os.path.basename(local_path), name)
                self.addCleanup(
                    lambda p=local_path: os.path.exists(p) and os.remove(p))

    def test_get_user_info_from_contacts(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [
            {"wxid": "wxid_x", "name": "X", "remark": "R"},
        ]
        info = b.get_user_info("wxid_x")
        self.assertIsNotNone(info)
        self.assertEqual(info.name, "X")
        self.assertEqual(info.remark, "R")
        self.assertIsNone(b.get_user_info("wxid_missing"))

    def test_get_user_info_loads_avatar_from_wechat_database(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [
            {"wxid": "wxid_x", "name": "X", "remark": "R"},
        ]
        b._wcf.query_sql.return_value = [{
            "bigHeadImgUrl": "https://example.test/large.jpg",
            "smallHeadImgUrl": "https://example.test/small.jpg",
        }]

        info = b.get_user_info("wxid_x")

        self.assertEqual(info.avatar, "https://example.test/large.jpg")
        b._wcf.query_sql.assert_called_once_with(
            "MicroMsg.db",
            "SELECT bigHeadImgUrl, smallHeadImgUrl FROM ContactHeadImgUrl "
            "WHERE usrName = 'wxid_x' LIMIT 1;")

    def test_get_user_info_prefers_avatar_in_contact_row(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [{
            "wxid": "wxid_x", "name": "X", "avatar": "https://example.test/direct.jpg",
        }]

        info = b.get_user_info("wxid_x")

        self.assertEqual(info.avatar, "https://example.test/direct.jpg")
        b._wcf.query_sql.assert_not_called()

    def test_avatar_database_failure_is_non_fatal_and_cached(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [{"wxid": "wxid_x", "name": "X"}]
        b._wcf.query_sql.side_effect = RuntimeError("table unavailable")

        self.assertEqual(b.get_user_info("wxid_x").avatar, "")
        self.assertEqual(b.get_user_info("wxid_x").avatar, "")
        b._wcf.query_sql.assert_called_once()

    def test_get_group_list_from_contacts(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [
            {"wxid": "wxid_friend", "name": "Friend"},
            {"wxid": "room@chatroom", "name": "Room"},
            {"wxid": "gh_official", "name": "Official"},
        ]
        groups = b.get_group_list()
        self.assertEqual([g.id for g in groups], ["room@chatroom"])

    def test_friend_list_includes_official_accounts(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [
            {"wxid": "wxid_friend", "name": "Friend"},
            {"wxid": "gh_official", "name": "Official service"},
            {"wxid": "newsapp", "name": "Subscriptions"},
            {"wxid": "room@chatroom", "name": "Room"},
        ]

        friends = b.get_friend_list()

        self.assertEqual(
            [(friend.id, friend.name) for friend in friends],
            [("wxid_friend", "Friend"),
             ("gh_official", "Official service")])

    def test_get_group_info_loads_avatar(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [
            {"wxid": "room@chatroom", "name": "Room"},
        ]
        b._wcf.get_chatroom_members.return_value = {"wxid_x": "X"}
        b._wcf.query_sql.side_effect = [
            [{"Announcement": "Maintenance tonight"}],
            [{"bigHeadImgUrl": "https://example.test/room.jpg"}],
        ]

        group = b.get_group_info("room@chatroom")

        self.assertEqual(group.avatar, "https://example.test/room.jpg")
        self.assertEqual(group.notice, "Maintenance tonight")
        self.assertEqual(group.members, ["wxid_x"])
        self.assertEqual(
            b._wcf.query_sql.call_args_list[0].args,
            ("MicroMsg.db",
             "SELECT Announcement FROM ChatRoomInfo "
             "WHERE ChatRoomName = 'room@chatroom' LIMIT 1;"))

    def test_business_avatar_prefers_local_thumbnail_and_caches_it(self):
        image = b"\xff\xd8\xff" + b"business-avatar"
        for wxid, urls in (("gh_service", []), ("123@openim", [
                {"bigHeadImgUrl": "https://example.test/expired"}])):
            with self.subTest(wxid=wxid):
                b = FakeBackend()
                b._wcf = mock.MagicMock()
                b._wcf.get_contacts.return_value = [{"wxid": wxid, "name": "Shop"}]
                b._wcf.query_sql.side_effect = [urls, [{"smallHeadBuf": image}]]
                info = b.get_user_info(wxid)
                self.assertEqual(info.name, "Shop")
                self.assertEqual(info.avatar, "data:image/jpeg;base64," +
                                 base64.b64encode(image).decode("ascii"))
                self.assertEqual(b.get_user_info(wxid).avatar, info.avatar)
                self.assertEqual(b._wcf.query_sql.call_count, 2)
                db, sql = b._wcf.query_sql.call_args.args
                self.assertEqual(db, "Misc.db")
                self.assertIn("usrName = '" + wxid + "'", sql)

    def test_business_avatar_keeps_url_if_cache_unavailable(self):
        url = "https://example.test/shop.jpg"
        for result in ([], [{"smallHeadBuf": b"invalid"}], RuntimeError("no table")):
            with self.subTest(result=result):
                b = FakeBackend()
                b._wcf = mock.MagicMock()
                b._wcf.query_sql.side_effect = [[{"smallHeadImgUrl": url}], result]
                self.assertEqual(b._get_avatar("gh_shop"), url)

    def test_get_group_info_falls_back_to_cached_avatar(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [
            {"wxid": "room@chatroom", "name": "Room"},
        ]
        b._wcf.get_chatroom_members.return_value = {"wxid_x": "X"}
        image = b"\x89PNG\r\n\x1a\n" + b"group-avatar"
        b._wcf.query_sql.side_effect = [
            [], [], [{"smallHeadBuf": image}],
        ]

        group = b.get_group_info("room@chatroom")

        self.assertTrue(group.avatar.startswith("data:image/png;base64,"))
        self.assertEqual(
            base64.b64decode(group.avatar.split(",", 1)[1]), image)
        self.assertEqual(
            b._wcf.query_sql.call_args_list[2].args[0], "Misc.db")

    def test_group_notice_database_failure_is_non_fatal(self):
        b = FakeBackend()
        b._wcf = mock.MagicMock()
        b._wcf.get_contacts.return_value = [{
            "wxid": "room@chatroom", "name": "Room", "avatar": "https://example.test/room.jpg",
        }]
        b._wcf.get_chatroom_members.return_value = {}
        b._wcf.query_sql.side_effect = RuntimeError("table unavailable")

        group = b.get_group_info("room@chatroom")

        self.assertEqual(group.name, "Room")
        self.assertEqual(group.notice, "")
        self.assertEqual(group.avatar, "https://example.test/room.jpg")


if __name__ == "__main__":
    unittest.main()
