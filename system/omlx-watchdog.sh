#!/bin/zsh
# Root watchdog: restarts system/local.omlx after 3 consecutive /health failures (hang).
# 503 "loading" counts as alive. Run every 60 s by launchd: local.omlx-watchdog
STATE=/var/run/omlx-watchdog.fails; LOG=/var/log/omlx-watchdog.log
code=$(/usr/bin/curl -s -o /dev/null -w '%{http_code}' -m 30 http://127.0.0.1:8000/health)
if [[ "$code" == "200" || "$code" == "503" ]]; then echo 0 > $STATE; exit 0; fi
n=$(( $(cat $STATE 2>/dev/null || echo 0) + 1 )); echo $n > $STATE
echo "$(date '+%F %T') health=$code fails=$n" >> $LOG
if (( n >= 3 )); then
  echo "$(date '+%F %T') restarting system/local.omlx" >> $LOG
  /bin/launchctl kickstart -k system/local.omlx; echo -2 > $STATE   # grace period for reload
fi
