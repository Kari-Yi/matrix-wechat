# matrix-wechat

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

A maintained Matrix–WeChat puppeting bridge based on
[mautrix-go](https://github.com/mautrix/go) and
[WeChatFerry](https://github.com/lich0821/WeChatFerry).

The supported deployment runs the Go appservice and a split Linux/Wine agent
on one x86_64 Linux host. Python runs natively on Linux by default; Wine is
kept only for WeChat 3.9.12.51 and the WeChatFerry 39.5.2 hook.

## Capabilities

- Matrix ↔ WeChat text
- Matrix → WeChat images, stickers, files and media fallbacks
- WeChat → Matrix images, stickers, video, files, voice, replies, locations
  and revocations
- direct and group portals with synchronized names and avatars
- Matrix bot login flow with QR codes and remembered-account confirmation
- automatic first installation of WeChat in the persistent Wine volume
- automatic agent reconnect after a bridge-only restart
- persistent bridge, agent and Wine data

The Linux/Wine deployment has been exercised with text and media in both
directions. See [`deploy/single-host/VALIDATION.md`](deploy/single-host/VALIDATION.md)
for the exact evidence and remaining gaps.
The detailed compatibility baseline is documented in
[`docs/FEATURES.md`](docs/FEATURES.md).

## Architecture

```text
Matrix homeserver
    │ appservice HTTP
matrix-wechat bridge (Docker)
    │ authenticated internal WebSocket
native Linux Python agent + WeChatFerry/WeChat 3.9.12.51 (Wine/Docker)
```

The WeChatFerry and appservice interfaces must stay on trusted networks. The
single-host deployment publishes no WCF or agent WebSocket ports.

## Deploy

Use [`deploy/single-host/README.md`](deploy/single-host/README.md) with an
existing homeserver. In outline:

1. generate configuration, acknowledge the bundled SDK disclaimer once and
   build the images;
2. register the generated appservice with the homeserver;
3. start both containers;
4. message `@wechatbot:<server>` and run `!wechat login`;
5. confirm the remembered account on the phone, or scan the QR code in Matrix
   when WeChat requires a fresh login;
6. verify text and media in both directions.

noVNC is available through an optional loopback-bound recovery container. It
is not part of the normal agent image or required for installation and login.
Set `AGENT_RUNTIME=windows` only as a compatibility rollback; the default is
the smaller native Linux Python runtime.

## Development

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

Do not upgrade WeChat and WeChatFerry independently. Their binary interfaces
are version-specific.

## Data and secrets

Never commit bridge configuration, appservice tokens, Matrix access tokens,
agent secrets, downloaded installers or Wine profile data. Back up
`data/bridge`, `data/agent`, `agent-config.yaml` and the Wine volume while the
containers are stopped.

## Limitations and risk

- This is an unofficial hook-based integration and may violate WeChat policy;
  use a dedicated account and avoid bulk or automated messaging.
- A host or agent restart can require a new QR scan or phone confirmation.
- Group behavior, revoke handling and double puppeting need broader live tests.
- A complete Wine-volume restore should be tested for every production host.

The project is not affiliated with Tencent or WeChat and provides no warranty.
It does not redistribute the proprietary WeChat client; the deployment script
downloads the pinned installer from the matching upstream release.

## More

- [`docs/OPERATIONS-EN.md`](docs/OPERATIONS-EN.md)
- [`docs/OPERATIONS-DE.md`](docs/OPERATIONS-DE.md)
- [`docs/FEATURES.md`](docs/FEATURES.md)
- [`CONTRIBUTING.md`](CONTRIBUTING.md)
- [`ROADMAP.md`](ROADMAP.md)

License: AGPL-3.0, matching the upstream bridge.
