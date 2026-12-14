from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from depthlock_gui.state import StagedSettingsModel

TIME_PRESET_MAP: dict[str, tuple[str, str]] = {
    "HH:mm": ("24h", "$TIME"),
    "H:mm": ("24h_nozero", 'cmd[update:5000] date +"%-H:%M"'),
    "HH:mm:ss": ("24h_sec", 'cmd[update:1000] date +"%H:%M:%S"'),
    "H:mm:ss": ("24h_sec_nozero", 'cmd[update:1000] date +"%-H:%M:%S"'),
    "hh:mm AP": ("12h", 'cmd[update:5000] date +"%I:%M %p"'),
    "h:mm AP": ("12h_nozero", 'cmd[update:5000] date +"%-I:%M %p"'),
    "hh:mm:ss AP": ("12h_sec", 'cmd[update:1000] date +"%I:%M:%S %p"'),
    "h:mm:ss AP": ("12h_sec_nozero", 'cmd[update:1000] date +"%-I:%M:%S %p"'),
    "hh:mm": ("12h_compact", 'cmd[update:5000] date +"%I:%M"'),
    "h:mm": ("12h_compact_nozero", 'cmd[update:5000] date +"%-I:%M"'),
}

HYPR_TIME_PRESETS: dict[str, str] = {
    "24h": "$TIME",
    "24h_nozero": 'cmd[update:5000] date +"%-H:%M"',
    "24h_sec": 'cmd[update:1000] date +"%H:%M:%S"',
    "24h_sec_nozero": 'cmd[update:1000] date +"%-H:%M:%S"',
    "12h": 'cmd[update:5000] date +"%I:%M %p"',
    "12h_nozero": 'cmd[update:5000] date +"%-I:%M %p"',
    "12h_sec": 'cmd[update:1000] date +"%I:%M:%S %p"',
    "12h_sec_nozero": 'cmd[update:1000] date +"%-I:%M:%S %p"',
    "12h_compact": 'cmd[update:5000] date +"%I:%M"',
    "12h_compact_nozero": 'cmd[update:5000] date +"%-I:%M"',
}

DATE_PRESET_MAP: dict[str, tuple[str, str]] = {
    "dddd, MMMM d": ("full", "%A, %B %-d"),
    "dddd d MMMM": ("day_first", "%A %-d %B"),
    "ddd MMM d": ("short", "%a %b %-d"),
    "yyyy-MM-dd": ("iso", "%Y-%m-%d"),
}

HYPR_DATE_PRESETS: dict[str, str] = {
    "full": "%A, %B %-d",
    "day_first": "%A %-d %B",
    "short": "%a %b %-d",
    "iso": "%Y-%m-%d",
}

DEFAULT_HYPRLOCK_SETTINGS: dict[str, Any] = {
    "syncWithSddm": False,
    "clockVisible": True,
    "dateVisible": True,
    "fontFamily": "Google Sans",
    "timePreset": "24h",
    "datePreset": "full",
    "clockSize": 155,
    "dateSize": 20,
    "clockOffsetX": 0,
    "clockOffsetY": 95,
    "dateOffsetY": 215,
    "clockColor": "#F2FFFFFF",
    "dateColor": "#E6F5F5FA",
    "accentColor": "#B7CEF1",
    "inputWidth": 250,
    "inputHeight": 50,
    "inputOffsetY": -220,
    "fgSize": 1080,
    "hideCursor": False,
    "blurPasses": 0,
    "watcherBackend": "auto",
    "watcherWallpaperFile": "",
    "watcherMode": "depth",
    "watcherNear": 0.035,
    "watcherFar": 0.012,
    "watcherFeather": 0.4,
    "watcherWidth": 1920,
    "watcherHeight": 1080,
    "publishShared": False,
}

INCLUDE_LINE = "source = ~/.config/hypr/depthlock.conf"


def _xdg_config_home() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return Path(xdg).expanduser() if xdg else Path.home() / ".config"


def get_hyprlock_json_file(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env = os.environ.get("DEPTHLOCK_GUI_HYPRLOCK_JSON")
    if env:
        return Path(env).expanduser().resolve()
    return (_xdg_config_home() / "depthlock" / "hyprlock.json").resolve()


def get_watch_json_file(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env = os.environ.get("DEPTHLOCK_WATCH_CONFIG")
    if env:
        return Path(env).expanduser().resolve()
    return (_xdg_config_home() / "depthlock" / "watch.json").resolve()


def get_hyprlock_include_file(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env = os.environ.get("DEPTHLOCK_HYPRLOCK_INCLUDE_FILE")
    if env:
        return Path(env).expanduser().resolve()
    return (_xdg_config_home() / "hypr" / "depthlock.conf").resolve()


def get_hyprlock_main_file(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env = os.environ.get("DEPTHLOCK_HYPRLOCK_MAIN_FILE")
    if env:
        return Path(env).expanduser().resolve()
    return (_xdg_config_home() / "hypr" / "hyprlock.conf").resolve()


def hex_to_hyprlock_rgba(hex_str: str, fallback: str = "rgba(255, 255, 255, 0.95)") -> str:
    cleaned = str(hex_str or "").strip()
    if not re.fullmatch(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$", cleaned):
        return fallback
    if len(cleaned) == 7:
        a = 1.0
        r = int(cleaned[1:3], 16)
        g = int(cleaned[3:5], 16)
        b = int(cleaned[5:7], 16)
    else:
        a = int(cleaned[1:3], 16) / 255.0
        r = int(cleaned[3:5], 16)
        g = int(cleaned[5:7], 16)
        b = int(cleaned[7:9], 16)
    return f"rgba({r}, {g}, {b}, {a:.2f})"


def _atomic_write(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.parent / f".{target.name}.{os.getpid()}.tmp"
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, target)


def _signal_watcher_reload() -> bool:
    if os.environ.get("DEPTHLOCK_TEST_MODE") == "1":
        return False
    if not hasattr(signal, "SIGHUP"):
        return False
    try:
        proc = subprocess.run(["pgrep", "-f", "depthlock(\\.watcher|-watch)"], capture_output=True, text=True, check=False)
        sent = False
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line.isdigit():
                pid = int(line)
                if pid != os.getpid():
                    os.kill(pid, signal.SIGHUP)
                    sent = True
        return sent
    except (OSError, subprocess.SubprocessError):
        return False


class HyprlockSettingsModel(QObject):
    changed = pyqtSignal()
    applied = pyqtSignal(bool, str)

    def __init__(
        self,
        sddm_model: StagedSettingsModel,
        hypr_json: Path | None = None,
        watch_json: Path | None = None,
        include_file: Path | None = None,
        main_file: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._sddm = sddm_model
        self._hypr_json = get_hyprlock_json_file(hypr_json)
        self._watch_json = get_watch_json_file(watch_json)
        self._include_file = get_hyprlock_include_file(include_file)
        self._main_file = get_hyprlock_main_file(main_file)
        self._data: dict[str, Any] = deepcopy(DEFAULT_HYPRLOCK_SETTINGS)
        self._dirty = False
        self._load()
        self._sddm.stagedChanged.connect(self._on_sddm_changed)

    def _on_sddm_changed(self) -> None:
        if self._data["syncWithSddm"] and not self.canSyncWithSddm:
            self._data["syncWithSddm"] = False
        self.changed.emit()

    def _load(self) -> None:
        if self._hypr_json.is_file():
            try:
                raw = json.loads(self._hypr_json.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for k, default_val in DEFAULT_HYPRLOCK_SETTINGS.items():
                        if k in raw and type(raw[k]) is type(default_val):
                            self._data[k] = raw[k]
                        elif k in raw and isinstance(default_val, float) and isinstance(raw[k], (int, float)) and not isinstance(raw[k], bool):
                            self._data[k] = float(raw[k])
            except (OSError, json.JSONDecodeError):
                pass
        if self._data["syncWithSddm"] and not self.canSyncWithSddm:
            self._data["syncWithSddm"] = False

    def _set(self, key: str, value: Any) -> None:
        if self._data.get(key) == value:
            return
        self._data[key] = value
        self._dirty = True
        self.changed.emit()

    @pyqtProperty(bool, notify=changed)
    def dirty(self) -> bool:
        return self._dirty

    @pyqtProperty(bool, notify=changed)
    def canSyncWithSddm(self) -> bool:
        return self._sddm.timeFormat in TIME_PRESET_MAP and self._sddm.dateFormat in DATE_PRESET_MAP

    @pyqtProperty(bool, notify=changed)
    def syncWithSddm(self) -> bool:
        return bool(self._data["syncWithSddm"]) and self.canSyncWithSddm

    @syncWithSddm.setter
    def syncWithSddm(self, value: bool) -> None:
        if bool(value) and not self.canSyncWithSddm:
            return
        self._set("syncWithSddm", bool(value))

    @pyqtProperty(bool, notify=changed)
    def clockVisible(self) -> bool:
        return bool(self._data["clockVisible"])

    @clockVisible.setter
    def clockVisible(self, value: bool) -> None:
        self._set("clockVisible", bool(value))

    @pyqtProperty(bool, notify=changed)
    def dateVisible(self) -> bool:
        return bool(self._data["dateVisible"])

    @dateVisible.setter
    def dateVisible(self, value: bool) -> None:
        self._set("dateVisible", bool(value))

    @pyqtProperty(str, notify=changed)
    def fontFamily(self) -> str:
        return str(self._data["fontFamily"])

    @fontFamily.setter
    def fontFamily(self, value: str) -> None:
        cleaned = str(value).strip()
        if cleaned and len(cleaned) <= 80:
            self._set("fontFamily", cleaned)

    @pyqtProperty(str, notify=changed)
    def timePreset(self) -> str:
        return str(self._data["timePreset"])

    @timePreset.setter
    def timePreset(self, value: str) -> None:
        if value in HYPR_TIME_PRESETS:
            self._set("timePreset", value)

    @pyqtProperty(str, notify=changed)
    def datePreset(self) -> str:
        return str(self._data["datePreset"])

    @datePreset.setter
    def datePreset(self, value: str) -> None:
        if value in HYPR_DATE_PRESETS:
            self._set("datePreset", value)

    @pyqtProperty(int, notify=changed)
    def clockSize(self) -> int:
        return int(self._data["clockSize"])

    @clockSize.setter
    def clockSize(self, value: int) -> None:
        self._set("clockSize", max(60, min(260, int(value))))

    @pyqtProperty(int, notify=changed)
    def dateSize(self) -> int:
        return int(self._data["dateSize"])

    @dateSize.setter
    def dateSize(self, value: int) -> None:
        self._set("dateSize", max(12, min(48, int(value))))

    @pyqtProperty(int, notify=changed)
    def clockOffsetX(self) -> int:
        return int(self._data["clockOffsetX"])

    @clockOffsetX.setter
    def clockOffsetX(self, value: int) -> None:
        self._set("clockOffsetX", max(-800, min(800, int(value))))

    @pyqtProperty(int, notify=changed)
    def clockOffsetY(self) -> int:
        return int(self._data["clockOffsetY"])

    @clockOffsetY.setter
    def clockOffsetY(self, value: int) -> None:
        self._set("clockOffsetY", max(-500, min(500, int(value))))

    @pyqtProperty(int, notify=changed)
    def dateOffsetY(self) -> int:
        return int(self._data["dateOffsetY"])

    @dateOffsetY.setter
    def dateOffsetY(self, value: int) -> None:
        self._set("dateOffsetY", max(-500, min(500, int(value))))

    @pyqtProperty(str, notify=changed)
    def clockColor(self) -> str:
        return str(self._data["clockColor"])

    @clockColor.setter
    def clockColor(self, value: str) -> None:
        self._set("clockColor", str(value).strip())

    @pyqtProperty(str, notify=changed)
    def dateColor(self) -> str:
        return str(self._data["dateColor"])

    @dateColor.setter
    def dateColor(self, value: str) -> None:
        self._set("dateColor", str(value).strip())

    @pyqtProperty(str, notify=changed)
    def accentColor(self) -> str:
        return str(self._data["accentColor"])

    @accentColor.setter
    def accentColor(self, value: str) -> None:
        self._set("accentColor", str(value).strip())

    @pyqtProperty(int, notify=changed)
    def fgSize(self) -> int:
        return int(self._data["fgSize"])

    @fgSize.setter
    def fgSize(self, value: int) -> None:
        self._set("fgSize", max(480, min(4320, int(value))))

    @pyqtProperty(bool, notify=changed)
    def hideCursor(self) -> bool:
        return bool(self._data["hideCursor"])

    @hideCursor.setter
    def hideCursor(self, value: bool) -> None:
        self._set("hideCursor", bool(value))

    @pyqtProperty(int, notify=changed)
    def blurPasses(self) -> int:
        return int(self._data["blurPasses"])

    @blurPasses.setter
    def blurPasses(self, value: int) -> None:
        self._set("blurPasses", max(0, min(4, int(value))))

    @pyqtProperty(str, notify=changed)
    def watcherBackend(self) -> str:
        return str(self._data["watcherBackend"])

    @watcherBackend.setter
    def watcherBackend(self, value: str) -> None:
        if value in ("auto", "file", "swww", "hyprpaper", "caelestia"):
            self._set("watcherBackend", value)

    @pyqtProperty(str, notify=changed)
    def watcherWallpaperFile(self) -> str:
        return str(self._data["watcherWallpaperFile"])

    @watcherWallpaperFile.setter
    def watcherWallpaperFile(self, value: str) -> None:
        self._set("watcherWallpaperFile", str(value).strip())

    @pyqtProperty(str, notify=changed)
    def watcherMode(self) -> str:
        return str(self._data["watcherMode"])

    @watcherMode.setter
    def watcherMode(self, value: str) -> None:
        if value in ("depth", "isnet"):
            self._set("watcherMode", value)

    @pyqtProperty(float, notify=changed)
    def watcherNear(self) -> float:
        return float(self._data["watcherNear"])

    @watcherNear.setter
    def watcherNear(self, value: float) -> None:
        self._set("watcherNear", round(max(0.0, min(1.0, float(value))), 3))

    @pyqtProperty(float, notify=changed)
    def watcherFar(self) -> float:
        return float(self._data["watcherFar"])

    @watcherFar.setter
    def watcherFar(self, value: float) -> None:
        self._set("watcherFar", round(max(0.0, min(1.0, float(value))), 3))

    @pyqtProperty(float, notify=changed)
    def watcherFeather(self) -> float:
        return float(self._data["watcherFeather"])

    @watcherFeather.setter
    def watcherFeather(self, value: float) -> None:
        self._set("watcherFeather", round(max(0.0, min(10.0, float(value))), 2))

    @pyqtProperty(int, notify=changed)
    def watcherWidth(self) -> int:
        return int(self._data["watcherWidth"])

    @watcherWidth.setter
    def watcherWidth(self, value: int) -> None:
        self._set("watcherWidth", max(640, min(7680, int(value))))

    @pyqtProperty(int, notify=changed)
    def watcherHeight(self) -> int:
        return int(self._data["watcherHeight"])

    @watcherHeight.setter
    def watcherHeight(self, value: int) -> None:
        self._set("watcherHeight", max(480, min(4320, int(value))))

    @pyqtProperty(bool, notify=changed)
    def publishShared(self) -> bool:
        return bool(self._data["publishShared"])

    @publishShared.setter
    def publishShared(self, value: bool) -> None:
        self._set("publishShared", bool(value))

    @pyqtProperty(str, constant=True)
    def includeFilePath(self) -> str:
        return str(self._include_file)

    @pyqtProperty(bool, notify=changed)
    def hasIncludeLine(self) -> bool:
        if not self._main_file.is_file():
            return False
        try:
            lines = self._main_file.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            return False
        return any(line.strip() == INCLUDE_LINE for line in lines)

    def render_include_conf(self) -> str:
        use_sync = self.syncWithSddm
        clock_visible = self._sddm.clockVisible if use_sync else self.clockVisible
        date_visible = self._sddm.dateVisible if use_sync else self.dateVisible
        font_family = self._sddm.fontFamily if use_sync else self.fontFamily
        clock_color = hex_to_hyprlock_rgba(self._sddm.clockColor if use_sync else self.clockColor)
        date_color = hex_to_hyprlock_rgba(self._sddm.dateColor if use_sync else self.dateColor, "rgba(245, 245, 250, 0.90)")
        accent_color = hex_to_hyprlock_rgba(
            (self._sddm.dockAccentColor if (use_sync and self._sddm.dockTintMode != "neutral") else (self._sddm.accentColor if use_sync else self.accentColor)),
            "rgba(183, 206, 241, 0.75)",
        )
        if use_sync and self._sddm.dockTintMode != "neutral":
            bg_hex = str(self._sddm.dockBgColor).lstrip("#")
            if len(bg_hex) == 8:
                bg_hex = bg_hex[2:]
            if len(bg_hex) == 6:
                input_inner_color = f"rgba({int(bg_hex[0:2], 16)}, {int(bg_hex[2:4], 16)}, {int(bg_hex[4:6], 16)}, {self._sddm.dockOpacity:.2f})"
            else:
                input_inner_color = "rgba(17, 17, 20, 0.72)"
            input_font_color = hex_to_hyprlock_rgba(self._sddm.dockTextColor, "rgba(244, 244, 245, 1.0)")
        else:
            input_inner_color = "rgba(17, 17, 20, 0.72)"
            input_font_color = "rgba(244, 244, 245, 1.0)"
        if use_sync:
            _, time_expr = TIME_PRESET_MAP[self._sddm.timeFormat]
            _, date_strftime = DATE_PRESET_MAP[self._sddm.dateFormat]
            clock_px = max(60, min(260, int(round(155 * self._sddm.clockScale))))
            date_px = max(12, min(48, int(round(20 * max(0.75, min(1.3, self._sddm.clockScale))))))
            fg_lesser = min(self._sddm.outputWidth, self._sddm.outputHeight)
            clock_layout = self._sddm.clockLayout
            clock_align = self._sddm.clockAlignment
            date_pos = "hidden" if not date_visible else self._sddm.datePosition
            line_spacing = self._sddm.clockLineSpacing
            use_12 = self._sddm.clockUse12Hour
            leading_zero = self._sddm.clockLeadingZero
        else:
            time_expr = HYPR_TIME_PRESETS.get(self.timePreset, "$TIME")
            date_strftime = HYPR_DATE_PRESETS.get(self.datePreset, "%A, %B %-d")
            clock_px = self.clockSize
            date_px = self.dateSize
            fg_lesser = self.fgSize
            clock_layout = "horizontal"
            clock_align = "center"
            date_pos = "above" if date_visible else "hidden"
            line_spacing = 0.88
            use_12 = False
            leading_zero = True

        halign = clock_align if clock_align in ("left", "right") else "center"
        text_align = halign
        x_pos = (
            80 + self.clockOffsetX
            if halign == "left"
            else (-80 + self.clockOffsetX if halign == "right" else self.clockOffsetX)
        )

        blocks = [
            f"general {{\n    hide_cursor = {'true' if self.hideCursor else 'false'}\n}}\n",
            f"background {{\n    monitor =\n    path = ~/.cache/depthlock/current/bg.jpg\n    color = rgba(24, 24, 27, 1.0)\n    blur_passes = {self.blurPasses}\n}}\n",
        ]
        if clock_visible and clock_layout == "stacked":
            stacked_px = max(48, min(220, int(round(clock_px * 0.78))))
            step_y = int(round(stacked_px * line_spacing * 0.95))
            hours_y = self.clockOffsetY + step_y // 2
            minutes_y = self.clockOffsetY - step_y // 2
            hour_fmt = ("%I" if leading_zero else "%-I") if use_12 else ("%H" if leading_zero else "%-H")
            if date_pos == "above":
                date_y = hours_y + int(round(stacked_px * 0.72))
                blocks.append(
                    "label {\n"
                    "    monitor =\n"
                    f"    text = cmd[update:5000] date +\"{date_strftime}\"\n"
                    f"    color = {date_color}\n"
                    f"    font_size = {date_px}\n"
                    f"    font_family = {font_family}\n"
                    f"    text_align = {text_align}\n"
                    f"    position = {x_pos}, {date_y}\n"
                    f"    halign = {halign}\n"
                    "    valign = center\n"
                    "    zindex = 1\n"
                    "}\n"
                )
            blocks.append(
                "label {\n"
                "    monitor =\n"
                f"    text = cmd[update:5000] date +\"{hour_fmt}\"\n"
                f"    color = {clock_color}\n"
                f"    font_size = {stacked_px}\n"
                f"    font_family = {font_family}\n"
                f"    text_align = {text_align}\n"
                f"    position = {x_pos}, {hours_y}\n"
                f"    halign = {halign}\n"
                "    valign = center\n"
                "    zindex = 1\n"
                "}\n"
            )
            blocks.append(
                "label {\n"
                "    monitor =\n"
                "    text = cmd[update:1000] date +\"%M\"\n"
                f"    color = {clock_color}\n"
                f"    font_size = {stacked_px}\n"
                f"    font_family = {font_family}\n"
                f"    text_align = {text_align}\n"
                f"    position = {x_pos}, {minutes_y}\n"
                f"    halign = {halign}\n"
                "    valign = center\n"
                "    zindex = 1\n"
                "}\n"
            )
            if date_pos == "below":
                date_y = minutes_y - int(round(stacked_px * 0.72))
                blocks.append(
                    "label {\n"
                    "    monitor =\n"
                    f"    text = cmd[update:5000] date +\"{date_strftime}\"\n"
                    f"    color = {date_color}\n"
                    f"    font_size = {date_px}\n"
                    f"    font_family = {font_family}\n"
                    f"    text_align = {text_align}\n"
                    f"    position = {x_pos}, {date_y}\n"
                    f"    halign = {halign}\n"
                    "    valign = center\n"
                    "    zindex = 1\n"
                    "}\n"
                )
        else:
            if clock_visible and date_pos == "above":
                date_y = self.dateOffsetY if use_sync else self.dateOffsetY
                blocks.append(
                    "label {\n"
                    "    monitor =\n"
                    f"    text = cmd[update:5000] date +\"{date_strftime}\"\n"
                    f"    color = {date_color}\n"
                    f"    font_size = {date_px}\n"
                    f"    font_family = {font_family}\n"
                    f"    text_align = {text_align}\n"
                    f"    position = {x_pos}, {date_y}\n"
                    f"    halign = {halign}\n"
                    "    valign = center\n"
                    "    zindex = 1\n"
                    "}\n"
                )
            if clock_visible:
                blocks.append(
                    "label {\n"
                    "    monitor =\n"
                    f"    text = {time_expr}\n"
                    f"    color = {clock_color}\n"
                    f"    font_size = {clock_px}\n"
                    f"    font_family = {font_family}\n"
                    f"    text_align = {text_align}\n"
                    f"    position = {x_pos}, {self.clockOffsetY}\n"
                    f"    halign = {halign}\n"
                    "    valign = center\n"
                    "    zindex = 1\n"
                    "}\n"
                )
            if clock_visible and date_pos == "below":
                date_y = self.clockOffsetY - int(round(clock_px * 0.72))
                blocks.append(
                    "label {\n"
                    "    monitor =\n"
                    f"    text = cmd[update:5000] date +\"{date_strftime}\"\n"
                    f"    color = {date_color}\n"
                    f"    font_size = {date_px}\n"
                    f"    font_family = {font_family}\n"
                    f"    text_align = {text_align}\n"
                    f"    position = {x_pos}, {date_y}\n"
                    f"    halign = {halign}\n"
                    "    valign = center\n"
                    "    zindex = 1\n"
                    "}\n"
                )
        blocks.append(
            "image {\n"
            "    monitor =\n"
            "    path = ~/.cache/depthlock/current/fg.png\n"
            f"    size = {fg_lesser}\n"
            "    rounding = 0\n"
            "    border_size = 0\n"
            "    reload_time = 0\n"
            "    position = 0, 0\n"
            "    halign = center\n"
            "    valign = center\n"
            "    zindex = 2\n"
            "}\n"
        )
        blocks.append(
            "input-field {\n"
            "    monitor =\n"
            f"    size = {self._data['inputWidth']}, {self._data['inputHeight']}\n"
            "    outline_thickness = 2\n"
            "    dots_size = 0.2\n"
            "    dots_spacing = 0.3\n"
            f"    outer_color = {accent_color}\n"
            f"    inner_color = {input_inner_color}\n"
            f"    font_color = {input_font_color}\n"
            f"    check_color = {accent_color}\n"
            "    fail_color = rgba(239, 68, 68, 0.90)\n"
            "    capslock_color = rgba(245, 158, 11, 0.90)\n"
            "    fade_on_empty = true\n"
            f"    position = 0, {self._data['inputOffsetY']}\n"
            "    halign = center\n"
            "    valign = center\n"
            "    zindex = 3\n"
            "}\n"
        )
        blocks.append(
            "label {\n"
            "    monitor =\n"
            "    text = $LAYOUT\n"
            "    color = rgba(244, 244, 245, 0.85)\n"
            "    font_size = 14\n"
            f"    font_family = {font_family}\n"
            "    position = -30, 30\n"
            "    halign = right\n"
            "    valign = bottom\n"
            "    zindex = 3\n"
            "}\n"
        )
        blocks.append(
            "label {\n"
            "    monitor =\n"
            "    text = $FAIL\n"
            "    color = rgba(252, 165, 165, 0.95)\n"
            "    font_size = 13\n"
            f"    font_family = {font_family}\n"
            "    position = 0, -275\n"
            "    halign = center\n"
            "    valign = center\n"
            "    zindex = 3\n"
            "}\n"
        )
        blocks.append(
            "label {\n"
            "    monitor =\n"
            "    text = $USER\n"
            "    color = rgba(244, 244, 245, 0.90)\n"
            "    font_size = 18\n"
            f"    font_family = {font_family}\n"
            "    position = 0, 50\n"
            "    halign = center\n"
            "    valign = bottom\n"
            "    zindex = 3\n"
            "}\n"
        )
        return "\n".join(blocks)

    def build_watch_payload(self, max_cache_entries: int = 20) -> dict[str, Any]:
        use_sync = self.syncWithSddm
        return {
            "backend": self.watcherBackend,
            "wallpaper_file": self.watcherWallpaperFile,
            "mode": self._sddm.mode if use_sync else self.watcherMode,
            "width": self._sddm.outputWidth if use_sync else self.watcherWidth,
            "height": self._sddm.outputHeight if use_sync else self.watcherHeight,
            "near_threshold": self._sddm.nearThreshold if use_sync else self.watcherNear,
            "far_threshold": self._sddm.farThreshold if use_sync else self.watcherFar,
            "feather": self._sddm.featherRadius if use_sync else self.watcherFeather,
            "max_cache_entries": max(1, min(500, int(max_cache_entries))),
            "publish_shared": self.publishShared,
        }

    @pyqtSlot(int, result=bool)
    def applyHyprlock(self, max_cache_entries: int = 20) -> bool:
        try:
            _atomic_write(self._hypr_json, json.dumps(self._data, indent=2) + "\n")
            _atomic_write(self._watch_json, json.dumps(self.build_watch_payload(max_cache_entries), indent=2) + "\n")
            _atomic_write(self._include_file, self.render_include_conf())
            _signal_watcher_reload()
            self._dirty = False
            self.changed.emit()
            self.applied.emit(True, f"Updated {self._include_file.name} and watcher config")
            return True
        except OSError as exc:
            self.applied.emit(False, f"Failed to write Hyprlock config: {exc}")
            return False

    @pyqtSlot(result=bool)
    def ensureIncludeInMainConf(self) -> bool:
        try:
            self._main_file.parent.mkdir(parents=True, exist_ok=True)
            if not self._include_file.is_file():
                _atomic_write(self._include_file, self.render_include_conf())
            if self.hasIncludeLine:
                self.applied.emit(True, "Include line already present in hyprlock.conf")
                return True
            if self._main_file.is_file():
                ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                backup = Path(f"{self._main_file}.bak.{ts}")
                shutil.copy2(self._main_file, backup)
                existing = self._main_file.read_text(encoding="utf-8")
                new_text = f"{INCLUDE_LINE}\n{existing}"
            else:
                new_text = f"{INCLUDE_LINE}\n"
            _atomic_write(self._main_file, new_text)
            self.changed.emit()
            self.applied.emit(True, f"Added depthlock include to {self._main_file.name}")
            return True
        except OSError as exc:
            self.applied.emit(False, f"Failed to update hyprlock.conf: {exc}")
            return False

    @pyqtSlot()
    def restoreDefaults(self) -> None:
        self._data = deepcopy(DEFAULT_HYPRLOCK_SETTINGS)
        self._dirty = True
        self.changed.emit()
