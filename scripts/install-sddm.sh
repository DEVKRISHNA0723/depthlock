#!/usr/bin/env bash
set -euo pipefail

if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" && "${EUID}" -ne 0 ]]; then
  echo "Run with sudo: sudo $0" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_USER="${DEPTHLOCK_SDDM_USER:-${SUDO_USER:-}}"
if [[ -z "${TARGET_USER}" ]]; then
  if [[ "${DEPTHLOCK_TEST_MODE:-0}" == "1" ]]; then
    TARGET_USER="$(id -un)"
  else
    echo "Error: SUDO_USER or DEPTHLOCK_SDDM_USER must be set." >&2
    exit 1
  fi
fi
SDDM_GROUP="${DEPTHLOCK_SDDM_GROUP:-sddm}"
SHARED_CACHE="${DEPTHLOCK_SHARED_CACHE:-/var/cache/depthlock}"
THEME_SRC="${REPO_ROOT}/sddm"
THEME_DST="${DEPTHLOCK_THEME_DST:-/usr/share/sddm/themes/depthlock}"
CONF_FILE="${DEPTHLOCK_CONF_FILE:-/etc/sddm.conf.d/theme.conf}"
STATE_DIR="${DEPTHLOCK_STATE_DIR:-/var/lib/depthlock}"
BACKUP_DIR="${STATE_DIR}/backups"
LAST_BACKUP_REF="${STATE_DIR}/last-backup-ref"
RESTORE_TARGET_REF="${STATE_DIR}/restore-target-ref"

if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" ]] && ! id -u "${SDDM_GROUP}" >/dev/null 2>&1; then
  echo "Error: group/user '${SDDM_GROUP}' does not exist." >&2
  exit 1
fi

echo "[1/4] Creating shared cache ${SHARED_CACHE} (${TARGET_USER}:${SDDM_GROUP}, mode 2750)..."
if [[ "${DEPTHLOCK_TEST_MODE:-0}" == "1" ]]; then
  install -d -m 0750 "${SHARED_CACHE}" "${SHARED_CACHE}/entries"
else
  install -d -m 2750 -o "${TARGET_USER}" -g "${SDDM_GROUP}" "${SHARED_CACHE}"
  install -d -m 2750 -o "${TARGET_USER}" -g "${SDDM_GROUP}" "${SHARED_CACHE}/entries"
fi

USER_HOME="$(getent passwd "${TARGET_USER}" | cut -d: -f6 || echo "${HOME}")"
USER_CACHE_CURRENT="${DEPTHLOCK_USER_CACHE_CURRENT:-${USER_HOME}/.cache/depthlock/current}"
if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" || -n "${DEPTHLOCK_USER_CACHE_CURRENT:-}" ]]; then
  if [[ -f "${USER_CACHE_CURRENT}/bg.jpg" && -f "${USER_CACHE_CURRENT}/fg.png" ]]; then
    SEED_CMD=(env "PYTHONPATH=${REPO_ROOT}/src" "DEPTHLOCK_SEED_SRC=${USER_CACHE_CURRENT}" "DEPTHLOCK_SEED_DST=${SHARED_CACHE}" python3 -)
    if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" ]]; then
      SEED_CMD=(sudo -u "${TARGET_USER}" "${SEED_CMD[@]}")
    fi
    "${SEED_CMD[@]}" <<'PY'
import os
from pathlib import Path
from depthlock.publisher import is_shared_cache_ready, seed_shared_cache_from_user_cache

src = Path(os.environ["DEPTHLOCK_SEED_SRC"])
dst = Path(os.environ["DEPTHLOCK_SEED_DST"])
if is_shared_cache_ready(dst):
    print(f"[2/4] Preserving existing {dst}/current.")
elif seed_shared_cache_from_user_cache(src, dst):
    print(f"[2/4] Seeded {dst} from {src}.")
else:
    print(f"[2/4] Skipping user cache seed ({src} missing or empty).")
PY
  else
    echo "[2/4] Skipping user cache seed (not present)."
  fi
else
  echo "[2/4] Skipping user cache seed (test mode)."
fi

echo "[3/4] Installing standalone theme to ${THEME_DST}..."
THEME_STAGING="${THEME_DST}.staging.$$"
rm -rf "${THEME_STAGING}"
install -d -m 0755 "${THEME_STAGING}" "${THEME_STAGING}/Components"
install -m 0644 "${THEME_SRC}/metadata.desktop" "${THEME_STAGING}/metadata.desktop"
install -m 0644 "${THEME_SRC}/theme.conf" "${THEME_STAGING}/theme.conf"
install -m 0644 "${THEME_SRC}/Main.qml" "${THEME_STAGING}/Main.qml"
install -m 0644 "${THEME_SRC}/Components/DepthClock.qml" "${THEME_STAGING}/Components/DepthClock.qml"
install -m 0644 "${THEME_SRC}/Components/LoginDock.qml" "${THEME_STAGING}/Components/LoginDock.qml"
install -m 0644 "${THEME_SRC}/Components/LoginDockView.qml" "${THEME_STAGING}/Components/LoginDockView.qml"
if [[ -f "${THEME_DST}/theme.conf.user" && ! -L "${THEME_DST}/theme.conf.user" ]]; then
  cp -a "${THEME_DST}/theme.conf.user" "${THEME_STAGING}/theme.conf.user"
  chmod 0644 "${THEME_STAGING}/theme.conf.user"
fi
if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" ]]; then
  chown -R root:root "${THEME_STAGING}"
fi
rm -rf "${THEME_DST}"
mv "${THEME_STAGING}" "${THEME_DST}"

echo "[4/4] Backing up ${CONF_FILE} and activating theme=depthlock..."
install -d -m 0755 "${STATE_DIR}" "${BACKUP_DIR}"
install -d -m 0755 "$(dirname "${CONF_FILE}")"

TS="$(date +%Y%m%d-%H%M%S)"
BACKUP_FILE="${BACKUP_DIR}/theme.conf.bak.${TS}.$$"

if [[ -f "${CONF_FILE}" ]]; then
  cp -a "${CONF_FILE}" "${BACKUP_FILE}"
  chmod 0644 "${BACKUP_FILE}"
  printf '%s\n' "${BACKUP_FILE}" > "${LAST_BACKUP_REF}.tmp.$$"
  mv "${LAST_BACKUP_REF}.tmp.$$" "${LAST_BACKUP_REF}"

  # Record the pre-depthlock backup if not already on depthlock or if no active restore target exists
  if [[ ! -f "${RESTORE_TARGET_REF}" ]] || ! grep -Eq '^[[:space:]]*Current[[:space:]]*=[[:space:]]*depthlock[[:space:]]*$' "${CONF_FILE}"; then
    printf '%s\n' "${BACKUP_FILE}" > "${RESTORE_TARGET_REF}.tmp.$$"
    mv "${RESTORE_TARGET_REF}.tmp.$$" "${RESTORE_TARGET_REF}"
  fi
else
  printf 'NONE\n' > "${LAST_BACKUP_REF}.tmp.$$"
  mv "${LAST_BACKUP_REF}.tmp.$$" "${LAST_BACKUP_REF}"
  if [[ ! -f "${RESTORE_TARGET_REF}" ]]; then
    printf 'NONE\n' > "${RESTORE_TARGET_REF}.tmp.$$"
    mv "${RESTORE_TARGET_REF}.tmp.$$" "${RESTORE_TARGET_REF}"
  fi
fi

cat > "${CONF_FILE}.tmp.$$" <<'EOF'
[General]
InputMethod=

[Theme]
Current=depthlock
EOF
chmod 0644 "${CONF_FILE}.tmp.$$"
mv "${CONF_FILE}.tmp.$$" "${CONF_FILE}"

echo "Done. SDDM was NOT restarted."
echo "Next step (run as your normal desktop user, NOT sudo):"
echo "  systemctl --user restart depthlock-watch.service"
echo "Then reboot (or run 'sudo systemctl restart sddm' from a TTY) to test real login."
