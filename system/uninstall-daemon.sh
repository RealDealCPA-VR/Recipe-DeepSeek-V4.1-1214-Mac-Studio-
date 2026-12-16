#!/bin/zsh
# Remove the oMLX LaunchDaemons. Usage: sudo ./system/uninstall-daemon.sh
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "run with sudo"; exit 1; }
launchctl bootout system/local.omlx-watchdog 2>/dev/null || true
launchctl bootout system/local.omlx 2>/dev/null || true
rm -f /Library/LaunchDaemons/local.omlx.plist /Library/LaunchDaemons/local.omlx-watchdog.plist /usr/local/libexec/omlx-watchdog.sh
echo "removed"
