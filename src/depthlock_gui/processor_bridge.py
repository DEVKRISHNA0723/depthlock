from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, QUrl, pyqtProperty, pyqtSignal, pyqtSlot


def get_sddm_cache_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_GUI_SDDM_CACHE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg_cache).expanduser() if xdg_cache else Path.home() / ".cache"
    return (base / "depthlock" / "sddm-cache").resolve()


def build_mask_overlay_from_fg(fg_path: Path, out_path: Path) -> Path:
    with Image.open(fg_path) as fg_img:
        rgba = fg_img.convert("RGBA")
        alpha = np.asarray(rgba.getchannel("A"), dtype=np.float32)
    overlay = np.zeros((alpha.shape[0], alpha.shape[1], 4), dtype=np.uint8)
    overlay[:, :, 0] = 239
    overlay[:, :, 1] = 68
    overlay[:, :, 2] = 68
    overlay[:, :, 3] = (alpha * 0.55).clip(0, 255).astype(np.uint8)
    tmp_path = out_path.parent / f".{out_path.name}.{os.getpid()}.tmp"
    Image.fromarray(overlay, "RGBA").save(tmp_path, "PNG", optimize=False)
    os.replace(tmp_path, out_path)
    return out_path


class ProcessorBridge(QObject):
    runningChanged = pyqtSignal()
    statusChanged = pyqtSignal()
    layersChanged = pyqtSignal()
    maskOverlayChanged = pyqtSignal()
    cacheStatsChanged = pyqtSignal()
    finishedWithResult = pyqtSignal(bool, str)

    def __init__(
        self,
        sddm_cache_root: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._cache_root = get_sddm_cache_root(sddm_cache_root)
        self._process: QProcess | None = None
        self._cancel_requested = False
        self._status_text = "Idle"
        self._error_text = ""
        self._generated_source = ""
        self._generated_bg_url = ""
        self._generated_fg_url = ""
        self._generated_mask_url = ""
        self._generated_mode = ""
        self._generated_near = 0.0
        self._generated_far = 0.0
        self._generated_feather = 0.0
        self._generated_width = 1920
        self._generated_height = 1080
        self._show_mask = False
        self._max_cache_entries = 20
        self._active_wallpaper = ""
        self._active_mode = "depth"
        self._active_near = 0.035
        self._active_far = 0.012
        self._active_feather = 0.4
        self._active_width = 1920
        self._active_height = 1080

        self._load_existing_cache_info()

    @pyqtProperty(bool, notify=runningChanged)
    def running(self) -> bool:
        return self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning

    @pyqtProperty(str, notify=statusChanged)
    def statusText(self) -> str:
        return self._status_text

    @pyqtProperty(str, notify=statusChanged)
    def errorText(self) -> str:
        return self._error_text

    @pyqtProperty(str, notify=layersChanged)
    def generatedSource(self) -> str:
        return self._generated_source

    @pyqtProperty(str, notify=layersChanged)
    def generatedBgUrl(self) -> str:
        return self._generated_bg_url

    @pyqtProperty(str, notify=layersChanged)
    def generatedFgUrl(self) -> str:
        return self._generated_fg_url

    @pyqtProperty(str, notify=layersChanged)
    def generatedMaskUrl(self) -> str:
        return self._generated_mask_url

    @pyqtProperty(str, notify=layersChanged)
    def generatedMode(self) -> str:
        return self._generated_mode

    @pyqtProperty(float, notify=layersChanged)
    def generatedNear(self) -> float:
        return self._generated_near

    @pyqtProperty(float, notify=layersChanged)
    def generatedFar(self) -> float:
        return self._generated_far

    @pyqtProperty(float, notify=layersChanged)
    def generatedFeather(self) -> float:
        return self._generated_feather

    @pyqtProperty(int, notify=layersChanged)
    def generatedWidth(self) -> int:
        return self._generated_width

    @pyqtProperty(int, notify=layersChanged)
    def generatedHeight(self) -> int:
        return self._generated_height

    @pyqtProperty(bool, notify=layersChanged)
    def hasGeneratedLayers(self) -> bool:
        return bool(self._generated_bg_url and self._generated_fg_url)

    @pyqtProperty(bool, notify=maskOverlayChanged)
    def showMask(self) -> bool:
        return self._show_mask

    @showMask.setter
    def showMask(self, value: bool) -> None:
        bval = bool(value)
        if self._show_mask != bval:
            self._show_mask = bval
            self.maskOverlayChanged.emit()

    @pyqtProperty(int, notify=cacheStatsChanged)
    def maxCacheEntries(self) -> int:
        return self._max_cache_entries

    @maxCacheEntries.setter
    def maxCacheEntries(self, value: int) -> None:
        ival = max(1, min(500, int(value)))
        if self._max_cache_entries != ival:
            self._max_cache_entries = ival
            self.cacheStatsChanged.emit()

    @pyqtProperty(int, notify=cacheStatsChanged)
    def cacheEntryCount(self) -> int:
        if not self._cache_root.is_dir():
            return 0
        return sum(
            1
            for child in self._cache_root.iterdir()
            if child.is_dir() and not child.is_symlink() and not child.name.startswith(".") and child.name != "current"
        )

    @pyqtProperty(str, constant=True)
    def cacheRootPath(self) -> str:
        return str(self._cache_root)

    def _set_status(self, status: str, error: str = "") -> None:
        self._status_text = status
        self._error_text = error
        self.statusChanged.emit()

    def _ensure_mask_overlay(self, fg_path: Path) -> str:
        mask_path = fg_path.parent / "mask_overlay.png"
        try:
            if not mask_path.is_file() or mask_path.stat().st_mtime < fg_path.stat().st_mtime:
                build_mask_overlay_from_fg(fg_path, mask_path)
            return QUrl.fromLocalFile(str(mask_path.resolve())).toString()
        except OSError:
            return ""

    def _load_existing_cache_info(self) -> None:
        current = self._cache_root / "current"
        bg = current / "bg.jpg"
        fg = current / "fg.png"
        meta_file = current / "meta.json"
        if bg.is_file() and fg.is_file() and bg.stat().st_size > 0 and fg.stat().st_size > 0:
            self._generated_bg_url = QUrl.fromLocalFile(str(bg.resolve())).toString()
            self._generated_fg_url = QUrl.fromLocalFile(str(fg.resolve())).toString()
            self._generated_mask_url = self._ensure_mask_overlay(fg.resolve())
            if meta_file.is_file():
                try:
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                    self._generated_source = str(meta.get("source", ""))
                    self._generated_mode = str(meta.get("mode", "depth"))
                    self._generated_near = float(meta.get("near_threshold", 0.035))
                    self._generated_far = float(meta.get("far_threshold", 0.012))
                    self._generated_feather = float(meta.get("feather_radius", 0.4))
                    res = str(meta.get("resolution", "1920x1080"))
                    if "x" in res:
                        w_str, h_str = res.split("x", 1)
                        self._generated_width = int(w_str)
                        self._generated_height = int(h_str)
                except (OSError, json.JSONDecodeError, ValueError):
                    pass
            self.layersChanged.emit()

    @pyqtSlot(result=bool)
    def clearCache(self) -> bool:
        if self.running or not self._cache_root.is_dir():
            return False
        for child in list(self._cache_root.iterdir()):
            try:
                if child.is_symlink() or child.is_file():
                    child.unlink(missing_ok=True)
                elif child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
            except OSError:
                return False
        self._generated_source = ""
        self._generated_bg_url = ""
        self._generated_fg_url = ""
        self._generated_mask_url = ""
        self.layersChanged.emit()
        self.cacheStatsChanged.emit()
        self._set_status("Cleared preview cache", "")
        return True

    @pyqtSlot(str, str, float, float, float, bool)
    def generate(
        self,
        wallpaper_path: str,
        mode: str = "depth",
        near_threshold: float = 0.035,
        far_threshold: float = 0.012,
        feather_radius: float = 0.4,
        force: bool = False,
    ) -> None:
        self.generateWithResolution(
            wallpaper_path,
            mode,
            near_threshold,
            far_threshold,
            feather_radius,
            force,
            1920,
            1080,
        )

    @pyqtSlot(str, str, float, float, float, bool, int, int)
    def generateWithResolution(
        self,
        wallpaper_path: str,
        mode: str = "depth",
        near_threshold: float = 0.035,
        far_threshold: float = 0.012,
        feather_radius: float = 0.4,
        force: bool = False,
        width: int = 1920,
        height: int = 1080,
    ) -> None:
        if self.running:
            return

        wall = Path(wallpaper_path).expanduser()
        if not wall.is_file():
            self._set_status("Error", f"Wallpaper file not found: {wallpaper_path}")
            self.finishedWithResult.emit(False, self._error_text)
            return

        self._cancel_requested = False
        self._active_wallpaper = str(wall.resolve())
        self._active_mode = mode if mode in ("depth", "isnet") else "depth"
        self._active_near = round(float(near_threshold), 3)
        self._active_far = round(float(far_threshold), 3)
        self._active_feather = round(float(feather_radius), 2)
        self._active_width = max(640, min(7680, int(width)))
        self._active_height = max(480, min(4320, int(height)))
        self._set_status("Generating layers…", "")

        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        src_dir = str(Path(__file__).resolve().parents[1])
        existing_pp = env.value("PYTHONPATH", "")
        env.insert("PYTHONPATH", f"{src_dir}:{existing_pp}" if existing_pp else src_dir)
        proc.setProcessEnvironment(env)

        args = [
            "-m",
            "depthlock.cli",
            self._active_wallpaper,
            "--mode",
            self._active_mode,
            "--width",
            str(self._active_width),
            "--height",
            str(self._active_height),
            "--near-threshold",
            f"{self._active_near:.3f}",
            "--far-threshold",
            f"{self._active_far:.3f}",
            "--feather",
            f"{self._active_feather:.2f}",
            "--cache-dir",
            str(self._cache_root),
            "--max-cache-entries",
            str(self._max_cache_entries),
            "--no-preview",
        ]
        if force:
            args.append("--force")

        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_error)
        self._process = proc
        self.runningChanged.emit()
        proc.start(sys.executable, args)

    @pyqtSlot()
    def cancel(self) -> None:
        if not self.running or self._process is None:
            return
        self._cancel_requested = True
        self._set_status("Cancelling…", "")
        self._process.terminate()
        if not self._process.waitForFinished(1500):
            self._process.kill()

    def _on_error(self, _err: QProcess.ProcessError) -> None:
        if self._cancel_requested:
            return
        msg = self._process.errorString() if self._process else "Subprocess failed to start"
        self._cleanup_process()
        self._set_status("Error", msg)
        self.finishedWithResult.emit(False, msg)

    def _on_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        proc = self._process
        stdout = bytes(proc.readAllStandardOutput()).decode("utf-8", errors="replace").strip() if proc else ""
        stderr = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip() if proc else ""
        cancelled = self._cancel_requested
        self._cleanup_process()

        if cancelled:
            self._set_status("Cancelled", "")
            self.finishedWithResult.emit(False, "Cancelled")
            return

        if exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0:
            err_msg = stderr or stdout or f"depthlock.cli exited with code {exit_code}"
            try:
                err_obj = json.loads(err_msg)
                if isinstance(err_obj, dict) and "error" in err_obj:
                    err_msg = str(err_obj["error"])
            except json.JSONDecodeError:
                pass
            self._set_status("Error", err_msg)
            self.finishedWithResult.emit(False, err_msg)
            return

        try:
            payload = json.loads(stdout)
        except json.JSONDecodeError:
            self._set_status("Error", "Invalid JSON output from depthlock.cli")
            self.finishedWithResult.emit(False, self._error_text)
            return

        if payload.get("skipped"):
            reason = str(payload.get("reason", "Another generation is running"))
            self._set_status("Skipped", reason)
            self.finishedWithResult.emit(False, reason)
            return

        bg_path = Path(str(payload.get("bg_path", "")))
        fg_path = Path(str(payload.get("fg_path", "")))
        if not bg_path.is_file() or not fg_path.is_file():
            self._set_status("Error", "Generated layer files are missing")
            self.finishedWithResult.emit(False, self._error_text)
            return

        mask_url = self._ensure_mask_overlay(fg_path.resolve())

        self._generated_bg_url = ""
        self._generated_fg_url = ""
        self._generated_mask_url = ""
        self.layersChanged.emit()

        self._generated_source = self._active_wallpaper
        self._generated_mode = self._active_mode
        self._generated_near = self._active_near
        self._generated_far = self._active_far
        self._generated_feather = self._active_feather
        self._generated_width = self._active_width
        self._generated_height = self._active_height
        self._generated_bg_url = QUrl.fromLocalFile(str(bg_path.resolve())).toString()
        self._generated_fg_url = QUrl.fromLocalFile(str(fg_path.resolve())).toString()
        self._generated_mask_url = mask_url
        self.layersChanged.emit()
        self.cacheStatsChanged.emit()

        cache_hit = bool(payload.get("cache_hit"))
        elapsed = payload.get("elapsed_seconds")
        summary = (
            f"Ready (cache hit in {elapsed}s)"
            if cache_hit
            else f"Generated in {elapsed}s (RSS {payload.get('peak_rss_mb', '?')} MB)"
        )
        self._set_status(summary, "")
        self.finishedWithResult.emit(True, summary)

    def _cleanup_process(self) -> None:
        if self._process is not None:
            self._process.deleteLater()
            self._process = None
        self.runningChanged.emit()
