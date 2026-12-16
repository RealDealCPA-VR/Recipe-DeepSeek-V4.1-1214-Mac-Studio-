#!/bin/zsh
# oMLX server launcher for DeepSeek-V4.1-Flash-1214 (run by launchd: local.omlx)
# Expects the venv at ~/ai/environments/omlx (see README). Override with OMLX_VENV.
HERE="${0:A:h}"
VENV="${OMLX_VENV:-$HOME/ai/environments/omlx}"
export PATH="$VENV/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export HF_HUB_OFFLINE=1            # never phone home / auto-download at runtime
export PYTHONUNBUFFERED=1
cd "$HOME"
# caffeinate -i: block idle sleep while serving; -s: block system sleep on AC
exec /usr/bin/caffeinate -is "$VENV/bin/python" -I "$HERE/omlx_launch.py" serve --headless
