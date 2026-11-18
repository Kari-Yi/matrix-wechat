#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p assets
cd assets
fetch() {
    if [[ ! -f "$1" ]]; then
        curl --fail --location --retry 3 "$2" -o "$1.part"
        mv -- "$1.part" "$1"
    fi
}
fetch python-3.12.10-amd64.exe https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe
fetch WeChatSetup-3.9.12.51.exe https://github.com/lich0821/WeChatFerry/releases/download/v39.5.2/WeChatSetup-3.9.12.51.exe
fetch v39.5.2.zip https://github.com/lich0821/WeChatFerry/releases/download/v39.5.2/v39.5.2.zip
if [[ -f SHA256SUMS ]]; then
    sha256sum -c SHA256SUMS
else
    sha256sum python-3.12.10-amd64.exe WeChatSetup-3.9.12.51.exe v39.5.2.zip > SHA256SUMS
fi
