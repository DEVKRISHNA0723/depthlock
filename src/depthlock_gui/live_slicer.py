from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image
from PyQt6.QtCore import QObject, QSize, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage
from PyQt6.QtQuick import QQuickImageProvider

from depthlock.cache import compute_raw_depth_key, get_default_model_path
from depthlock.depth import depth_to_foreground
from depthlock_gui.processor_bridge import get_sddm_cache_root


class LiveSliceImageProvider(QQuickImageProvider):
    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._lock = threading.Lock()
        self._fg_image = QImage(1, 1, QImage.Format.Format_RGBA8888)
        self._fg_image.fill(0)
        self._mask_image = QImage(1, 1, QImage.Format.Format_RGBA8888)
        self._mask_image.fill(0)

    def set_images(self, fg_img: QImage, mask_img: QImage) -> None:
        with self._lock:
            self._fg_image = fg_img
            self._mask_image = mask_img

    def requestImage(self, image_id: str, requested_size: QSize) -> tuple[QImage, QSize]:
        kind = image_id.split("/", 1)[0]
        with self._lock:
            out = self._mask_image if kind == "mask" else self._fg_image
        if requested_size.isValid() and not requested_size.isEmpty():
            out = out.scaled(requested_size)
        return out, out.size()


def _wallpaper_identity(wallpaper_path: str) -> tuple[str, int, int] | str:
    if not wallpaper_path:
        return ""
    try:
        resolved = Path(wallpaper_path).expanduser().resolve()
        st = resolved.stat()
        return (str(resolved), int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        return wallpaper_path


def _compute_slice_arrays(
    raw_key: str,
    bg_img: Image.Image,
    depth_norm: np.ndarray,
    full_width: int,
    near_threshold: float,
    far_threshold: float,
    feather_radius: float,
) -> dict[str, object]:
    t0 = time.perf_counter()
    scale = bg_img.width / max(1, full_width)
    scaled_feather = max(0.0, float(feather_radius) * scale)
    res = depth_to_foreground(
        bg=bg_img,
        depth_norm=depth_norm,
        near_threshold=float(near_threshold),
        far_threshold=float(far_threshold),
        feather_radius=scaled_feather,
    )
    fg_rgba = np.ascontiguousarray(np.asarray(res.foreground, dtype=np.uint8))
    h, w, _ = fg_rgba.shape
    alpha = np.asarray(res.mask, dtype=np.float32)
    mask_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    mask_rgba[:, :, 0] = 239
    mask_rgba[:, :, 1] = 68
    mask_rgba[:, :, 2] = 68
    mask_rgba[:, :, 3] = (alpha * 0.55).clip(0, 255).astype(np.uint8)
    mask_contig = np.ascontiguousarray(mask_rgba)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "raw_key": raw_key,
        "width": w,
        "height": h,
        "fg_bytes": fg_rgba.tobytes(),
        "mask_bytes": mask_contig.tobytes(),
        "elapsed_ms": elapsed_ms,
    }


class LiveSlicer(QObject):
    sliceChanged = pyqtSignal()
    _workerFinished = pyqtSignal(object)

    def __init__(
        self,
        provider: LiveSliceImageProvider,
        cache_root: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._provider = provider
        self._cache_root = get_sddm_cache_root(cache_root)
        self._loaded_dir: Path | None = None
        self._depth_norm: np.ndarray | None = None
        self._bg_img: Image.Image | None = None
        self._bg_url = ""
        self._full_width = 1920
        self._full_height = 1080
        self._rev = 0
        self._available = False
        self._active = False
        self._last_slice_ms = 0.0
        self._raw_key = ""
        self._last_signature: tuple[object, ...] | None = None
        self._perf_monitor: object | None = None
        self._in_flight = False
        self._pending_reslice: tuple[float, float, float] | None = None
        self._active_thread: threading.Thread | None = None
        self._workerFinished.connect(self._on_worker_finished)

    def set_perf_monitor(self, monitor: object | None) -> None:
        self._perf_monitor = monitor

    def invalidate_signature(self) -> None:
        self._last_signature = None

    @pyqtProperty(bool, notify=sliceChanged)
    def available(self) -> bool:
        return self._available

    @pyqtProperty(bool, notify=sliceChanged)
    def active(self) -> bool:
        return self._active

    @pyqtProperty(str, notify=sliceChanged)
    def bgUrl(self) -> str:
        return self._bg_url

    @pyqtProperty(str, notify=sliceChanged)
    def fgUrl(self) -> str:
        return f"image://depthlive/fg/{self._rev}" if self._active else ""

    @pyqtProperty(str, notify=sliceChanged)
    def maskUrl(self) -> str:
        return f"image://depthlive/mask/{self._rev}" if self._active else ""

    @pyqtProperty(float, notify=sliceChanged)
    def lastSliceMs(self) -> float:
        return self._last_slice_ms

    @pyqtProperty(str, notify=sliceChanged)
    def rawKey(self) -> str:
        return self._raw_key

    def _find_cached_raw_dir(self, wall: Path, width: int, height: int) -> tuple[Path | None, str]:
        if not wall.is_file():
            return None, ""
        try:
            model_name = get_default_model_path(mode="depth").name
        except Exception:
            model_name = "depth-anything-v2-small.onnx"
        raw_key = compute_raw_depth_key(wall, width, height, model_name)
        candidate = self._cache_root / ".raw_depth" / raw_key
        if (candidate / "depth_preview.npy").is_file() and (candidate / "bg_preview.jpg").is_file():
            return candidate, raw_key
        return None, raw_key

    def _load_raw_dir(self, raw_dir: Path, width: int, height: int) -> bool:
        if self._loaded_dir == raw_dir and self._depth_norm is not None and self._bg_img is not None:
            self._full_width = width
            self._full_height = height
            return True
        try:
            depth_arr = np.load(raw_dir / "depth_preview.npy").astype(np.float32)
            with Image.open(raw_dir / "bg_preview.jpg") as img:
                bg_rgb = img.convert("RGB")
                bg_rgb.load()
            self._depth_norm = depth_arr
            self._bg_img = bg_rgb
            self._bg_url = QUrl.fromLocalFile(str((raw_dir / "bg_preview.jpg").resolve())).toString()
            self._loaded_dir = raw_dir
            self._full_width = width
            self._full_height = height
            return True
        except (OSError, ValueError):
            self._loaded_dir = None
            self._depth_norm = None
            self._bg_img = None
            self._bg_url = ""
            return False

    def _build_signature(
        self,
        wallpaper_path: str,
        mode: str,
        depth_enabled: bool,
        width: int,
        height: int,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
        sharpen: bool = True,
    ) -> tuple[object, ...]:
        return (
            _wallpaper_identity(wallpaper_path),
            str(mode),
            bool(depth_enabled),
            int(width),
            int(height),
            round(float(near_threshold), 3),
            round(float(far_threshold), 3),
            round(float(feather_radius), 2),
            bool(sharpen),
        )

    def _prepare_sync(
        self,
        wallpaper_path: str,
        mode: str,
        depth_enabled: bool,
        width: int,
        height: int,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
    ) -> bool:
        signature = self._build_signature(
            wallpaper_path,
            mode,
            depth_enabled,
            width,
            height,
            near_threshold,
            far_threshold,
            feather_radius,
        )
        if signature == self._last_signature:
            return False
        self._last_signature = signature

        if not depth_enabled or mode != "depth" or not wallpaper_path:
            changed = self._available or self._active or self._raw_key != ""
            self._available = False
            self._active = False
            self._raw_key = ""
            self._pending_reslice = None
            if changed:
                self.sliceChanged.emit()
            return False

        wall = Path(wallpaper_path).expanduser()
        raw_dir, raw_key = self._find_cached_raw_dir(wall, width, height)
        if raw_dir is None or not self._load_raw_dir(raw_dir, width, height):
            changed = self._available or self._active or self._raw_key != raw_key
            self._available = False
            self._active = False
            self._raw_key = raw_key
            self._pending_reslice = None
            if changed:
                self.sliceChanged.emit()
            return False

        self._available = True
        self._raw_key = raw_key
        return True

    def _apply_slice_result(self, payload: dict[str, object]) -> None:
        w = int(payload["width"])
        h = int(payload["height"])
        fg_bytes = payload["fg_bytes"]
        mask_bytes = payload["mask_bytes"]
        fg_qimg = QImage(fg_bytes, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        mask_qimg = QImage(mask_bytes, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        self._provider.set_images(fg_qimg, mask_qimg)
        self._rev += 1
        self._active = True
        self._last_slice_ms = float(payload["elapsed_ms"])
        self.sliceChanged.emit()

    def _dispatch_worker(self, near_threshold: float, far_threshold: float, feather_radius: float) -> None:
        if not self._available or self._depth_norm is None or self._bg_img is None:
            return
        if self._perf_monitor is not None:
            self._perf_monitor.record_reslice_call()
        self._in_flight = True
        raw_key = self._raw_key
        bg_img = self._bg_img
        depth_norm = self._depth_norm
        full_width = self._full_width
        near_f = float(near_threshold)
        far_f = float(far_threshold)
        feather_f = float(feather_radius)

        def _worker() -> None:
            payload = _compute_slice_arrays(
                raw_key,
                bg_img,
                depth_norm,
                full_width,
                near_f,
                far_f,
                feather_f,
            )
            self._workerFinished.emit(payload)

        t = threading.Thread(target=_worker, daemon=True)
        self._active_thread = t
        t.start()

    @pyqtSlot(object)
    def _on_worker_finished(self, payload: object) -> None:
        self._in_flight = False
        self._active_thread = None
        if isinstance(payload, dict) and self._available and payload.get("raw_key") == self._raw_key:
            self._apply_slice_result(payload)
        if self._pending_reslice is not None and self._available:
            nxt = self._pending_reslice
            self._pending_reslice = None
            self._dispatch_worker(nxt[0], nxt[1], nxt[2])

    @pyqtSlot(str, str, bool, int, int, float, float, float)
    def sync(
        self,
        wallpaper_path: str,
        mode: str,
        depth_enabled: bool,
        width: int,
        height: int,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
    ) -> None:
        if not self._prepare_sync(
            wallpaper_path,
            mode,
            depth_enabled,
            width,
            height,
            near_threshold,
            far_threshold,
            feather_radius,
        ):
            return
        self.reslice(near_threshold, far_threshold, feather_radius)

    @pyqtSlot(str, str, bool, int, int, float, float, float)
    def scheduleSync(
        self,
        wallpaper_path: str,
        mode: str,
        depth_enabled: bool,
        width: int,
        height: int,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
    ) -> None:
        if not self._prepare_sync(
            wallpaper_path,
            mode,
            depth_enabled,
            width,
            height,
            near_threshold,
            far_threshold,
            feather_radius,
        ):
            return
        params = (float(near_threshold), float(far_threshold), float(feather_radius))
        if self._in_flight:
            self._pending_reslice = params
            return
        self._pending_reslice = None
        self._dispatch_worker(params[0], params[1], params[2])

    @pyqtSlot(float, float, float)
    def reslice(
        self,
        near_threshold: float,
        far_threshold: float,
        feather_radius: float,
    ) -> None:
        if not self._available or self._depth_norm is None or self._bg_img is None:
            return
        if self._perf_monitor is not None:
            self._perf_monitor.record_reslice_call()
        payload = _compute_slice_arrays(
            self._raw_key,
            self._bg_img,
            self._depth_norm,
            self._full_width,
            float(near_threshold),
            float(far_threshold),
            float(feather_radius),
        )
        self._apply_slice_result(payload)
