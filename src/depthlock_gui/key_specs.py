from __future__ import annotations

import json
import math
import os
import re
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

SUPPORTED_SCHEMA_VERSION = 1
PRODUCTION_KEY_SPECS_PATH = Path("/usr/local/libexec/depthlock-key-specs.json")


def get_key_specs_path(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_path = os.environ.get("DEPTHLOCK_KEY_SPECS_FILE")
    if env_path:
        return Path(env_path).expanduser().resolve()
    repo_candidate = Path(__file__).resolve().parents[2] / "configs" / "key_specs.json"
    if repo_candidate.is_file():
        return repo_candidate
    prefix_candidate = Path(sys.prefix) / "share" / "depthlock" / "key_specs.json"
    if prefix_candidate.is_file():
        return prefix_candidate
    if PRODUCTION_KEY_SPECS_PATH.is_file():
        return PRODUCTION_KEY_SPECS_PATH
    return repo_candidate


def load_key_specs(explicit: Path | None = None) -> dict[str, Any]:
    path = get_key_specs_path(explicit)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("schema_version") != SUPPORTED_SCHEMA_VERSION:
        raise RuntimeError(f"Unsupported key specs schema in {path}")
    keys = raw.get("keys")
    if not isinstance(keys, dict) or not keys:
        raise RuntimeError(f"Invalid key specs in {path}")
    return raw


KEY_SPECS_SCHEMA = load_key_specs()
KEY_SPECS: dict[str, dict[str, Any]] = KEY_SPECS_SCHEMA["keys"]
FORBIDDEN_KEYS: set[str] = set(KEY_SPECS_SCHEMA.get("forbidden_keys", []))

STATE_KEY_SPECS: dict[str, dict[str, Any]] = {
    str(spec["state_key"]): {**spec, "schema_key": name}
    for name, spec in KEY_SPECS.items()
    if isinstance(spec, dict) and "state_key" in spec
}


def build_default_settings() -> dict[str, Any]:
    defaults: dict[str, Any] = {}
    for state_key, spec in STATE_KEY_SPECS.items():
        defaults[state_key] = deepcopy(spec["default"])
    return defaults


def get_helper_sddm_specs() -> dict[str, dict[str, Any]]:
    return {
        name: spec
        for name, spec in KEY_SPECS.items()
        if spec.get("helper_allowed") is True and name not in FORBIDDEN_KEYS
    }


def is_omit_when_default(sddm_key: str) -> bool:
    spec = KEY_SPECS.get(sddm_key)
    return bool(spec and spec.get("omit_when_default") is True)


def load_installed_key_specs(path: Path | None = None) -> dict[str, Any] | None:
    target = path if path is not None else PRODUCTION_KEY_SPECS_PATH
    if not target.is_file() or target.is_symlink():
        return None
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict) or raw.get("schema_version") != SUPPORTED_SCHEMA_VERSION:
        return None
    keys = raw.get("keys")
    if not isinstance(keys, dict) or not keys:
        return None
    return raw


def get_missing_helper_keys(installed_path: Path | None = None) -> set[str]:
    installed = load_installed_key_specs(installed_path)
    if installed is None:
        return set()
    installed_keys = {
        name
        for name, spec in installed["keys"].items()
        if isinstance(spec, dict) and spec.get("helper_allowed") is True
    }
    return set(get_helper_sddm_specs().keys()) - installed_keys


def validate_state_value(state_key: str, value: Any) -> str:
    spec = STATE_KEY_SPECS.get(state_key)
    if spec is None:
        return ""
    kind = spec.get("type")
    if kind == "string":
        if not isinstance(value, str):
            return f"{state_key} must be text"
        cleaned = value.strip()
        max_len = int(spec.get("max_length", 80))
        if not cleaned or len(cleaned) > max_len:
            return f"Must be 1 to {max_len} characters"
        forbidden_pat = spec.get("forbidden_pattern")
        if forbidden_pat and re.search(forbidden_pat, cleaned):
            return "Contains unsupported characters"
        allowed_pat = spec.get("pattern")
        if allowed_pat and not re.fullmatch(allowed_pat, cleaned):
            return "Contains unsupported characters"
        return ""
    if kind == "bool":
        if not isinstance(value, bool):
            return f"{state_key} must be true or false"
        return ""
    if kind == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return f"{state_key} must be a number"
        num = float(value)
        if not math.isfinite(num):
            return f"{state_key} must be finite"
        lo = float(spec["min"])
        hi = float(spec["max"])
        if not (lo <= num <= hi):
            return f"Must be between {lo} and {hi}"
        return ""
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return f"{state_key} must be a whole number"
        lo = int(spec["min"])
        hi = int(spec["max"])
        if not (lo <= value <= hi):
            return f"Must be between {lo} and {hi}"
        return ""
    if kind == "enum":
        allowed = spec.get("allowed", [])
        if not isinstance(value, str) or value not in allowed:
            return f"Must be one of {', '.join(str(x) for x in allowed)}"
        return ""
    if kind == "color":
        pattern = str(spec["pattern"])
        if not isinstance(value, str) or not re.fullmatch(pattern, value.strip()):
            return "Use #RRGGBB or #AARRGGBB hex format"
        return ""
    return ""


def clamp_or_normalize_state_value(state_key: str, value: Any) -> tuple[bool, Any]:
    spec = STATE_KEY_SPECS.get(state_key)
    if spec is None:
        return True, value
    kind = spec.get("type")
    if kind == "bool":
        return True, bool(value)
    if kind == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False, value
        num = float(value)
        if not math.isfinite(num):
            return False, value
        lo = float(spec["min"])
        hi = float(spec["max"])
        decimals = int(spec.get("decimals", 3))
        return True, round(max(lo, min(hi, num)), decimals)
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return False, value
        lo = int(spec["min"])
        hi = int(spec["max"])
        return True, max(lo, min(hi, value))
    if kind == "enum":
        allowed = spec.get("allowed", [])
        if isinstance(value, str) and value in allowed:
            return True, value
        return False, value
    if kind in ("string", "color"):
        if not isinstance(value, str):
            return False, value
        return True, value
    return True, value


def parse_ini_value(sddm_key: str, raw_value: str) -> tuple[bool, Any]:
    spec = KEY_SPECS.get(sddm_key)
    if spec is None:
        return False, None
    cleaned = raw_value.strip()
    kind = spec.get("type")
    if kind == "bool":
        lowered = cleaned.lower()
        if lowered == "true":
            return True, True
        if lowered == "false":
            return True, False
        return False, None
    if kind == "float":
        try:
            num = float(cleaned)
        except ValueError:
            return False, None
        if not math.isfinite(num):
            return False, None
        lo = float(spec["min"])
        hi = float(spec["max"])
        if not (lo <= num <= hi):
            return False, None
        decimals = int(spec.get("decimals", 3))
        return True, round(num, decimals)
    if kind == "int":
        try:
            num_i = int(cleaned)
        except ValueError:
            return False, None
        lo = int(spec["min"])
        hi = int(spec["max"])
        if not (lo <= num_i <= hi):
            return False, None
        return True, num_i
    if kind == "enum":
        allowed = spec.get("allowed", [])
        return (cleaned in allowed), cleaned
    if kind == "color":
        pattern = str(spec["pattern"])
        if re.fullmatch(pattern, cleaned):
            return True, cleaned.upper()
        return False, None
    if kind == "string":
        state_key = str(spec["state_key"])
        if validate_state_value(state_key, cleaned) == "":
            return True, cleaned
        return False, None
    return False, None
