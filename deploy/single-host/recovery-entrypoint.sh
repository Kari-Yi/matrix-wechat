#!/usr/bin/env bash
set -euo pipefail
for ((i=0; i<60; i++)); do
    [[ -S /tmp/.X11-unix/X99 ]] && break
    sleep 1
done
[[ -S /tmp/.X11-unix/X99 ]] || { echo 'Agent X display is not available'; exit 1; }
x11vnc -display :99 -forever -shared -nopw -noshm -rfbport 5900 >/tmp/recovery-vnc.log 2>&1 &
vnc_pid=$!
trap 'kill "$vnc_pid" 2>/dev/null || true' EXIT TERM INT
exec websockify --web=/usr/share/novnc 6080 localhost:5900
