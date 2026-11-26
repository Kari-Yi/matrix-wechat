"""Wire protocol between matrix-wechat (Go bridge) and the agent.

This mirrors internal/wechat/protocol.go of the bridge 1:1. All "type"
fields on the wire are plain integers (iota constants in Go); the string
names below are for logging only.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from typing import Any, Optional

# Message types
MSG_REQUEST = 0
MSG_RESPONSE = 1

# Request/Response types
REQ_EVENT = 0
REQ_CONNECT = 1
REQ_DISCONNECT = 2
REQ_LOGIN_QR = 3
REQ_IS_LOGIN = 4
REQ_GET_SELF = 5
REQ_GET_USER_INFO = 6
REQ_GET_GROUP_INFO = 7
REQ_GET_GROUP_MEMBERS = 8
REQ_GET_GROUP_MEMBER_NICKNAME = 9
REQ_GET_FRIEND_LIST = 10
REQ_GET_GROUP_LIST = 11

REQ_NAMES = {
    REQ_EVENT: "event",
    REQ_CONNECT: "connect",
    REQ_DISCONNECT: "disconnect",
    REQ_LOGIN_QR: "login_qr",
    REQ_IS_LOGIN: "is_login",
    REQ_GET_SELF: "get_self",
    REQ_GET_USER_INFO: "get_user_info",
    REQ_GET_GROUP_INFO: "get_group_info",
    REQ_GET_GROUP_MEMBERS: "get_group_members",
    REQ_GET_GROUP_MEMBER_NICKNAME: "get_group_member_nickname",
    REQ_GET_FRIEND_LIST: "get_friend_list",
    REQ_GET_GROUP_LIST: "get_group_list",
}

# Event types
EVENT_TEXT = 0
EVENT_PHOTO = 1
EVENT_STICKER = 2
EVENT_AUDIO = 3
EVENT_VIDEO = 4
EVENT_FILE = 5
EVENT_LOCATION = 6
EVENT_NOTICE = 7
EVENT_APP = 8
EVENT_REVOKE = 9
EVENT_VOIP = 10
EVENT_SYSTEM = 11

EVENT_NAMES = {
    EVENT_TEXT: "text",
    EVENT_PHOTO: "photo",
    EVENT_STICKER: "sticker",
    EVENT_AUDIO: "audio",
    EVENT_VIDEO: "video",
    EVENT_FILE: "file",
    EVENT_LOCATION: "location",
    EVENT_NOTICE: "notice",
    EVENT_APP: "app",
    EVENT_REVOKE: "revoke",
    EVENT_VOIP: "voip",
    EVENT_SYSTEM: "system",
}

# Chat types
CHAT_PRIVATE = 0
CHAT_GROUP = 1


@dataclass
class ErrorResponse(Exception):
    code: str = "PROCESS_FAILED"
    message: str = ""

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}

    @staticmethod
    def from_dict(data: dict) -> "ErrorResponse":
        return ErrorResponse(code=data.get("code", "PROCESS_FAILED"), message=data.get("message", ""))


@dataclass
class User:
    id: str
    username: str = ""
    remark: str = ""

    def to_dict(self) -> dict:
        d = {"id": self.id, "username": self.username}
        if self.remark:
            d["remark"] = self.remark
        return d

    @staticmethod
    def from_dict(data: dict) -> "User":
        return User(id=data.get("id", ""), username=data.get("username", ""), remark=data.get("remark", ""))


@dataclass
class Chat:
    id: str
    type: int = CHAT_PRIVATE
    title: str = ""

    def to_dict(self) -> dict:
        d = {"id": self.id, "type": self.type}
        if self.title:
            d["title"] = self.title
        return d

    @staticmethod
    def from_dict(data: dict) -> "Chat":
        return Chat(id=data.get("id", ""), type=data.get("type", CHAT_PRIVATE), title=data.get("title", ""))


@dataclass
class ReplyInfo:
    id: str = ""
    ts: int = 0
    sender: str = ""
    content: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "ts": self.ts, "sender": self.sender, "content": self.content}

    @staticmethod
    def from_dict(data: dict) -> "ReplyInfo":
        return ReplyInfo(
            id=data.get("id", ""), ts=data.get("ts", 0),
            sender=data.get("sender", ""), content=data.get("content", ""))


@dataclass
class BlobData:
    binary: bytes = b""
    name: str = ""
    mime: str = ""

    def to_dict(self) -> dict:
        d: dict = {"binary": base64.b64encode(self.binary).decode("ascii")}
        if self.name:
            d["name"] = self.name
        if self.mime:
            d["mime"] = self.mime
        return d

    @staticmethod
    def from_dict(data: dict) -> "BlobData":
        raw = data.get("binary", "")
        return BlobData(
            binary=base64.b64decode(raw) if raw else b"",
            name=data.get("name", ""), mime=data.get("mime", ""))


@dataclass
class LocationData:
    longitude: float = 0.0
    latitude: float = 0.0
    name: str = ""
    address: str = ""

    def to_dict(self) -> dict:
        d = {"longitude": self.longitude, "latitude": self.latitude}
        if self.name:
            d["name"] = self.name
        if self.address:
            d["address"] = self.address
        return d

    @staticmethod
    def from_dict(data: dict) -> "LocationData":
        return LocationData(
            longitude=data.get("longitude", 0.0), latitude=data.get("latitude", 0.0),
            name=data.get("name", ""), address=data.get("address", ""))


@dataclass
class AppData:
    title: str = ""
    desc: str = ""
    source: str = ""
    url: str = ""
    raw: str = ""
    blobs: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d: dict = {}
        if self.title:
            d["title"] = self.title
        if self.desc:
            d["desc"] = self.desc
        if self.source:
            d["source"] = self.source
        if self.url:
            d["url"] = self.url
        if self.raw:
            d["raw"] = self.raw
        if self.blobs:
            d["blobs"] = self.blobs
        return d

    @staticmethod
    def from_dict(data: dict) -> "AppData":
        return AppData(
            title=data.get("title", ""), desc=data.get("desc", ""), source=data.get("source", ""),
            url=data.get("url", ""), raw=data.get("raw", ""), blobs=data.get("blobs") or {})


@dataclass
class Event:
    id: str
    timestamp: int
    from_user: User
    chat: Chat
    type: int
    content: str = ""
    mentions: list = field(default_factory=list)
    reply: Optional[ReplyInfo] = None
    data: Any = None
    thread_id: str = ""

    def to_dict(self) -> dict:
        d: dict = {
            "id": self.id,
            "timestamp": self.timestamp,
            "from": self.from_user.to_dict(),
            "chat": self.chat.to_dict(),
            "type": self.type,
        }
        if self.thread_id:
            d["thread_id"] = self.thread_id
        if self.content:
            d["content"] = self.content
        if self.mentions:
            d["mentions"] = self.mentions
        if self.reply is not None:
            d["reply"] = self.reply.to_dict()
        if self.data is not None:
            d["data"] = _data_to_dict(self.data)
        return d

    @staticmethod
    def from_dict(data: dict) -> "Event":
        ev = Event(
            id=data.get("id", ""), timestamp=data.get("timestamp", 0),
            from_user=User.from_dict(data.get("from", {})), chat=Chat.from_dict(data.get("chat", {})),
            type=data.get("type", EVENT_TEXT), content=data.get("content", ""),
            mentions=data.get("mentions") or [], thread_id=data.get("thread_id", ""))
        if data.get("reply"):
            ev.reply = ReplyInfo.from_dict(data["reply"])
        if data.get("data") is not None:
            ev.data = _data_from_dict(ev.type, data["data"])
        return ev


def _data_to_dict(value: Any) -> Any:
    if isinstance(value, list):
        return [_data_to_dict(v) for v in value]
    if isinstance(value, (BlobData, LocationData, AppData)):
        return value.to_dict()
    return value


def _data_from_dict(evtype: int, data: Any) -> Any:
    if evtype == EVENT_PHOTO:
        return [BlobData.from_dict(d) for d in data]
    if evtype in (EVENT_STICKER, EVENT_AUDIO, EVENT_VIDEO, EVENT_FILE):
        return BlobData.from_dict(data)
    if evtype == EVENT_LOCATION:
        return LocationData.from_dict(data)
    if evtype == EVENT_APP:
        return AppData.from_dict(data)
    return data


@dataclass
class UserInfo:
    id: str
    name: str = ""
    avatar: str = ""
    remark: str = ""

    def to_dict(self) -> dict:
        d = {"id": self.id, "name": self.name}
        if self.avatar:
            d["avatar"] = self.avatar
        if self.remark:
            d["remark"] = self.remark
        return d

    @staticmethod
    def from_dict(data: dict) -> "UserInfo":
        return UserInfo(id=data.get("id", ""), name=data.get("name", ""),
                        avatar=data.get("avatar", ""), remark=data.get("remark", ""))


@dataclass
class GroupInfo:
    id: str
    name: str = ""
    avatar: str = ""
    notice: str = ""
    members: list = field(default_factory=list)

    def to_dict(self) -> dict:
        d = {"id": self.id, "name": self.name, "members": self.members}
        if self.avatar:
            d["avatar"] = self.avatar
        if self.notice:
            d["notice"] = self.notice
        return d

    @staticmethod
    def from_dict(data: dict) -> "GroupInfo":
        return GroupInfo(id=data.get("id", ""), name=data.get("name", ""),
                         avatar=data.get("avatar", ""), notice=data.get("notice", ""),
                         members=data.get("members") or [])


@dataclass
class Request:
    type: int
    data: Any = None

    def to_dict(self) -> dict:
        d = {"type": self.type}
        if self.data is not None:
            if isinstance(self.data, Event):
                d["data"] = self.data.to_dict()
            else:
                d["data"] = self.data
        return d

    @staticmethod
    def from_dict(data: dict) -> "Request":
        req = Request(type=data.get("type", 0))
        if data.get("data") is not None:
            if req.type == REQ_EVENT:
                req.data = Event.from_dict(data["data"])
            else:
                req.data = data["data"]
        return req


@dataclass
class Response:
    type: int
    data: Any = None
    error: Optional[ErrorResponse] = None

    def to_dict(self) -> dict:
        d: dict = {"type": self.type}
        if self.error is not None:
            d["error"] = self.error.to_dict()
        elif self.data is not None:
            if isinstance(self.data, Event):
                d["data"] = self.data.to_dict()
            elif isinstance(self.data, list) and self.data and isinstance(self.data[0], (UserInfo, GroupInfo)):
                d["data"] = [i.to_dict() for i in self.data]
            elif isinstance(self.data, (UserInfo, GroupInfo)):
                d["data"] = self.data.to_dict()
            elif isinstance(self.data, (bytes, bytearray)):
                d["data"] = base64.b64encode(self.data).decode("ascii")
            else:
                d["data"] = self.data
        return d

    @staticmethod
    def from_dict(data: dict) -> "Response":
        if data.get("error"):
            return Response(type=data.get("type", 0), error=ErrorResponse.from_dict(data["error"]))
        raw = data.get("data")
        t = data.get("type", 0)
        parsed: Any = raw
        if t == REQ_LOGIN_QR and isinstance(raw, str):
            parsed = base64.b64decode(raw)
        elif t == REQ_EVENT and isinstance(raw, dict):
            parsed = Event.from_dict(raw)
        elif t == REQ_GET_SELF or t == REQ_GET_USER_INFO:
            parsed = UserInfo.from_dict(raw) if isinstance(raw, dict) else raw
        elif t == REQ_GET_GROUP_INFO:
            parsed = GroupInfo.from_dict(raw) if isinstance(raw, dict) else raw
        elif t == REQ_GET_FRIEND_LIST and isinstance(raw, list):
            parsed = [UserInfo.from_dict(i) for i in raw]
        elif t == REQ_GET_GROUP_LIST and isinstance(raw, list):
            parsed = [GroupInfo.from_dict(i) for i in raw]
        return Response(type=t, data=parsed)


@dataclass
class Message:
    type: int
    mxid: str = ""
    id: int = 0
    data: Any = None

    def to_dict(self) -> dict:
        d: dict = {"id": self.id, "mxid": self.mxid, "type": self.type}
        if self.data is not None:
            if isinstance(self.data, Request):
                d["data"] = self.data.to_dict()
            elif isinstance(self.data, Response):
                d["data"] = self.data.to_dict()
            else:
                d["data"] = self.data
        return d

    @staticmethod
    def from_dict(data: dict) -> "Message":
        msg = Message(type=data.get("type", 0), mxid=data.get("mxid", ""), id=data.get("id", 0))
        if data.get("data") is not None:
            if msg.type == MSG_REQUEST:
                msg.data = Request.from_dict(data["data"])
            elif msg.type == MSG_RESPONSE:
                msg.data = Response.from_dict(data["data"])
        return msg

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @staticmethod
    def from_json(text: str) -> "Message":
        return Message.from_dict(json.loads(text))
