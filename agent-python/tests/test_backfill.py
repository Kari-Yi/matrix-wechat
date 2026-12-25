"""Exercise the actual history SQL against SQLite, without a running hook."""
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import protocol
from backfill import ALREADY_CONFIRMED, IMAGE_UNAVAILABLE, HistoryReceipts, TextBackfill
from wc_backend import WcBackend


class BackfillTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE MSG (localId INTEGER, MsgSvrID INTEGER, "
                        "CreateTime INTEGER, StrTalker TEXT, StrContent TEXT, "
                        "Type INTEGER, IsSender INTEGER)")
        self.sent = []
        self.backend = SimpleNamespace(_self="self", is_login=lambda: True,
            wcf=SimpleNamespace(get_dbs=lambda: ["MicroMsg.db", "MSG0.db"],
                query_sql=lambda db, sql: [dict(row) for row in self.db.execute(sql)]))
        self.importer = TextBackfill(self.backend, self.deliver, lambda: None, batch=2)

    def deliver(self, event):
        self.sent.append(event)
        return True

    def row(self, n, content="hello", talker="peer", kind=1, own=0, ts=999999):
        self.db.execute("INSERT INTO MSG VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (n, 2692795953794526400 + n, ts, talker, content, kind, own))

    def tick(self, now=1000000):
        with patch("backfill.time.time", return_value=now):
            self.importer.tick()

    def test_pagination_with_equal_timestamps_and_exact_ids(self):
        for n in range(1, 4):
            self.row(n)
        self.tick()
        self.tick(1000005)
        self.assertEqual([e.id for e in self.sent],
                         [str(2692795953794526400 + n) for n in range(1, 4)])
        self.assertEqual(self.sent[0].timestamp, 999999000)
        self.assertEqual(self.sent[0].chat.id, "self")
        self.assertEqual(self.sent[0].from_user.id, "peer")

    def test_failed_transport_does_not_advance_cursor(self):
        self.row(1)
        self.importer.deliver = lambda event: False
        self.tick()
        self.assertEqual(self.importer.cursors, {})
        self.importer.deliver = self.deliver
        self.tick(1000005)
        self.assertEqual(len(self.sent), 1)

    def test_replays_window_and_finds_delayed_history(self):
        self.row(1)
        self.tick()
        self.row(2, ts=999998)
        self.tick(1000300)
        self.assertEqual([e.id for e in self.sent],
                         [str(2692795953794526401), str(2692795953794526402),
                          str(2692795953794526401)])

    def test_excludes_old_outgoing_and_nontext(self):
        self.row(1, ts=1)
        self.row(2, own=1)
        self.row(3, kind=49)
        self.row(4, kind=3)
        self.tick()
        self.assertEqual(self.sent, [])

    def test_images_paginate_and_missing_files_are_retried(self):
        self.db.execute("ALTER TABLE MSG ADD COLUMN BytesExtra BLOB")
        for n in range(1, 4):
            self.db.execute("INSERT INTO MSG VALUES (?, ?, 999999, 'peer', '', 3, 0, ?)",
                            (n, n, bytes([n])))
        self.db.execute("INSERT INTO MSG VALUES (4, 4, 999999, 'peer', 'text', 1, 0, NULL)")
        self.db.execute("INSERT INTO MSG VALUES (5, 5, 999999, 'peer', '', 3, 1, NULL)")
        self.importer.images = True
        self.importer.batch = 20
        seen = []

        def deliver(event, extra=None):
            if event.type != protocol.EVENT_PHOTO:
                return self.deliver(event)
            self.assertEqual(extra, bytes([int(event.id)]))
            seen.append(event.id)
            return IMAGE_UNAVAILABLE if event.id == "1" else self.deliver(event)

        self.importer.deliver = deliver
        self.tick()
        self.assertEqual(seen, ["1", "2"])
        self.tick(1000005)
        with self.assertLogs("agent.backfill", level="INFO") as logs:
            self.tick(1000010)
        self.assertIn("images_pushed=2 images_skipped=1", logs.output[-1])
        self.assertEqual([e.id for e in self.sent], ["2", "3", "4"])
        self.tick(1000310)
        self.assertEqual(seen.count("1"), 2)

    def test_missing_image_column_preserves_text(self):
        self.importer.images = True
        self.row(1, kind=3)
        self.row(2)
        with self.assertLogs("agent.backfill", level="WARNING"):
            self.tick()
        self.assertEqual([e.content for e in self.sent], ["hello"])

    def test_groups_require_sender_prefix(self):
        self.row(1, talker="group@chatroom", content="member:\nhello")
        self.row(2, talker="group@chatroom", content="no sender")
        self.tick()
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0].from_user.id, "member")
        self.assertEqual(self.sent[0].chat.id, "group@chatroom")
        self.assertEqual(self.sent[0].content, "hello")

    def test_recovers_after_login_probe_timeout(self):
        self.row(1)

        def timeout():
            raise TimeoutError("hook unavailable")

        self.backend.is_login = timeout
        with self.assertLogs("agent.backfill", level="WARNING"):
            self.tick()
        self.assertEqual(self.sent, [])
        self.backend.is_login = lambda: True
        self.tick(1000030)
        self.assertEqual(len(self.sent), 1)

    def test_waits_for_connection_and_login(self):
        self.row(1)
        self.importer.wait_reason = lambda: "waiting for bridge connection"
        self.tick()
        self.importer.wait_reason = lambda: None
        self.backend.is_login = lambda: False
        self.tick(1000005)
        self.assertEqual(self.sent, [])

    def test_wait_reasons_only_logged_on_change(self):
        self.importer.wait_reason = lambda: "waiting for Matrix user ID"
        with self.assertLogs("agent.backfill", level="INFO") as logs:
            self.tick()
            self.tick()
            self.importer.wait_reason = lambda: None
            self.backend.is_login = lambda: False
            self.tick()
            self.tick(1000005)
            self.backend.is_login = lambda: True
            self.backend._self = ""
            self.tick(1000010)
            self.backend._self = "self"
            self.tick(1000015)
        output = "\n".join(logs.output)
        for reason in ("Matrix user ID", "WeChat login", "WeChat account ID", "resumed"):
            self.assertEqual(output.count(reason), 1)

    def test_restart_counts_seven_cached_texts_across_pages(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "history.sqlite3")
            cache = HistoryReceipts()
            cache.open(path)
            for n in range(7):
                self.row(n)
                cache.db.execute("INSERT INTO delivered VALUES (?,?,?,?,?,?)",
                                 ("self", "@me:test", "self", "peer",
                                  str(2692795953794526400 + n), 999999000))
            cache.db.commit()
            cache.db.close()
            cache = HistoryReceipts()
            cache.open(path)
            try:
                self.importer.deliver = lambda event: cache.send(
                    "self", "@me:test", event, self.fail)
                with self.assertLogs("agent.backfill", level="INFO") as logs:
                    for step in range(4):
                        self.tick(1000000 + step * 5)
                self.assertIn("cached=7 pushed=0", logs.output[-1])
                self.importer.deliver = self.deliver
                with self.assertLogs("agent.backfill", level="INFO") as logs:
                    for step in range(4):
                        self.tick(1000400 + step * 5)
                self.assertIn("cached=0 pushed=7", logs.output[-1])
            finally:
                cache.db.close()

    def test_bad_query_result_retries_without_advancing(self):
        self.backend.wcf.query_sql = lambda *args: None
        with self.assertLogs("agent.backfill", level="ERROR"):
            self.tick()
        self.assertEqual(self.importer.cursors, {})
        self.assertEqual(self.importer.next_scan, 1000300)

    def test_bounds(self):
        importer = TextBackfill(None, None, None, days=500, batch=10000)
        self.assertEqual((importer.days, importer.batch), (30, 200))

    def test_multiple_shards_keep_separate_cursors(self):
        self.row(1)
        self.row(2)
        self.backend.wcf.get_dbs = lambda: ["MSG0.db", "MSG1.db", "MicroMsg.db"]
        self.tick()
        self.assertEqual(set(self.importer.cursors), {"MSG0.db", "MSG1.db"})
        self.assertEqual(len(self.sent), 4)

    def test_restart_replays_without_persistent_delivery_claim(self):
        self.row(1)
        self.tick()
        self.importer = TextBackfill(self.backend, self.deliver, lambda: None)
        self.tick(1000005)
        self.assertEqual([e.id for e in self.sent], [str(2692795953794526401)] * 2)

    def test_changed_account_resets_partial_cursor(self):
        self.row(1)
        self.row(2)
        self.tick()
        self.backend._self = "second"
        self.tick(1000005)
        self.assertEqual(len(self.sent), 4)
        self.assertEqual(self.sent[-1].chat.id, "second")


class QuoteTests(unittest.TestCase):
    xml = ("<msg><appmsg><type>57</type><title><![CDATA[Antwort & 好]]></title>"
           "<refermsg><type>1</type><svrid>9007199254740993</svrid>"
           "<fromusr>alice</fromusr><content>Q &amp; A</content>"
           "<createtime>999980</createtime></refermsg></appmsg></msg>")

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE MSG (localId, MsgSvrID, CreateTime, StrTalker, "
                        "StrContent, Type, IsSender, SubType, CompressContent)")
        self.sent = []
        hook = SimpleNamespace(get_dbs=lambda: ["MSG0.db"],
                               query_sql=lambda db, sql: [dict(r) for r in self.db.execute(sql)])
        backend = SimpleNamespace(_self="self", is_login=lambda: True, wcf=hook)
        self.importer = TextBackfill(backend, self.deliver, lambda: None, quotes=True)

    def deliver(self, event):
        self.sent.append(event)
        return True

    def row(self, n, content, blob=None, chat="peer", subtype=57, own=0, kind=49):
        self.db.execute("INSERT INTO MSG VALUES (?,?,999999,?,?,?,?,?,?)",
                        (n, 100+n, chat, content, kind, own, subtype, blob))

    def tick(self):
        with patch("backfill.time.time", return_value=1000000):
            self.importer.tick()

    def test_direct_reply_preserves_ids_and_escaped_content(self):
        self.row(1, self.xml)
        self.tick()
        event, = self.sent
        self.assertEqual((event.id, event.type, event.content), ("101", protocol.EVENT_TEXT, "Antwort & 好"))
        self.assertEqual(event.reply.to_dict(), dict(id="9007199254740993", sender="alice",
                                                   content="Q & A", ts=999980))
        self.assertEqual(event.mentions, [])

    def test_lz4_and_group_sender(self):
        import lz4.block
        blob = lz4.block.compress(self.xml.encode(), store_size=False)
        self.row(1, "", blob)
        self.row(2, "member:\n", blob, "room@chatroom")
        self.row(3, "", blob, "room@chatroom")
        with self.assertLogs("agent.backfill", level="INFO") as logs:
            self.tick()
        self.assertIn("quotes_parsed=2 quotes_skipped=1", logs.output[-1])
        self.assertEqual([e.from_user.id for e in self.sent], ["peer", "member"])
        self.assertEqual(self.sent[1].chat.id, "room@chatroom")
        self.assertEqual(self.sent[1].reply.id, "9007199254740993")

    def test_invalid_or_unrelated_rows_do_not_stop_plain_text(self):
        self.row(1, "", b"bad")
        self.row(2, "<msg>")
        self.row(3, self.xml, subtype=5)
        self.row(4, self.xml, own=1)
        self.row(5, self.xml.replace("<type>1<", "<type>3<"))
        self.row(6, self.xml.replace("9007199254740993", "0"))
        self.row(7, "plain", kind=1)
        self.tick()
        self.assertEqual([e.content for e in self.sent], ["plain"])

    def test_disabled_keeps_plain_text_only(self):
        self.importer.quotes = False
        self.row(1, self.xml)
        self.row(2, "plain", kind=1)
        self.tick()
        self.assertEqual([e.content for e in self.sent], ["plain"])

    def test_schema_without_compression(self):
        self.row(1, self.xml)
        self.db.execute("ALTER TABLE MSG RENAME COLUMN CompressContent TO Other")
        self.tick()
        self.assertEqual(self.sent[0].reply.content, "Q & A")

    def test_no_subtype_keeps_plain_text(self):
        self.row(1, self.xml)
        self.row(2, "plain", kind=1)
        self.db.execute("ALTER TABLE MSG RENAME COLUMN SubType TO Other")
        with self.assertLogs("agent.backfill", level="WARNING"):
            self.tick()
        self.assertEqual([e.content for e in self.sent], ["plain"])


@unittest.skipIf(os.name == "nt", "Wine profile layout")
class LocalImageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.backend = WcBackend(temp.name, lambda event: None)
        self.addCleanup(self.backend.stop)
        self.backend._self = "wxid_test"
        prefix = patch.dict(os.environ, {"WINEPREFIX": temp.name})
        prefix.start()
        self.addCleanup(prefix.stop)
        self.relative = "FileStorage/MsgAttach/" + "a" * 32 + "/Image/2026-12/photo.dat"
        self.extra = b"\x01\x00" + self.relative.replace("/", "\\").encode() + b"\0"
        self.path = (Path(temp.name) / "drive_c/users/agent/Documents/WeChat Files"
                     / "wxid_test" / self.relative)
        self.path.parent.mkdir(parents=True)

    def test_local_image_leaves_no_copy(self):
        from PIL import Image
        Image.new("RGB", (4, 4)).save(self.path, format="PNG")
        blob = self.backend.history_image("wxid_test", self.extra)
        self.assertEqual(blob.binary, self.path.read_bytes())
        self.assertEqual(list(Path(self.backend.workdir).iterdir()), [Path(self.backend.workdir) / "drive_c"])
        self.assertIsNone(self.backend._wcf)

    def test_missing_oversized_ambiguous_and_foreign_paths(self):
        load = self.backend.history_image
        self.assertIsNone(load("wxid_test", self.extra))
        with self.path.open("wb") as file:
            file.truncate(8 * 1024 * 1024 + 1)
        with patch("wc_backend._xor_decrypt") as read:
            self.assertIsNone(load("wxid_test", self.extra))
            self.path.write_bytes(b"test")
            self.assertIsNone(load("other", self.extra))
            self.assertIsNone(load("wxid_test", self.extra.replace(b"photo", b"..\\other")))
            self.assertIsNone(load("wxid_test", self.extra + self.extra.replace(b"photo", b"second")))
            self.path.unlink()
            self.path.symlink_to(Path(__file__).resolve())
            self.assertIsNone(load("wxid_test", self.extra))
            read.assert_not_called()


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "backfill.sqlite3")
        self.restart()
        self.sent = []
        self.event = protocol.Event("123", int(time.time()) * 1000, protocol.User("sender"),
                                    protocol.Chat("room", protocol.CHAT_GROUP),
                                    protocol.EVENT_TEXT, "private text")

    def restart(self):
        self.cache = HistoryReceipts()
        self.cache.open(self.path)
        self.addCleanup(self.cache.db.close)

    def send(self, account="self", recipient="@me:test", success=True):
        def push(event, number, mxid):
            self.sent.append(number)
            return success
        return self.cache.send(account, recipient, self.event, push)

    def reply(self, number=1, recipient="@me:test", mid="123", error=None):
        self.cache.accept(protocol.Message.from_dict({
            "type": protocol.MSG_RESPONSE, "mxid": recipient, "id": number,
            "data": {"type": protocol.REQ_EVENT, "data": {"id": mid}, "error": error}}))

    def test_confirmed_survives_restart_and_is_scoped(self):
        self.send()
        self.reply()
        self.cache.flush()
        self.cache.db.close()
        self.restart()
        self.assertIs(self.send(), ALREADY_CONFIRMED)
        self.assertEqual(self.sent, [1])
        self.assertNotIn("private text", str(list(self.cache.db.iterdump())))
        self.send(account="other")
        self.send(recipient="@other:test")
        self.event.chat.id = "other"
        self.send()
        self.assertEqual(len(self.sent), 4)

    def test_missing_and_invalid_receipts_replay(self):
        self.send()
        self.reply(number=2)
        self.reply(recipient="@other:test")
        self.reply(mid="124")
        self.reply(error={"message": "failed"})
        self.cache.flush()
        self.send()
        self.assertEqual(self.sent, [1, 2])
        self.reply(number=2)
        self.cache.flush()
        self.send()
        self.assertEqual(self.sent, [1, 2])

    def test_photo_confirmation_skips_file_access_after_restart(self):
        self.event.type = protocol.EVENT_PHOTO
        def push(event, number, recipient):
            self.assertEqual(event.data[0].binary, b"photo")
            self.reply(number=number, recipient=recipient, mid=event.id)
            return True
        def send(loader):
            return self.cache.send("self", "@me:test", self.event, push, loader)
        self.assertIs(send(lambda: None), IMAGE_UNAVAILABLE)
        self.assertTrue(send(lambda: protocol.BlobData(name="photo", mime="", binary=b"photo")))
        self.cache.flush()
        self.cache.db.close()
        self.restart()
        self.assertIs(send(self.fail), ALREADY_CONFIRMED)

    def test_failed_write_and_interrupted_flush_replay(self):
        self.assertFalse(self.send(success=False))
        self.reply()
        self.cache.flush()
        self.send()
        self.reply(number=2)
        self.cache.db.close()
        self.restart()
        self.send()
        self.assertEqual(self.sent, [1, 2, 1])

    def test_expired_receipts_are_removed(self):
        self.event.timestamp -= 31 * 86400000
        self.send()
        self.reply()
        self.cache.flush()
        self.cache.prune_at = 0
        self.cache.flush()
        self.send()
        self.assertEqual(self.sent, [1, 2])


if __name__ == "__main__":
    unittest.main()
