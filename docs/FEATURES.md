# Feature support

**[English](FEATURES.md) · [Deutsch](FEATURES-DE.md) · [简体中文](FEATURES-ZH-CN.md) · [繁體中文](FEATURES-ZH-TW.md)**

This matrix separates implemented behavior from live validation. It also keeps
the feature baseline of the original ComWeChatRobot-based bridge visible while
the supported agent uses WeChatFerry.

Legend: **verified** has a recorded live round trip, **implemented** has
automated regression coverage, and **fallback** is delivered in a compatible
but non-native representation.

## Matrix to WeChat

| Capability | Status | Notes |
|---|---|---|
| Text | verified | Direct chats; group routing is implemented. |
| Image | verified | Sent through WeChat's image operation. |
| Sticker | implemented | Matrix `m.sticker` uses WeChat's native emotion operation. |
| Video | fallback | Delivered as a file because WeChatFerry has no video-send operation. The original agent also routed video through a generic media operation. |
| Audio | fallback | Converted to MP3 and delivered as a file. |
| File | implemented | Sent through WeChat's file operation. |
| Mention | implemented | Matrix mentions are mapped to WeChat group member IDs. |
| Reply | fallback | The referenced sender is mentioned and the reply is sent as text. |
| Direct and group chats | implemented | Portals support both chat types. |

## WeChat to Matrix

| Capability | Status | Notes |
|---|---|---|
| Text | verified | Includes automatic portal creation on receipt. |
| Image | verified | Local XOR-obfuscated images are decoded before upload. |
| Sticker | implemented | Uses the full CDN asset, then a preview fallback; GIF, JPEG, PNG and WebP are supported. |
| Video | implemented | Downloaded and uploaded as Matrix video. |
| Voice | verified | Uploaded as Matrix audio after conversion when required. |
| File | verified | Preserves the downloaded filename where available. |
| Mention | implemented | Group mention lists are mapped to Matrix users. |
| Reply | implemented | Quote metadata is mapped to a Matrix reply. |
| Location | implemented | Coordinates and labels are mapped to Matrix location content. |
| Revoke | implemented | Redacts the matching Matrix event when redaction is enabled. |
| Direct and group chats | implemented | Both portal types are supported. |
| User metadata | verified | Contact names and avatars are synchronized. |
| Group metadata | implemented | Names and avatars are synchronized, including cached group avatars. The stored group announcement is used for a new room topic and later notice events update it. Names and avatars were live-tested; initial announcement import is covered by unit tests but still needs a production round trip. |

## Session and Matrix integration

| Capability | Status | Notes |
|---|---|---|
| QR login | verified | Also handles remembered-account phone confirmation. |
| Automatic portal creation | implemented | Incoming private and group messages create their Matrix portal on demand. |
| End-to-bridge encryption | verified | Enabled for new portals; existing bridge rooms can be migrated. |
| Double puppeting | implemented | Retained from the upstream bridge; current-Synapse live validation is pending. |
| Background contact/group sync | verified | Existing portal metadata can be refreshed explicitly. |

Live evidence and operational gaps are tracked in
[`../deploy/single-host/VALIDATION.md`](../deploy/single-host/VALIDATION.md).
