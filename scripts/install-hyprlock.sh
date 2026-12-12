#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HYPR_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr"
HYPRLOCK_CONF="${HYPR_DIR}/hyprlock.conf"
DEPTHLOCK_INCLUDE="${HYPR_DIR}/depthlock.conf"
SYSTEMD_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SRC_CONF="${REPO_ROOT}/configs/hyprlock.conf.depthlock"
SRC_SERVICE="${REPO_ROOT}/configs/depthlock-watch.service"
INCLUDE_LINE="source = ~/.config/hypr/depthlock.conf"

DRY_RUN=0
ENABLE_SERVICE=0
INCLUDE_ONLY=0

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --enable-service) ENABLE_SERVICE=1 ;;
    --include-only) INCLUDE_ONLY=1 ;;
    -h|--help)
      echo "Usage: $0 [--dry-run] [--enable-service] [--include-only]"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

PYTHON_BIN="${DEPTHLOCK_PYTHON:-$(command -v python3)}"
WATCH_BIN="$(command -v depthlock-watch || true)"

echo "[1/3] Ensuring current depth layers exist..."
if [[ "$DRY_RUN" -eq 1 ]]; then
  if [[ -d "${REPO_ROOT}/src/depthlock" ]]; then
    echo "DRY-RUN: PYTHONPATH=${REPO_ROOT}/src ${PYTHON_BIN} -m depthlock.cli --no-preview"
  else
    echo "DRY-RUN: ${PYTHON_BIN} -m depthlock.cli --no-preview"
  fi
elif [[ "${DEPTHLOCK_TEST_MODE:-0}" == "1" && -z "${DEPTHLOCK_TEST_WALLPAPER:-}" ]]; then
  echo "TEST-MODE: skipping layer generation without wallpaper"
else
  if [[ -d "${REPO_ROOT}/src/depthlock" ]]; then
    PYTHONPATH="${REPO_ROOT}/src" "${PYTHON_BIN}" -m depthlock.cli --no-preview >/dev/null
  else
    "${PYTHON_BIN}" -m depthlock.cli --no-preview >/dev/null
  fi
fi

echo "[2/3] Configuring Hyprlock..."
if [[ -f "$HYPRLOCK_CONF" ]]; then
  BACKUP="${HYPRLOCK_CONF}.bak.$(date +%Y%m%d-%H%M%S)"
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "DRY-RUN: cp -a '$HYPRLOCK_CONF' '$BACKUP'"
  else
    cp -a "$HYPRLOCK_CONF" "$BACKUP"
    echo "Backup saved: $BACKUP"
  fi
fi

if [[ "$INCLUDE_ONLY" -eq 1 ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "DRY-RUN: install -Dm644 '$SRC_CONF' '$DEPTHLOCK_INCLUDE'"
    echo "DRY-RUN: ensure exact line '$INCLUDE_LINE' in '$HYPRLOCK_CONF'"
  else
    if [[ ! -f "$DEPTHLOCK_INCLUDE" ]]; then
      install -Dm644 "$SRC_CONF" "$DEPTHLOCK_INCLUDE"
      echo "Installed include file: $DEPTHLOCK_INCLUDE"
    fi
    install -d -m 0755 "$HYPR_DIR"
    if [[ ! -f "$HYPRLOCK_CONF" ]]; then
      printf '%s\n' "$INCLUDE_LINE" > "$HYPRLOCK_CONF"
      echo "Created $HYPRLOCK_CONF with include line"
    elif ! grep -Fxq "$INCLUDE_LINE" "$HYPRLOCK_CONF"; then
      {
        printf '%s\n' "$INCLUDE_LINE"
        cat "$HYPRLOCK_CONF"
      } > "${HYPRLOCK_CONF}.tmp.$$"
      mv "${HYPRLOCK_CONF}.tmp.$$" "$HYPRLOCK_CONF"
      echo "Added include line to $HYPRLOCK_CONF"
    else
      echo "Include line already present in $HYPRLOCK_CONF"
    fi
  fi
else
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "DRY-RUN: install -Dm644 '$SRC_CONF' '$HYPRLOCK_CONF'"
  else
    install -Dm644 "$SRC_CONF" "$HYPRLOCK_CONF"
    echo "Installed: $HYPRLOCK_CONF"
  fi
fi

if [[ "$ENABLE_SERVICE" -eq 1 ]]; then
  echo "[3/3] Installing and enabling systemd user service..."
  SERVICE_DST="${SYSTEMD_DIR}/depthlock-watch.service"
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "DRY-RUN: install -Dm644 '$SRC_SERVICE' '${SERVICE_DST}'"
    echo "DRY-RUN: systemctl --user daemon-reload && systemctl --user enable --now depthlock-watch.service"
  else
    install -d -m 0755 "${SYSTEMD_DIR}"
    if [[ -n "$WATCH_BIN" ]]; then
      sed "s|^ExecStart=.*|ExecStart=${WATCH_BIN} --mode depth --near-threshold 0.035 --far-threshold 0.012 --feather 0.4|" "$SRC_SERVICE" > "${SERVICE_DST}.tmp.$$"
    elif [[ -d "${REPO_ROOT}/src/depthlock" ]]; then
      sed -e "s|^ExecStart=.*|ExecStart=${PYTHON_BIN} -m depthlock.watcher --mode depth --near-threshold 0.035 --far-threshold 0.012 --feather 0.4|" \
          -e "/^\[Service\]/a Environment=PYTHONPATH=${REPO_ROOT}/src" \
          "$SRC_SERVICE" > "${SERVICE_DST}.tmp.$$"
    else
      cp -a "$SRC_SERVICE" "${SERVICE_DST}.tmp.$$"
    fi
    chmod 0644 "${SERVICE_DST}.tmp.$$"
    mv "${SERVICE_DST}.tmp.$$" "${SERVICE_DST}"
    if [[ "${DEPTHLOCK_TEST_MODE:-0}" == "1" ]]; then
      echo "TEST-MODE: skipping systemctl --user enable --now"
    else
      systemctl --user daemon-reload
      systemctl --user enable --now depthlock-watch.service
      echo "Enabled and started depthlock-watch.service"
    fi
  fi
else
  echo "[3/3] Skipping systemd service (pass --enable-service to install and start it)."
fi
