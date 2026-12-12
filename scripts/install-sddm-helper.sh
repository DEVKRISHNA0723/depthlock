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

HELPER_DST="${DEPTHLOCK_HELPER_DST:-/usr/local/libexec/depthlock-sddm-config}"
KEY_SPECS_DST="${DEPTHLOCK_KEY_SPECS_DST:-$(dirname "${HELPER_DST}")/depthlock-key-specs.json}"
POLICY_DST="${DEPTHLOCK_POLICY_DST:-/usr/share/polkit-1/actions/org.depthlock.sddm.configure.policy}"

install -d -m 0755 "$(dirname "${HELPER_DST}")"
install -d -m 0755 "$(dirname "${KEY_SPECS_DST}")"
install -d -m 0755 "$(dirname "${POLICY_DST}")"

install -m 0755 "${HELPER_SRC}" "${HELPER_DST}"
install -m 0644 "${KEY_SPECS_SRC}" "${KEY_SPECS_DST}"
install -m 0644 "${POLICY_SRC}" "${POLICY_DST}"

if [[ "${DEPTHLOCK_TEST_MODE:-0}" != "1" ]]; then
  chown root:root "${HELPER_DST}" "${KEY_SPECS_DST}" "${POLICY_DST}"
fi

echo "Installed helper: ${HELPER_DST}"
echo "Installed key specs: ${KEY_SPECS_DST}"
echo "Installed Polkit policy: ${POLICY_DST}"
