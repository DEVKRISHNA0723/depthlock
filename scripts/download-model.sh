#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
TARGET_DIR="${2:-${PROJECT_ROOT}/models}"
MODEL_CHOICE="${1:-all}"

mkdir -p "${TARGET_DIR}"

download_and_verify() {
    local fname="$1"
    local url="$2"
    local expected_sha256="$3"
    local expected_md5="${4:-}"
    local model_file="${TARGET_DIR}/${fname}"

    verify() {
        local sha256_actual md5_actual
        sha256_actual="$(sha256sum "${model_file}" | awk '{print $1}')"
        if [[ "${sha256_actual}" != "${expected_sha256}" ]]; then
            echo "ERROR: ${fname} SHA-256 mismatch (got ${sha256_actual}, expected ${expected_sha256})" >&2
            return 1
        fi
        if [[ -n "${expected_md5}" ]]; then
            md5_actual="$(md5sum "${model_file}" | awk '{print $1}')"
            if [[ "${md5_actual}" != "${expected_md5}" ]]; then
                echo "ERROR: ${fname} MD5 mismatch (got ${md5_actual}, expected ${expected_md5})" >&2
                return 1
            fi
        fi
        echo "Checksum OK: ${model_file}"
    }

    if [[ -f "${model_file}" ]]; then
        echo "Model already exists at ${model_file}; verifying checksums..."
        if verify; then
            return 0
        fi
        echo "Existing file failed verification; re-downloading..."
    fi

    local tmp_file="${model_file}.part"
    curl -fL "${url}" -o "${tmp_file}"
    mv "${tmp_file}" "${model_file}"
    verify
}

case "${MODEL_CHOICE}" in
    depth|depth-anything-v2-small)
        download_and_verify \
            "depth-anything-v2-small.onnx" \
            "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx" \
            "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"
        ;;
    isnet|salient|isnet-general-use)
        download_and_verify \
            "isnet-general-use.onnx" \
            "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx" \
            "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a" \
            "fc16ebd8b0c10d971d3513d564d01e29"
        ;;
    all)
        download_and_verify \
            "depth-anything-v2-small.onnx" \
            "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx" \
            "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"
        download_and_verify \
            "isnet-general-use.onnx" \
            "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx" \
            "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a" \
            "fc16ebd8b0c10d971d3513d564d01e29"
        ;;
    *)
        echo "Usage: $0 [all|depth|isnet] [target_dir]" >&2
        exit 1
        ;;
esac
