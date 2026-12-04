#!/usr/bin/env bash
# Usage: bash setup.sh SERVER_NAME HOMESERVER_URL APPSERVICE_URL OWNER_MXID
set -euo pipefail
cd "$(dirname "$0")"
[[ $# == 4 ]] || { echo 'Usage: bash setup.sh SERVER_NAME HOMESERVER_URL APPSERVICE_URL OWNER_MXID'; exit 2; }
[[ "$(uname -m)" == x86_64 ]] || { echo 'Wine deployment requires x86_64 Linux'; exit 1; }
command -v docker >/dev/null
command -v python3 >/dev/null
python3 -c 'import yaml' || { echo 'Install python3-yaml (e.g. sudo apt install python3-yaml)'; exit 1; }
docker compose version >/dev/null
docker info >/dev/null
umask 077
python3 configure.py --server-name "$1" --homeserver-url "$2" --appservice-url "$3" --owner "$4"
mkdir -p data/agent
# Container runs as a dedicated non-root UID.
if [[ "$(stat -c %u data/agent)" != 10001 ]]; then
    echo 'Granting container UID 10001 ownership of data/agent (sudo may prompt).'
    sudo chown -R 10001:10001 data/agent
fi
# Agent must be able to read its config through the bind mount.
sudo chgrp 10001 agent-config.yaml
chmod 640 agent-config.yaml
bash prepare-assets.sh
if [[ ! -f .wcf-disclaimer-accepted ]]; then
    python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile

archive = Path('assets/v39.5.2.zip')
with ZipFile(archive) as package:
    print(package.read('DISCLAIMER.md').decode('utf-8'))
PY
    echo 'The bundled WeChatFerry SDK requires this one-time acknowledgement before it starts.'
    read -r -p 'Type I ACCEPT to record your acknowledgement: ' acceptance
    [[ "$acceptance" == 'I ACCEPT' ]] || { echo 'WeChatFerry disclaimer not accepted; stopping.'; exit 1; }
    printf 'Accepted interactively during single-host setup.\n' > .wcf-disclaimer-accepted
    chmod 644 .wcf-disclaimer-accepted
fi
docker compose build
if [[ ! -s data/bridge/registration.yaml ]]; then
    docker compose run --rm --no-deps matrix-wechat /usr/bin/matrix-wechat \
        -g -c /data/config.yaml -r /data/registration.yaml
fi
[[ -s data/bridge/registration.yaml ]] || { echo 'Appservice registration missing'; exit 1; }
echo 'Configuration generated. Install data/bridge/registration.yaml on your EXISTING homeserver.'
echo 'Add its server-side path to app_service_config_files and restart the homeserver.'
echo 'Then run: docker compose up -d'
echo 'Normal login is handled through the Matrix bot.'
echo 'For the optional recovery console: docker compose --profile recovery up -d recovery'
echo 'Then tunnel noVNC: ssh -L 6080:127.0.0.1:6080 USER@LINUX-HOST'
