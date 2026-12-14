from __future__ import annotations

import json
import math
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QUrl, QVariant, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from depthlock.publisher import DEFAULT_SHARED_CACHE_DIR, _sha256_file
from depthlock_gui.dock_tint import NEUTRAL_DOCK_PALETTE, resolve_dock_palette
from depthlock_gui.gallery_model import is_supported_image
from depthlock_gui.key_specs import (
    KEY_SPECS,
    STATE_KEY_SPECS,
    build_default_settings,
    clamp_or_normalize_state_value,
    get_helper_sddm_specs,
    is_omit_when_default,
    parse_ini_value,
    validate_state_value,
)

DEFAULT_WALLPAPER_DIR = str((Path.home() / "Pictures" / "Wallpapers").expanduser())
DEFAULT_SDDM_THEME_DIR = Path("/usr/share/sddm/themes/depthlock")
DRIFT_MESSAGE = "The published SDDM wallpaper does not match the selected one. Press Apply to republish."

APPEARANCE_KEYS = tuple(
    str(spec["state_key"])
    for spec in get_helper_sddm_specs().values()
)

RESOLVED_DOCK_COLOR_STATE_KEYS = (
    "dockBgColor",
    "dockTextColor",
    "dockMutedTextColor",
    "dockBorderColor",
    "dockFieldBgColor",
    "dockAccentColor",
)

RESOLVED_DOCK_COLOR_SDDM_KEYS = frozenset(
    {
        "DockBgColor",
        "DockTextColor",
        "DockMutedTextColor",
        "DockBorderColor",
        "DockFieldBgColor",
        "DockAccentColor",
    }
)

DOCK_TINT_TRIGGER_KEYS = frozenset(
    {
        "dockTintMode",
        "dockCustomColor",
        "dockOpacity",
        "selectedWallpaper",
        "outputWidth",
        "outputHeight",
        "accentColor",
    }
)

KNOWN_TIME_PRESETS: dict[str, tuple[str, bool, bool]] = {
    "HH:mm": ("hm", False, True),
    "H:mm": ("hm", False, False),
    "hh:mm AP": ("hm", True, True),
    "h:mm AP": ("hm", True, False),
    "HH:mm:ss": ("hms", False, True),
    "H:mm:ss": ("hms", False, False),
    "hh:mm:ss AP": ("hms", True, True),
    "h:mm:ss AP": ("hms", True, False),
    "hh:mm": ("hm_compact", True, True),
    "h:mm": ("hm_compact", True, False),
}

TIME_PRESET_BY_GROUP: dict[tuple[str, bool, bool], str] = {
    ("hm", False, True): "HH:mm",
    ("hm", False, False): "H:mm",
    ("hm", True, True): "hh:mm AP",
    ("hm", True, False): "h:mm AP",
    ("hms", False, True): "HH:mm:ss",
    ("hms", False, False): "H:mm:ss",
    ("hms", True, True): "hh:mm:ss AP",
    ("hms", True, False): "h:mm:ss AP",
    ("hm_compact", False, True): "HH:mm",
    ("hm_compact", False, False): "H:mm",
    ("hm_compact", True, True): "hh:mm",
    ("hm_compact", True, False): "h:mm",
}

WALLPAPER_DEPTH_KEYS = (
    "selectedWallpaper",
    "depthEnabled",
    "mode",
    "nearThreshold",
    "farThreshold",
    "featherRadius",
    "outputWidth",
    "outputHeight",
)

STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "Minimal": {
        "clockScale": 0.85,
        "clockOpacity": 0.90,
        "clockFontWeight": "light",
        "dateVisible": True,
        "dockOpacity": 0.65,
        "dockRadius": 12,
        "dockBottomMargin": 32,
        "showPowerButtons": False,
        "showPasswordToggle": False,
    },
    "Bold": {
        "clockScale": 1.20,
        "clockOpacity": 1.00,
        "clockFontWeight": "bold",
        "dateVisible": True,
        "dockOpacity": 0.96,
        "dockRadius": 16,
        "dockBottomMargin": 44,
        "showPowerButtons": True,
        "showPasswordToggle": True,
    },
    "Soft": {
        "clockScale": 1.00,
        "clockOpacity": 0.92,
        "clockFontWeight": "medium",
        "dateVisible": True,
        "dockOpacity": 0.72,
        "dockRadius": 24,
        "dockBottomMargin": 48,
        "showPowerButtons": True,
        "showPasswordToggle": True,
    },
}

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


def get_shared_cache_dir(explicit: Path | None = None) -> Path | None:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_GUI_SHARED_CACHE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_SHARED_CACHE_DIR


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


def load_sddm_theme_overrides(theme_dir: Path) -> tuple[dict[str, Any], set[str]]:
    if not theme_dir.is_dir():
        return {}, set()
    merged_ini: dict[str, str] = {}
    merged_ini.update(_read_ini_general(theme_dir / "theme.conf"))
    user_ini = _read_ini_general(theme_dir / "theme.conf.user")
    merged_ini.update(user_ini)
    parsed: dict[str, Any] = {}
    helper_specs = get_helper_sddm_specs()
    for sddm_key, spec in helper_specs.items():
        if sddm_key not in merged_ini:
            continue
        ok, val = parse_ini_value(sddm_key, merged_ini[sddm_key])
        if ok:
            parsed[str(spec["state_key"])] = val
    if "DateVisible" in user_ini and "DatePosition" not in user_ini:
        if parsed.get("dateVisible") is False:
            parsed["datePosition"] = "hidden"
    elif "DatePosition" in user_ini:
        parsed["dateVisible"] = parsed.get("datePosition", "above") != "hidden"
    if (
        "TimeFormat" in user_ini
        and "ClockUse12Hour" not in user_ini
        and "ClockLeadingZero" not in user_ini
    ):
        fmt = parsed.get("timeFormat")
        if isinstance(fmt, str) and fmt in KNOWN_TIME_PRESETS:
            _, use12, leading = KNOWN_TIME_PRESETS[fmt]
            parsed["clockUse12Hour"] = use12
            parsed["clockLeadingZero"] = leading
    return parsed, set(user_ini.keys())


class StagedSettingsModel(QObject):
    stagedChanged = pyqtSignal()
    appliedChanged = pyqtSignal()
    dirtyChanged = pyqtSignal()
    statusMessageChanged = pyqtSignal()
    validationChanged = pyqtSignal()
    needsRepublishChanged = pyqtSignal()

    def __init__(
        self,
        state_file: Path | None = None,
        sddm_theme_dir: Path | None = None,
        shared_cache_dir: Path | None = None,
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

        if shared_cache_dir is not None or os.environ.get("DEPTHLOCK_GUI_SHARED_CACHE_DIR"):
            self._shared_cache_dir = get_shared_cache_dir(shared_cache_dir)
        elif state_file is None and not os.environ.get("DEPTHLOCK_GUI_STATE_FILE"):
            self._shared_cache_dir = get_shared_cache_dir(None)
        else:
            self._shared_cache_dir = None

        self._applied: dict[str, Any] = deepcopy(DEFAULT_SETTINGS)
        self._staged: dict[str, Any] = deepcopy(DEFAULT_SETTINGS)
        self._gallery_folders: list[str] = [DEFAULT_WALLPAPER_DIR]
        self._extra_files: list[str] = []
        self._status_message = "Ready"
        self._validation_errors: dict[str, str] = {}
        self._needs_republish = False
        self._drift_message = ""
        self._perf_monitor: Any = None
        self._sddm_user_keys: set[str] = set()
        self._dock_tint_was_adjusted: bool = False
        self._key_specs_variant = QVariant(STATE_KEY_SPECS)
        self._load_state_file()
        self._reconcile_sddm_theme()
        if self._staged.get("dockTintMode", "neutral") == "neutral":
            for dk, dv in NEUTRAL_DOCK_PALETTE.items():
                self._applied[dk] = dv
                self._staged[dk] = dv
        self._reconcile_shared_cache()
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
            "outputWidth",
            "outputHeight",
            *APPEARANCE_KEYS,
        ):
            if key in raw:
                ok, norm = clamp_or_normalize_state_value(key, raw[key])
                if ok and validate_state_value(key, norm) == "":
                    self._applied[key] = norm
                    self._staged[key] = norm

        if "dateVisible" in raw and "datePosition" not in raw:
            if self._applied.get("dateVisible") is False:
                self._applied["datePosition"] = "hidden"
                self._staged["datePosition"] = "hidden"
        elif "datePosition" in raw:
            vis = self._applied.get("datePosition", "above") != "hidden"
            self._applied["dateVisible"] = vis
            self._staged["dateVisible"] = vis

        if "timeFormat" in raw and "clockUse12Hour" not in raw and "clockLeadingZero" not in raw:
            fmt = self._applied.get("timeFormat")
            if isinstance(fmt, str) and fmt in KNOWN_TIME_PRESETS:
                _, use12, leading = KNOWN_TIME_PRESETS[fmt]
                self._applied["clockUse12Hour"] = use12
                self._staged["clockUse12Hour"] = use12
                self._applied["clockLeadingZero"] = leading
                self._staged["clockLeadingZero"] = leading

    def _reconcile_sddm_theme(self) -> None:
        if self._sddm_theme_dir is None:
            return
        reconciled, user_keys = load_sddm_theme_overrides(self._sddm_theme_dir)
        self._sddm_user_keys = user_keys
        for state_key, value in reconciled.items():
            self._applied[state_key] = value
            self._staged[state_key] = value

    def _reconcile_shared_cache(self) -> None:
        if self._shared_cache_dir is None:
            return
        applied_wall = str(self._applied.get("selectedWallpaper", "") or "")
        if not applied_wall:
            return
        current = self._shared_cache_dir / "current"
        bg = current / "bg.jpg"
        fg = current / "fg.png"
        meta_file = current / "meta.json"
        drifted = False
        try:
            if not (current.exists() or current.is_symlink()):
                drifted = True
            elif not (bg.is_file() and fg.is_file() and bg.stat().st_size > 0 and fg.stat().st_size > 0):
                drifted = True
            elif not meta_file.is_file():
                drifted = True
            else:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                if not isinstance(meta, dict):
                    drifted = True
                else:
                    if "bg_sha256" in meta and str(meta["bg_sha256"]) != _sha256_file(bg):
                        drifted = True
                    if "fg_sha256" in meta and str(meta["fg_sha256"]) != _sha256_file(fg):
                        drifted = True
                    src = meta.get("source")
                    if not isinstance(src, str) or not src.strip():
                        drifted = True
                    else:
                        resolved_src = str(Path(src).expanduser().resolve())
                        resolved_applied = str(Path(applied_wall).expanduser().resolve())
                        if resolved_src != resolved_applied:
                            drifted = True
        except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError):
            drifted = True

        self._needs_republish = drifted
        self._drift_message = DRIFT_MESSAGE if drifted else ""
        if drifted:
            self._status_message = DRIFT_MESSAGE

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
            "outputWidth": self._applied["outputWidth"],
            "outputHeight": self._applied["outputHeight"],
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
        return (self._staged != self._applied) or self._needs_republish

    def _emit_all_changed(self) -> None:
        self._recompute_validation(emit_signal=True)
        self.stagedChanged.emit()
        self.dirtyChanged.emit()

    @pyqtProperty(bool, notify=dirtyChanged)
    def dirty(self) -> bool:
        return self._is_dirty()

    @pyqtProperty(bool, notify=needsRepublishChanged)
    def needsRepublish(self) -> bool:
        return self._needs_republish

    @pyqtProperty(str, notify=needsRepublishChanged)
    def driftMessage(self) -> str:
        return self._drift_message

    @pyqtProperty(str, notify=statusMessageChanged)
    def statusMessage(self) -> str:
        return self._status_message

    @pyqtProperty("QVariantMap", notify=validationChanged)
    def validationErrors(self) -> dict[str, str]:
        return dict(self._validation_errors)

    @pyqtProperty(bool, notify=validationChanged)
    def hasValidationErrors(self) -> bool:
        return bool(self._validation_errors)

    @pyqtProperty("QVariant", constant=True)
    def keySpecs(self) -> QVariant:
        return self._key_specs_variant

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
        if self._staged.get("timeFormat") == value:
            return
        self._staged["timeFormat"] = value
        if value in KNOWN_TIME_PRESETS:
            _, use12, leading = KNOWN_TIME_PRESETS[value]
            self._staged["clockUse12Hour"] = use12
            self._staged["clockLeadingZero"] = leading
        if self._perf_monitor is not None:
            self._perf_monitor.record_state_write()
        self._emit_all_changed()
        self._set_status("Unsaved changes")

    @pyqtProperty(bool, notify=stagedChanged)
    def isCustomTimeFormat(self) -> bool:
        return str(self._staged["timeFormat"]) not in KNOWN_TIME_PRESETS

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

    @pyqtProperty(float, notify=stagedChanged)
    def clockScale(self) -> float:
        return float(self._staged["clockScale"])

    @clockScale.setter
    def clockScale(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("clockScale", float(value))
        if ok:
            self._update_field("clockScale", clamped)

    @pyqtProperty(float, notify=stagedChanged)
    def clockOpacity(self) -> float:
        return float(self._staged["clockOpacity"])

    @clockOpacity.setter
    def clockOpacity(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("clockOpacity", float(value))
        if ok:
            self._update_field("clockOpacity", clamped)

    @pyqtProperty(str, notify=stagedChanged)
    def clockFontWeight(self) -> str:
        return str(self._staged["clockFontWeight"])

    @clockFontWeight.setter
    def clockFontWeight(self, value: str) -> None:
        ok, norm = clamp_or_normalize_state_value("clockFontWeight", value)
        if ok:
            self._update_field("clockFontWeight", norm)

    @pyqtProperty(bool, notify=stagedChanged)
    def dateVisible(self) -> bool:
        return bool(self._staged["dateVisible"])

    @dateVisible.setter
    def dateVisible(self, value: bool) -> None:
        bval = bool(value)
        next_pos = "hidden" if not bval else (
            "above" if self._staged.get("datePosition") == "hidden" else str(self._staged.get("datePosition", "above"))
        )
        if self._staged.get("dateVisible") == bval and self._staged.get("datePosition") == next_pos:
            return
        self._staged["dateVisible"] = bval
        self._staged["datePosition"] = next_pos
        if self._perf_monitor is not None:
            self._perf_monitor.record_state_write()
        self._emit_all_changed()
        self._set_status("Unsaved changes")

    @pyqtProperty(str, notify=stagedChanged)
    def clockLayout(self) -> str:
        return str(self._staged["clockLayout"])

    @clockLayout.setter
    def clockLayout(self, value: str) -> None:
        ok, norm = clamp_or_normalize_state_value("clockLayout", value)
        if ok:
            self._update_field("clockLayout", norm)

    @pyqtProperty(str, notify=stagedChanged)
    def clockAlignment(self) -> str:
        return str(self._staged["clockAlignment"])

    @clockAlignment.setter
    def clockAlignment(self, value: str) -> None:
        ok, norm = clamp_or_normalize_state_value("clockAlignment", value)
        if ok:
            self._update_field("clockAlignment", norm)

    @pyqtProperty(float, notify=stagedChanged)
    def clockLineSpacing(self) -> float:
        return float(self._staged["clockLineSpacing"])

    @clockLineSpacing.setter
    def clockLineSpacing(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("clockLineSpacing", float(value))
        if ok:
            self._update_field("clockLineSpacing", clamped)

    @pyqtProperty(str, notify=stagedChanged)
    def datePosition(self) -> str:
        return str(self._staged["datePosition"])

    @datePosition.setter
    def datePosition(self, value: str) -> None:
        ok, norm = clamp_or_normalize_state_value("datePosition", value)
        if not ok:
            return
        vis = norm != "hidden"
        if self._staged.get("datePosition") == norm and self._staged.get("dateVisible") == vis:
            return
        self._staged["datePosition"] = norm
        self._staged["dateVisible"] = vis
        if self._perf_monitor is not None:
            self._perf_monitor.record_state_write()
        self._emit_all_changed()
        self._set_status("Unsaved changes")

    @pyqtProperty(bool, notify=stagedChanged)
    def clockUse12Hour(self) -> bool:
        return bool(self._staged["clockUse12Hour"])

    @clockUse12Hour.setter
    def clockUse12Hour(self, value: bool) -> None:
        bval = bool(value)
        cur_fmt = str(self._staged.get("timeFormat", ""))
        next_fmt = cur_fmt
        if cur_fmt in KNOWN_TIME_PRESETS:
            group, _, _ = KNOWN_TIME_PRESETS[cur_fmt]
            next_fmt = TIME_PRESET_BY_GROUP[(group, bval, bool(self._staged.get("clockLeadingZero", True)))]
        if self._staged.get("clockUse12Hour") == bval and cur_fmt == next_fmt:
            return
        self._staged["clockUse12Hour"] = bval
        self._staged["timeFormat"] = next_fmt
        if self._perf_monitor is not None:
            self._perf_monitor.record_state_write()
        self._emit_all_changed()
        self._set_status("Unsaved changes")

    @pyqtProperty(bool, notify=stagedChanged)
    def clockLeadingZero(self) -> bool:
        return bool(self._staged["clockLeadingZero"])

    @clockLeadingZero.setter
    def clockLeadingZero(self, value: bool) -> None:
        bval = bool(value)
        cur_fmt = str(self._staged.get("timeFormat", ""))
        next_fmt = cur_fmt
        if cur_fmt in KNOWN_TIME_PRESETS:
            group, _, _ = KNOWN_TIME_PRESETS[cur_fmt]
            next_fmt = TIME_PRESET_BY_GROUP[(group, bool(self._staged.get("clockUse12Hour", False)), bval)]
        if self._staged.get("clockLeadingZero") == bval and cur_fmt == next_fmt:
            return
        self._staged["clockLeadingZero"] = bval
        self._staged["timeFormat"] = next_fmt
        if self._perf_monitor is not None:
            self._perf_monitor.record_state_write()
        self._emit_all_changed()
        self._set_status("Unsaved changes")

    @pyqtProperty(float, notify=stagedChanged)
    def dockOpacity(self) -> float:
        return float(self._staged["dockOpacity"])

    @dockOpacity.setter
    def dockOpacity(self, value: float) -> None:
        ok, clamped = clamp_or_normalize_state_value("dockOpacity", float(value))
        if ok:
            self._update_field("dockOpacity", clamped)

    @pyqtProperty(int, notify=stagedChanged)
    def dockRadius(self) -> int:
        return int(self._staged["dockRadius"])

    @dockRadius.setter
    def dockRadius(self, value: int) -> None:
        ok, clamped = clamp_or_normalize_state_value("dockRadius", int(value))
        if ok:
            self._update_field("dockRadius", clamped)

    @pyqtProperty(int, notify=stagedChanged)
    def dockBottomMargin(self) -> int:
        return int(self._staged["dockBottomMargin"])

    @dockBottomMargin.setter
    def dockBottomMargin(self, value: int) -> None:
        ok, clamped = clamp_or_normalize_state_value("dockBottomMargin", int(value))
        if ok:
            self._update_field("dockBottomMargin", clamped)

    @pyqtProperty(bool, notify=stagedChanged)
    def showUserSelector(self) -> bool:
        return bool(self._staged["showUserSelector"])

    @showUserSelector.setter
    def showUserSelector(self, value: bool) -> None:
        self._update_field("showUserSelector", bool(value))

    @pyqtProperty(bool, notify=stagedChanged)
    def showSessionSelector(self) -> bool:
        return bool(self._staged["showSessionSelector"])

    @showSessionSelector.setter
    def showSessionSelector(self, value: bool) -> None:
        self._update_field("showSessionSelector", bool(value))

    @pyqtProperty(bool, notify=stagedChanged)
    def showPowerButtons(self) -> bool:
        return bool(self._staged["showPowerButtons"])

    @showPowerButtons.setter
    def showPowerButtons(self, value: bool) -> None:
        self._update_field("showPowerButtons", bool(value))

    @pyqtProperty(bool, notify=stagedChanged)
    def showPasswordToggle(self) -> bool:
        return bool(self._staged["showPasswordToggle"])

    @showPasswordToggle.setter
    def showPasswordToggle(self, value: bool) -> None:
        self._update_field("showPasswordToggle", bool(value))

    @pyqtProperty(str, notify=stagedChanged)
    def dockTintMode(self) -> str:
        return str(self._staged["dockTintMode"])

    @dockTintMode.setter
    def dockTintMode(self, value: str) -> None:
        ok, norm = clamp_or_normalize_state_value("dockTintMode", value)
        if ok:
            self._update_field("dockTintMode", norm)

    @pyqtProperty(str, notify=stagedChanged)
    def dockCustomColor(self) -> str:
        return str(self._staged["dockCustomColor"])

    @dockCustomColor.setter
    def dockCustomColor(self, value: str) -> None:
        self._update_field("dockCustomColor", value)

    @pyqtProperty(str, notify=stagedChanged)
    def dockBgColor(self) -> str:
        return str(self._staged["dockBgColor"])

    @pyqtProperty(str, notify=stagedChanged)
    def dockTextColor(self) -> str:
        return str(self._staged["dockTextColor"])

    @pyqtProperty(str, notify=stagedChanged)
    def dockMutedTextColor(self) -> str:
        return str(self._staged["dockMutedTextColor"])

    @pyqtProperty(str, notify=stagedChanged)
    def dockBorderColor(self) -> str:
        return str(self._staged["dockBorderColor"])

    @pyqtProperty(str, notify=stagedChanged)
    def dockFieldBgColor(self) -> str:
        return str(self._staged["dockFieldBgColor"])

    @pyqtProperty(str, notify=stagedChanged)
    def dockAccentColor(self) -> str:
        return str(self._staged["dockAccentColor"])

    @pyqtProperty(bool, notify=stagedChanged)
    def dockTintWasAdjusted(self) -> bool:
        return self._dock_tint_was_adjusted

    @pyqtProperty(int, notify=stagedChanged)
    def outputWidth(self) -> int:
        return int(self._staged["outputWidth"])

    @outputWidth.setter
    def outputWidth(self, value: int) -> None:
        ok, clamped = clamp_or_normalize_state_value("outputWidth", int(value))
        if ok:
            self._update_field("outputWidth", clamped)

    @pyqtProperty(int, notify=stagedChanged)
    def outputHeight(self) -> int:
        return int(self._staged["outputHeight"])

    @outputHeight.setter
    def outputHeight(self, value: int) -> None:
        ok, clamped = clamp_or_normalize_state_value("outputHeight", int(value))
        if ok:
            self._update_field("outputHeight", clamped)

    @pyqtProperty(int, constant=True)
    def detectedScreenWidth(self) -> int:
        app = QGuiApplication.instance()
        if app is not None and app.primaryScreen() is not None:
            w = app.primaryScreen().size().width()
            if w >= 640:
                return min(7680, w)
        return 1920

    @pyqtProperty(int, constant=True)
    def detectedScreenHeight(self) -> int:
        app = QGuiApplication.instance()
        if app is not None and app.primaryScreen() is not None:
            h = app.primaryScreen().size().height()
            if h >= 480:
                return min(4320, h)
        return 1080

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

    def set_perf_monitor(self, monitor: Any) -> None:
        self._perf_monitor = monitor

    def _recompute_dock_palette(self) -> None:
        palette = resolve_dock_palette(
            mode=str(self._staged.get("dockTintMode", "neutral")),
            wallpaper_path=str(self._staged.get("selectedWallpaper", "")),
            custom_color=str(self._staged.get("dockCustomColor", "#1E293B")),
            dock_opacity=float(self._staged.get("dockOpacity", 0.85)),
            output_width=int(self._staged.get("outputWidth", 1920)),
            output_height=int(self._staged.get("outputHeight", 1080)),
            accent_color=str(self._staged.get("accentColor", "#B7CEF1")),
        )
        for key in RESOLVED_DOCK_COLOR_STATE_KEYS:
            self._staged[key] = str(palette[key])
        self._dock_tint_was_adjusted = bool(palette.get("adjusted", False))

    def _update_field(self, key: str, value: Any) -> None:
        if self._staged.get(key) == value:
            return
        self._staged[key] = value
        if key in DOCK_TINT_TRIGGER_KEYS:
            self._recompute_dock_palette()
        if self._perf_monitor is not None:
            self._perf_monitor.record_state_write()
        self._emit_all_changed()
        self._set_status("Unsaved changes")

    @pyqtSlot(float, float)
    def setClockPosition(self, x_ratio: float, y_ratio: float) -> None:
        ok_x, clamped_x = clamp_or_normalize_state_value("clockXRatio", float(x_ratio))
        ok_y, clamped_y = clamp_or_normalize_state_value("clockYRatio", float(y_ratio))
        if not ok_x or not ok_y:
            return
        changed = False
        if self._staged.get("clockXRatio") != clamped_x:
            self._staged["clockXRatio"] = clamped_x
            changed = True
        if self._staged.get("clockYRatio") != clamped_y:
            self._staged["clockYRatio"] = clamped_y
            changed = True
        if not changed:
            return
        if self._perf_monitor is not None:
            self._perf_monitor.record_state_write()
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
        if state_key not in DEFAULT_SETTINGS:
            return
        if state_key == "datePosition":
            self.datePosition = str(DEFAULT_SETTINGS["datePosition"])
            return
        if state_key == "dateVisible":
            self.dateVisible = bool(DEFAULT_SETTINGS["dateVisible"])
            return
        if state_key == "timeFormat":
            self.timeFormat = str(DEFAULT_SETTINGS["timeFormat"])
            return
        if state_key == "clockUse12Hour":
            self.clockUse12Hour = bool(DEFAULT_SETTINGS["clockUse12Hour"])
            return
        if state_key == "clockLeadingZero":
            self.clockLeadingZero = bool(DEFAULT_SETTINGS["clockLeadingZero"])
            return
        self._update_field(state_key, deepcopy(DEFAULT_SETTINGS[state_key]))

    @pyqtSlot("QVariantList")
    def resetSection(self, state_keys: list[Any]) -> None:
        changed = False
        for key in state_keys:
            k = str(key)
            if k in DEFAULT_SETTINGS and self._staged.get(k) != DEFAULT_SETTINGS[k]:
                self._staged[k] = deepcopy(DEFAULT_SETTINGS[k])
                changed = True
            if k == "datePosition" and self._staged.get("dateVisible") != DEFAULT_SETTINGS["dateVisible"]:
                self._staged["dateVisible"] = deepcopy(DEFAULT_SETTINGS["dateVisible"])
                changed = True
            if k == "dateVisible" and self._staged.get("datePosition") == "hidden":
                self._staged["datePosition"] = "above"
                changed = True
            if k == "timeFormat":
                for synced_key in ("clockUse12Hour", "clockLeadingZero"):
                    if self._staged.get(synced_key) != DEFAULT_SETTINGS[synced_key]:
                        self._staged[synced_key] = deepcopy(DEFAULT_SETTINGS[synced_key])
                        changed = True
        if changed:
            if any(str(k) in DOCK_TINT_TRIGGER_KEYS for k in state_keys):
                self._recompute_dock_palette()
            self._emit_all_changed()
            self._set_status("Section defaults staged")

    @pyqtSlot(str)
    def applyStylePreset(self, preset_name: str) -> None:
        preset = STYLE_PRESETS.get(preset_name)
        if not preset:
            return
        changed = False
        for k, v in preset.items():
            if self._staged.get(k) != v:
                self._staged[k] = v
                changed = True
        if preset.get("dateVisible") is True and self._staged.get("datePosition") == "hidden":
            self._staged["datePosition"] = "above"
            changed = True
        if changed:
            if any(k in DOCK_TINT_TRIGGER_KEYS for k in preset):
                self._recompute_dock_palette()
            self._emit_all_changed()
            self._set_status(f"Applied {preset_name} preset")

    @pyqtSlot()
    def applyAutoDetectedResolution(self) -> None:
        w = self.detectedScreenWidth
        h = self.detectedScreenHeight
        changed = False
        if self._staged.get("outputWidth") != w:
            self._staged["outputWidth"] = w
            changed = True
        if self._staged.get("outputHeight") != h:
            self._staged["outputHeight"] = h
            changed = True
        if changed:
            self._recompute_dock_palette()
            self._emit_all_changed()
            self._set_status("Unsaved changes")

    @pyqtSlot(result="QVariantList")
    def changedKeys(self) -> list[str]:
        return [k for k in self._staged if self._staged[k] != self._applied[k]]

    @pyqtSlot(result="QVariantMap")
    def appearancePayload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        is_neutral = self._staged.get("dockTintMode", "neutral") == "neutral"
        has_stale_resolved = any(k in self._sddm_user_keys for k in RESOLVED_DOCK_COLOR_SDDM_KEYS)
        for sddm_key, spec in get_helper_sddm_specs().items():
            if is_neutral and sddm_key in RESOLVED_DOCK_COLOR_SDDM_KEYS:
                continue
            state_key = str(spec["state_key"])
            val = self._staged[state_key]
            if spec.get("type") == "bool":
                val = bool(val)
            if sddm_key == "DockTintMode" and is_neutral:
                if "DockTintMode" not in self._sddm_user_keys and not has_stale_resolved:
                    continue
                payload[sddm_key] = val
                continue
            if is_omit_when_default(sddm_key):
                default_val = spec.get("default")
                if spec.get("type") == "float" and isinstance(val, (int, float)) and isinstance(default_val, (int, float)):
                    is_default = math.isclose(float(val), float(default_val), abs_tol=1e-6)
                else:
                    is_default = val == default_val
                if is_default and sddm_key not in self._sddm_user_keys:
                    continue
            payload[sddm_key] = val
        return payload

    @pyqtSlot(result=bool)
    def needsWallpaperPublish(self) -> bool:
        return self._needs_republish or any(
            self._staged[k] != self._applied[k] for k in WALLPAPER_DEPTH_KEYS
        )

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
        parts.append("\nApplies to the SDDM login screen only.")
        return "\n".join(parts)

    @pyqtSlot(bool, str)
    def completeApply(self, ok: bool, message: str) -> None:
        if ok:
            was_republish = self._needs_republish
            self._needs_republish = False
            self._drift_message = ""
            written_keys = set(self.appearancePayload().keys())
            self._sddm_user_keys |= written_keys
            if self._staged.get("dockTintMode", "neutral") == "neutral":
                self._sddm_user_keys -= RESOLVED_DOCK_COLOR_SDDM_KEYS
            self._applied = deepcopy(self._staged)
            self.save_state_file()
            if was_republish:
                self.needsRepublishChanged.emit()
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
        self._dock_tint_was_adjusted = False
        self._emit_all_changed()
        self._set_status(self._drift_message if self._needs_republish else "Reverted staged changes")

    @pyqtSlot()
    def restoreDefaults(self) -> None:
        self._staged = deepcopy(DEFAULT_SETTINGS)
        self._dock_tint_was_adjusted = False
        self._emit_all_changed()
        if self._is_dirty():
            self._set_status("Defaults staged")
