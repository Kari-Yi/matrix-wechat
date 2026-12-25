"""Bounded replay of received desktop text history; Matrix deduplicates IDs."""
from collections import OrderedDict
import logging
import queue
import sqlite3
import threading
import re
import time
import xml.etree.ElementTree as ET

import protocol

log = logging.getLogger("agent.backfill")
ALREADY_CONFIRMED = object()
IMAGE_UNAVAILABLE = object()
MAX_QUOTE = 512 * 1024
MAX_COMPRESSED = 64 * 1024


def quote_text(content, compressed):
    """Read only type-57 text replies, never forward raw app XML."""
    if compressed and isinstance(compressed, bytes) and len(compressed) <= MAX_COMPRESSED:
        import lz4.block
        try:
            raw = lz4.block.decompress(compressed, uncompressed_size=MAX_QUOTE)
            content = raw.rstrip(b"\0").decode("utf-8")
        except (lz4.block.LZ4BlockError, UnicodeDecodeError):
            pass  # Some profiles also store the XML in StrContent.
    if not content or len(content) > MAX_QUOTE or "<!DOCTYPE" in content:
        return None
    try:
        root = ET.fromstring(content.strip())
    except ET.ParseError:
        return None
    app = root if root.tag == "appmsg" else root.find("appmsg")
    if app is None or app.findtext("type") != "57":
        return None
    body = app.findtext("title") or ""
    ref = app.find("refermsg")
    if not body.strip() or ref is None or ref.findtext("type", "1") != "1":
        return None
    original = ref.findtext("content") or ""
    mid = ref.findtext("svrid") or ref.findtext("msgid") or ""
    if not original or not re.fullmatch(r"[1-9][0-9]{0,19}", mid):
        return None
    stamp = ref.findtext("createtime") or ""
    return body, protocol.ReplyInfo(
        id=mid, content=original, sender=ref.findtext("fromusr") or ref.findtext("displayname") or "",
        ts=int(stamp) if re.fullmatch(r"[0-9]{1,10}", stamp) else 0)


class HistoryReceipts:
    """Only the importer accesses SQLite. The websocket thread queues replies."""

    def __init__(self):
        self.pending = OrderedDict()
        self.lock = threading.Lock()
        self.responses = queue.Queue(maxsize=4096)
        self.sequence = 0
        self.db = None
        self.prune_at = 0

    def open(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS delivered ("
                        "account TEXT, mxid TEXT, chat TEXT, sender TEXT, "
                        "message TEXT, stamp INTEGER, "
                        "PRIMARY KEY(account, mxid, chat, sender, message)) WITHOUT ROWID")

    def flush(self):
        if self.db is None:
            return
        now = time.time()
        recorded = 0
        with self.db:
            if now >= self.prune_at:
                self.db.execute("DELETE FROM delivered WHERE stamp < ?",
                                (int(now - 30 * 86400) * 1000,))
                self.prune_at = now + 3600
            while True:
                try:
                    row = self.responses.get_nowait()
                except queue.Empty:
                    break
                recorded += self.db.execute(
                    "INSERT OR IGNORE INTO delivered VALUES (?,?,?,?,?,?)", row).rowcount
        if recorded:
            log.info("Saved %d history confirmations", recorded)

    def send(self, account, mxid, event, push, load_image=None):
        key = (account, mxid, event.chat.id, event.from_user.id, event.id)
        if self.db is None:
            if load_image:
                return IMAGE_UNAVAILABLE
            return push(event, 0, mxid)
        try:
            if self.db.execute(
                    "SELECT 1 FROM delivered WHERE account=? AND mxid=? AND chat=? "
                    "AND sender=? AND message=?", key).fetchone():
                return ALREADY_CONFIRMED
        except sqlite3.Error:
            log.exception("History cache read failed; using replay only")
            self.db.close()
            self.db = None
            if load_image:
                return IMAGE_UNAVAILABLE
            return push(event, 0, mxid)
        if load_image:
            blob = load_image()
            if not blob:
                return IMAGE_UNAVAILABLE
            event.data = [blob]
        with self.lock:
            self.sequence += 1
            number = self.sequence
            # Legacy bridges never reply. Eviction just permits another replay.
            if len(self.pending) >= 4096:
                self.pending.popitem(last=False)
            self.pending[number] = (*key, event.timestamp)
        if push(event, number, mxid):
            return True
        with self.lock:
            self.pending.pop(number, None)
        return False

    def accept(self, msg):
        response = msg.data
        if not (isinstance(response, protocol.Response) and not response.error
                and response.type == protocol.REQ_EVENT
                and isinstance(response.data, protocol.Event)):
            return
        with self.lock:
            row = self.pending.get(msg.id)
            if row is None or row[1] != msg.mxid or row[4] != response.data.id:
                return
            del self.pending[msg.id]
        try:
            self.responses.put_nowait(row)
        except queue.Full:
            log.warning("History confirmation queue full; will replay unrecorded IDs")


class TextBackfill:
    def __init__(self, backend, deliver, wait_reason, days=7, batch=100, quotes=False, images=False):
        self.backend, self.deliver, self.wait_reason = backend, deliver, wait_reason
        self.days = max(1, min(int(days), 30))
        self.batch = max(1, min(int(batch), 200))
        self.cursors = {}
        self.account = ""
        self.cutoff = 0
        self.next_scan = 0
        self.paused = None
        self.cached = self.pushed = 0
        self.quotes = quotes
        self.images = images
        self.images_skipped = self.images_pushed = self.images_cached = 0
        self.parsed_quotes = self.skipped_quotes = 0
        self.columns = {}

    def history_query(self, database, ts, local_id):
        fields = "localId, MsgSvrID, CreateTime, StrTalker, StrContent, Type"
        types = "Type=1"
        if self.quotes or self.images:
            if database not in self.columns:
                try:
                    info = self.backend.wcf.query_sql(database, "SELECT name FROM pragma_table_info('MSG')")
                except Exception:
                    log.warning("History schema lookup failed for %s; retrying next pass", database)
                    info = []
                self.columns[database] = {str(r.get("name", "")).lower() for r in info or []}
                if self.quotes and "subtype" not in self.columns[database]:
                    log.warning("History quotes unavailable in %s; no subtype column", database)
                if self.images and "bytesextra" not in self.columns[database]:
                    log.warning("History images unavailable in %s; no BytesExtra column", database)
            columns = self.columns[database]
            if self.quotes and "subtype" in columns:
                types = "(Type=1 OR (Type=49 AND SubType=57))"
                if "compresscontent" in columns:
                    fields += (f", CASE WHEN Type=49 AND length(CompressContent)<={MAX_COMPRESSED} "
                               "THEN CompressContent ELSE X'' END AS QuoteBlob")
            if self.images and "bytesextra" in columns:
                types = f"({types} OR Type=3)"
                fields += (", CASE WHEN Type=3 AND length(BytesExtra)<=65536 "
                           "THEN BytesExtra ELSE X'' END AS ImageExtra")
        return (f"SELECT {fields} FROM MSG WHERE {types} AND IsSender=0 AND MsgSvrID>0 "
                f"AND (CreateTime>{ts} OR (CreateTime={ts} AND localId>{local_id})) "
                f"ORDER BY CreateTime, localId LIMIT {self.batch}")

    def pause(self, reason):
        if self.paused != reason:
            log.info("Text history paused: %s", reason)
            self.paused = reason

    def tick(self):
        now = time.time()
        if now < self.next_scan:
            return
        reason = self.wait_reason()
        if reason:
            self.pause(reason)
            return
        self.next_scan = now + 5
        b = self.backend
        try:
            logged_in = b.is_login()
        except Exception:
            log.warning("History paused: WeChat login status unavailable", exc_info=True)
            self.next_scan = now + 30
            return
        if not logged_in:
            self.pause("waiting for WeChat login")
            return
        if not b._self:
            self.pause("waiting for WeChat account ID")
            return
        if self.paused:
            log.info("Text history resumed")
            self.paused = None
        if self.account != b._self:
            self.account = b._self
            self.images_skipped = self.images_pushed = self.images_cached = 0
            self.parsed_quotes = self.skipped_quotes = 0
            self.columns.clear()
            self.cached = self.pushed = 0
            self.cursors.clear()
            self.cutoff = int(now) - self.days * 86400
        try:
            databases = sorted(name for name in b.wcf.get_dbs()
                               if re.fullmatch(r"MSG\d*\.db", name, re.I))
            if not databases:
                log.warning("No MSG history databases available")
                self.next_scan = now + 300
                return
            complete = True
            for database in databases:
                ts, local_id = self.cursors.get(database, (self.cutoff, -1))
                rows = b.wcf.query_sql(database, self.history_query(database, ts, local_id))
                if not isinstance(rows, list):
                    raise ValueError("History query returned no row list")
                for row in rows:
                    event = self.event(row)
                    image = int(row["Type"]) == 3
                    result = IMAGE_UNAVAILABLE
                    if event is not None:
                        result = self.deliver(event, row.get("ImageExtra")) if image else self.deliver(event)
                        if not result:
                            log.warning("Text history delivery interrupted; retrying current row")
                            return
                        if result is ALREADY_CONFIRMED:
                            self.cached += 1
                        elif result is not IMAGE_UNAVAILABLE:
                            self.pushed += 1
                    if int(row["Type"]) == 49:
                        if event is None:
                            self.skipped_quotes += 1
                        else:
                            self.parsed_quotes += 1
                    self.cursors[database] = (int(row["CreateTime"]), int(row["localId"]))
                    if image:
                        if result is IMAGE_UNAVAILABLE:
                            self.images_skipped += 1
                        elif result is ALREADY_CONFIRMED:
                            self.images_cached += 1
                        else:
                            self.images_pushed += 1
                            return  # Limit uploads to one photo per scan step.
                complete = complete and len(rows) < self.batch
            if complete:
                # Revisit the window for delayed phone sync and failed Matrix
                # delivery. A websocket write is not a Matrix delivery receipt.
                self.cursors.clear()
                self.columns.clear()
                self.cutoff = int(now) - self.days * 86400
                self.next_scan = now + 300
                log.info("Text history pass complete; replay window=%s days cached=%d pushed=%d "
                         "quotes_parsed=%d quotes_skipped=%d images_cached=%d images_pushed=%d "
                         "images_skipped=%d", self.days, self.cached, self.pushed,
                         self.parsed_quotes, self.skipped_quotes, self.images_cached,
                         self.images_pushed, self.images_skipped)
                self.images_skipped = self.images_pushed = self.images_cached = 0
                self.parsed_quotes = self.skipped_quotes = 0
                self.cached = self.pushed = 0
        except Exception:
            log.exception("Text history scan failed; retrying in five minutes")
            self.next_scan = now + 300

    def event(self, row):
        talker = str(row["StrTalker"] or "")
        content = str(row["StrContent"] or "")
        if not talker:
            return None
        group = talker.endswith("@chatroom")
        sender = talker
        if group:
            sender, separator, content = content.partition(":\n")
            if not separator or not sender or re.search(r"[\s<>]", sender):
                return None  # never attribute a group message to the room itself
        reply = None
        if int(row["Type"]) == 49:
            if not self.quotes:
                return None
            parsed = quote_text(content, row.get("QuoteBlob"))
            if not parsed:
                return None
            content, reply = parsed
        image = int(row["Type"]) == 3
        if image and not self.images:
            return None
        if not image and not content:
            return None
        return protocol.Event(
            id=str(row["MsgSvrID"]), timestamp=int(row["CreateTime"]) * 1000,
            from_user=protocol.User(id=sender),
            chat=protocol.Chat(id=talker if group else self.account,
                               type=protocol.CHAT_GROUP if group else protocol.CHAT_PRIVATE),
            type=protocol.EVENT_PHOTO if image else protocol.EVENT_TEXT,
            content="" if image else content, reply=reply)
