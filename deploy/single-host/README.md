# Linux single-host deployment (experimental)

Run the Matrix appservice and its WeChat agent on **one x86_64 Linux machine**.
Use your **existing Matrix homeserver**; this stack does not install Synapse.
No Windows VM or Windows licence is needed. The Windows WeChat client and Python
agent still run under Wine. This is not a native Linux WeChat hook.

**Status:** configuration and scripts can be checked locally; the image build,
WeChat 3.9.12.51 injection under Wine, login, media and restart recovery need live
validation. Do not replace a working deployment before those checks pass.
Wine avoids a Windows guest OS, but WeChat itself can still use substantial RAM.

## Requirements

- x86_64 Linux, Docker Engine with Compose v2, Python 3 with PyYAML, curl,
  sha256sum, unzip and sudo. Debian/Ubuntu: install python3-yaml and curl.
- Outbound HTTPS for builds, dependencies, WeChat and your homeserver.
- Your homeserver must reach this host on TCP 17778 (or a TLS reverse proxy).
  Restrict access to the homeserver using your network/Docker firewall rules.
- A VNC viewer and SSH for installation and QR login. No host desktop needed.

## Setup

From this directory:

~~~sh
bash setup.sh hatsune.at https://matrix.hatsune.at \
  http://BRIDGE-LAN-IP:17778 @YOUR_USER:hatsune.at
~~~

Replace BRIDGE-LAN-IP and YOUR_USER. Server name is the part after the colon in
your Matrix ID, which may differ from the homeserver URL hostname.
The appservice URL must be reachable **from the homeserver**, including when
that homeserver runs in Docker. Use HTTPS for traffic outside a trusted LAN.
The setup uses the checked-out source, not an older published bridge image.

The script downloads the version-matched WeChat installer, WCF release DLLs and
Python installer from their upstream releases. SHA256SUMS records the first
download and detects later local changes; it is not an upstream signature check.
Credentials are generated once. Rerunning setup preserves tokens, databases and
login state and rejects conflicting configuration arguments.

1. Copy data/bridge/registration.yaml to your existing homeserver's configuration
   directory (keep it private; it contains appservice tokens).
2. Add the **server-side** file path to Synapse's app_service_config_files and
   restart Synapse. For another homeserver use its appservice registration method.
   If an old WeChat appservice exists, migrate deliberately: do not register both
   with the same bot/ghost namespace. This setup creates fresh bridge data; it
   does not migrate existing portals, encryption keys or accounts.
3. Start: docker compose up -d
4. Tunnel: ssh -L 5900:127.0.0.1:5900 USER@BRIDGE-LAN-IP
5. Connect a VNC viewer to localhost:5900. Complete WeChat installation using the
   default x64 path, then log in/scan the QR with your phone. If the installer
   starts WeChat automatically, close WeChat before finishing the installer;
   the agent starts a fresh session for the hook.
6. Message @wechatbot:hatsune.at from the configured owner account and send
   !wechat login, followed by !wechat ping.
7. Test text and a picture in both directions, then restart the agent container
   and repeat. Verify that rooms and login state survive before migrating.

## Operation

~~~sh
docker compose ps
docker compose logs --tail=100 -f
docker compose restart agent
docker compose down
~~~

Restart the **whole agent container**, not just Python: the hook needs a fresh
WeChat session. Login confirmation may still be required after a restart.
VNC is deliberately bound to host loopback and has no separate password: use
only through SSH and do not change the port binding to a public address.
Agent WS (20002) and WCF RPC (10086/10087) are not published to the host.

Data: data/bridge contains the bridge database, crypto state and registration;
data/agent stores logs/media; the named wine volume holds WeChat, Python and the
login profile. Back up all three plus agent-config.yaml with containers stopped.
Do not use docker compose down -v unless you intend to delete the Wine profile.
The agent runs as UID 10001; setup sets ownership only for its data directory.
There are no host Defender changes, privileged containers or Docker-socket mounts.

For an isolated Synapse integration-test stack, use `deploy/linux-vm`.

## Sources / compatibility

- [WeChatFerry v39.5.2](https://github.com/lich0821/WeChatFerry/releases/tag/v39.5.2): matching WeChat 3.9.12.51.
- [WeChatFerry](https://github.com/lich0821/WeChatFerry): links Linux/Wine Docker approaches.
- [docker_wechat](https://github.com/Saroth/docker_wechat): reference for the Wine approach, not proof this exact image works.

Browser-Login / browser login: forward port 6080 with SSH
(`ssh -L 6080:127.0.0.1:6080 USER@LINUX-HOST`) and open
http://localhost:6080/vnc.html in your browser. This port is also loopback-only.

[Live validation status / aktueller Teststand](VALIDATION.md)
