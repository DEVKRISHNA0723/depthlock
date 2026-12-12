#!/usr/bin/env bash
set -euo pipefail

if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" && "${EUID}" -ne 0 ]]; then
  echo "Run with sudo: sudo $0" >&2
  exit 1
fi

CONF_FILE="${DEPTHLOCK_CONF_FILE:-/etc/sddm.conf.d/theme.conf}"
THEME_DST="${DEPTHLOCK_THEME_DST:-/usr/share/sddm/themes/depthlock}"
STATE_DIR="${DEPTHLOCK_STATE_DIR:-/var/lib/depthlock}"
BACKUP_DIR="${STATE_DIR}/backups"
LAST_BACKUP_REF="${STATE_DIR}/last-backup-ref"
RESTORE_TARGET_REF="${STATE_DIR}/restore-target-ref"

REF_FILE=""
if [[ -f "${RESTORE_TARGET_REF}" ]]; then
  REF_FILE="${RESTORE_TARGET_REF}"
elif [[ -f "${LAST_BACKUP_REF}" ]]; then
  REF_FILE="${LAST_BACKUP_REF}"
else
  echo "Error: No backup reference found in ${STATE_DIR}. Refusing to guess." >&2
  exit 1
fi

TARGET_BACKUP="$(head -n 1 "${REF_FILE}" | tr -d '\r\n')"
if [[ -z "${TARGET_BACKUP}" ]]; then
  echo "Error: Backup reference file ${REF_FILE} is empty." >&2
  exit 1
fi

install -d -m 0755 "${BACKUP_DIR}"
if [[ -f "${CONF_FILE}" ]]; then
  PRE_ROLLBACK="${BACKUP_DIR}/theme.conf.pre-rollback.$(date +%Y%m%d-%H%M%S).$$"
  cp -a "${CONF_FILE}" "${PRE_ROLLBACK}"
  chmod 0644 "${PRE_ROLLBACK}"
fi

if [[ "${TARGET_BACKUP}" == "NONE" ]]; then
  rm -f "${CONF_FILE}"
  echo "Removed ${CONF_FILE} (did not exist prior to installation)."
else
  if [[ ! -f "${TARGET_BACKUP}" || ! -r "${TARGET_BACKUP}" ]]; then
    echo "Error: Referenced backup '${TARGET_BACKUP}' is missing or unreadable." >&2
    exit 1
  fi
  cp -a "${TARGET_BACKUP}" "${CONF_FILE}.restore.$$"
  chmod 0644 "${CONF_FILE}.restore.$$"
  mv "${CONF_FILE}.restore.$$" "${CONF_FILE}"
  echo "Restored exact backup '${TARGET_BACKUP}' to ${CONF_FILE}."
fi

if [[ -f "${RESTORE_TARGET_REF}" ]]; then
  mv "${RESTORE_TARGET_REF}" "${STATE_DIR}/last-restored-ref"
fi

if [[ "${1:-}" == "--purge" ]]; then
  rm -rf "${THEME_DST}"
fi

echo "SDDM was NOT restarted. Reboot or run 'sudo systemctl restart sddm' from a TTY."
