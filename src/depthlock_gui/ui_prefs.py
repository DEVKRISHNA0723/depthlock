from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

DEFAULT_UI_PREFS: dict[str, Any] = {
    "windowWidth": 1240,
    "windowHeight": 740,
    "lastPage": 0,
    "themeMode": "system",
    "gallerySort": "name",
    "galleryRecursive": False,
    "previewPanelVisible": True,
    "maxCacheEntries": 20,
}


def get_ui_prefs_file(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_file = os.environ.get("DEPTHLOCK_GUI_UI_FILE")
    if env_file:
        return Path(env_file).expanduser().resolve()
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config).expanduser() if xdg_config else Path.home() / ".config"
    return (base / "depthlock" / "ui.json").resolve()


class UiPreferencesModel(QObject):
    prefsChanged = pyqtSignal()

    def __init__(
        self,
        prefs_file: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._prefs_file = get_ui_prefs_file(prefs_file)
        self._prefs: dict[str, Any] = deepcopy(DEFAULT_UI_PREFS)
        self._load()

    def _load(self) -> None:
        if not self._prefs_file.is_file():
            return
        try:
            raw = json.loads(self._prefs_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(raw, dict):
            return

        w = raw.get("windowWidth")
        if isinstance(w, int) and not isinstance(w, bool):
            self._prefs["windowWidth"] = max(780, min(7680, w))

        h = raw.get("windowHeight")
        if isinstance(h, int) and not isinstance(h, bool):
            self._prefs["windowHeight"] = max(520, min(4320, h))

        page = raw.get("lastPage")
        if isinstance(page, int) and not isinstance(page, bool):
            self._prefs["lastPage"] = max(0, min(20, page))

        theme = raw.get("themeMode")
        if theme in ("system", "dark", "light"):
            self._prefs["themeMode"] = theme

        sort = raw.get("gallerySort")
        if sort in ("name", "date"):
            self._prefs["gallerySort"] = sort

        rec = raw.get("galleryRecursive")
        if isinstance(rec, bool):
            self._prefs["galleryRecursive"] = rec

        prev = raw.get("previewPanelVisible")
        if isinstance(prev, bool):
            self._prefs["previewPanelVisible"] = prev

        cache_max = raw.get("maxCacheEntries")
        if isinstance(cache_max, int) and not isinstance(cache_max, bool):
            self._prefs["maxCacheEntries"] = max(1, min(500, cache_max))

    def _save(self) -> None:
        self._prefs_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._prefs_file.parent / f".{self._prefs_file.name}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(self._prefs, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self._prefs_file)

    def _set(self, key: str, value: Any) -> None:
        if self._prefs.get(key) == value:
            return
        self._prefs[key] = value
        self._save()
        self.prefsChanged.emit()

    @pyqtProperty(int, notify=prefsChanged)
    def windowWidth(self) -> int:
        return int(self._prefs["windowWidth"])

    @windowWidth.setter
    def windowWidth(self, value: int) -> None:
        self._set("windowWidth", max(780, min(7680, int(value))))

    @pyqtProperty(int, notify=prefsChanged)
    def windowHeight(self) -> int:
        return int(self._prefs["windowHeight"])

    @windowHeight.setter
    def windowHeight(self, value: int) -> None:
        self._set("windowHeight", max(520, min(4320, int(value))))

    @pyqtProperty(int, notify=prefsChanged)
    def lastPage(self) -> int:
        return int(self._prefs["lastPage"])

    @lastPage.setter
    def lastPage(self, value: int) -> None:
        self._set("lastPage", max(0, min(20, int(value))))

    @pyqtProperty(str, notify=prefsChanged)
    def themeMode(self) -> str:
        return str(self._prefs["themeMode"])

    @themeMode.setter
    def themeMode(self, value: str) -> None:
        if value in ("system", "dark", "light"):
            self._set("themeMode", value)

    @pyqtProperty(str, notify=prefsChanged)
    def gallerySort(self) -> str:
        return str(self._prefs["gallerySort"])

    @gallerySort.setter
    def gallerySort(self, value: str) -> None:
        if value in ("name", "date"):
            self._set("gallerySort", value)

    @pyqtProperty(bool, notify=prefsChanged)
    def galleryRecursive(self) -> bool:
        return bool(self._prefs["galleryRecursive"])

    @galleryRecursive.setter
    def galleryRecursive(self, value: bool) -> None:
        self._set("galleryRecursive", bool(value))

    @pyqtProperty(bool, notify=prefsChanged)
    def previewPanelVisible(self) -> bool:
        return bool(self._prefs["previewPanelVisible"])

    @previewPanelVisible.setter
    def previewPanelVisible(self, value: bool) -> None:
        self._set("previewPanelVisible", bool(value))

    @pyqtProperty(int, notify=prefsChanged)
    def maxCacheEntries(self) -> int:
        return int(self._prefs["maxCacheEntries"])

    @maxCacheEntries.setter
    def maxCacheEntries(self, value: int) -> None:
        self._set("maxCacheEntries", max(1, min(500, int(value))))

    @pyqtSlot()
    def resetAll(self) -> None:
        self._prefs = deepcopy(DEFAULT_UI_PREFS)
        self._save()
        self.prefsChanged.emit()
