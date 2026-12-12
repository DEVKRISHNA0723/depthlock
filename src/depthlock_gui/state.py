from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QUrl, pyqtProperty, pyqtSignal, pyqtSlot

from depthlock_gui.gallery_model import is_supported_image
from depthlock_gui.key_specs import (
    KEY_SPECS,
    STATE_KEY_SPECS,
    build_default_settings,
    clamp_or_normalize_state_value,
    get_helper_sddm_specs,
    parse_ini_value,
    validate_state_value,
)

DEFAULT_WALLPAPER_DIR = str((Path.home() / "Pictures" / "Wallpapers").expanduser())
DEFAULT_SDDM_THEME_DIR = Path("/usr/share/sddm/themes/depthlock")

APPEARANCE_KEYS = tuple(
    str(spec["state_key"])
    for spec in get_helper_sddm_specs().values()
)

WALLPAPER_DEPTH_KEYS = (
    "selectedWallpaper",
    "depthEnabled",
    "mode",
    "nearThreshold",
    "farThreshold",
    "featherRadius",
)

DEFAULT_SETTINGS: dict[str, Any] = {
    "wallpaperDir": DEFAULT_WALLPAPER_DIR,
    "selectedWallpaper": "",
    **build_default_settings(),
}


def get_sddm_state_file(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_file = os.environ.get("DEPTHLOCK_GUI_STATE_FILE")
    if env_file:
        return Path(env_file).expanduser().resolve()
    xdg_state = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg_state).expanduser() if xdg_state else Path.home() / ".local" / "state"
    return (base / "depthlock" / "sddm-wallpaper.json").resolve()


def get_sddm_theme_dir(explicit: Path | None = None) -> Path | None:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_GUI_SDDM_THEME_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_SDDM_THEME_DIR


def _read_ini_general(path: Path) -> dict[str, str]:
    if not path.is_file() or path.is_symlink():
        return {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    in_general = False
    found: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith(";"):
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            in_general = stripped[1:-1].strip() == "General"
            continue
        if in_general and "=" in line:
            k, v = line.split("=", 1)
            found[k.strip()] = v.strip()
    return found


def load_sddm_theme_overrides(theme_dir: Path) -> dict[str, Any]:
    if not theme_dir.is_dir():
        return {}
    merged_ini: dict[str, str] = {}
    merged_ini.update(_read_ini_general(theme_dir / "theme.conf"))
    merged_ini.update(_read_ini_general(theme_dir / "theme.conf.user"))
    parsed: dict[str, Any] = {}
    helper_specs = get_helper_sddm_specs()
    for sddm_key, spec in helper_specs.items():
        if sddm_key not in merged_ini:
            continue
        ok, val = parse_ini_value(sddm_key, merged_ini[sddm_key])
        if ok:
            parsed[str(spec["state_key"])] = val
    return parsed


class StagedSettingsModel(QObject):
    stagedChanged = pyqtSignal()
    appliedChanged = pyqtSignal()
    dirtyChanged = pyqtSignal()
    statusMessageChanged = pyqtSignal()
    validationChanged = pyqtSignal()

    def __init__(
        self,
        state_file: Path | None = None,
        sddm_theme_dir: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._state_file = get_sddm_state_file(state_file)
        if sddm_theme_dir is not None or os.environ.get("DEPTHLOCK_GUI_SDDM_THEME_DIR"):
            self._sddm_theme_dir = get_sddm_theme_dir(sddm_theme_dir)
        elif state_file is None and not os.environ.get("DEPTHLOCK_GUI_STATE_FILE"):
            self._sddm_theme_dir = get_sddm_theme_dir(None)
        else:
            self._sddm_theme_dir = None

        self._applied: dict[str, Any] = deepcopy(DEFAULT_SETTINGS)
        self._staged: dict[str, Any] = deepcopy(DEFAULT_SETTINGS)
        self._gallery_folders: list[str] = [DEFAULT_WALLPAPER_DIR]
        self._extra_files: list[str] = []
        self._status_message = "Ready"
        self._validation_errors: dict[str, str] = {}
        self._load_state_file()
        self._reconcile_sddm_theme()
        self._recompute_validation(emit_signal=False)

    def _load_state_file(self) -> None:
        if not self._state_file.is_file():
            return
        try:
            raw = json.loads(self._state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(raw, dict):
            return

        wall = raw.get("selectedWallpaper")
        if isinstance(wall, str) and wall and is_supported_image(Path(wall)):
            resolved = str(Path(wall).resolve())
            self._applied["selectedWallpaper"] = resolved
            self._staged["selectedWallpaper"] = resolved

        folders = raw.get("galleryFolders")
        if isinstance(folders, list):
            valid_folders = [
                str(Path(f).expanduser())
                for f in folders
                if isinstance(f, str) and f and Path(f).expanduser().is_dir()
            ]
            if valid_folders:
                self._gallery_folders = valid_folders
                self._applied["wallpaperDir"] = valid_folders[0]
                self._staged["wallpaperDir"] = valid_folders[0]

        extras = raw.get("extraFiles")
        if isinstance(extras, list):
            self._extra_files = [
                str(Path(p).resolve())
                for p in extras
                if isinstance(p, str) and p and is_supported_image(Path(p))
            ]

        for key in (
            "depthEnabled",
            "mode",
            "nearThreshold",
            "farThreshold",
            "featherRadius",
            *APPEARANCE_KEYS,
        ):
            if key in raw:
                ok, norm = clamp_or_normalize_state_value(key, raw[key])
                if ok and validate_state_value(key, norm) == "":
                    self._applied[key] = norm
                    self._staged[key] = norm

    def _reconcile_sddm_theme(self) -> None:
        if self._sddm_theme_dir is None:
            return
        reconciled = load_sddm_theme_overrides(self._sddm_theme_dir)
        for state_key, value in reconciled.items():
            self._applied[state_key] = value
            self._staged[state_key] = value

    def save_state_file(self) -> None:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "selectedWallpaper": self._applied["selectedWallpaper"],
            "galleryFolders": self._gallery_folders,
            "extraFiles": self._extra_files,
            "depthEnabled": self._applied["depthEnabled"],
            "mode": self._applied["mode"],
            "nearThreshold": self._applied["nearThreshold"],
            "farThreshold": self._applied["farThreshold"],
            "featherRadius": self._applied["featherRadius"],
            **{k: self._applied[k] for k in APPEARANCE_KEYS},
        }
        tmp = self._state_file.parent / f".{self._state_file.name}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self._state_file)

    def _recompute_validation(self, emit_signal: bool = True) -> None:
        errors: dict[str, str] = {}
        for state_key in STATE_KEY_SPECS:
            err = validate_state_value(state_key, self._staged.get(state_key))
            if err:
                errors[state_key] = err
        if errors != self._validation_errors:
            self._validation_errors = errors
            if emit_signal:
                self.validationChanged.emit()

    @property
    def gallery_folders(self) -> list[str]:
        return list(self._gallery_folders)

    @property
    def extra_files(self) -> list[str]:
        return list(self._extra_files)

    def set_gallery_sources(self, folders: list[str], extra_files: list[str]) -> None:
        self._gallery_folders = list(folders)
        self._extra_files = list(extra_files)
        if self._gallery_folders:
            self._staged["wallpaperDir"] = self._gallery_folders[0]
            self._applied["wallpaperDir"] = self._gallery_folders[0]
            self.stagedChanged.emit()
        self.save_state_file()

    def _is_dirty(self) -> bool:
        return self._staged != self._applied

    def _emit_all_changed(self) -> None:
        self._recompute_validation(emit_signal=True)
        self.stagedChanged.emit()
        self.dirtyChanged.emit()

    @pyqtProperty(bool, notify=dirtyChanged)
    def dirty(self) -> bool:
        return self._is_dirty()

    @pyqtProperty(str, notify=statusMessageChanged)
    def statusMessage(self) -> str:
        return self._status_message

    @pyqtProperty("QVariantMap", notify=validationChanged)
    def validationErrors(self) -> dict[str, str]:
        return dict(self._validation_errors)

    @pyqtProperty(bool, notify=validationChanged)
    def hasValidationErrors(self) -> bool:
        return bool(self._validation_errors)

    @pyqtProperty("QVariantMap", constant=True)
    def keySpecs(self) -> dict[str, Any]:
        return deepcopy(STATE_KEY_SPECS)

    def _set_status(self, msg: str) -> None:
        if self._status_message != msg:
            self._status_message = msg
            self.statusMessageChanged.emit()

    @pyqtProperty(str, notify=stagedChanged)
    def wallpaperDir(self) -> str:
        return str(self._staged["wallpaperDir"])

    @wallpaperDir.setter
    def wallpaperDir(self, value: str) -> None:
        self._update_field("wallpaperDir", value)

    @pyqtProperty(str, notify=stagedChanged)
    def selectedWallpaper(self) -> str:
        return str(self._staged["selectedWallpaper"])

    @selectedWallpaper.setter
    def selectedWallpaper(self, value: str) -> None:
        if not value:
            self._update_field("selectedWallpaper", "")
            return
        p = Path(value).expanduser()
        if not is_supported_image(p):
            self._set_status(f"Ignored unsupported or missing image: {p.name}")
            return
        resolved = str(p.resolve())
        self._update_field("selectedWallpaper", resolved)

    @pyqtProperty(str, notify=stagedChanged)
    def selectedWallpaperUrl(self) -> str:
        wall = self.selectedWallpaper
        return QUrl.fromLocalFile(wall).toString() if wall else ""

    @pyqtProperty(str, notify=stagedChanged)
    def selectedWallpaperName(self) -> str:
        wall = self.selectedWallpaper
        return Path(wall).name if wall else "None selected"

    @pyqtProperty(str, notify=stagedChanged)
    def fontFamily(self) -> str:
        return str(self._staged["fontFamily"])

    @fontFamily.setter
    def fontFamily(self, value: str) -> None:
        self._update_field("fontFamily", value)

    @pyqtProperty(str, notify=stagedChanged)
    def timeFormat(self) -> str:
        return str(self._staged["timeFormat"])

    @timeFormat.setter
    def timeFormat(self, value: str) -> None:
        self._update_field("timeFormat", value)

    @pyqtProperty(str, notify=stagedChanged)
    def dateFormat(self) -> str:
        return str(self._staged["dateFormat"])

    @dateFormat.setter
    def dateFormat(self, value: str) -> None:
        self._update_field("dateFormat", value)

    @pyqtProperty(bool, notify=stagedChanged)
    def clockVisible(self) -> bool:
        return bool(self._staged["clockVisible"])

    @clockVisible.setter
    def clockVisible(self, value: bool) -> None:
        self._update_field("clockVisible", bool(value))

    @pyqtProperty(float, notify=stagedChanged)
    def clockXRatio(self) -> float:
        return float(self._staged["clockXRatio"])

    @clockXRatio.setter
    def clockXRatio(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("clockXRatio", float(value))
        if ok:
            self._update_field("clockXRatio", clamped)

    @pyqtProperty(float, notify=stagedChanged)
    def clockYRatio(self) -> float:
        return float(self._staged["clockYRatio"])

    @clockYRatio.setter
    def clockYRatio(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("clockYRatio", float(value))
        if ok:
            self._update_field("clockYRatio", clamped)

    @pyqtProperty(str, notify=stagedChanged)
    def clockColor(self) -> str:
        return str(self._staged["clockColor"])

    @clockColor.setter
    def clockColor(self, value: str) -> None:
        self._update_field("clockColor", value)

    @pyqtProperty(str, notify=stagedChanged)
    def dateColor(self) -> str:
        return str(self._staged["dateColor"])

    @dateColor.setter
    def dateColor(self, value: str) -> None:
        self._update_field("dateColor", value)

    @pyqtProperty(str, notify=stagedChanged)
    def accentColor(self) -> str:
        return str(self._staged["accentColor"])

    @accentColor.setter
    def accentColor(self, value: str) -> None:
        self._update_field("accentColor", value)

    @pyqtProperty(bool, notify=stagedChanged)
    def depthEnabled(self) -> bool:
        return bool(self._staged["depthEnabled"])

    @depthEnabled.setter
    def depthEnabled(self, value: bool) -> None:
        self._update_field("depthEnabled", bool(value))

    @pyqtProperty(str, notify=stagedChanged)
    def mode(self) -> str:
        return str(self._staged["mode"])

    @mode.setter
    def mode(self, value: str) -> None:
        ok, normalized = clamp_or_normalize_state_value("mode", value)
        if ok:
            self._update_field("mode", normalized)

    @pyqtProperty(float, notify=stagedChanged)
    def nearThreshold(self) -> float:
        return float(self._staged["nearThreshold"])

    @nearThreshold.setter
    def nearThreshold(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("nearThreshold", float(value))
        if ok:
            self._update_field("nearThreshold", clamped)

    @pyqtProperty(float, notify=stagedChanged)
    def farThreshold(self) -> float:
        return float(self._staged["farThreshold"])

    @farThreshold.setter
    def farThreshold(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("farThreshold", float(value))
        if ok:
            self._update_field("farThreshold", clamped)

    @pyqtProperty(float, notify=stagedChanged)
    def featherRadius(self) -> float:
        return float(self._staged["featherRadius"])

    @featherRadius.setter
    def featherRadius(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("featherRadius", float(value))
        if ok:
            self._update_field("featherRadius", clamped)

    def _update_field(self, key: str, value: Any) -> None:
        if self._staged.get(key) == value:
            return
        self._staged[key] = value
        self._emit_all_changed()
        self._set_status("Unsaved changes")

    @pyqtSlot(str, "QVariant", result=str)
    def validateField(self, state_key: str, value: Any) -> str:
        return validate_state_value(state_key, value)

    @pyqtSlot(str, result=str)
    def fieldError(self, state_key: str) -> str:
        return self._validation_errors.get(state_key, "")

    @pyqtSlot(str, result="QVariantMap")
    def specFor(self, state_key: str) -> dict[str, Any]:
        return deepcopy(STATE_KEY_SPECS.get(state_key, {}))

    @pyqtSlot(str)
    def resetField(self, state_key: str) -> None:
        if state_key in DEFAULT_SETTINGS:
            self._update_field(state_key, deepcopy(DEFAULT_SETTINGS[state_key]))

    @pyqtSlot("QVariantList")
    def resetSection(self, state_keys: list[Any]) -> None:
        changed = False
        for key in state_keys:
            k = str(key)
            if k in DEFAULT_SETTINGS and self._staged.get(k) != DEFAULT_SETTINGS[k]:
                self._staged[k] = deepcopy(DEFAULT_SETTINGS[k])
                changed = True
        if changed:
            self._emit_all_changed()
            self._set_status("Section defaults staged")

    @pyqtSlot(result="QVariantList")
    def changedKeys(self) -> list[str]:
        return [k for k in self._staged if self._staged[k] != self._applied[k]]

    @pyqtSlot(result="QVariantMap")
    def appearancePayload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        for sddm_key, spec in get_helper_sddm_specs().items():
            state_key = str(spec["state_key"])
            val = self._staged[state_key]
            if spec.get("type") == "bool":
                val = bool(val)
            payload[sddm_key] = val
        return payload

    @pyqtSlot(result=bool)
    def needsWallpaperPublish(self) -> bool:
        return any(self._staged[k] != self._applied[k] for k in WALLPAPER_DEPTH_KEYS)

    @pyqtSlot(result=bool)
    def needsAppearanceWrite(self) -> bool:
        return any(self._staged[k] != self._applied[k] for k in APPEARANCE_KEYS)

    @pyqtSlot(result=str)
    def applySummary(self) -> str:
        parts: list[str] = []
        if self.needsWallpaperPublish():
            mode_desc = f"{self.mode} depth" if self.depthEnabled else "transparent foreground (depth disabled)"
            parts.append(f"• Publish SDDM wallpaper ({self.selectedWallpaperName}, {mode_desc}) to /var/cache/depthlock")
        if self.needsAppearanceWrite():
            parts.append("• Update /usr/share/sddm/themes/depthlock/theme.conf.user (requires Polkit auth)")
        if not parts:
            return "No pending SDDM changes."
        parts.append("\nYour Caelestia desktop wallpaper and Hyprlock config will not be modified.")
        return "\n".join(parts)

    @pyqtSlot(bool, str)
    def completeApply(self, ok: bool, message: str) -> None:
        if ok:
            self._applied = deepcopy(self._staged)
            self.save_state_file()
            self.appliedChanged.emit()
            self.dirtyChanged.emit()
        self._set_status(message)

    @pyqtSlot()
    def apply(self) -> None:
        if not self._is_dirty():
            return
        self._applied = deepcopy(self._staged)
        self.save_state_file()
        self.appliedChanged.emit()
        self.dirtyChanged.emit()
        self._set_status("Applied staged settings")

    @pyqtSlot()
    def reset(self) -> None:
        if not self._is_dirty():
            return
        self._staged = deepcopy(self._applied)
        self._emit_all_changed()
        self._set_status("Reverted staged changes")

    @pyqtSlot()
    def restoreDefaults(self) -> None:
        self._staged = deepcopy(DEFAULT_SETTINGS)
        self._emit_all_changed()
        if self._is_dirty():
            self._set_status("Defaults staged")
