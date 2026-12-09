# Linux single-host deployment

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

Optional [text history backfill](../../agent-python/README.md#experimental-text-backfill) is configured in `agent-config.yaml` and disabled by default.

This deployment runs the Matrix appservice and a split Linux/Wine WeChat agent
on one x86_64 Linux host. Python runs natively on Linux by default; only the
pinned WeChat client and hook remain under Wine. It uses an existing Matrix
homeserver.

## Requirements

- Docker Engine with Compose v2
- Python 3 with PyYAML, `curl`, `sha256sum`, `unzip` and `sudo`
- outbound HTTPS for the pinned dependencies and the homeserver
- TCP 17778 reachable from the homeserver and restricted to that network

## Prepare

From this directory:

```sh
bash setup.sh example.org https://matrix.example.org \
  http://BRIDGE_LAN_IP:17778 @owner:example.org
```

The command downloads the matching WeChat, WeChatFerry and Python assets,
shows the WeChatFerry SDK disclaimer for its required one-time acknowledgement,
records checksums, generates credentials once, builds the normal runtime images
and creates `data/bridge/registration.yaml`. The acknowledgement, generated
configuration and downloaded assets remain local and are ignored by Git. The
assets are mounted read-only into the agent instead of being copied into its
image.

Install the registration on the homeserver, add its server-side path to
`app_service_config_files`, validate the homeserver configuration and restart
only the homeserver service. Do not register two appservices with the same bot
or ghost namespace.

## Start and log in

```sh
docker compose up -d
docker compose ps
```

On first start, the agent silently installs WeChat in the persistent Wine
volume. Then message `@wechatbot:example.org` from the configured owner:

```text
!wechat login
```

For a remembered account, the agent presses WeChat's local login button and the
bot asks for phone confirmation when necessary. For a fresh session, scan the
QR image sent by the bot. Follow with `!wechat ping`, then test text and media
in both directions.

The default `AGENT_RUNTIME=native` avoids a second Python runtime under Wine.
For rollback, set `AGENT_RUNTIME=windows` in `.env` and recreate only `agent`.
Both modes use the same persistent Wine volume; changing modes does not delete
the WeChat profile.

New installations enable Matrix end-to-bridge encryption for newly created
WeChat portals and management rooms. The bridge terminates Matrix encryption
and processes plaintext to forward messages to WeChat. For existing installs,
the explicit `bridge.migrate_existing_to_encryption` setting also migrates known
management, direct and group rooms. Enabling Matrix room encryption is permanent
and should only be done after backup and validation.

noVNC remains available only in the optional recovery container. Start it and
tunnel its loopback-bound web port when diagnostics are necessary:

```sh
docker compose --profile recovery up -d recovery
ssh -L 6080:127.0.0.1:6080 USER@BRIDGE_LAN_IP
```

Open `http://127.0.0.1:6080/vnc.html`. Do not publish ports 5900 or 6080.
Stop it afterwards with `docker compose --profile recovery stop recovery`.

## Operate and back up

```sh
docker compose logs --tail=100 -f
docker compose restart matrix-wechat
docker compose restart agent
docker compose down
```

Recreate one service at a time. Never use `docker compose down -v` during
normal maintenance: it deletes the Wine profile. With both containers stopped,
back up `data/bridge`, `data/agent`, `agent-config.yaml` and the named Wine
volume. Store the backup as sensitive account data and test restoration.

The deployment publishes only the appservice HTTP port. Agent WebSocket and WCF
ports remain inside the Compose network. Bind the appservice port to the bridge
host's LAN address or enforce an equivalent firewall rule.

See [`VALIDATION.md`](VALIDATION.md) and
[`../../docs/OPERATIONS-EN.md`](../../docs/OPERATIONS-EN.md).
