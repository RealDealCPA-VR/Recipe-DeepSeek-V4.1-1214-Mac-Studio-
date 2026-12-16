#!/bin/zsh
# Install oMLX as boot-time LaunchDaemons. Usage: sudo ./system/install-daemon.sh
# The server runs as the user who invoked sudo; the watchdog runs as root.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "run with sudo"; exit 1; }
U="${SUDO_USER:?run via sudo from your normal account}"
H=$(dscl . -read /Users/$U NFSHomeDirectory | awk '{print $2}')
REPO="${0:A:h:h}"
mkdir -p "$H/ai/logs"; chown "$U":staff "$H/ai/logs"
echo "== installing root-owned files (server runs as $U, repo $REPO)"
install -d -o root -g wheel -m 755 /usr/local/libexec
install -o root -g wheel -m 755 "$REPO/system/omlx-watchdog.sh" /usr/local/libexec/omlx-watchdog.sh
sed -e "s#__USER__#$U#g" -e "s#__HOME__#$H#g" -e "s#__REPO__#$REPO#g" \
    "$REPO/system/local.omlx.plist.template" > /Library/LaunchDaemons/local.omlx.plist
install -o root -g wheel -m 644 "$REPO/system/local.omlx-watchdog.plist" /Library/LaunchDaemons/local.omlx-watchdog.plist
chown root:wheel /Library/LaunchDaemons/local.omlx.plist; chmod 644 /Library/LaunchDaemons/local.omlx.plist
plutil -lint /Library/LaunchDaemons/local.omlx.plist /Library/LaunchDaemons/local.omlx-watchdog.plist
echo "== waiting for port 8000 to free"
for i in {1..30}; do lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1 || break; sleep 1; done
echo "== starting daemons"
launchctl bootstrap system /Library/LaunchDaemons/local.omlx.plist
launchctl bootstrap system /Library/LaunchDaemons/local.omlx-watchdog.plist
launchctl print system/local.omlx | grep -E "^\s+(state|pid|username)" || true
echo "done: the model loads in ~30-60 s; check: curl -s localhost:8000/health"
