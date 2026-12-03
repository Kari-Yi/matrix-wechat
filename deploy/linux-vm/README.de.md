# Linux-VM: Synapse + matrix-wechat-Stack

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

Test-/Deployment-Umgebung für die Bridge (Docker Compose: Synapse + Bridge).
Dieser Ordner wird zusammen mit dem Bridge-Repo auf die VM kopiert.

## Übertragen auf die VM

Vom Arbeitsrechner (Repo-Root):

```powershell
tar -a -cf matrix-wechat-src.zip --exclude=matrix-wechat/.git --exclude='*.exe' matrix-wechat
scp matrix-wechat-src.zip BENUTZER@VM_IP:~/
scp docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh BENUTZER@VM_IP:~/
```

Auf der VM:

```bash
sudo apt-get update && sudo apt-get install -y unzip
mkdir -p ~/wechat-test && mv matrix-wechat-src.zip wechat-test/
cd ~/wechat-test && unzip -q matrix-wechat-src.zip
mkdir -p deploy/linux-vm
mv -t deploy/linux-vm docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh
chmod +x deploy/linux-vm/setup.sh
deploy/linux-vm/setup.sh
```

Die Compose-Datei referenziert den Build-Kontext `../../matrix-wechat` — diese
Struktur muss erhalten bleiben (`~/wechat-test/deploy/linux-vm/` +
`~/wechat-test/matrix-wechat/`).

## Was setup.sh macht

1. Docker Engine + Compose-Plugin installieren (falls fehlend)
2. Secrets generieren (Bridge-`listen_secret`, Synapse-Shared-Secrets)
3. `data/bridge/config.yaml` und `data/synapse/homeserver.yaml` aus den Templates rendern
4. Bridge-Image bauen, einmal starten → `registration.yaml` erzeugen
   (Bot `@wechatbot:SERVER`, Ghost-Namespace `@_wechat_.*:SERVER`)
5. `registration.yaml` in die Synapse-Config kopieren (Bot-Name konsistent halten — Issue #33)
6. Stack starten, auf Synapse warten, Admin `@admin:SERVER` anlegen
7. Zugangsdaten und Bridge-Secret für den getrennten Agenten ausgeben

## Nützliche Befehle

```bash
docker compose logs -f matrix-wechat     # Bridge-Logs (Appservice-Ping, Agent)
docker compose logs -f synapse           # Synapse-Logs
docker compose restart matrix-wechat     # Bridge neu starten
docker compose down                      # Stack stoppen (Daten bleiben in ./data)
```

## Automatisierte Infra-Checks (I1–I7)

Nach `setup.sh` (Admin-Passwort steht in der Ausgabe):

```bash
python3 deploy/linux-vm/e2e-check.py <ADMIN_PASSWORD> [wechat.test]
```

Prüft Synapse-Healthcheck, Bot-DM und den Bridge-/Agent-Anfrageweg. Die echte
QR-Anmeldung wird im Single-Host-Deployment geprüft, nicht mit dem Mock-Agenten.

Client-API-Zugriff für Tests (nur localhost auf der VM):

```bash
ssh -L 8008:127.0.0.1:8008 BENUTZER@VM_IP   # dann Matrix-Client gegen http://localhost:8008
```

## Healthchecks

- **Appservice-Ping (Issues #33/#31):** in den Bridge-Logs darf kein
  „Homeserver -> bridge connection is not working" stehen; Synapse muss
  `http://matrix-wechat:17778` im Docker-Netz erreichen.
- **Agent-Verbindung:** sobald der Linux-/Wine-Agent verbunden ist, loggt die Bridge
  die WebSocket-Verbindung; `!wechat is-login` im Management-Raum liefert den
  Login-Status des WeChat-Clients.

## Doppelpuppeting-Test (T15)

Standard-Synapse hat kein devture/shared-secret-auth → `login_shared_secret_map`
greift nicht. Daher Token holen und `login-matrix` verwenden:

```bash
TOKEN=$(curl -s -XPOST http://127.0.0.1:8008/_matrix/client/v3/login \
  -H 'Content-Type: application/json' \
  -d '{"type":"m.login.password","identifier":{"type":"m.user","user":"admin"},"password":"<ADMIN_PASS>","initial_device_display_name":"bridge-test"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
```

Dann im Management-Raum: `!wechat login-matrix $TOKEN`.
