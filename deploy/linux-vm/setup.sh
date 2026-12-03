#!/usr/bin/env bash
# Einrichtung der WeChat-Bridge-Testumgebung auf der Linux-VM.
#
# Aufruf:  ./setup.sh [SERVER_NAME] [ADMIN_PASSWORD]
#   SERVER_NAME    Matrix-Servername der Testinstanz (Default: wechat.test)
#   ADMIN_PASSWORD Passwort fuer den Test-Admin @admin:SERVER_NAME
#                  (Default: zufaellig generiert, wird am Ende ausgegeben)
#
# Voraussetzung: Debian 12 / Ubuntu 24.04, ein sudo-User, Internet.
# Idempotent: kann nach Fehlern erneut ausgefuehrt werden.

set -euo pipefail
cd "$(dirname "$0")"

SERVER_NAME="${1:-wechat.test}"
ADMIN_PASSWORD="${2:-$(openssl rand -hex 12)}"
ADMIN_USER="admin"

say()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
fail() { printf '\n\033[1;31mFEHLER: %s\033[0m\n' "$*" >&2; exit 1; }

# --- 1. Docker installieren (falls noetig) --------------------------------
if ! command -v docker >/dev/null 2>&1; then
    say "Installiere Docker (offizielles Installationsskript)"
    if ! command -v curl >/dev/null 2>&1; then
        sudo apt-get update
        sudo apt-get install -y curl ca-certificates
    fi
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker "$USER"
    say "docker-Gruppe aktiviert – starte Skript mit neuer Gruppe neu ..."
    exec sg docker -c "bash \"$0\" $*"
fi
if ! docker compose version >/dev/null 2>&1; then
    fail "docker compose (Plugin v2) fehlt – bitte installieren (z.B. docker-compose-plugin Paket)."
fi

# --- 2. Secrets und Verzeichnisse -----------------------------------------
say "Lege Verzeichnisse und Secrets an"
mkdir -p data/bridge data/synapse

# Idempotent: bestehende Secrets NICHT rotieren (sonst muesste der Agent
# auf dem Agent-Host jedes Mal neu konfiguriert werden).
if [ -f data/bridge/config.yaml ]; then
    say "Behalte bestehende data/bridge/config.yaml (listen_secret bleibt)"
    BRIDGE_SECRET="$(grep -E '^[[:space:]]*listen_secret:' data/bridge/config.yaml | head -1 | sed "s/.*listen_secret:[[:space:]]*//" | tr -d '\"' | tr -d '\r')"
else
    BRIDGE_SECRET="$(openssl rand -hex 32)"
fi
REG_SHARED_SECRET="$(openssl rand -hex 32)"
MACAROON_SECRET="$(openssl rand -hex 32)"
FORM_SECRET="$(openssl rand -hex 32)"

# --- 3. Templates rendern -------------------------------------------------
say "Rendere Konfigurationen (Server: ${SERVER_NAME})"
if [ ! -f data/bridge/config.yaml ]; then
    sed -e "s|__SERVER_NAME__|${SERVER_NAME}|g" \
        -e "s|__BRIDGE_SECRET__|${BRIDGE_SECRET}|g" \
        bridge-config.yaml.template > data/bridge/config.yaml
else
    say "Bridge-Config existiert bereits - ueberspringe Rendern"
fi

if [ ! -f data/synapse/homeserver.yaml ]; then
    sed -e "s|__SERVER_NAME__|${SERVER_NAME}|g" \
        -e "s|__REG_SHARED_SECRET__|${REG_SHARED_SECRET}|g" \
        -e "s|__MACAROON_SECRET__|${MACAROON_SECRET}|g" \
        -e "s|__FORM_SECRET__|${FORM_SECRET}|g" \
        homeserver.yaml.template > data/synapse/homeserver.yaml
else
    say "homeserver.yaml existiert bereits - ueberspringe Rendern"
fi
cp -f log.config data/synapse/log.config
# Synapse laeuft im Image als UID/GID 991 und muss /data beschreiben koennen.
chown -R 991:991 data/synapse

# --- 4. Bridge bauen + registration.yaml generieren ------------------------
say "Baue Bridge-Image und generiere registration.yaml"
docker compose up -d --build matrix-wechat
# Erster Start: Container kopiert/ergaenzt config.yaml und generiert
# registration.yaml, beendet sich danach (docker-run.sh).
for i in $(seq 1 30); do
    [ -f data/bridge/registration.yaml ] && break
    sleep 2
done
[ -f data/bridge/registration.yaml ] || fail "registration.yaml wurde nicht generiert – Logs: docker compose logs matrix-wechat"

cp -f data/bridge/registration.yaml data/synapse/registration.yaml
say "registration.yaml nach data/synapse/ kopiert"

# --- 5. Gesamten Stack starten --------------------------------------------
say "Starte Stack (Synapse + Bridge)"
docker compose up -d

# --- 6. Synapse-Healthcheck -------------------------------------------------
say "Warte auf Synapse (max. 90s)"
for i in $(seq 1 45); do
    if curl -fsS http://127.0.0.1:8008/_matrix/client/versions >/dev/null 2>&1; then
        break
    fi
    sleep 2
done
curl -fsS http://127.0.0.1:8008/_matrix/client/versions >/dev/null 2>&1 \
    || fail "Synapse antwortet nicht – Logs: docker compose logs synapse"

# --- 7. Admin-User anlegen ---------------------------------------------------
say "Lege Admin-User @${ADMIN_USER}:${SERVER_NAME} an"
if ! docker compose exec -T synapse register_new_matrix_user \
        -u "${ADMIN_USER}" -p "${ADMIN_PASSWORD}" -a \
        -c /data/homeserver.yaml http://localhost:8008 \
        >/tmp/register-new-user.log 2>&1; then
    grep -qi "User ID already taken" /tmp/register-new-user.log \
        || { cat /tmp/register-new-user.log; fail "Admin-User konnte nicht angelegt werden."; }
    say "Admin-User existiert bereits."
fi

# --- 8. Zusammenfassung -------------------------------------------------------
say "FERTIG. Zusammenfassung:"
cat <<EOF

  Matrix-Server : ${SERVER_NAME}  (Client-API: http://127.0.0.1:8008 nur lokal,
                                    per SSH-Tunnel: ssh -L 8008:127.0.0.1:8008 <VM>)
  Admin         : @${ADMIN_USER}:${SERVER_NAME}
  Passwort      : ${ADMIN_PASSWORD}
  Bridge-Secret : ${BRIDGE_SECRET}   <- fuer die Agent-Konfiguration
                                          (bridge.listen_secret)

  Bridge-Status/Logs : docker compose logs -f matrix-wechat
  Synapse-Logs       : docker compose logs -f synapse

  Naechste Schritte:
   1. Linux-/Wine-Agent fuer ws://<LINUX-VM-IP>:20002 und das Secret oben konfigurieren.
   2. WeChat ueber noVNC einloggen und am Handy bestaetigen.
   3. Matrix-Client (z.B. Element) via SSH-Tunnel gegen ${SERVER_NAME} verwenden,
      mit @${ADMIN_USER}:${SERVER_NAME} einloggen und dem Bot @wechatbot:${SERVER_NAME}
      eine Direktnachricht schicken (Management-Raum: '!wechat help').
EOF
