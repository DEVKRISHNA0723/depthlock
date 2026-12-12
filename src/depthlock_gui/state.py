"""Staged settings model with independent SDDM wallpaper & appearance persistence."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QUrl, pyqtProperty, pyqtSignal, pyqtSlot

from depthlock_gui.gallery_model import is_supported_image

DEFAULT_WALLPAPER_DIR = str((Path.home() / "Pictures" / "Wallpapers").expanduser())

APPEARANCE_KEYS = (
    "fontFamily",
    "timeFormat",
    "dateFormat",
    "clockVisible",
    "clockXRatio",
    "clockYRatio",
    "clockColor",
    "dateColor",
    "accentColor",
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
    "fontFamily": "Google Sans",
    "timeFormat": "HH:mm",
    "dateFormat": "dddd d MMMM",
    "clockVisible": True,
    "clockXRatio": 0.500,
    "clockYRatio": 0.380,
    "clockColor": "#FFFFFF",
    "dateColor": "#E6FFFFFF",
    "accentColor": "#B7CEF1",
    "depthEnabled": True,
    "mode": "depth",
    "nearThreshold": 0.035,
    "farThreshold": 0.012,
    "featherRadius": 0.40,
}


def get_sddm_state_file(explicit: Path | None = None) -> Path:
    """Return ~/.local/state/depthlock/sddm-wallpaper.json (or test override)."""
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_file = os.environ.get("DEPTHLOCK_GUI_STATE_FILE")
    if env_file:
        return Path(env_file).expanduser().resolve()
    xdg_state = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg_state).expanduser() if xdg_state else Path.home() / ".local" / "state"
    return (base / "depthlock" / "sddm-wallpaper.json").resolve()


class StagedSettingsModel(QObject):
    """Holds applied vs. staged SDDM settings and independent state."""

    stagedChanged = pyqtSignal()
    appliedChanged = pyqtSignal()
    dirtyChanged = pyqtSignal()
    statusMessageChanged = pyqtSignal()

    def __init__(
        self,
        state_file: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._state_file = get_sddm_state_file(state_file)
        self._applied: dict[str, Any] = deepcopy(DEFAULT_SETTINGS)
        self._staged: dict[str, Any] = deepcopy(DEFAULT_SETTINGS)
        self._gallery_folders: list[str] = [DEFAULT_WALLPAPER_DIR]
        self._extra_files: list[str] = []
        self._status_message = "Ready"
        self._load_state_file()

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
                self._applied[key] = raw[key]
                self._staged[key] = raw[key]

    def save_state_file(self) -> None:
        """Atomically persist applied SDDM state & gallery sources."""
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
        self.stagedChanged.emit()
        self.dirtyChanged.emit()

    @pyqtProperty(bool, notify=dirtyChanged)
    def dirty(self) -> bool:
        return self._is_dirty()

    @pyqtProperty(str, notify=statusMessageChanged)
    def statusMessage(self) -> str:
        return self._status_message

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
        clamped = round(max(0.05, min(0.95, float(value))), 3)
        self._update_field("clockXRatio", clamped)

    @pyqtProperty(float, notify=stagedChanged)
    def clockYRatio(self) -> float:
        return float(self._staged["clockYRatio"])

    @clockYRatio.setter
    def clockYRatio(self, value: float) -> None:
        clamped = round(max(0.10, min(0.85, float(value))), 3)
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
        if value in ("depth", "isnet"):
            self._update_field("mode", value)

    @pyqtProperty(float, notify=stagedChanged)
    def nearThreshold(self) -> float:
        return float(self._staged["nearThreshold"])

    @nearThreshold.setter
    def nearThreshold(self, value: float) -> None:
        clamped = round(max(0.0, min(1.0, float(value))), 3)
        self._update_field("nearThreshold", clamped)

    @pyqtProperty(float, notify=stagedChanged)
    def farThreshold(self) -> float:
        return float(self._staged["farThreshold"])

    @farThreshold.setter
    def farThreshold(self, value: float) -> None:
        clamped = round(max(0.0, min(1.0, float(value))), 3)
        self._update_field("farThreshold", clamped)

    @pyqtProperty(float, notify=stagedChanged)
    def featherRadius(self) -> float:
        return float(self._staged["featherRadius"])

    @featherRadius.setter
    def featherRadius(self, value: float) -> None:
        clamped = round(max(0.0, min(10.0, float(value))), 2)
        self._update_field("featherRadius", clamped)

    def _update_field(self, key: str, value: Any) -> None:
        if self._staged.get(key) == value:
            return
        self._staged[key] = value
        self._emit_all_changed()
        self._set_status("Unsaved staged changes — click Apply to commit")

    @pyqtSlot(result="QVariantList")
    def changedKeys(self) -> list[str]:
        return [k for k in self._staged if self._staged[k] != self._applied[k]]

    @pyqtSlot(result="QVariantMap")
    def appearancePayload(self) -> dict[str, Any]:
        """Return whitelisted SDDM theme.conf.user keys for staged values."""
        return {
            "Font": self._staged["fontFamily"],
            "TimeFormat": self._staged["timeFormat"],
            "DateFormat": self._staged["dateFormat"],
            "ClockVisible": bool(self._staged["clockVisible"]),
            "ClockXRatio": self._staged["clockXRatio"],
            "ClockYRatio": self._staged["clockYRatio"],
            "ClockColor": self._staged["clockColor"],
            "DateColor": self._staged["dateColor"],
            "AccentColor": self._staged["accentColor"],
        }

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
        """Commit staged state to applied ONLY after Apply operations succeed."""
        if ok:
            self._applied = deepcopy(self._staged)
            self.save_state_file()
            self.appliedChanged.emit()
            self.dirtyChanged.emit()
        self._set_status(message)

    @pyqtSlot()
    def apply(self) -> None:
        """Commit staged state (used in unit tests or when no external action is needed)."""
        if not self._is_dirty():
            return
        self._applied = deepcopy(self._staged)
        self.save_state_file()
        self.appliedChanged.emit()
        self.dirtyChanged.emit()
        self._set_status("Applied staged settings")

    @pyqtSlot()
    def reset(self) -> None:
        """Discard staged edits and revert to last applied state without applying."""
        if not self._is_dirty():
            return
        self._staged = deepcopy(self._applied)
        self._emit_all_changed()
        self._set_status("Reverted staged changes")

    @pyqtSlot()
    def restoreDefaults(self) -> None:
        """Stage factory default values without applying immediately."""
        self._staged = deepcopy(DEFAULT_SETTINGS)
        self._emit_all_changed()
        if self._is_dirty():
            self._set_status("Defaults staged — click Apply to commit")
