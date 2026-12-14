"""SDDM Apply coordinator: isolated generation, atomic shared-cache publish, and pkexec config."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from depthlock.publisher import (
    DEFAULT_SHARED_CACHE_DIR,
    is_shared_cache_ready,
    publish_fallback_wallpaper,
    publish_pair_to_shared_cache,
)
from depthlock_gui.gallery_model import is_supported_image
from depthlock_gui.key_specs import PRODUCTION_KEY_SPECS_PATH, get_missing_helper_keys
from depthlock_gui.processor_bridge import get_sddm_cache_root

HELPER_BIN = Path("/usr/local/libexec/depthlock-sddm-config")


def get_shared_cache_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_dir = os.environ.get("DEPTHLOCK_GUI_SHARED_CACHE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_SHARED_CACHE_DIR


class SddmApplyCoordinator(QObject):
    applyingChanged = pyqtSignal()
    statusChanged = pyqtSignal()
    applyCompleted = pyqtSignal(bool, str)
    helperStatusChanged = pyqtSignal()

    def __init__(
        self,
        sddm_cache_root: Path | None = None,
        shared_cache_root: Path | None = None,
        helper_bin: Path | None = None,
        installed_key_specs: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._sddm_cache_root = get_sddm_cache_root(sddm_cache_root)
        self._shared_cache_root = get_shared_cache_root(shared_cache_root)
        self._helper_bin = helper_bin or HELPER_BIN
        self._installed_key_specs = installed_key_specs or PRODUCTION_KEY_SPECS_PATH
        self._proc: QProcess | None = None
        self._applying = False
        self._cancel_requested = False
        self._status = ""
        self._pending_appearance: dict[str, Any] | None = None
        self._pending_wallpaper = ""
        self._pending_width = 1920
        self._pending_height = 1080
        self._helper_missing_alert = False
        self._max_cache_entries = 20

    @pyqtProperty(bool, notify=applyingChanged)
    def applying(self) -> bool:
        return self._applying

    @pyqtProperty(str, notify=statusChanged)
    def status(self) -> str:
        return self._status

    @pyqtProperty(bool, notify=helperStatusChanged)
    def helperInstalled(self) -> bool:
        return self._helper_bin.is_file()

    @pyqtProperty(bool, notify=helperStatusChanged)
    def helperMissingAlert(self) -> bool:
        return self._helper_missing_alert and not self._helper_bin.is_file()

    @pyqtProperty(bool, notify=helperStatusChanged)
    def helperOutdated(self) -> bool:
        if not self._helper_bin.is_file():
            return False
        if not self._installed_key_specs.is_file():
            return True
        return bool(get_missing_helper_keys(self._installed_key_specs))

    @pyqtProperty(str, constant=True)
    def helperOutdatedMessage(self) -> str:
        return "The SDDM helper needs updating for the new options. Run the install command below."

    @pyqtProperty(str, constant=True)
    def helperInstallCommand(self) -> str:
        return "sudo ./scripts/install-sddm-helper.sh"

    @pyqtProperty(int)
    def maxCacheEntries(self) -> int:
        return self._max_cache_entries

    @maxCacheEntries.setter
    def maxCacheEntries(self, value: int) -> None:
        self._max_cache_entries = max(1, min(500, int(value)))

    @pyqtSlot()
    def refreshHelperStatus(self) -> None:
        if self._helper_bin.is_file():
            self._helper_missing_alert = False
        self.helperStatusChanged.emit()

    @pyqtSlot(result=bool)
    def copyHelperCommand(self) -> bool:
        app = QGuiApplication.instance()
        if app is not None:
            clipboard = QGuiApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(self.helperInstallCommand)
                return True
        return False

    def _set_status(self, text: str) -> None:
        if self._status != text:
            self._status = text
            self.statusChanged.emit()

    def _set_applying(self, active: bool) -> None:
        if self._applying != active:
            self._applying = active
            self.applyingChanged.emit()

    @pyqtSlot(str, bool, str, float, float, float, "QVariantMap", bool, bool)
    def startApply(
        self,
        wallpaper_path: str,
        depth_enabled: bool,
        mode: str,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
        appearance_payload: dict[str, Any],
        need_wallpaper_publish: bool,
        need_appearance_write: bool,
    ) -> None:
        self.startApplyWithResolution(
            wallpaper_path,
            depth_enabled,
            mode,
            near_threshold,
            far_threshold,
            feather_radius,
            appearance_payload,
            need_wallpaper_publish,
            need_appearance_write,
            1920,
            1080,
        )

    @pyqtSlot(str, bool, str, float, float, float, "QVariantMap", bool, bool, int, int)
    def startApplyWithResolution(
        self,
        wallpaper_path: str,
        depth_enabled: bool,
        mode: str,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
        appearance_payload: dict[str, Any],
        need_wallpaper_publish: bool,
        need_appearance_write: bool,
        width: int,
        height: int,
    ) -> None:
        if self._applying:
            return

        if not need_wallpaper_publish and not need_appearance_write:
            self.applyCompleted.emit(True, "No SDDM changes to apply")
            return

        if need_wallpaper_publish:
            if not wallpaper_path or not is_supported_image(Path(wallpaper_path)):
                msg = "Selected SDDM wallpaper is missing or unsupported"
                self._set_status(msg)
                self.applyCompleted.emit(False, msg)
                return

        self._cancel_requested = False
        self._pending_wallpaper = wallpaper_path
        self._pending_width = max(640, min(7680, int(width)))
        self._pending_height = max(480, min(4320, int(height)))
        self._pending_appearance = dict(appearance_payload) if need_appearance_write else None
        self._set_applying(True)

        if need_wallpaper_publish:
            if not depth_enabled:
                try:
                    self._set_status("Publishing wallpaper (depth disabled)…")
                    publish_fallback_wallpaper(
                        Path(wallpaper_path),
                        self._shared_cache_root,
                        width=self._pending_width,
                        height=self._pending_height,
                    )
                except Exception as exc:
                    self._finish(False, f"Failed to publish SDDM wallpaper: {exc}")
                    return
                self._run_helper_or_finish()
            else:
                self._run_generation(
                    wallpaper_path,
                    mode,
                    near_threshold,
                    far_threshold,
                    feather_radius,
                    self._pending_width,
                    self._pending_height,
                )
        else:
            self._run_helper_or_finish()

    def _run_generation(
        self,
        wallpaper_path: str,
        mode: str,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
        width: int,
        height: int,
    ) -> None:
        self._set_status("Generating SDDM depth layers…")
        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        src_dir = str(Path(__file__).resolve().parents[1])
        existing_pp = env.value("PYTHONPATH", "")
        env.insert("PYTHONPATH", f"{src_dir}:{existing_pp}" if existing_pp else src_dir)
        proc.setProcessEnvironment(env)

        args = [
            "-m",
            "depthlock.cli",
            str(Path(wallpaper_path).resolve()),
            "--mode",
            mode if mode in ("depth", "isnet") else "depth",
            "--width",
            str(width),
            "--height",
            str(height),
            "--near-threshold",
            f"{near_threshold:.3f}",
            "--far-threshold",
            f"{far_threshold:.3f}",
            "--feather",
            f"{feather_radius:.2f}",
            "--cache-dir",
            str(self._sddm_cache_root),
            "--max-cache-entries",
            str(self._max_cache_entries),
            "--no-preview",
        ]
        proc.finished.connect(self._on_gen_finished)
        proc.errorOccurred.connect(self._on_proc_error)
        self._proc = proc
        proc.start(sys.executable, args)

    def _on_gen_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        proc = self._proc
        stdout = bytes(proc.readAllStandardOutput()).decode("utf-8", errors="replace").strip() if proc else ""
        stderr = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip() if proc else ""
        self._cleanup_proc()

        if self._cancel_requested:
            self._finish(False, "Apply cancelled")
            return

        if exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0:
            err = stderr or stdout or f"depthlock.cli exited with code {exit_code}"
            if not is_shared_cache_ready(self._shared_cache_root) and self._pending_wallpaper:
                try:
                    publish_fallback_wallpaper(
                        Path(self._pending_wallpaper),
                        self._shared_cache_root,
                        width=self._pending_width,
                        height=self._pending_height,
                    )
                    self._finish(False, f"Generation failed; published transparent fallback ({err})")
                    return
                except Exception:
                    pass
            self._finish(False, f"Generation failed (last SDDM wallpaper preserved): {err}")
            return

        try:
            payload = json.loads(stdout)
            bg_path = Path(str(payload.get("bg_path", "")))
            fg_path = Path(str(payload.get("fg_path", "")))
            entry_key = str(payload["cache_key"]) if payload.get("cache_key") else None
            self._set_status("Publishing to /var/cache/depthlock…")
            publish_pair_to_shared_cache(
                bg_path=bg_path,
                fg_path=fg_path,
                shared_root=self._shared_cache_root,
                entry_key=entry_key,
                meta=payload,
            )
        except Exception as exc:
            self._finish(False, f"Failed to publish SDDM cache: {exc}")
            return

        self._run_helper_or_finish()

    def _run_helper_or_finish(self) -> None:
        if self._cancel_requested:
            self._finish(False, "Apply cancelled")
            return

        if not self._pending_appearance:
            self._finish(True, "Applied SDDM wallpaper to /var/cache/depthlock")
            return

        if not self._helper_bin.is_file():
            self._helper_missing_alert = True
            self.helperStatusChanged.emit()
            self._finish(
                False,
                f"Privileged helper not installed at {self._helper_bin}. Run: {self.helperInstallCommand}",
            )
            return

        self._set_status("Waiting for Polkit authorization…")
        proc = QProcess(self)
        proc.finished.connect(self._on_helper_finished)
        proc.errorOccurred.connect(self._on_proc_error)
        self._proc = proc
        if os.environ.get("DEPTHLOCK_TEST_MODE") == "1" and os.environ.get("DEPTHLOCK_SKIP_PKEXEC") == "1":
            proc.start(str(self._helper_bin), [])
        else:
            proc.start("pkexec", [str(self._helper_bin)])
        proc.write(json.dumps(self._pending_appearance).encode("utf-8"))
        proc.closeWriteChannel()

    def _on_helper_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        proc = self._proc
        stderr = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip() if proc else ""
        self._cleanup_proc()

        if self._cancel_requested:
            self._finish(False, "Apply cancelled")
            return

        if exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0:
            if exit_code in (126, 127):
                self._finish(False, "Polkit authorization dismissed or pkexec unavailable")
            elif "Unsupported configuration keys" in stderr and self.helperOutdated:
                self.helperStatusChanged.emit()
                self._finish(False, f"{self.helperOutdatedMessage} ({self.helperInstallCommand})")
            else:
                self._finish(False, stderr or f"Helper failed with exit code {exit_code}")
            return

        self._finish(True, "Applied SDDM changes successfully")

    def _on_proc_error(self, _err: QProcess.ProcessError) -> None:
        if self._cancel_requested:
            return
        msg = self._proc.errorString() if self._proc else "Subprocess failed"
        self._cleanup_proc()
        self._finish(False, msg)

    @pyqtSlot()
    def cancel(self) -> None:
        if not self._applying:
            return
        self._cancel_requested = True
        self._set_status("Cancelling Apply…")
        if self._proc is not None and self._proc.state() != QProcess.ProcessState.NotRunning:
            self._proc.terminate()
            if not self._proc.waitForFinished(1500):
                self._proc.kill()
        else:
            self._finish(False, "Apply cancelled")

    def _cleanup_proc(self) -> None:
        if self._proc is not None:
            self._proc.deleteLater()
            self._proc = None

    def _finish(self, ok: bool, message: str) -> None:
        self._pending_appearance = None
        self._set_status(message)
        self._set_applying(False)
        self.applyCompleted.emit(ok, message)
