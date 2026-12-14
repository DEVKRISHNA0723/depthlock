#!/usr/bin/env bash
set -euo pipefail

if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" && "${EUID}" -ne 0 ]]; then
  echo "Run with sudo: sudo $0" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HELPER_SRC="${REPO_ROOT}/scripts/depthlock-sddm-config"
KEY_SPECS_SRC="${REPO_ROOT}/configs/key_specs.json"
POLICY_SRC="${REPO_ROOT}/configs/org.depthlock.sddm.configure.policy"

DESTDIR="${DESTDIR:-}"
HELPER_DST="${DEPTHLOCK_HELPER_DST:-${DESTDIR}/usr/local/libexec/depthlock-sddm-config}"
KEY_SPECS_DST="${DEPTHLOCK_KEY_SPECS_DST:-$(dirname "${HELPER_DST}")/depthlock-key-specs.json}"
POLICY_DST="${DEPTHLOCK_POLICY_DST:-${DESTDIR}/usr/share/polkit-1/actions/org.depthlock.sddm.configure.policy}"
if [[ -n "${DEPTHLOCK_SHARED_CACHE:-}" ]]; then
  SHARED_CACHE="${DEPTHLOCK_SHARED_CACHE}"
elif [[ -n "${DESTDIR}" ]]; then
  SHARED_CACHE="${DESTDIR}/var/cache/depthlock"
elif [[ "${DEPTHLOCK_TEST_MODE:-0}" == "1" ]]; then
  SHARED_CACHE=""
else
  SHARED_CACHE="/var/cache/depthlock"
fi
SDDM_GROUP="${DEPTHLOCK_SDDM_GROUP:-sddm}"
TARGET_USER="${DEPTHLOCK_SDDM_USER:-${SUDO_USER:-}}"

install -d -m 0755 "$(dirname "${HELPER_DST}")"
install -d -m 0755 "$(dirname "${KEY_SPECS_DST}")"
install -d -m 0755 "$(dirname "${POLICY_DST}")"

install -m 0755 "${HELPER_SRC}" "${HELPER_DST}"
install -m 0644 "${KEY_SPECS_SRC}" "${KEY_SPECS_DST}"
install -m 0644 "${POLICY_SRC}" "${POLICY_DST}"

if [[ "${DEPTHLOCK_TEST_MODE:-0}" == "1" ]]; then
  if [[ -n "${SHARED_CACHE}" ]]; then
    install -d -m 0750 "${SHARED_CACHE}" "${SHARED_CACHE}/entries"
  fi
else
  chown root:root "${HELPER_DST}" "${KEY_SPECS_DST}" "${POLICY_DST}"
  if [[ -n "${SHARED_CACHE}" ]]; then
    if [[ -n "${TARGET_USER}" ]] && getent group "${SDDM_GROUP}" >/dev/null 2>&1; then
      install -d -m 2750 -o "${TARGET_USER}" -g "${SDDM_GROUP}" "${SHARED_CACHE}" "${SHARED_CACHE}/entries"
    else
      install -d -m 0750 "${SHARED_CACHE}" "${SHARED_CACHE}/entries"
    fi
  fi
fi

echo "Installed helper: ${HELPER_DST}"
echo "Installed key specs: ${KEY_SPECS_DST}"
echo "Installed Polkit policy: ${POLICY_DST}"
if [[ -n "${SHARED_CACHE}" ]]; then
  echo "Prepared shared cache: ${SHARED_CACHE}"
fi
