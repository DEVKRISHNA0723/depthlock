"""Non-blocking QProcess bridge to invoke `python3 -m depthlock.cli` into an isolated SDDM cache."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, QUrl, pyqtProperty, pyqtSignal, pyqtSlot


def get_sddm_cache_root(explicit: Path | None = None) -> Path:
    """Return the isolated SDDM generation cache root (~/.cache/depthlock/sddm-cache)."""
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_GUI_SDDM_CACHE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg_cache).expanduser() if xdg_cache else Path.home() / ".cache"
    return (base / "depthlock" / "sddm-cache").resolve()


class ProcessorBridge(QObject):
    """Runs `sys.executable -m depthlock.cli` via QProcess without blocking the GUI."""

    runningChanged = pyqtSignal()
    statusChanged = pyqtSignal()
    layersChanged = pyqtSignal()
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
        self._last_elapsed = 0.0
        self._last_peak_rss = 0.0
        self._active_wallpaper = ""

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

    @pyqtProperty(bool, notify=layersChanged)
    def hasGeneratedLayers(self) -> bool:
        return bool(self._generated_bg_url and self._generated_fg_url)

    @pyqtProperty(str, constant=True)
    def cacheRootPath(self) -> str:
        return str(self._cache_root)

    def _set_status(self, status: str, error: str = "") -> None:
        self._status_text = status
        self._error_text = error
        self.statusChanged.emit()

    def _load_existing_cache_info(self) -> None:
        current = self._cache_root / "current"
        bg = current / "bg.jpg"
        fg = current / "fg.png"
        meta_file = current / "meta.json"
        if bg.is_file() and fg.is_file() and bg.stat().st_size > 0 and fg.stat().st_size > 0:
            self._generated_bg_url = QUrl.fromLocalFile(str(bg.resolve())).toString()
            self._generated_fg_url = QUrl.fromLocalFile(str(fg.resolve())).toString()
            if meta_file.is_file():
                try:
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                    self._generated_source = str(meta.get("source", ""))
                except (OSError, json.JSONDecodeError):
                    pass
            self.layersChanged.emit()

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
        if self.running:
            return

        wall = Path(wallpaper_path).expanduser()
        if not wall.is_file():
            self._set_status("Error", f"Wallpaper file not found: {wallpaper_path}")
            self.finishedWithResult.emit(False, self._error_text)
            return

        self._cancel_requested = False
        self._active_wallpaper = str(wall.resolve())
        self._set_status("Processing SDDM layers…", "")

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
            mode if mode in ("depth", "isnet") else "depth",
            "--near-threshold",
            f"{near_threshold:.3f}",
            "--far-threshold",
            f"{far_threshold:.3f}",
            "--feather",
            f"{feather_radius:.2f}",
            "--cache-dir",
            str(self._cache_root),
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

        # Append cache-busting query? Using local file path directly; clear first so QML Image reloads cleanly.
        self._generated_bg_url = ""
        self._generated_fg_url = ""
        self.layersChanged.emit()

        self._generated_source = self._active_wallpaper
        self._generated_bg_url = QUrl.fromLocalFile(str(bg_path.resolve())).toString()
        self._generated_fg_url = QUrl.fromLocalFile(str(fg_path.resolve())).toString()
        self.layersChanged.emit()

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
