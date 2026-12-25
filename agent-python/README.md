# WeChatFerry agent

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

This Python agent connects the Go bridge to WeChatFerry 39.5.2 and WeChat
3.9.12.51. It replaces the obsolete ComWeChatRobot agent used by the original
project.

The supported deployment is [`../deploy/single-host`](../deploy/single-host).
It runs this Python agent natively on Linux by default while WeChat and the
WeChatFerry hook remain under Wine. The persistent volume contains the WeChat
installation and profile, not the native Python environment. A Windows-Python
compatibility fallback is available with `AGENT_RUNTIME=windows`.
When a Matrix user runs `!wechat login`, the agent resumes a remembered account
and reports required phone confirmation. For a fresh session it requests the
login payload from WeChatFerry, renders it as a PNG and returns it to Matrix.

If `ping` includes `RECEPTION_PENDING`, WeChat reports a login but the agent still needs the account ID or could not enable message reception. It retries automatically. Check `ping` again, then verify delivery with a new incoming text.

## Direct Windows development

1. Install the pinned WeChat version and 64-bit Python 3.12.
2. Install `requirements.txt`.
3. Copy `config.example.yaml` to an ignored local configuration.
4. Start `python agent.py -c config.yaml`.
5. Run `!wechat login` in the Matrix bot room.

The Linux image uses `requirements-native.txt`, which intentionally excludes
WeChatFerry's code-generation-only gRPC tools. Direct Windows development and
the compatibility fallback continue to use `requirements.txt`.

## Experimental text backfill

Backfill is disabled by default. In the agent configuration (single-host:
`deploy/single-host/agent-config.yaml`), add:

```yaml
backfill:
  enabled: true
  quotes: false
  images: false
  days: 7
  batch: 100
```

Restart only the agent after changing this setting. Once logged into WeChat and
connected to a mapped Matrix user, it queries the existing hook's local
`MSG*.db` databases. It imports incoming plain text from the last 7 days;
`days` is limited to 1–30 and `batch` to 1–200 rows per database per scan step
(steps are at least 5 seconds apart). Group texts require an identifiable
sender prefix. Outgoing history, videos, voice notes and other message types
are excluded. Nothing is downloaded from the phone or cloud: history must
already be present in this desktop profile.

Set `quotes: true` to include incoming replies to text (type 49, subtype 57).
The agent reads XML from `StrContent` or LZ4 blocks from `CompressContent`.
Quotes require the original text and a valid message ID. If the Matrix
target is missing, the reply may appear as plain text. `quotes_parsed`
counts recognized replies including cache hits, and `quotes_skipped` counts
skipped candidates. Databases without a subtype column skip quotes.

Upgrade both bridge and agent before setting `images: true`. Older bridges
cannot confirm photos. Incoming photos (type 3) up to 8 MiB require a single
matching image path in `BytesExtra` under the account's local
`FileStorage/MsgAttach`. Groups require a sender prefix. The agent sends at
most one photo per step, checks its cache before file access and removes the
temporary copy after reading. Missing files are retried within the window.
An unavailable cache suspends photo replay. The counters `images_cached`,
`images_pushed` and `images_skipped` track confirmed, transmitted and skipped
photos. Existing Matrix event mappings are never replaced.

In the agent log, `source=history type=text reply=True` identifies a replayed
reply and `source=live` a live event. This only confirms a WebSocket send.
Check in Element that the reply links to the original message.

After each pass the agent waits five minutes before rescanning for delayed
messages. The bridge confirms a text only after finding a successful Matrix
event mapping in its database, including on duplicate delivery. Keep that
database. A crash between sending to Matrix and saving the mapping can still
cause duplicates.

The agent skips confirmed messages across restarts. Its work directory contains
`backfill.sqlite3` with account, Matrix user, chat, sender and message IDs plus
timestamps, without message bodies. Hourly cleanup removes entries older than
30 days while backfill runs. Missing confirmations (including older bridges)
or an unavailable cache cause text replay within the configured window. WeChat
history queries remain read-only.

Original timestamps are retained, but historical messages are sent as new
Matrix events and may notify users; insertion at the original timeline
position and global ordering across database shards are not guaranteed.
Set `enabled: false` and restart the agent to stop further imports. This does
not delete imported events.

`Text history paused` reports changes in what the agent is waiting for
(bridge connection, Matrix user, WeChat login or account ID).
`Text history pass complete` counts previously confirmed messages skipped
(`cached`) and messages sent to the bridge (`pushed`), including photos. New confirmations are
logged separately as `Saved … history confirmations`. A pass with no
sends demonstrates a cache hit only if `cached` is positive.

## Tests

```sh
python -m unittest discover -s tests -v
```

## Limitations

- One agent instance is intended for one Matrix user and one WeChat account.
- Messages typed directly in the WeChat GUI are filtered with other self-echoes.
- Incoming store stickers may fall back to their static preview when WeChat's
  full-size CDN asset is unavailable.
- Replies sent to WeChat fall back to text; outbound video falls back to a file.
- Group administration and presence are not implemented.
- WeChatFerry is version-specific and hook-based; upgrading either component
  independently can break the agent or put the account at risk.
