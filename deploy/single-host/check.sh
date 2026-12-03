#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
docker compose config --quiet
docker compose ps
# TCP checks only establish infrastructure, not login or message delivery.
docker compose exec -T agent wine 'C:\Python312\python.exe' -c \
 'import socket; socket.create_connection(("matrix-wechat",20002),5).close(); socket.create_connection(("127.0.0.1",10086),5).close(); print("Bridge WS and WCF RPC reachable")'
echo 'Complete validation in Matrix: !wechat login, !wechat ping, messages/media both ways.'
