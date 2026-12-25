"""matrix-wechat-agent (WeChatFerry edition).

Connects to the matrix-wechat bridge over WebSocket (Authorization: Basic
<secret>) and serves its request/response protocol, backed by WeChatFerry
(wcferry) hooked into WeChat 3.9.12.51 on Windows.

Replaces the original ComWeChatRobot-based agent (dead: WeChat 3.7.0.30
logins are blocked by Tencent).
"""

from __future__ import annotations

import argparse
import asyncio
import io
import logging
import os
import sqlite3
import subprocess
import time
import threading
from logging.handlers import RotatingFileHandler

import yaml

import protocol
from wc_backend import WcBackend
from backfill import HistoryReceipts, TextBackfill

log = logging.getLogger("agent")


def render_qr_png(payload: str) -> bytes:
    """Render the login URL returned by WeChatFerry as a Matrix-ready PNG."""
    if not isinstance(payload, str) or not payload or len(payload) > 4096:
        raise ValueError("WeChatFerry returned an invalid QR payload")

    import qrcode  # noqa: PLC0415

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    output = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(output, format="PNG")
    png = output.getvalue()
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Failed to render login QR code as PNG")
    return png


def _find_wechat_window() -> tuple[int, tuple[int, int, int, int]]:
    """Find the QR panel through Win32 or the native X11 desktop."""
    if os.name != "nt":
        try:
            raw_ids = subprocess.check_output(
                ["xdotool", "search", "--onlyvisible", "--class", "wechat.exe"],
                text=True, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError):
            raw_ids = ""
        windows = []
        for value in raw_ids.split():
            try:
                window_id = int(value)
                geometry = subprocess.check_output(
                    ["xdotool", "getwindowgeometry", "--shell", value],
                    text=True, stderr=subprocess.DEVNULL)
                fields = dict(line.split("=", 1) for line in geometry.splitlines() if "=" in line)
                left, top = int(fields["X"]), int(fields["Y"])
                width, height = int(fields["WIDTH"]), int(fields["HEIGHT"])
            except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
                continue
            if width >= 200 and height >= 200:
                windows.append((width * height, window_id,
                                (left, top, left + width, top + height)))
        if not windows:
            raise RuntimeError("WeChat login window is not visible")
        _, window_id, rect = max(windows)
        return window_id, rect

    import ctypes  # noqa: PLC0415
    import ctypes.wintypes  # noqa: PLC0415

    user32 = ctypes.windll.user32
    rects = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    @callback_type
    def collect(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd)
        title_buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title_buffer, length + 1)
        title = title_buffer.value.casefold()
        rect = ctypes.wintypes.RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            width, height = rect.right - rect.left, rect.bottom - rect.top
            if width >= 200 and height >= 200 and title in {"weixin", "wechat", "微信"}:
                rects.append(((title == "weixin", width * height), hwnd,
                              (rect.left, rect.top, rect.right, rect.bottom)))
        return True

    user32.EnumChildWindows(user32.GetDesktopWindow(), collect, 0)
    if not rects:
        raise RuntimeError("WeChat login window is not visible")
    _, hwnd, rect = max(rects)
    return hwnd, rect


def _find_wechat_window_rect() -> tuple[int, int, int, int]:
    return _find_wechat_window()[1]


def try_resume_saved_login() -> bool:
    """Click the remembered-account login button in the WeChat window."""
    from PIL import ImageGrab  # noqa: PLC0415

    try:
        hwnd, rect = _find_wechat_window()
    except RuntimeError:
        return False
    image = ImageGrab.grab(bbox=rect, include_layered_windows=True).convert("RGB")
    green_pixels = sum(
        1 for red, green, blue in image.getdata()
        if green >= 130 and green >= red + 50 and green >= blue + 25
    )
    if green_pixels < image.width * image.height // 100:
        return False

    left, top, right, bottom = rect
    if os.name != "nt":
        try:
            subprocess.run([
                "xdotool", "windowactivate", "--sync", str(hwnd),
                "mousemove", "--window", str(hwnd), str((right - left) // 2),
                str((bottom - top) * 3 // 4), "click", "1",
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError):
            return False
    else:
        import ctypes  # noqa: PLC0415
        user32 = ctypes.windll.user32
        user32.SetForegroundWindow(hwnd)
        user32.SetCursorPos((left + right) // 2, top + (bottom - top) * 3 // 4)
        user32.mouse_event(0x0002, 0, 0, 0, 0)  # MOUSEEVENTF_LEFTDOWN
        user32.mouse_event(0x0004, 0, 0, 0, 0)  # MOUSEEVENTF_LEFTUP
    return True


def capture_wechat_login_png() -> bytes:
    """Capture the visible WeChat login window when WCF cannot expose its URL."""
    from PIL import ImageGrab  # noqa: PLC0415

    image = ImageGrab.grab(bbox=_find_wechat_window_rect(), include_layered_windows=True)
    output = io.BytesIO()
    image.save(output, format="PNG")
    png = output.getvalue()
    if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png) < 1000:
        raise RuntimeError("Failed to capture the WeChat login window")
    return png


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    bridge = cfg.get("bridge") or {}
    return {
        "bridge": {
            "addr": bridge.get("addr", "ws://127.0.0.1:20002"),
            "secret": bridge.get("secret", ""),
            "ping_interval": int(bridge.get("ping_interval", 30)),
        },
        "workdir": cfg.get("workdir", "./agent-data"),
        "self_wxid": cfg.get("self_wxid", ""),
        "backfill": cfg.get("backfill") or {},
        "hook_recovery": cfg.get("hook_recovery", True),
        "log_level": (cfg.get("log") or {}).get("level", "info").lower(),
        "log_file": (cfg.get("log") or {}).get("file")
        or os.path.join(cfg.get("workdir", "./agent-data"), "agent.log"),
    }


class Agent:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.backend: WcBackend | None = None
        self.ws = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.reconnect_delay = 2
        # The bridge routes incoming events by the MXID field of the message
        # (see bridge internal/wechat/service.go). Every bridge request
        # carries the MXID of the Matrix user it belongs to; remember it so
        # pushed WeChat events reach that user. Single-user assumption: one
        # WeChat account, events go to the most recently active bridge user.
        self.mxid: str = ""
        self.receipts = HistoryReceipts()

    # --- websocket ---------------------------------------------------------

    async def connect_loop(self) -> None:
        import websockets  # noqa: PLC0415

        self.loop = asyncio.get_running_loop()
        # The bridge compares the header value after "Basic " with the
        # configured secret, i.e. the value is the literal "Basic <secret>".
        auth = f"Basic {self.cfg['bridge']['secret']}"
        while True:
            try:
                async with websockets.connect(
                    self.cfg["bridge"]["addr"],
                    additional_headers={"Authorization": auth},
                    ping_interval=self.cfg["bridge"]["ping_interval"],
                    max_size=32 * 1024 * 1024,
                ) as ws:
                    self.ws = ws
                    self.reconnect_delay = 2
                    log.info("connected to bridge %s", self.cfg["bridge"]["addr"])
                    await self.recv_loop(ws)
            except Exception as e:
                self.ws = None
                log.warning("bridge connection lost (%s), reconnecting in %ds", e, self.reconnect_delay)
                await asyncio.sleep(self.reconnect_delay)
                self.reconnect_delay = min(self.reconnect_delay * 2, 60)

    async def recv_loop(self, ws) -> None:
        async for raw in ws:
            try:
                msg = protocol.Message.from_json(raw)
            except Exception:
                log.exception("failed to parse message from bridge")
                continue
            if msg.type == protocol.MSG_REQUEST and isinstance(msg.data, protocol.Request):
                if msg.mxid:
                    self.mxid = msg.mxid
                await self.handle_request(ws, msg)
            elif msg.type == protocol.MSG_RESPONSE:
                self.receipts.accept(msg)

    # --- request handling --------------------------------------------------

    async def handle_request(self, ws, msg: protocol.Message) -> None:
        req: protocol.Request = msg.data
        try:
            # Keep websocket pings and outbound messages moving during blocking
            # hook calls. recv_loop still processes requests in order.
            resp = await asyncio.to_thread(self.process_request, msg.mxid, req)
        except Exception as e:
            log.exception("request %s failed", protocol.REQ_NAMES.get(req.type, req.type))
            resp = protocol.Response(type=req.type, error=protocol.ErrorResponse(message=str(e)))
        if msg.id:
            out = protocol.Message(id=msg.id, mxid=msg.mxid, type=protocol.MSG_RESPONSE, data=resp)
            try:
                await ws.send(out.to_json())
            except Exception as e:
                log.warning("failed to send response #%d: %s", msg.id, e)

    def process_request(self, mxid: str, req: protocol.Request) -> protocol.Response:
        b = self.backend
        t = req.type

        def ready_response(data):
            if b.ensure_receiving():
                return protocol.Response(type=t, data=data)
            reason = ("waiting for the WeChat account ID" if not b._self
                      else "could not enable the message listener")
            log.warning("WeChat signed in but reception is pending: %s", reason)
            return protocol.Response(type=t, error=protocol.ErrorResponse(
                code="RECEPTION_PENDING",
                message=f"WeChat is signed in, but reception is pending ({reason}). "
                        "The agent is retrying. Check again with ping."))

        if t == protocol.REQ_CONNECT:
            return protocol.Response(type=t)
        if t == protocol.REQ_DISCONNECT:
            return protocol.Response(type=t)
        if t == protocol.REQ_LOGIN_QR:
            if b.is_login():
                return ready_response(b"")
            if try_resume_saved_login():
                # Waiting for the phone here consumes the bridge's entire
                # request timeout and blocks the WebSocket event loop.
                if b.is_login():
                    log.info("remembered WeChat account logged in")
                    return ready_response(b"")
                log.info("remembered WeChat login pending; requesting phone confirmation")
                return protocol.Response(type=t, error=protocol.ErrorResponse(
                    code="LOGIN_CONFIRMATION_REQUIRED",
                    message=("Saved WeChat account detected and the local login button was pressed. "
                             "Confirm the login on your phone, then use `login` again.")))
            payload = b.get_login_qr()
            if payload:
                return protocol.Response(type=t, data=render_qr_png(payload))
            log.info("WeChatFerry returned no QR URL; capturing the visible login window")
            return protocol.Response(type=t, data=capture_wechat_login_png())
        if t == protocol.REQ_IS_LOGIN:
            logged_in = b.is_login()
            if logged_in:
                return ready_response(True)
            return protocol.Response(type=t, data=False)
        if t == protocol.REQ_GET_SELF:
            info = b.get_self()
            if info is None:
                return protocol.Response(type=t, error=protocol.ErrorResponse(message="not logged in"))
            return protocol.Response(type=t, data=info)
        if t == protocol.REQ_GET_USER_INFO:
            info = b.get_user_info(req.data[0])
            if info is None:
                return protocol.Response(type=t, error=protocol.ErrorResponse(message="user not found"))
            return protocol.Response(type=t, data=info)
        if t == protocol.REQ_GET_GROUP_INFO:
            info = b.get_group_info(req.data[0])
            if info is None:
                return protocol.Response(type=t, error=protocol.ErrorResponse(message="group not found"))
            return protocol.Response(type=t, data=info)
        if t == protocol.REQ_GET_GROUP_MEMBERS:
            return protocol.Response(type=t, data=b.get_group_members(req.data[0]))
        if t == protocol.REQ_GET_GROUP_MEMBER_NICKNAME:
            return protocol.Response(type=t, data=b.get_group_member_nickname(req.data[0], req.data[1]))
        if t == protocol.REQ_GET_FRIEND_LIST:
            return protocol.Response(type=t, data=b.get_friend_list())
        if t == protocol.REQ_GET_GROUP_LIST:
            return protocol.Response(type=t, data=b.get_group_list())
        if t == protocol.REQ_EVENT:
            sent_id = b.send_event(req.data)
            return protocol.Response(type=t, data=protocol.Event(
                id=sent_id, timestamp=int(time.time() * 1000),
                from_user=protocol.User(id=""), chat=req.data.chat, type=req.data.type))
        return protocol.Response(type=t, error=protocol.ErrorResponse(
            message=f"unsupported request {protocol.REQ_NAMES.get(t, t)}"))

    # --- event pushing -----------------------------------------------------

    def push_event(self, event: protocol.Event, number=0, recipient=None) -> bool:
        """Send a live event or a replay with an explicit recipient."""
        if self.ws is None or self.loop is None:
            log.debug("dropping event %s: not connected", event.id)
            return False
        mxid = self.mxid if recipient is None else recipient
        if not mxid or mxid != self.mxid:
            log.warning("dropping event %s: no bridge user mxid known yet", event.id)
            return False
        out = protocol.Message(
            id=number, mxid=mxid,
            type=protocol.MSG_REQUEST,
            data=protocol.Request(type=protocol.REQ_EVENT, data=event))
        try:
            fut = asyncio.run_coroutine_threadsafe(self.ws.send(out.to_json()), self.loop)
            fut.result(timeout=30)
            # History can also use request zero when its cache is unavailable.
            log.info("Event sent to bridge source=%s type=%s reply=%s",
                     "live" if recipient is None else "history",
                     protocol.EVENT_NAMES.get(event.type, event.type),
                     event.reply is not None)
            log.debug("Sent event id=%s from=%s chat=%s",
                      event.id, event.from_user.id, event.chat.id)
            return True
        except Exception as e:
            log.warning("failed to push event %s: %s", event.id, e)
            return False

    def backfill_loop(self):
        config = self.cfg.get("backfill", {})

        def deliver(event, image_extra=None):
            if self.backend._self != importer.account or self.mxid != target:
                return False
            loader = None
            if event.type == protocol.EVENT_PHOTO:
                loader = lambda: self.backend.history_image(importer.account, image_extra)
            return self.receipts.send(importer.account, target, event, self.push_event, loader)

        def wait_reason():
            if self.ws is None:
                return "waiting for bridge connection"
            if not target:
                return "waiting for Matrix user ID"
            return None

        importer = TextBackfill(self.backend, deliver, wait_reason,
                                quotes=config.get("quotes") is True,
                                images=config.get("images") is True,
                                days=config.get("days", 7), batch=config.get("batch", 100))
        try:
            self.receipts.open(os.path.join(self.backend.workdir, "backfill.sqlite3"))
        except sqlite3.Error:
            log.exception("History cache unavailable; using replay only")
            self.receipts.db = None
        while not self.backend._stop.wait(5):
            target = self.mxid
            try:
                self.receipts.flush()
            except sqlite3.Error:
                log.exception("Could not save history confirmations; using replay only")
                self.receipts.db.close()
                self.receipts.db = None
            importer.tick()

    def run(self) -> None:
        self.backend = WcBackend(self.cfg["workdir"], self.push_event,
                                 self_wxid=self.cfg.get("self_wxid", ""))
        if os.environ.get("WCF_MANAGED_NATIVE") == "1" and self.cfg.get("hook_recovery") is True:
            from hook_recovery import HookRecovery
            self.backend.hook_recovery = HookRecovery(self.backend.workdir)
            log.info("WeChatFerry timeout recovery enabled")
        self.backend.start()
        if self.cfg.get("backfill", {}).get("enabled", False):
            threading.Thread(target=self.backfill_loop, name="text-backfill", daemon=True).start()
        asyncio.run(self.connect_loop())


def main() -> None:
    parser = argparse.ArgumentParser(description="matrix-wechat agent (WeChatFerry)")
    parser.add_argument("-c", "--config", default="config.yaml", help="path to config file")
    args = parser.parse_args()

    cfg = load_config(args.config)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    log_path = cfg["log_file"]
    if log_path:
        os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
        file_handler = RotatingFileHandler(log_path, maxBytes=5 * 1024 * 1024,
                                          backupCount=3, encoding="utf-8")
        file_handler.setFormatter(fmt)
        handlers.append(file_handler)
    for h in handlers:
        h.setFormatter(fmt)
    logging.basicConfig(
        level=getattr(logging, cfg["log_level"].upper(), logging.INFO),
        handlers=handlers)
    log.info("log file: %s", log_path)

    log.info("starting matrix-wechat-agent (wcferry)")
    Agent(cfg).run()


if __name__ == "__main__":
    main()
