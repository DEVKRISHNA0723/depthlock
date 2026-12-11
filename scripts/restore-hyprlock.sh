#!/usr/bin/env bash
set -euo pipefail

HYPRLOCK_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprlock.conf"
LATEST_BAK="$(ls -1t "${HYPRLOCK_CONF}".bak.* 2>/dev/null | head -n 1 || true)"

if [[ -z "$LATEST_BAK" ]]; then
  echo "No backup found matching ${HYPRLOCK_CONF}.bak.*" >&2
  exit 1
fi

cp -a "$LATEST_BAK" "$HYPRLOCK_CONF"
echo "Restored ${HYPRLOCK_CONF} from ${LATEST_BAK}"
