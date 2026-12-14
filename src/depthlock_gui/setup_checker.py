from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QProcess, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

MODEL_HASHES: dict[str, str] = {
    "depth-anything-v2-small.onnx": "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c",
    "isnet-general-use.onnx": "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a",
}

REQUIRED_SDDM_FILES = (
    "Main.qml",
    "theme.conf",
    "metadata.desktop",
    "Components/DepthClock.qml",
    "Components/LoginDock.qml",
    "Components/LoginDockView.qml",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class SetupChecker(QObject):
    checksChanged = pyqtSignal()
    busyChanged = pyqtSignal()
    actionCompleted = pyqtSignal(bool, str)

    def __init__(
        self,
        repo_root: Path | None = None,
        model_dir: Path | None = None,
        helper_bin: Path | None = None,
        key_specs_file: Path | None = None,
        policy_file: Path | None = None,
        sddm_theme_dir: Path | None = None,
        shared_cache_dir: Path | None = None,
        hypr_main_file: Path | None = None,
        hypr_include_file: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._repo_root = repo_root or Path(__file__).resolve().parents[2]
        self._model_dir = model_dir or (self._repo_root / "models")
        self._helper_bin = helper_bin or Path("/usr/local/libexec/depthlock-sddm-config")
        self._key_specs_file = key_specs_file or Path("/usr/local/libexec/depthlock-key-specs.json")
        self._policy_file = policy_file or Path("/usr/share/polkit-1/actions/org.depthlock.sddm.configure.policy")
        self._sddm_theme_dir = sddm_theme_dir or Path("/usr/share/sddm/themes/depthlock")
        self._shared_cache_dir = shared_cache_dir or Path("/var/cache/depthlock")
        xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")).expanduser()
        self._hypr_main_file = hypr_main_file or (xdg_cfg / "hypr" / "hyprlock.conf")
        self._hypr_include_file = hypr_include_file or (xdg_cfg / "hypr" / "depthlock.conf")
        self._hash_cache: dict[tuple[str, int, int], bool] = {}
        self._checks: list[dict[str, Any]] = []
        self._proc: QProcess | None = None
        self._busy = False
        self._busy_label = ""
        self.refresh()

    @pyqtProperty("QVariantList", notify=checksChanged)
    def checks(self) -> list[dict[str, Any]]:
        return list(self._checks)

    @pyqtProperty(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @pyqtProperty(str, notify=busyChanged)
    def busyLabel(self) -> str:
        return self._busy_label

    def _find_model_file(self, filename: str) -> Path | None:
        env_model = os.environ.get("DEPTHLOCK_MODEL")
        if env_model and Path(env_model).name == filename and Path(env_model).is_file():
            return Path(env_model)
        repo_cand = self._model_dir / filename
        if repo_cand.is_file():
            return repo_cand
        xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")).expanduser()
        user_cand = xdg_data / "depthlock" / filename
        if user_cand.is_file():
            return user_cand
        return None

    def _verify_model_hash(self, filename: str, path: Path) -> bool:
        try:
            st = path.stat()
        except OSError:
            return False
        cache_key = (str(path), st.st_size, st.st_mtime_ns)
        if cache_key in self._hash_cache:
            return self._hash_cache[cache_key]
        ok = _sha256_file(path) == MODEL_HASHES[filename]
        self._hash_cache[cache_key] = ok
        return ok

    def _check_models(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for fname, action_id, label, optional in (
            ("depth-anything-v2-small.onnx", "download_depth", "Depth Anything V2 Small model", False),
            ("isnet-general-use.onnx", "download_isnet", "ISNet General Use model (optional)", True),
        ):
            found = self._find_model_file(fname)
            cmd = f"./scripts/download-model.sh {'depth' if 'depth' in action_id else 'isnet'}"
            if found is None:
                results.append(
                    {
                        "id": f"model_{action_id}",
                        "title": label,
                        "status": "warn" if optional else "fail",
                        "detail": f"Missing {fname}. Download with verified SHA-256 checksum.",
                        "fixKind": "action",
                        "fixLabel": "Download",
                        "actionId": action_id,
                        "command": cmd,
                    }
                )
            elif not self._verify_model_hash(fname, found):
                results.append(
                    {
                        "id": f"model_{action_id}",
                        "title": label,
                        "status": "fail",
                        "detail": f"Checksum mismatch at {found}. Re-download to repair.",
                        "fixKind": "action",
                        "fixLabel": "Re-download",
                        "actionId": action_id,
                        "command": cmd,
                    }
                )
            else:
                results.append(
                    {
                        "id": f"model_{action_id}",
                        "title": label,
                        "status": "ok",
                        "detail": f"Verified SHA-256 at {found}",
                        "fixKind": "none",
                        "fixLabel": "",
                        "actionId": "",
                        "command": "",
                    }
                )
        return results

    def _check_polkit_helper(self) -> dict[str, Any]:
        cmd = "sudo ./scripts/install-sddm-helper.sh"
        missing = []
        if not self._helper_bin.is_file():
            missing.append(str(self._helper_bin))
        if not self._key_specs_file.is_file():
            missing.append(str(self._key_specs_file))
        if not self._policy_file.is_file():
            missing.append(str(self._policy_file))

        if missing:
            return {
                "id": "polkit_helper",
                "title": "SDDM Polkit helper & key schema",
                "status": "fail",
                "detail": "Missing: " + ", ".join(missing),
                "fixKind": "copy",
                "fixLabel": "Copy Command",
                "actionId": "",
                "command": cmd,
            }

        try:
            schema = json.loads(self._key_specs_file.read_text(encoding="utf-8"))
            if schema.get("schema_version") != 1:
                raise ValueError("schema_version != 1")
            installed_keys = {
                k for k, v in schema.get("keys", {}).items()
                if isinstance(v, dict) and v.get("helper_allowed") is True
            }
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return {
                "id": "polkit_helper",
                "title": "SDDM Polkit helper & key schema",
                "status": "fail",
                "detail": f"Invalid key specs ({exc})",
                "fixKind": "copy",
                "fixLabel": "Copy Command",
                "actionId": "",
                "command": cmd,
            }

        repo_specs_path = self._repo_root / "configs" / "key_specs.json"
        if repo_specs_path.is_file():
            try:
                repo_schema = json.loads(repo_specs_path.read_text(encoding="utf-8"))
                repo_keys = {
                    k for k, v in repo_schema.get("keys", {}).items()
                    if isinstance(v, dict) and v.get("helper_allowed") is True
                }
                if repo_keys - installed_keys:
                    return {
                        "id": "polkit_helper",
                        "title": "SDDM Polkit helper & key schema",
                        "status": "warn",
                        "detail": "The SDDM helper needs updating for the new options. Run the install command below.",
                        "fixKind": "copy",
                        "fixLabel": "Copy Command",
                        "actionId": "",
                        "command": cmd,
                    }
            except (OSError, ValueError, json.JSONDecodeError):
                pass

        return {
            "id": "polkit_helper",
            "title": "SDDM Polkit helper & key schema",
            "status": "ok",
            "detail": f"Installed at {self._helper_bin}",
            "fixKind": "none",
            "fixLabel": "",
            "actionId": "",
            "command": "",
        }

    def _check_sddm_theme(self) -> dict[str, Any]:
        cmd = "sudo ./scripts/install-sddm.sh"
        missing = [rel for rel in REQUIRED_SDDM_FILES if not (self._sddm_theme_dir / rel).is_file()]
        if missing or not self._shared_cache_dir.is_dir():
            parts = []
            if missing:
                parts.append(f"missing theme files ({', '.join(missing)})")
            if not self._shared_cache_dir.is_dir():
                parts.append(f"missing {self._shared_cache_dir}")
            return {
                "id": "sddm_theme",
                "title": "SDDM theme & shared cache",
                "status": "fail",
                "detail": "; ".join(parts),
                "fixKind": "copy",
                "fixLabel": "Copy Command",
                "actionId": "",
                "command": cmd,
            }
        return {
            "id": "sddm_theme",
            "title": "SDDM theme & shared cache",
            "status": "ok",
            "detail": f"All {len(REQUIRED_SDDM_FILES)} theme files and {self._shared_cache_dir} present",
            "fixKind": "none",
            "fixLabel": "",
            "actionId": "",
            "command": "",
        }

    def _check_dependencies(self) -> dict[str, Any]:
        missing_py = [mod for mod in ("numpy", "onnxruntime", "PIL", "PyQt6") if importlib.util.find_spec(mod) is None]
        missing_bin = [b for b in ("hyprlock",) if shutil.which(b) is None]
        if missing_py or missing_bin:
            detail_parts = []
            if missing_py:
                detail_parts.append("Python modules: " + ", ".join(missing_py))
            if missing_bin:
                detail_parts.append("Binaries: " + ", ".join(missing_bin))
            return {
                "id": "dependencies",
                "title": "Python, Qt6 & system dependencies",
                "status": "fail",
                "detail": "Missing " + "; ".join(detail_parts),
                "fixKind": "copy",
                "fixLabel": "Copy Command",
                "actionId": "",
                "command": "sudo pacman -S --needed python-onnxruntime-cpu python-numpy python-pillow python-pyqt6 hyprlock",
            }
        greeter_note = "sddm-greeter-qt6 found" if shutil.which("sddm-greeter-qt6") else "sddm-greeter-qt6 optional"
        return {
            "id": "dependencies",
            "title": "Python, Qt6 & system dependencies",
            "status": "ok",
            "detail": f"numpy, onnxruntime, Pillow, PyQt6, hyprlock ready ({greeter_note})",
            "fixKind": "none",
            "fixLabel": "",
            "actionId": "",
            "command": "",
        }

    def _check_hyprlock_and_watcher(self) -> list[dict[str, Any]]:
        has_inc = False
        if self._hypr_main_file.is_file():
            try:
                has_inc = any(
                    line.strip() == "source = ~/.config/hypr/depthlock.conf"
                    for line in self._hypr_main_file.read_text(encoding="utf-8").splitlines()
                )
            except (OSError, UnicodeDecodeError):
                has_inc = False

        inc_ok = has_inc and self._hypr_include_file.is_file()
        inc_entry = {
            "id": "hyprlock_include",
            "title": "Hyprlock depthlock.conf include",
            "status": "ok" if inc_ok else "warn",
            "detail": f"Sourced in {self._hypr_main_file}" if inc_ok else "Run include setup or click Add Include to source depthlock.conf.",
            "fixKind": "none" if inc_ok else "action",
            "fixLabel": "" if inc_ok else "Add Include",
            "actionId": "" if inc_ok else "add_include",
            "command": "./scripts/install-hyprlock.sh --include-only",
        }

        watcher_active = False
        watcher_detail = "systemd user service not checked"
        if os.environ.get("DEPTHLOCK_TEST_MODE") != "1" and shutil.which("systemctl"):
            try:
                res = subprocess.run(
                    ["systemctl", "--user", "is-active", "depthlock-watch.service"],
                    capture_output=True,
                    text=True,
                    timeout=2.0,
                    check=False,
                )
                state = res.stdout.strip() or "inactive"
                watcher_active = res.returncode == 0
                watcher_detail = f"depthlock-watch.service is {state}"
            except (OSError, subprocess.SubprocessError):
                watcher_detail = "Unable to query systemctl --user"
        else:
            watcher_detail = "Test mode or systemctl unavailable"

        watcher_entry = {
            "id": "watcher_service",
            "title": "Wallpaper watcher service",
            "status": "ok" if watcher_active else "warn",
            "detail": watcher_detail,
            "fixKind": "none" if watcher_active else "action",
            "fixLabel": "" if watcher_active else "Enable & Start",
            "actionId": "" if watcher_active else "enable_watcher",
            "command": "./scripts/install-hyprlock.sh --include-only --enable-service",
        }
        return [inc_entry, watcher_entry]

    @pyqtSlot()
    def refresh(self) -> None:
        items = [
            *self._check_models(),
            self._check_polkit_helper(),
            self._check_sddm_theme(),
            self._check_dependencies(),
            *self._check_hyprlock_and_watcher(),
        ]
        self._checks = items
        self.checksChanged.emit()

    @pyqtSlot(str, result=bool)
    def copyCommand(self, command: str) -> bool:
        app = QGuiApplication.instance()
        if app is not None:
            cb = QGuiApplication.clipboard()
            if cb is not None:
                cb.setText(command)
                return True
        return False

    @pyqtSlot(str)
    def runAction(self, action_id: str) -> None:
        if self._busy:
            return
        if action_id in ("download_depth", "download_isnet"):
            choice = "depth" if action_id == "download_depth" else "isnet"
            script = str(self._repo_root / "scripts" / "download-model.sh")
            self._start_process("Downloading model…", "bash", [script, choice, str(self._model_dir)])
            return
        if action_id == "enable_watcher":
            script = str(self._repo_root / "scripts" / "install-hyprlock.sh")
            self._start_process("Enabling watcher service…", "bash", [script, "--include-only", "--enable-service"])
            return
        if action_id == "add_include":
            self.actionCompleted.emit(False, "Use Lock Screen -> Add Include")

    def _start_process(self, label: str, prog: str, args: list[str]) -> None:
        self._busy = True
        self._busy_label = label
        self.busyChanged.emit()
        proc = QProcess(self)
        proc.finished.connect(self._on_proc_finished)
        proc.errorOccurred.connect(self._on_proc_error)
        self._proc = proc
        proc.start(prog, args)

    def _on_proc_error(self, _err: QProcess.ProcessError) -> None:
        msg = self._proc.errorString() if self._proc else "Process failed"
        self._cleanup_proc()
        self.refresh()
        self.actionCompleted.emit(False, msg)

    def _on_proc_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        proc = self._proc
        stderr = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip() if proc else ""
        self._cleanup_proc()
        self.refresh()
        if exit_status == QProcess.ExitStatus.NormalExit and exit_code == 0:
            self.actionCompleted.emit(True, "Setup step completed")
        else:
            self.actionCompleted.emit(False, stderr or f"Command exited with code {exit_code}")

    def _cleanup_proc(self) -> None:
        if self._proc is not None:
            self._proc.deleteLater()
            self._proc = None
        self._busy = False
        self._busy_label = ""
        self.busyChanged.emit()
