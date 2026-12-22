#!/usr/bin/env bash
set -euo pipefail
# Docker restarts keep /tmp even though the previous X server is gone.
if ! xdpyinfo >/dev/null 2>&1; then
    rm -f /tmp/.X99-lock /tmp/.X11-unix/X99
fi
Xvfb :99 -screen 0 1280x800x24 -nolisten tcp -ac &
xpid=$!
cleanup() { wineserver -k || true; kill "$xpid" 2>/dev/null || true; }
trap cleanup EXIT
trap 'exit 0' TERM INT
for ((i=0; i<30; i++)); do xdpyinfo >/dev/null 2>&1 && break; sleep 1; done
xdpyinfo >/dev/null 2>&1 || { echo 'Xvfb did not start'; exit 1; }
openbox >/tmp/openbox.log 2>&1 &
runtime="${AGENT_RUNTIME:-native}"
if [[ "$runtime" != native && "$runtime" != windows ]]; then
    echo "AGENT_RUNTIME must be 'native' or 'windows'"
    exit 2
fi
if [[ ! -f "$WINEPREFIX/.wine-initialized" && ! -f "$WINEPREFIX/.agent-deps" ]]; then
    wineboot -u
    wineserver -w
fi
touch "$WINEPREFIX/.wine-initialized"
runtime_dir="$WINEPREFIX/drive_c/wcferry-runtime"
mkdir -p "$runtime_dir" /tmp/wcf-release
unzip -oq /opt/assets/v39.5.2.zip -d /tmp/wcf-release
sdk=$(find /tmp/wcf-release -iname sdk.dll -print -quit)
spy=$(find /tmp/wcf-release -iname spy.dll -print -quit)
[[ -n "$sdk" && -n "$spy" ]] || { echo 'Release DLLs missing'; exit 1; }
cp "$sdk" "$runtime_dir/sdk.dll"
cp "$spy" "$runtime_dir/spy.dll"
# WeChatFerry shows a blocking Windows dialog before starting WeChat unless its
# bundled disclaimer was explicitly acknowledged during host setup.
unzip -oq /opt/assets/v39.5.2.zip DISCLAIMER.md -d "$runtime_dir"
if [[ -f /wcf-license-accepted ]]; then
    cp /wcf-license-accepted "$runtime_dir/.license_accepted.flag"
fi
if [[ ! -f "$runtime_dir/.license_accepted.flag" ]]; then
    echo 'WeChatFerry disclaimer acknowledgement missing; rerun setup.sh.'
    exit 1
fi
wechat="$WINEPREFIX/drive_c/Program Files/Tencent/WeChat/WeChat.exe"
wechat_marker="$WINEPREFIX/.wechat-3.9.12.51-installed"
if [[ ! -f "$wechat_marker" ]]; then
    echo 'Installing WeChat silently in the persistent Wine profile.'
    # The pinned installer is NSIS; /S is its case-sensitive silent switch.
    # Always rerun without the marker: an interrupted GUI setup may already
    # have copied WeChat.exe without completing registry and profile setup.
    timeout 300 wine /opt/assets/WeChatSetup-3.9.12.51.exe /S
    [[ -f "$wechat" ]] || { echo 'WeChat not installed in the default x64 path'; exit 1; }
    wineserver -k || true
    wineserver -w || true
    touch "$wechat_marker"
fi
[[ -f "$wechat" ]] || { echo 'WeChat installation marker exists but executable is missing'; exit 1; }
# Under Wine, invoking WxInitSDK from Python can hang before the RPC listener is
# created. A small native Windows launcher owns the SDK, while Python connects
# to the resulting local RPC service without attempting a second injection.
cp /opt/injector.exe "$runtime_dir/injector.exe"
(cd "$runtime_dir" && wine ./injector.exe 10086 false) >/tmp/injector.log 2>&1 &
injector_pid=$!
for ((i=0; i<90; i++)); do
    grep -q 'WCF injector ready' /tmp/injector.log 2>/dev/null && break
    kill -0 "$injector_pid" 2>/dev/null || break
    sleep 1
done
if ! grep -q 'WCF injector ready' /tmp/injector.log 2>/dev/null; then
    echo 'WCF injector did not become ready'
    tail -n 50 /tmp/injector.log || true
    exit 1
fi
if [[ "$runtime" == native ]]; then
    echo 'Starting matrix-wechat agent with native Linux Python.'
    WCF_MANAGED_NATIVE=1 WCF_HOST=127.0.0.1 /opt/agent-venv/bin/python /opt/agent/agent.py -c /config/agent.yaml &
else
    echo 'Starting matrix-wechat agent with Windows Python fallback.'
    python="$WINEPREFIX/drive_c/Python312/python.exe"
    if [[ ! -f "$python" ]]; then
        wine /opt/assets/python-3.12.10-amd64.exe /quiet InstallAllUsers=0 TargetDir='C:\Python312' Include_test=0 PrependPath=0
        [[ -f "$python" ]] || { echo 'Python installation failed'; exit 1; }
    fi
    fingerprint=$(cat /opt/agent/requirements.txt /opt/assets/SHA256SUMS | sha256sum | cut -d' ' -f1)
    target="$WINEPREFIX/drive_c/Python312/Lib/site-packages/wcferry"
    if [[ ! -f "$WINEPREFIX/.agent-deps" ]] || [[ "$(cat "$WINEPREFIX/.agent-deps")" != "$fingerprint" ]]; then
        wine "$python" -m pip install -r 'Z:\opt\agent\requirements.txt'
        printf '%s' "$fingerprint" > "$WINEPREFIX/.agent-deps"
    fi
    python3 /opt/patch_wcferry.py "$target/client.py"
    WCF_HOST=127.0.0.1 wine "$python" 'Z:\opt\agent\agent.py' -c 'Z:\config\agent.yaml' &
fi
agent_pid=$!
wait "$agent_pid"
