"""WeChatFerry (wcferry) backend adapter.

Maps between the bridge protocol (protocol.py) and the wcferry API.
All API assumptions below were verified against the wcferry v39.5.2
source (WeChat 3.9.12.51):

- ``clients/python/wcferry/client.py`` (Wcf methods and signatures)
- ``WeChatFerry/spy/message_handler.cpp`` (real message type numbers,
  field semantics: ``thumb``/``extra`` are absolute paths, ``is_self``
  flag, group sender handling, ``ts`` in seconds)

Important differences to the old ComWeChatRobot hook:
- ``download_attach`` returns only a status int; use the wrapper methods
  ``download_image``/``download_video``/``get_audio_msg`` for media.
- ``get_info_by_wxid`` is not implemented -> user info comes from the
  contacts list.
- ``send_text`` wants ``aters`` as a comma-separated string.
- Revoke messages are type 10002 (0x2712); 10000 is generic system.
- Files arrive as type 0x41000031, quotes as 0x31000031.
- ``get_chatrooms`` does not exist -> groups are @chatroom contacts.
"""

from __future__ import annotations

import base64
import html
import functools
import logging
import os
import queue
import re
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import xml.etree.ElementTree as ET
from typing import Any, Callable, Dict, List, Optional

import protocol

log = logging.getLogger("agent.wc")

# WeChat message types (wcferry v39.5.2 / WeChat 3.9.12.51, from
# WeChatFerry/spy/message_handler.cpp GetMsgTypes)
WX_TEXT = 1
WX_IMAGE = 3
WX_VOICE = 34              # 0x22
WX_FRIEND_CONFIRM = 37     # 0x25 (ignore)
WX_CARD = 42               # 0x2A
WX_VIDEO = 43              # 0x2B
WX_EMOJI = 47              # 0x2F
WX_LOCATION = 48           # 0x30
WX_APP = 49                # 0x31 (legacy: file/transfer/link)
WX_VOIP = 50               # 0x32 (ignore)
WX_WXINIT = 51             # 0x33 "微信初始化" (ignore)
WX_MINIVIDEO = 62          # 0x3E 小视频 -> handle like video
WX_REDPACKET = 66          # 0x42 微信红包 (ignore for now)
WX_SYS_NOTICE = 9999       # 0x270F SYSNOTICE
WX_SYSTEM = 10000          # 0x2710 red packet / system message
WX_REVOKE = 10002          # 0x2712 revoke (3.9.x has its own type)

# 3.9.x "app" messages encoded with category bits in the type
WX_APP_LINK = 0x1000031            # link
WX_APP_REDPACKET = 0x1A000031      # red packet
WX_APP_VIDEO_CHANNEL = 0x2D000031  # channels video
WX_APP_VIDEO_CARD = 0x2E000031     # channels card
WX_APP_QUOTE = 0x31000031          # quote/reply
WX_APP_PAT = 0x37000031            # pat-a-member
WX_APP_MUSIC = 0x3E000031          # music link
WX_APP_FILE = 0x41000031           # file

# Messages whose parsing may block on a download -> run in the media worker.
_MEDIA_TYPES = {WX_IMAGE, WX_VIDEO, WX_MINIVIDEO, WX_VOICE, WX_EMOJI, WX_APP_FILE}

_AT_LIST_RE = re.compile(r"<atuserlist>(.*?)</atuserlist>")
_MSGID_RE = re.compile(r"<msgid>(.*?)</msgid>")
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
_LABEL_RE = re.compile(r'label="([^"]*)"')
_DESC_RE = re.compile(r'poiname="([^"]*)"|des="([^"]*)"', re.S)
_REFERMSG_RE = re.compile(r"<refermsg>.*?<content>(.*?)</content>.*?</refermsg>", re.S)

# A valid 1x1 transparent PNG. WeChatFerry's native FUNC_SEND_XML handler
# constructs std::string directly from the protobuf path field. The official
# Python client omits that field when no thumbnail is supplied, which leaves a
# null pointer and makes v39.5.2 throw before it can send type-57 replies.
_QUOTE_THUMBNAIL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAA"
    "BQABpfZFQAAAAABJRU5ErkJggg==")

CONTACTS_CACHE_TTL = 60.0
AVATAR_CACHE_TTL = 300.0
MAX_EMBEDDED_AVATAR_BYTES = 1024 * 1024


def _wine_to_host_path(path: str, wineprefix: str) -> str:
    """Map a path returned by the Windows hook into the shared Wine tree."""
    if not path or not re.match(r"^[A-Za-z]:[\\/]", path):
        return path
    drive = path[0].lower()
    rest = path[2:].replace("\\", "/").lstrip("/")
    if drive == "z":
        return "/" + rest
    return os.path.join(wineprefix, f"drive_{drive}", *rest.split("/"))


def _host_to_wine_path(path: str, wineprefix: str) -> str:
    """Map a Linux path into the drive namespace visible to Wine."""
    if not path or re.match(r"^[A-Za-z]:[\\/]", path):
        return path
    absolute = os.path.abspath(path)
    drive_c = os.path.abspath(os.path.join(wineprefix, "drive_c"))
    try:
        relative = os.path.relpath(absolute, drive_c)
    except ValueError:
        relative = ".."
    if relative != ".." and not relative.startswith(".." + os.sep):
        return "C:\\" + relative.replace("/", "\\")
    return "Z:" + absolute.replace("/", "\\")


def _xml_child_text(xml: str, tag: str) -> str:
    # Leading whitespace before an XML declaration is invalid for expat, and
    # _xml_source may prepend a newline when only one of the two fields is set.
    try:
        root = ET.fromstring(xml.strip())
    except ET.ParseError:
        return ""
    el = root.find(f".//{tag}")
    if el is None or el.text is None:
        return ""
    return el.text


# WeChat 3.9.x .dat media is XOR-obfuscated; the hook's decrypt hangs here.
_XOR_MAGIC = [
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"GIF8", "gif"),
    (b"BM", "bmp"),
    (b"#!SILK_V3", "silk"),
    (b"\x02#!SILK_V3", "silk"),
]


def _emoji_urls(xml: str) -> List[str]:
    """Return full-size and preview sticker URLs in preference order."""
    urls: List[str] = []
    try:
        root = ET.fromstring(xml.strip())
        emoji = root if root.tag == "emoji" else root.find(".//emoji")
        if emoji is not None:
            for key in ("cdnurl", "thumburl"):
                value = html.unescape((emoji.attrib.get(key) or "").strip())
                if value and value not in urls:
                    urls.append(value)
    except ET.ParseError:
        # Some hook versions return a fragment with non-XML prefixes. Keep a
        # conservative attribute fallback for those payloads.
        for key in ("cdnurl", "thumburl"):
            match = re.search(rf'\b{key}\s*=\s*["\']([^"\']+)["\']', xml, re.S)
            if match:
                value = html.unescape(match.group(1).strip())
                if value and value not in urls:
                    urls.append(value)
    return urls


def _http_get(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _xor_decrypt(path: str, out_dir: str, tag: str) -> str:
    """Decode a WeChat .dat file (single-byte XOR) into a real image file.

    Returns the path of the decoded file, or "" if the magic bytes never match
    a known image format (then the caller may still try the hook).
    """
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return ""
    if len(data) < 8:
        return ""
    key = None
    ext = ""
    for k in range(256):
        head = bytes(b ^ k for b in data[:12])
        for magic, candidate_ext in _XOR_MAGIC:
            if head.startswith(magic):
                key, ext = k, candidate_ext
                break
        if key is None and head.startswith(b"RIFF") and head[8:12] == b"WEBP":
            key, ext = k, "webp"
        if key is None and head[4:8] == b"ftyp":
            key, ext = k, "mp4"
        if key is not None:
            break
    if key is None:
        return ""
    out = os.path.join(out_dir, f"{tag}.{ext}")
    with open(out, "wb") as f:
        f.write(bytes(b ^ key for b in data))
    return out



def _xml_refermsg(xml: str) -> tuple[str, str, str, int]:
    """Extract quoted text, sender, server ID and timestamp from quote XML."""
    refer = ""
    sender = ""
    msgid = ""
    timestamp = 0
    m = re.search(r"<refermsg>(.*?)</refermsg>", xml, re.S)
    if m:
        block = m.group(1)
        cm = re.search(r"<content>(.*?)</content>", block, re.S)
        if cm:
            refer = cm.group(1)
        for tag in ("fromusr", "displayname", "chatusr"):
            sm = re.search(rf"<{tag}>(.*?)</{tag}>", block, re.S)
            if sm and sm.group(1):
                sender = sm.group(1)
                break
        for tag in ("svrid", "msgid"):
            im = re.search(rf"<{tag}>(.*?)</{tag}>", block, re.S)
            if im and im.group(1):
                msgid = im.group(1)
                break
        tm = re.search(r"<createtime>(\d+)</createtime>", block)
        if tm:
            timestamp = int(tm.group(1))
    return refer, sender, msgid, timestamp


class WcBackend:
    """Thin wrapper around wcferry with the agent's needs."""

    def __init__(self, workdir: str, on_message: Callable[[protocol.Event], None], self_wxid: str = ""):
        self.workdir = workdir
        self.on_message = on_message
        self._wcf = None
        self.hook_recovery = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._receive_lock = threading.Lock()
        self._receiving_enabled = False
        self._history_lock = threading.Lock()
        # Media downloads (which can block for tens of seconds) run here so the
        # pump keeps delivering text messages.
        self._media_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="media")
        self._history: Dict[str, float] = {}
        self._pending_send_lock = threading.Lock()
        self._pending_send: Optional[Dict[str, Any]] = None
        self._self: str = ""
        self._configured_self = self_wxid
        self._contacts: List[Dict[str, Any]] = []
        self._contacts_at: float = 0.0
        self._avatars: Dict[str, tuple[str, float]] = {}

    def _local_path(self, path: str) -> str:
        if os.name == "nt":
            return path
        return _wine_to_host_path(path, os.environ.get("WINEPREFIX", os.path.expanduser("~/.wine")))

    def _hook_path(self, path: str) -> str:
        if os.name == "nt":
            # The Windows client rejects relative media paths. This matters
            # when the agent itself runs under Wine and ``workdir`` is ``.``.
            return os.path.abspath(path)
        return _host_to_wine_path(path, os.environ.get("WINEPREFIX", os.path.expanduser("~/.wine")))

    def _install_wine_path_adapter(self, client: Any) -> None:
        """Let native Python validate paths that the Windows hook can open."""
        if os.name == "nt" or not hasattr(client, "_process_path"):
            return
        process_path = client._process_path

        @functools.wraps(process_path)
        def process_shared_path(path):
            if (isinstance(path, str)
                    and re.match(r"^[A-Za-z]:[\\/]", path)
                    and os.path.exists(self._local_path(path))):
                # Keep the Wine path in the RPC request, but validate the
                # corresponding shared Linux file instead of returning -101.
                return path
            return process_path(path)

        client._process_path = process_shared_path

    # --- lifecycle ---------------------------------------------------------

    @staticmethod
    def _hook_running() -> bool:
        """True if the wcferry spy already listens inside WeChat (port 10086)."""
        import socket  # noqa: PLC0415
        try:
            with socket.create_connection(("127.0.0.1", 10086), timeout=1.0):
                return True
        except OSError:
            return False

    @property
    def wcf(self):
        if self._wcf is None:
            from wcferry import Wcf  # noqa: PLC0415
            forced_host = os.environ.get("WCF_HOST", "").strip()
            # One injection per WeChat session: attach if a spy already runs.
            if forced_host:
                log.info("connecting to wcferry hook on %s:10086", forced_host)
                self._wcf = Wcf(host=forced_host, port=10086, block=False)
            elif self._hook_running():
                log.info("attaching to running wcferry hook on 127.0.0.1:10086")
                self._wcf = Wcf(host="127.0.0.1", port=10086, block=False)
            else:
                log.info("injecting wcferry into WeChat")
                # block=False: do not wait for the WeChat login here.
                self._wcf = Wcf(debug=False, block=False)
            # Pair1 uses one shared request/reply stream across the pump,
            # bridge handlers and media workers. Keep each exchange atomic.
            send_request = self._wcf._send_request
            request_lock = threading.RLock()

            @functools.wraps(send_request)
            def locked_request(*args, **kwargs):
                with request_lock:
                    if not args or not hasattr(args[0], "func"):
                        return send_request(*args, **kwargs)
                    from wcferry.client import wcf_pb2
                    if args[0].func != wcf_pb2.FUNC_IS_LOGIN:
                        return send_request(*args, **kwargs)
                    try:
                        response = send_request(*args, **kwargs)
                        # WCF 39.5.2 returns an empty protobuf after two timeouts.
                        if not response.HasField("status"):
                            raise TimeoutError("WeChatFerry did not return a login status")
                    except TimeoutError:
                        if self.hook_recovery:
                            self.hook_recovery.observe(False)
                        raise
                    if self.hook_recovery:
                        self.hook_recovery.observe(True)
                    return response

            self._wcf._send_request = locked_request
            self._install_wine_path_adapter(self._wcf)
        return self._wcf

    def start(self) -> None:
        """Initialize wcferry and start the message pump."""
        os.makedirs(self.workdir, exist_ok=True)
        self._refresh_self()
        self._stop.clear()
        self._thread = threading.Thread(target=self._pump, name="wcf-pump", daemon=True)
        self._thread.start()
        log.info("wcferry backend started (self=%s)", self._self)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._media_executor.shutdown(wait=False)

    def _pump(self) -> None:
        while not self._stop.is_set():
            if not self.ensure_receiving():
                # Leave messages in WCF's queue until login identifies the
                # receiver used by the bridge's private portal key.
                self._stop.wait(1 if not self._self else 2)
                continue
            try:
                msg = self.wcf.get_msg(block=False)
            except queue.Empty:
                time.sleep(0.2)
                continue
            except Exception:  # pragma: no cover
                time.sleep(1)
                continue
            if msg is None:
                continue
            if int(getattr(msg, "type", 0)) in _MEDIA_TYPES:
                self._media_executor.submit(self._convert_and_push, msg)
            else:
                self._convert_and_push(msg)

    def ensure_receiving(self) -> bool:
        """Refresh login identity and enable reception without a restart."""
        if self._receiving_enabled and self._self:
            return True
        # The pump and a login poll can race to start the same SDK listener.
        with self._receive_lock:
            if not self._self:
                self._refresh_self()
            if not self._self:
                return False
            if self._receiving_enabled:
                return True
            try:
                self._receiving_enabled = bool(self.wcf.enable_receiving_msg())
            except Exception:
                log.exception("failed to enable WeChat message reception")
            if self._receiving_enabled:
                log.info("WeChat message reception enabled for %s", self._self)
            else:
                log.warning("WeChat message reception is not ready; retrying")
            return self._receiving_enabled

    def _convert_and_push(self, msg: Any) -> None:
        try:
            event = self._convert(msg)
        except Exception:
            log.exception("failed to convert wx msg id=%s type=%s", getattr(msg, "id", "?"), getattr(msg, "type", "?"))
            return
        if event is not None:
            self.on_message(event)

    def _record_sent_echo(self, msg: Any) -> None:
        """Attach WCF's real server ID to the currently pending bridge send."""
        msgid = str(getattr(msg, "id", "") or "")
        if not msgid:
            return
        with self._pending_send_lock:
            pending = self._pending_send
            if pending is None:
                return
            event = pending["event"]
            if (event.type == protocol.EVENT_TEXT and event.reply is None
                    and (getattr(msg, "content", "") or "") != event.content):
                return
            pending["id"] = msgid
            pending["ready"].set()
        log.info("matched sent WeChat echo id=%s", msgid)

    def _refresh_self(self) -> str:
        try:
            wxid = self.wcf.get_self_wxid()
        except Exception as exc:
            log.debug("Own ID lookup failed (%s); trying profile", type(exc).__name__)
            wxid = ""
        if not wxid:
            try:
                wxid = (self.wcf.get_user_info() or {}).get("wxid", "")
            except Exception as exc:
                log.debug("Own profile lookup failed (%s)", type(exc).__name__)
        if not wxid and self._configured_self:
            try:
                if self.is_login():
                    wxid = self._configured_self
            except Exception as exc:
                log.debug("Cannot confirm login (%s)", type(exc).__name__)
        if wxid:
            self._self = wxid
        return wxid or ""

    # --- read --------------------------------------------------------------

    def is_login(self) -> bool:
        # Propagate hook failures to the bridge instead of reporting logout.
        status = self.wcf.is_login()
        if status is None:
            raise RuntimeError("WeChatFerry returned no login status")
        return bool(status)

    def get_login_qr(self) -> str:
        """Return the opaque login payload generated by WeChatFerry."""
        try:
            return self.wcf.get_qrcode() or ""
        except Exception:
            log.exception("failed to get WeChat login QR payload")
            return ""

    def get_self(self) -> Optional[protocol.UserInfo]:
        current = self._refresh_self()
        try:
            info = self.wcf.get_user_info()
        except Exception:
            # Profile metadata is optional when the account ID was resolved.
            info = {}
        info = info or {}
        current = info.get("wxid", "") or current
        if not current:
            return None
        self._self = current
        return protocol.UserInfo(
            id=self._self,
            name=info.get("name") or "",
            avatar=self._get_avatar(self._self, info),
            remark=info.get("remark") or "")

    def _get_contacts(self) -> List[Dict[str, Any]]:
        now = time.time()
        if self._contacts and now - self._contacts_at < CONTACTS_CACHE_TTL:
            return self._contacts
        try:
            self._contacts = list(self.wcf.get_contacts())
        except Exception:
            return self._contacts
        self._contacts_at = now
        return self._contacts

    def _get_avatar(self, wxid: str, contact: Optional[Dict[str, Any]] = None) -> str:
        """Return a contact's profile image URL from WeChat's local database."""
        if not wxid:
            return ""

        # Some compatible backends include the URL directly in contact rows.
        contact = contact or {}
        for key in ("avatar", "bigHeadImgUrl", "smallHeadImgUrl"):
            url = contact.get(key) or ""
            if url:
                return str(url)

        now = time.time()
        cached = self._avatars.get(wxid)
        if cached and now - cached[1] < AVATAR_CACHE_TTL:
            return cached[0]

        # wcferry 39.5.2 omits avatars from get_contacts(), but exposes the
        # standard WeChat ContactHeadImgUrl table through query_sql().
        escaped = wxid.replace("'", "''")
        sql = ("SELECT bigHeadImgUrl, smallHeadImgUrl FROM ContactHeadImgUrl "
               f"WHERE usrName = '{escaped}' LIMIT 1;")
        url = ""
        try:
            rows = self.wcf.query_sql("MicroMsg.db", sql)
            if rows:
                row = rows[0]
                url = row.get("bigHeadImgUrl") or row.get("smallHeadImgUrl") or ""
        except Exception as exc:
            # Avatar support is optional on forks with a different DB schema.
            log.debug("failed to read avatar for %s: %s", wxid, exc)

        # Official accounts and WeCom contacts may have a local thumbnail
        # even when the URL is missing or inaccessible outside WeChat.
        # Keep the URL if the cached data is unusable.
        business = wxid.startswith("gh_") or wxid.endswith("@openim")
        if business or (not url and wxid.endswith("@chatroom")):
            sql = ("SELECT smallHeadBuf FROM ContactHeadImg1 "
                   f"WHERE usrName = '{escaped}' LIMIT 1;")
            try:
                rows = self.wcf.query_sql("Misc.db", sql)
                if rows:
                    blob = rows[0].get("smallHeadBuf")
                    if isinstance(blob, bytes) and 0 < len(blob) <= MAX_EMBEDDED_AVATAR_BYTES:
                        if blob.startswith(b"\x89PNG\r\n\x1a\n"):
                            mime = "image/png"
                        elif blob.startswith(b"GIF87a") or blob.startswith(b"GIF89a"):
                            mime = "image/gif"
                        elif blob.startswith(b"RIFF") and blob[8:12] == b"WEBP":
                            mime = "image/webp"
                        elif blob.startswith(b"\xff\xd8\xff"):
                            mime = "image/jpeg"
                        else:
                            mime = ""
                            log.debug("cached avatar has an unknown format for %s", wxid)
                        if mime:
                            encoded = base64.b64encode(blob).decode("ascii")
                            url = f"data:{mime};base64,{encoded}"
                    elif isinstance(blob, bytes) and len(blob) > MAX_EMBEDDED_AVATAR_BYTES:
                        log.warning("ignoring oversized avatar for %s", wxid)
            except Exception as exc:
                log.debug("failed to read cached avatar for %s: %s", wxid, exc)
        self._avatars[wxid] = (str(url), now)
        return str(url)

    def get_user_info(self, wxid: str) -> Optional[protocol.UserInfo]:
        # get_info_by_wxid is not implemented in wcferry -> search contacts.
        for c in self._get_contacts():
            if c.get("wxid") == wxid:
                return protocol.UserInfo(
                    id=wxid, name=c.get("name") or "",
                    avatar=self._get_avatar(wxid, c),
                    remark=c.get("remark") or "")
        return None

    def get_friend_list(self) -> List[protocol.UserInfo]:
        # wcferry's get_friends() intentionally removes gh_ official accounts.
        # They are real Matrix portal candidates, so filter the full contact
        # list ourselves and keep subscription services.
        contacts = self._get_contacts()
        system_contacts = {
            "fmessage", "medianote", "floatbottle", "filehelper", "newsapp",
        }
        out: List[protocol.UserInfo] = []
        for c in contacts:
            wxid = c.get("wxid", "")
            if not wxid or wxid.endswith("@chatroom") or wxid in system_contacts:
                continue
            out.append(protocol.UserInfo(
                id=wxid, name=c.get("name") or "",
                remark=c.get("remark") or ""))
        return out

    def get_group_list(self) -> List[protocol.GroupInfo]:
        # wcferry has no get_chatrooms -> groups are @chatroom contacts.
        out: List[protocol.GroupInfo] = []
        for c in self._get_contacts():
            wxid = c.get("wxid", "")
            if not wxid or not wxid.endswith("@chatroom"):
                continue
            out.append(protocol.GroupInfo(id=wxid, name=c.get("name") or ""))
        return out

    def get_group_info(self, wxid: str) -> Optional[protocol.GroupInfo]:
        members = list(self.wcf.get_chatroom_members(wxid).keys())
        notice = self._get_group_notice(wxid)
        for c in self._get_contacts():
            if c.get("wxid") == wxid:
                return protocol.GroupInfo(
                    id=wxid, name=c.get("name") or "",
                    avatar=self._get_avatar(wxid, c), notice=notice, members=members)
        return protocol.GroupInfo(
            id=wxid, avatar=self._get_avatar(wxid), notice=notice, members=members)

    def _get_group_notice(self, wxid: str) -> str:
        """Return the currently stored group announcement, if available."""
        if not wxid or not wxid.endswith("@chatroom"):
            return ""
        escaped = wxid.replace("'", "''")
        sql = ("SELECT Announcement FROM ChatRoomInfo "
               f"WHERE ChatRoomName = '{escaped}' LIMIT 1;")
        try:
            rows = self.wcf.query_sql("MicroMsg.db", sql)
            if rows:
                return str(rows[0].get("Announcement") or "")
        except Exception as exc:
            # Compatible backends and older database schemas may not expose
            # ChatRoomInfo. A missing announcement must not block the portal.
            log.debug("failed to read group notice for %s: %s", wxid, exc)
        return ""

    def get_group_members(self, wxid: str) -> List[str]:
        return list(self.wcf.get_chatroom_members(wxid).keys())

    def get_group_member_nickname(self, group: str, wxid: str) -> str:
        members = self.wcf.get_chatroom_members(group)
        return members.get(wxid, "")

    # --- send --------------------------------------------------------------

    def send_event(self, event: protocol.Event) -> str:
        target = event.chat.id
        log.info("sending event type=%s chat=%s", protocol.EVENT_NAMES.get(event.type, event.type), target)
        pending = {"id": "", "ready": threading.Event(), "event": event}
        with self._pending_send_lock:
            self._pending_send = pending
        try:
            if event.type == protocol.EVENT_TEXT:
                if event.reply is not None:
                    thumbnail = self._hook_path(self._quote_thumbnail_path())
                    status = self.wcf.send_xml(
                        target, self._quote_xml(event), WX_APP, thumbnail)
                    self._require_send_ok(status, "send_xml")
                else:
                    # wcferry wants aters as a comma-separated string (or notify@all).
                    aters = ",".join(event.mentions) if event.mentions else ""
                    status = self.wcf.send_text(event.content, target, aters)
                    if status != 0:
                        raise RuntimeError(f"wcferry send_text failed (status {status})")
            elif event.type == protocol.EVENT_PHOTO:
                path = self._save_blob(event.data[0], "img")
                status = self.wcf.send_image(self._hook_path(path), target)
                self._require_send_ok(status, "send_image")
            elif event.type == protocol.EVENT_STICKER:
                path = self._save_blob(event.data, "emoji")
                status = self.wcf.send_emotion(self._hook_path(path), target)
                self._require_send_ok(status, "send_emotion")
            elif event.type in (protocol.EVENT_VIDEO, protocol.EVENT_FILE):
                path = self._save_blob(event.data, "file")
                status = self.wcf.send_file(self._hook_path(path), target)
                self._require_send_ok(status, "send_file")
            else:
                raise ValueError(f"cannot send event type {protocol.EVENT_NAMES.get(event.type, event.type)}")
            if self._receiving_enabled:
                pending["ready"].wait(2.0)
            return str(pending["id"])
        finally:
            with self._pending_send_lock:
                if self._pending_send is pending:
                    self._pending_send = None

    def _quote_xml(self, event: protocol.Event) -> str:
        """Build the native WeChat type-57 payload for a quoted reply."""
        reply = event.reply
        if reply is None:
            raise ValueError("quoted reply has no reply metadata")

        display_name = reply.sender
        try:
            if event.chat.id.endswith("@chatroom"):
                display_name = (
                    self.get_group_member_nickname(event.chat.id, reply.sender)
                    or display_name)
            else:
                info = self.get_user_info(reply.sender)
                if info is not None:
                    display_name = info.name or info.remark or display_name
        except Exception as exc:
            log.debug("failed to resolve quoted sender %s: %s", reply.sender, exc)

        root = ET.Element("msg")
        appmsg = ET.SubElement(root, "appmsg", {"appid": "", "sdkver": "0"})
        ET.SubElement(appmsg, "title").text = event.content
        ET.SubElement(appmsg, "type").text = "57"
        refer = ET.SubElement(appmsg, "refermsg")
        ET.SubElement(refer, "type").text = "1"
        ET.SubElement(refer, "svrid").text = reply.id
        ET.SubElement(refer, "fromusr").text = reply.sender
        ET.SubElement(refer, "chatusr").text = (
            event.chat.id if event.chat.id.endswith("@chatroom") else "")
        ET.SubElement(refer, "displayname").text = display_name
        ET.SubElement(refer, "content").text = reply.content
        ET.SubElement(refer, "createtime").text = str(reply.ts)
        ET.SubElement(root, "fromusername").text = self._self
        ET.SubElement(root, "scene").text = "0"
        return ET.tostring(root, encoding="unicode")

    def _quote_thumbnail_path(self) -> str:
        """Return a real thumbnail path so WCF never receives a null path."""
        os.makedirs(self.workdir, exist_ok=True)
        path = os.path.join(self.workdir, ".matrix-wechat-quote.png")
        if not os.path.isfile(path):
            with open(path, "wb") as handle:
                handle.write(_QUOTE_THUMBNAIL)
        return path

    @staticmethod
    def _require_send_ok(status: int, operation: str) -> None:
        if status != 0:
            raise RuntimeError(f"wcferry {operation} failed (status {status})")

    def _save_blob(self, blob: protocol.BlobData, subdir: str) -> str:
        os.makedirs(os.path.join(self.workdir, subdir), exist_ok=True)
        name = blob.name or f"{int(time.time() * 1000)}.bin"
        path = os.path.join(self.workdir, subdir, os.path.basename(name))
        with open(path, "wb") as f:
            f.write(blob.binary)
        return path

    # --- conversion --------------------------------------------------------

    @staticmethod
    def _msg_self(msg: Any) -> bool:
        from_self = getattr(msg, "from_self", None)
        if callable(from_self):
            try:
                return bool(from_self())
            except Exception:
                pass
        return False

    def _read_blob(self, path: str, name: str = "") -> Optional[protocol.BlobData]:
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as e:
            log.warning("blob: cannot read %r: %s", path, e)
            return None
        if not data:
            log.warning("blob: %r is empty", path)
            return None
        return protocol.BlobData(binary=data, name=name or os.path.basename(path), mime="")

    def _download_status(self, msg: Any) -> bool:
        """Run download_attach (status int only) and return success."""
        msgid = int(getattr(msg, "id", 0) or 0)
        thumb = getattr(msg, "thumb", "") or ""
        extra = getattr(msg, "extra", "") or ""
        local_extra = self._local_path(extra)
        started = time.time()
        try:
            status = self.wcf.download_attach(msgid, thumb, extra)
        except Exception:
            log.exception("download_attach failed for msg %s", msgid)
            return False
        log.info("media: download_attach id=%s thumb=%r extra=%r -> status=%s in %.1fs, extra_exists=%s",
                 msgid, thumb, extra, status, time.time() - started,
                 os.path.isfile(local_extra) if local_extra else False)
        return status == 0

    # -- media fetch helpers (seams for tests) ------------------------------

    def _download_to(self, msg: Any, target: str, wait: float = 10.0) -> bool:
        """Ask the hook to download an attachment to `target` and wait for it."""
        msgid = int(getattr(msg, "id", 0) or 0)
        try:
            status = self.wcf.download_attach(
                msgid, getattr(msg, "thumb", "") or "", self._hook_path(target))
        except Exception:
            log.exception("download_attach(target) failed for msg %s", msgid)
            return False
        deadline = time.time() + wait
        while time.time() < deadline and not os.path.isfile(target):
            time.sleep(0.3)
        ok = os.path.isfile(target)
        log.info("media: download_attach(target=%r) id=%s status=%s exists=%s", target, msgid, status, ok)
        return ok

    def history_image(self, account: str, extra: bytes) -> Optional[protocol.BlobData]:
        """Resolve only a single local attachment under the current desktop profile."""
        if (not account or account != self._self or not re.fullmatch(r"[\w@-]+", account)
                or not isinstance(extra, bytes)):
            return None
        # BytesExtra may also contain a thumbnail. Never use an arbitrary path
        # from a message, or search other accounts for a matching filename.
        matches = set(re.findall(
            rb"FileStorage/MsgAttach/([0-9a-f]{32})/Image/(\d{4}-\d{2})/([a-z0-9_-]{1,128}\.dat)",
            extra.replace(b"\\", b"/"), re.I))
        if len(matches) != 1:
            return None
        folder, month, name = (part.decode("ascii") for part in matches.pop())
        if os.name == "nt":
            documents = Path.home() / "Documents"
        elif os.environ.get("WINEPREFIX"):
            documents = Path(os.environ["WINEPREFIX"]) / "drive_c/users/agent/Documents"
        else:
            return None
        root = documents / "WeChat Files" / account / "FileStorage" / "MsgAttach"
        try:
            path = root / folder / "Image" / month / name
            if not path.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
                return None
            if not path.is_file() or not 0 < path.stat().st_size <= 8 * 1024 * 1024:
                return None
            with tempfile.TemporaryDirectory(dir=self.workdir) as tmp:
                local = _xor_decrypt(str(path), tmp, "image")
                if not local or Path(local).suffix.lower() not in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}:
                    return None
                return self._read_blob(local, "image")
        except (OSError, RuntimeError):
            return None

    def _fetch_image(self, msg: Any) -> str:
        msgid = int(getattr(msg, "id", 0) or 0)
        extra = getattr(msg, "extra", "") or ""
        thumb = getattr(msg, "thumb", "") or ""
        local_extra = self._local_path(extra)
        local_thumb = self._local_path(thumb)
        log.info("media: image id=%s extra=%r extra_exists=%s thumb=%r thumb_exists=%s",
                 msgid, extra, os.path.isfile(local_extra) if local_extra else False,
                 thumb, os.path.isfile(local_thumb) if local_thumb else False)
        try:
            if extra and not os.path.isfile(local_extra):
                # download_attach is async: wait for the file before decoding.
                self._download_status(msg)
                deadline = time.time() + 15
                while time.time() < deadline and not os.path.isfile(local_extra):
                    time.sleep(0.5)
                log.info("media: image id=%s extra arrived=%s after grace period",
                         msgid, os.path.isfile(local_extra))
            # WeChat 3.9.x .dat files are single-byte XOR encoded; decode them
            # locally because FUNC_DECRYPT_IMAGE hangs on this hook build.
            if extra and os.path.isfile(local_extra):
                started = time.time()
                local = _xor_decrypt(local_extra, self.workdir, f"img_{msgid}")
                log.info("media: xor-decrypt id=%s -> %r in %.2fs", msgid, local, time.time() - started)
                if local:
                    return local
            if extra and os.path.isfile(local_extra):
                # Unknown container: last resort, ask the hook (it may time out).
                started = time.time()
                try:
                    path = self.wcf.decrypt_image(extra, self._hook_path(self.workdir))
                except Exception:
                    log.exception("media: decrypt_image failed for msg %s", msgid)
                    path = ""
                log.info("media: decrypt_image(extra) id=%s -> %r in %.1fs", msgid, path, time.time() - started)
                local_path = self._local_path(path)
                if local_path and os.path.isfile(local_path):
                    return local_path
            if thumb and os.path.isfile(local_thumb):
                local = _xor_decrypt(local_thumb, self.workdir, f"thumb_{msgid}")
                log.info("media: xor-decrypt(thumb) id=%s -> %r", msgid, local)
                if local:
                    return local
            return ""
        except Exception:
            log.exception("image fetch failed for msg %s", msgid)
            return ""

    def _fetch_video(self, msg: Any) -> str:
        msgid = int(getattr(msg, "id", 0) or 0)
        extra = getattr(msg, "extra", "") or ""
        thumb = getattr(msg, "thumb", "") or ""
        local_extra = self._local_path(extra)
        local_thumb = self._local_path(thumb)
        video_path = os.path.splitext(local_thumb)[0] + ".mp4" if local_thumb else ""

        def existing_video() -> str:
            if video_path and os.path.isfile(video_path):
                return video_path
            if local_extra and os.path.isfile(local_extra):
                if os.path.splitext(local_extra)[1].lower() == ".mp4":
                    return local_extra
                local = _xor_decrypt(local_extra, self.workdir, f"video_{msgid}")
                log.info("media: xor-decrypt(video) id=%s -> %r", msgid, local)
                if local:
                    return local
            return ""

        path = existing_video()
        if path:
            return path

        # wcferry.download_video performs os.path.exists() on the Windows
        # thumbnail path. That cannot work when Python runs natively on Linux,
        # even though the hook correctly writes into the shared Wine prefix.
        started = time.time()
        try:
            status = self.wcf.download_attach(msgid, thumb, "")
        except Exception:
            log.exception("media: video download failed for msg %s", msgid)
            return ""
        deadline = time.time() + 30
        while time.time() < deadline:
            path = existing_video()
            if path:
                log.info("media: video id=%s -> %r status=%s in %.1fs",
                         msgid, path, status, time.time() - started)
                return path
            time.sleep(0.5)
        log.warning("media: video id=%s did not arrive (status=%s)", msgid, status)
        return ""

    def _fetch_voice(self, msg: Any) -> str:
        msgid = int(getattr(msg, "id", 0) or 0)
        extra = getattr(msg, "extra", "") or ""
        local_extra = self._local_path(extra)
        # First try to make the hook write the (silk) file to a path we control.
        target = os.path.join(self.workdir, f"voice_{msgid}.dat")
        if self._download_to(msg, target) or (extra and os.path.isfile(local_extra)):
            src = target if os.path.isfile(target) else local_extra
            decoded = _xor_decrypt(src, self.workdir, f"voice_{msgid}")
            log.info("media: voice file %r decoded -> %r", src, decoded)
            if decoded:
                return decoded
        # Fall back to the hook transcoder (hangs on some builds).
        started = time.time()
        path = self.wcf.get_audio_msg(msgid, self._hook_path(self.workdir), timeout=10)
        log.info("media: get_audio_msg id=%s -> %r in %.1fs", msgid, path, time.time() - started)
        return self._local_path(path)

    def _fetch_emotion(self, msg: Any) -> str:
        msgid = int(getattr(msg, "id", 0) or 0)
        extra = getattr(msg, "extra", "") or ""
        local_extra = self._local_path(extra)
        log.info("media: emotion id=%s extra=%r extra_exists=%s",
                 msgid, extra, os.path.isfile(local_extra) if local_extra else False)
        if not extra or not os.path.isfile(local_extra):
            target = os.path.join(self.workdir, f"sticker_{msgid}.dat")
            if self._download_to(msg, target) or (extra and os.path.isfile(local_extra)):
                local_extra = target if os.path.isfile(target) else local_extra
        if local_extra and os.path.isfile(local_extra):
            local = _xor_decrypt(local_extra, self.workdir, f"sticker_{msgid}")
            log.info("media: xor-decrypt(sticker) id=%s -> %r", msgid, local)
            if local:
                return local
        # Stickers carry a public full-size URL and often a static preview.
        # Try both: store stickers may restrict the full asset while leaving
        # the preview available.
        for url in _emoji_urls(self._xml_source(msg)):
            log.info("media: sticker cdnurl id=%s url=%s", msgid, url[:140])
            try:
                data = _http_get(url)
            except Exception as e:
                log.warning("media: sticker download failed for id=%s: %s", msgid, e)
                data = b""
            if data:
                raw = os.path.join(self.workdir, f"sticker_{msgid}.raw")
                with open(raw, "wb") as f:
                    f.write(data)
                log.info("media: sticker cdn bytes=%d head=%r", len(data), data[:8])
                local = _xor_decrypt(raw, self.workdir, f"sticker_{msgid}")
                log.info("media: xor-decrypt(sticker-cdn) id=%s -> %r", msgid, local)
                if local:
                    return local
        return ""

    def _fetch_file(self, msg: Any) -> str:
        # Files are usually on disk already; wait briefly if not.
        extra = getattr(msg, "extra", "") or ""
        local_extra = self._local_path(extra)
        log.info("media: file id=%s extra=%r exists=%s",
                 getattr(msg, "id", "?"), extra, os.path.isfile(local_extra) if local_extra else False)
        if extra and os.path.isfile(local_extra):
            return local_extra
        self._download_status(msg)
        for _ in range(6):
            if extra and os.path.isfile(local_extra):
                return local_extra
            time.sleep(0.5)
        log.info("media: file id=%s still missing after grace period", getattr(msg, "id", "?"))
        return local_extra if extra and os.path.isfile(local_extra) else ""

    # -- message conversion -------------------------------------------------

    def _convert(self, msg: Any) -> Optional[protocol.Event]:
        if not self._self:
            self._refresh_self()
            if not self._self:
                log.warning("deferring message conversion until own WeChat ID is available")
                return None
        mtype = int(getattr(msg, "type", 0))
        sender = getattr(msg, "sender", "") or ""
        roomid = getattr(msg, "roomid", "") or ""
        content = getattr(msg, "content", "") or ""
        msgid = str(getattr(msg, "id", "") or "")
        ts = int(getattr(msg, "ts", 0) or 0) * 1000
        from_group = getattr(msg, "from_group", None)
        if callable(from_group):
            try:
                is_group = bool(from_group())
            except Exception:
                is_group = False
        else:
            is_group = roomid.endswith("@chatroom")

        # Dedupe: repeated deliveries of the same message id (WeChat resends
        # a message on every client restart). Keep a sliding window.
        if msgid:
            now = time.time()
            with self._history_lock:
                if msgid in self._history and now - self._history[msgid] < 300:
                    return None
                self._history[msgid] = now
                if len(self._history) > 20000:
                    for k in list(self._history)[:5000]:
                        self._history.pop(k, None)

        # Drop own messages: no IsSendByPhone flag exists, echoes would duplicate.
        if self._msg_self(msg):
            self._record_sent_echo(msg)
            return None

        if not self._self:
            self._refresh_self()

        log.debug("wx msg id=%s type=%s sender=%s roomid=%s is_self=%s thumb=%r extra=%r xml=%r content=%r",
                  msgid, mtype, sender, roomid, self._msg_self(msg),
                  getattr(msg, "thumb", ""), getattr(msg, "extra", ""),
                  (getattr(msg, "xml", "") or "")[:40], content[:60])
        chat_id = roomid if is_group else self._self
        event = protocol.Event(
            id=msgid or str(int(time.time() * 1000)),
            timestamp=ts,
            from_user=protocol.User(id=sender),
            chat=protocol.Chat(id=chat_id, type=protocol.CHAT_GROUP if is_group else protocol.CHAT_PRIVATE),
            type=protocol.EVENT_TEXT,
            content=content)

        if mtype == WX_TEXT:
            if is_group:
                event.mentions = self._parse_at_users(getattr(msg, "xml", "") or "")
        elif mtype == WX_IMAGE:
            path = self._fetch_image(msg)
            blob = self._read_blob(path, f"image_{msgid}") if path else None
            if blob is None:
                event.content = "[图片下载失败]"
            else:
                event.type = protocol.EVENT_PHOTO
                event.data = [blob]
        elif mtype == WX_VOICE:
            path = self._fetch_voice(msg)
            blob = self._read_blob(path, f"voice_{msgid}") if path else None
            if blob is None:
                event.content = "[语音下载失败]"
            else:
                blob.mime = "audio/silk" if path.endswith(".silk") else "audio/mpeg"
                event.type = protocol.EVENT_AUDIO
                event.data = blob
        elif mtype in (WX_VIDEO, WX_MINIVIDEO):
            path = self._fetch_video(msg)
            blob = self._read_blob(path, f"video_{msgid}") if path else None
            if blob is None:
                event.content = "[视频下载失败]"
            else:
                event.type = protocol.EVENT_VIDEO
                event.data = blob
        elif mtype == WX_EMOJI:
            path = self._fetch_emotion(msg)
            blob = self._read_blob(path, f"sticker_{msgid}") if path else None
            if blob is None:
                event.content = "[表情下载失败]"
            else:
                event.type = protocol.EVENT_STICKER
                event.data = blob
        elif mtype == WX_CARD:
            event.type = protocol.EVENT_APP
            event.data = protocol.AppData(title="[名片]", raw=content)
        elif mtype == WX_LOCATION:
            loc = self._parse_location(self._xml_source(msg))
            if loc is None:
                event.content = "[位置解析失败]"
            else:
                event.type = protocol.EVENT_LOCATION
                event.data = loc
        elif mtype == WX_APP_FILE:
            path = self._fetch_file(msg)
            blob = self._read_blob(path, os.path.splitext(os.path.basename(path))[0]) if path else None
            if blob is None:
                event.content = "[文件下载失败]"
            else:
                event.type = protocol.EVENT_FILE
                event.data = blob
        elif mtype == WX_APP_QUOTE:
            self._convert_quote(event, msg)
        elif mtype == WX_APP_LINK:
            title = _xml_child_text(self._xml_source(msg), "title")
            event.type = protocol.EVENT_APP
            event.data = protocol.AppData(title=title or "[链接]", raw=content)
        elif mtype == WX_APP:
            self._convert_app(event, msg)
        elif mtype == WX_REVOKE:
            self._convert_revoke(event, msg, msgid)
        elif mtype == WX_SYSTEM:
            if "revokemsg" in self._xml_source(msg):
                self._convert_revoke(event, msg, msgid)
            else:
                event.type = protocol.EVENT_SYSTEM
                event.content = "[系统消息]"
        elif mtype == WX_SYS_NOTICE:
            event.type = protocol.EVENT_SYSTEM
            event.content = "[系统消息]"
        elif mtype in (WX_VOIP, WX_WXINIT, WX_FRIEND_CONFIRM, WX_REDPACKET,
                       WX_APP_REDPACKET, WX_APP_PAT, WX_APP_VIDEO_CHANNEL,
                       WX_APP_VIDEO_CARD, WX_APP_MUSIC):
            return None
        else:
            return None

        if event.content == "" and event.data is None and event.type == protocol.EVENT_TEXT:
            return None
        return event

    @staticmethod
    def _xml_source(msg: Any) -> str:
        # xml and content may be different documents; prefer the parsable one.
        xml_attr = getattr(msg, "xml", "") or ""
        content = getattr(msg, "content", "") or ""
        if xml_attr == content or not xml_attr:
            return content
        if not content:
            return xml_attr
        for candidate in (content, xml_attr):
            try:
                ET.fromstring(candidate.strip())
                return candidate
            except ET.ParseError:
                continue
        return content + "\n" + xml_attr

    def _convert_app(self, event: protocol.Event, msg: Any) -> None:
        xml = self._xml_source(msg)
        app_type = ""
        # Older clients put the type into the attribute, newer ones into a
        # <type> child element of <appmsg>.
        m = re.search(r'<appmsg[^>]*\btype="(\d+)"', xml)
        if m:
            app_type = m.group(1)
        else:
            inner = re.search(r'<appmsg[^>]*>(.*?)</appmsg>', xml, re.S)
            if inner:
                t = re.search(r'<type>(\d+)</type>', inner.group(1))
                if t:
                    app_type = t.group(1)
        if app_type == "6":  # file (legacy)
            path = self._fetch_file(msg)
            blob = self._read_blob(path, os.path.splitext(os.path.basename(path))[0]) if path else None
            if blob is None:
                event.content = "[文件下载失败]"
            else:
                event.type = protocol.EVENT_FILE
                event.data = blob
        elif app_type == "57":  # reply/quote (legacy)
            self._convert_quote(event, msg)
        elif app_type == "87":  # group notice
            event.type = protocol.EVENT_NOTICE
            event.content = _xml_child_text(xml, "title")
        elif app_type == "2001":  # red packet etc.
            event.type = protocol.EVENT_APP
            event.data = protocol.AppData(title="[红包]", raw=xml)
        else:
            title = _xml_child_text(xml, "title")
            event.type = protocol.EVENT_APP
            event.data = protocol.AppData(title=title or "[链接]", raw=xml)

    def _convert_quote(self, event: protocol.Event, msg: Any) -> None:
        xml = self._xml_source(msg)
        own_text = getattr(msg, "content", "") or ""
        if not own_text.strip() or own_text.strip().startswith("<"):
            # Content is the appmsg xml itself -> the reply text is the title.
            title = _xml_child_text(xml, "title")
            if title:
                own_text = title
        refer, sender, msgid, timestamp = _xml_refermsg(xml)
        event.content = own_text
        if refer:
            event.reply = protocol.ReplyInfo(
                id=msgid, ts=timestamp or (event.timestamp // 1000),
                sender=sender, content=refer)

    def _convert_revoke(self, event: protocol.Event, msg: Any, msgid: str) -> None:
        xml = self._xml_source(msg)
        original_id = ""
        m = _MSGID_RE.search(xml)
        if m:
            original_id = m.group(1)
        event.type = protocol.EVENT_REVOKE
        # Revoke: carry the original msgid as event id (bridge redaction lookup).
        event.id = original_id or str(int(time.time() * 1000))
        if original_id:
            event.reply = protocol.ReplyInfo(
                id=original_id, ts=event.timestamp, sender=event.chat.id, content="")
        event.content = "撤回了一条消息"

    def _parse_at_users(self, xml: str) -> List[str]:
        m = _AT_LIST_RE.search(xml)
        if not m:
            return []
        return [u for u in m.group(1).split(",") if u]

    def _parse_location(self, xml: str) -> Optional[protocol.LocationData]:
        m = re.search(r"<location[^>]*\bx=\"([^\"]+)\"[^>]*\by=\"([^\"]+)\"", xml)
        if not m:
            m = re.search(r"<location[^>]*\by=\"([^\"]+)\"[^>]*\bx=\"([^\"]+)\"", xml)
            if m:
                lat, lng = m.group(1), m.group(2)
            else:
                return None
        else:
            lng, lat = m.group(1), m.group(2)
        try:
            lng_f, lat_f = float(lng), float(lat)
        except ValueError:
            return None
        label = _LABEL_RE.search(xml)
        return protocol.LocationData(longitude=lng_f, latitude=lat_f,
                                     name=label.group(1) if label else "")
