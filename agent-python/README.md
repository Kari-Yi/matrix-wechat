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
  days: 7
  batch: 100
```

Restart only the agent after changing this setting. Once logged into WeChat and
connected to a mapped Matrix user, it queries the existing hook's local
`MSG*.db` databases. It imports incoming plain text from the last 7 days;
`days` is limited to 1–30 and `batch` to 1–200 rows per database per scan step
(steps are at least 5 seconds apart). Group texts require an identifiable
sender prefix. Outgoing history, media, quoted replies and other message types
are excluded. Nothing is downloaded from the phone or cloud: history must
already be present in this desktop profile.

A completed window is scanned again after five minutes, including after a
restart, to pick up delayed synchronization and retry delivery. The bridge
uses the original message IDs to suppress messages already stored in its
database. Keep that database; removing it also removes this deduplication
history. A WebSocket send is not a Matrix delivery acknowledgment, so this is
bounded replay, not an exactly-once import guarantee. Scans are read-only and
use the existing serialized hook connection.

Original timestamps are retained, but historical messages are sent as new
Matrix events and may notify users; insertion at the original timeline
position and global ordering across database shards are not guaranteed.
Set `enabled: false` and restart the agent to stop further imports. This does
not delete imported events. Logs contain `Text history pass complete` or
`Text history scan failed`. Automated tests cover SQL paging, retry and
filtering; a real-profile backfill test is still required.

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
