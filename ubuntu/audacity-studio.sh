#!/bin/bash
# Launched from the built-in phone PC session; Audacity and its projects stay local.
set -eu
studio="$HOME/Music/AirCursor Studio"
mkdir -p "$studio"
cd "$studio"
if [ "${1:-}" = --install ]; then
    shift
    export DEBIAN_FRONTEND=noninteractive
    if ! (apt-get update && apt-get -o DPkg::Lock::Timeout=60 install -y --no-install-recommends audacity libasound2-plugins); then
        zenity --error --no-markup --title="Audacity setup" --text="Installation failed. Check your connection and available storage, then open Audacity again."
        exit 1
    fi
elif ! command -v audacity >/dev/null || ! dpkg-query -W -f='${db:Status-Status}' libasound2-plugins 2>/dev/null | grep -qx installed; then
    zenity --question --title="Install Audacity" --ok-label="Install" --text="Download Audacity and its audio output support from the Ubuntu repositories on this phone?" || exit 0
    exec xfce4-terminal --disable-server --title="Installing Audacity" --execute bash "$0" --install "$@"
fi
exec audacity "$@"
