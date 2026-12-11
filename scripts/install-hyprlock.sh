#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HYPRLOCK_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprlock.conf"
SYSTEMD_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SRC_CONF="${REPO_ROOT}/configs/hyprlock.conf.depthlock"
SRC_SERVICE="${REPO_ROOT}/configs/depthlock-watch.service"

DRY_RUN=0
ENABLE_SERVICE=0

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --enable-service) ENABLE_SERVICE=1 ;;
    -h|--help)
      echo "Usage: $0 [--dry-run] [--enable-service]"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

echo "[1/3] Ensuring current depth layers exist..."
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "DRY-RUN: PYTHONPATH=${REPO_ROOT}/src python3 -m depthlock.cli --no-preview"
else
  PYTHONPATH="${REPO_ROOT}/src" python3 -m depthlock.cli --no-preview >/dev/null
fi

echo "[2/3] Backing up and installing ${HYPRLOCK_CONF}..."
if [[ -f "$HYPRLOCK_CONF" ]]; then
  BACKUP="${HYPRLOCK_CONF}.bak.$(date +%Y%m%d-%H%M%S)"
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "DRY-RUN: cp -a '$HYPRLOCK_CONF' '$BACKUP'"
  else
    cp -a "$HYPRLOCK_CONF" "$BACKUP"
    echo "Backup saved: $BACKUP"
  fi
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "DRY-RUN: install -Dm644 '$SRC_CONF' '$HYPRLOCK_CONF'"
else
  install -Dm644 "$SRC_CONF" "$HYPRLOCK_CONF"
  echo "Installed: $HYPRLOCK_CONF"
fi

if [[ "$ENABLE_SERVICE" -eq 1 ]]; then
  echo "[3/3] Installing and enabling systemd user service..."
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "DRY-RUN: install -Dm644 '$SRC_SERVICE' '${SYSTEMD_DIR}/depthlock-watch.service'"
    echo "DRY-RUN: systemctl --user daemon-reload && systemctl --user enable --now depthlock-watch.service"
  else
    install -Dm644 "$SRC_SERVICE" "${SYSTEMD_DIR}/depthlock-watch.service"
    systemctl --user daemon-reload
    systemctl --user enable --now depthlock-watch.service
    echo "Enabled and started depthlock-watch.service"
  fi
else
  echo "[3/3] Skipping systemd service (pass --enable-service to install and start it)."
fi
