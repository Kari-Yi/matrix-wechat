# Linux VM: Synapse + matrix-wechat stack

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

Test/deployment environment for the bridge (Docker Compose: Synapse + bridge).
This folder goes to the VM together with the bridge repository.

## Transfer to the VM

From the repository root on your workstation:

```powershell
tar -a -cf matrix-wechat-src.zip --exclude=matrix-wechat/.git --exclude='*.exe' matrix-wechat
scp matrix-wechat-src.zip USER@VM_IP:~/
scp docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh USER@VM_IP:~/
```

On the VM:

```bash
sudo apt-get update && sudo apt-get install -y unzip
mkdir -p ~/wechat-test && mv matrix-wechat-src.zip wechat-test/
cd ~/wechat-test && unzip -q matrix-wechat-src.zip
mkdir -p deploy/linux-vm
mv -t deploy/linux-vm docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh
chmod +x deploy/linux-vm/setup.sh
deploy/linux-vm/setup.sh
```

The compose file references the build context `../../matrix-wechat`, so keep that
layout (`~/wechat-test/deploy/linux-vm/` + `~/wechat-test/matrix-wechat/`).

## What setup.sh does

1. installs Docker Engine and the Compose plugin (if missing)
2. generates secrets (bridge `listen_secret`, Synapse shared secrets)
3. renders `data/bridge/config.yaml` and `data/synapse/homeserver.yaml` from the templates
4. builds the bridge image, starts it once to generate `registration.yaml`
   (bot `@wechatbot:SERVER`, ghost namespace `@_wechat_.*:SERVER`)
5. copies `registration.yaml` into the Synapse config (keep the bot name
   consistent — issue #33)
6. starts the stack, waits for Synapse, creates the admin `@admin:SERVER`
7. prints the credentials and bridge secret needed by the separate agent

## Useful commands

```bash
docker compose logs -f matrix-wechat     # bridge logs (appservice ping, agent)
docker compose logs -f synapse           # Synapse logs
docker compose restart matrix-wechat     # restart the bridge
docker compose down                      # stop (data stays in ./data)
```

## Automated infra checks (I1–I7)

After `setup.sh` (admin password is printed at the end):

```bash
python3 deploy/linux-vm/e2e-check.py <ADMIN_PASSWORD> [wechat.test]
```

Checks the Synapse healthcheck, bot DM and bridge/agent request path. Real QR
login is validated with the single-host deployment, not the mock agent here.

Client API access for tests (localhost only on the VM):

```bash
ssh -L 8008:127.0.0.1:8008 USER@VM_IP   # then point a Matrix client at http://localhost:8008
```

## Health checks

- **Appservice ping (issues #33/#31):** the bridge logs must not show
  "Homeserver -> bridge connection is not working"; Synapse must reach
  `http://matrix-wechat:17778` in the Docker network.
- **Agent connection:** once the Linux/Wine agent connects, the bridge logs the
  WebSocket connection; `!wechat is-login` in the management room returns the
  WeChat client's login state.

## Double puppeting test (T15)

Stock Synapse has no devture/shared-secret-auth, so `login_shared_secret_map`
does not apply. Fetch a token and use `login-matrix` instead:

```bash
TOKEN=$(curl -s -XPOST http://127.0.0.1:8008/_matrix/client/v3/login \
  -H 'Content-Type: application/json' \
  -d '{"type":"m.login.password","identifier":{"type":"m.user","user":"admin"},"password":"<ADMIN_PASS>","initial_device_display_name":"bridge-test"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
```

Then in the bridge management room (bot DM): `!wechat login-matrix $TOKEN`.
