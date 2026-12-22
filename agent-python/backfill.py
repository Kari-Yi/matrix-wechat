"""Bounded replay of received desktop text history; Matrix deduplicates IDs."""
import logging
import re
import time

import protocol

log = logging.getLogger("agent.backfill")


class TextBackfill:
    def __init__(self, backend, deliver, ready, days=7, batch=100):
        self.backend, self.deliver, self.ready = backend, deliver, ready
        self.days = max(1, min(int(days), 30))
        self.batch = max(1, min(int(batch), 200))
        self.cursors = {}
        self.account = ""
        self.cutoff = 0
        self.next_scan = 0

    def tick(self):
        now = time.time()
        if now < self.next_scan or not self.ready():
            return
        self.next_scan = now + 5
        b = self.backend
        try:
            logged_in = b.is_login()
        except Exception:
            log.warning("History paused: WeChat login status unavailable", exc_info=True)
            self.next_scan = now + 30
            return
        if not logged_in or not b._self:
            return
        if self.account != b._self:
            self.account = b._self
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
                rows = b.wcf.query_sql(database, (
                    "SELECT localId, MsgSvrID, CreateTime, StrTalker, StrContent "
                    "FROM MSG WHERE Type=1 AND IsSender=0 AND MsgSvrID>0 "
                    f"AND (CreateTime>{ts} OR (CreateTime={ts} AND localId>{local_id})) "
                    f"ORDER BY CreateTime, localId LIMIT {self.batch}"))
                if not isinstance(rows, list):
                    raise ValueError("History query returned no row list")
                for row in rows:
                    event = self.event(row)
                    if event is not None and not self.deliver(event):
                        return  # retry this row after transport recovery
                    self.cursors[database] = (int(row["CreateTime"]), int(row["localId"]))
                complete = complete and len(rows) < self.batch
            if complete:
                # Revisit the window for delayed phone sync and failed Matrix
                # delivery. A websocket write is not a Matrix delivery receipt.
                self.cursors.clear()
                self.cutoff = int(now) - self.days * 86400
                self.next_scan = now + 300
                log.info("Text history pass complete; replay window=%s days", self.days)
        except Exception:
            log.exception("Text history scan failed; retrying in five minutes")
            self.next_scan = now + 300

    def event(self, row):
        talker = str(row["StrTalker"] or "")
        content = str(row["StrContent"] or "")
        if not talker or not content:
            return None
        group = talker.endswith("@chatroom")
        sender = talker
        if group:
            sender, separator, content = content.partition(":\n")
            if not separator or not sender or any(c.isspace() for c in sender):
                return None  # never attribute a group message to the room itself
        return protocol.Event(
            id=str(row["MsgSvrID"]), timestamp=int(row["CreateTime"]) * 1000,
            from_user=protocol.User(id=sender),
            chat=protocol.Chat(id=talker if group else self.account,
                               type=protocol.CHAT_GROUP if group else protocol.CHAT_PRIVATE),
            type=protocol.EVENT_TEXT, content=content)
