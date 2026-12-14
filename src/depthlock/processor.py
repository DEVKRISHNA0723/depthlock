"""Image resizing, layer generation, preview compositing, and diagnostics."""

from __future__ import annotations

import json
import os
import resource
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from depthlock.cache import (
    acquire_generation_lock,
    compute_cache_key,
    compute_raw_depth_key,
    get_max_cache_entries,
    prune_cache_entries,
    touch_cache_entry,
    update_current_symlink,
)
from depthlock.depth import (
    DEFAULT_FAR_THRESHOLD,
    DEFAULT_FEATHER_RADIUS,
    DEFAULT_NEAR_THRESHOLD,
    colorize_depth,
    estimate_depth_foreground,
)
from depthlock.segmentation import segment_foreground

DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
RAW_DEPTH_LONG_EDGE = 640


def _compute_preview_size(width: int, height: int, long_edge: int = RAW_DEPTH_LONG_EDGE) -> tuple[int, int]:
    if width >= height:
        pw = min(width, long_edge)
        ph = max(1, int(round(height * (pw / width))))
    else:
        ph = min(height, long_edge)
        pw = max(1, int(round(width * (ph / height))))
    return pw, ph


def _save_raw_depth_preview(
    raw_dir: Path,
    bg: Image.Image,
    depth_norm: np.ndarray,
) -> tuple[Path, Path]:
    pw, ph = _compute_preview_size(bg.width, bg.height)
    bg_small = bg.convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
    depth_img = Image.fromarray(depth_norm.astype(np.float32), mode="F").resize((pw, ph), Image.Resampling.BILINEAR)
    depth_arr = np.clip(np.asarray(depth_img, dtype=np.float32), 0.0, 1.0).astype(np.float16)

    staging = raw_dir.parent / f".staging-{raw_dir.name}-{os.getpid()}"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)
    try:
        bg_small.save(staging / "bg_preview.jpg", "JPEG", quality=90)
        np.save(staging / "depth_preview.npy", depth_arr)
        _promote_staging_dir(staging, raw_dir)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    return raw_dir / "depth_preview.npy", raw_dir / "bg_preview.jpg"


def _copy_raw_preview_next_to_layers(raw_dir: Path, target_dir: Path) -> None:
    depth_src = raw_dir / "depth_preview.npy"
    bg_src = raw_dir / "bg_preview.jpg"
    if depth_src.is_file() and bg_src.is_file():
        shutil.copy2(depth_src, target_dir / "depth_preview.npy")
        shutil.copy2(bg_src, target_dir / "bg_preview.jpg")


def fit_cover(img: Image.Image, width: int, height: int) -> Image.Image:
    """Center-crop and scale image to exact target dimensions without distortion."""
    rgb = ImageOps.exif_transpose(img).convert("RGB")
    return ImageOps.fit(rgb, (width, height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/TTF/GoogleSansFlex-Bold.ttf",
        "/usr/share/fonts/TTF/GoogleSans-Bold.ttf",
        "/usr/share/fonts/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/liberation/LiberationSans-Bold.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def build_preview(
    bg: Image.Image,
    fg: Image.Image,
    out_path: Path,
    clock_y_ratio: float = 0.42,
) -> None:
    """Composite background -> sample iOS-style clock -> foreground subject."""
    canvas = bg.convert("RGBA")
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    now = datetime.now()
    time_text = now.strftime("%H:%M")
    date_text = now.strftime("%A, %B %d")

    clock_font = _load_font(max(48, int(canvas.height * 0.22)))
    date_font = _load_font(max(16, int(canvas.height * 0.032)))

    cx = canvas.width // 2
    clock_y = int(canvas.height * clock_y_ratio)
    date_y = int(clock_y - canvas.height * 0.14)

    draw.text((cx, date_y), date_text, font=date_font, fill=(245, 245, 250, 230), anchor="mm")
    draw.text((cx, clock_y), time_text, font=clock_font, fill=(255, 255, 255, 240), anchor="mm")

    composed = Image.alpha_composite(canvas, overlay)
    composed = Image.alpha_composite(composed, fg)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    composed.convert("RGB").save(out_path, "JPEG", quality=92)


def _make_checkerboard(width: int, height: int, tile: int = 20) -> Image.Image:
    cb = np.zeros((height, width, 3), dtype=np.uint8)
    yy, xx = np.indices((height, width))
    squares = ((xx // tile) + (yy // tile)) % 2
    cb[squares == 0] = [200, 200, 200]
    cb[squares == 1] = [120, 120, 120]
    return Image.fromarray(cb, "RGB").convert("RGBA")


def save_diagnostics(
    diag_dir: Path,
    bg: Image.Image,
    fg: Image.Image,
    mask: Image.Image,
    preview_path: Path,
    depth_norm: np.ndarray | None = None,
) -> dict[str, str]:
    """Save full visual diagnostics for inspection."""
    diag_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}

    orig_p = diag_dir / "1_original.jpg"
    bg.save(orig_p, "JPEG", quality=92)
    paths["original"] = str(orig_p)

    if depth_norm is not None:
        d_gray = Image.fromarray((depth_norm * 255.0).clip(0, 255).astype(np.uint8), mode="L")
        d_gray_p = diag_dir / "2_depth_gray.png"
        d_gray.save(d_gray_p)
        paths["depth_gray"] = str(d_gray_p)

        d_color = colorize_depth(depth_norm)
        d_color_p = diag_dir / "3_depth_color.png"
        d_color.save(d_color_p)
        paths["depth_color"] = str(d_color_p)

    mask_p = diag_dir / "4_fg_mask.png"
    mask.save(mask_p)
    paths["fg_mask"] = str(mask_p)

    mask_arr = np.asarray(mask, dtype=np.uint8)
    red_arr = np.zeros((bg.height, bg.width, 4), dtype=np.uint8)
    red_arr[:, :, 0] = 255
    red_arr[:, :, 3] = (mask_arr.astype(np.float32) * 0.65).astype(np.uint8)
    overlay_p = diag_dir / "5_mask_overlay.jpg"
    Image.alpha_composite(bg.convert("RGBA"), Image.fromarray(red_arr, "RGBA")).convert("RGB").save(
        overlay_p, "JPEG", quality=92
    )
    paths["mask_overlay"] = str(overlay_p)

    fg_p = diag_dir / "6_fg.png"
    fg.save(fg_p, "PNG", optimize=False)
    paths["fg_png"] = str(fg_p)

    cb = _make_checkerboard(bg.width, bg.height)
    cb_p = diag_dir / "7_fg_checkerboard.png"
    Image.alpha_composite(cb, fg).convert("RGB").save(cb_p)
    paths["fg_checkerboard"] = str(cb_p)

    comp_p = diag_dir / "8_composite_preview.jpg"
    if preview_path.is_file():
        shutil.copy2(preview_path, comp_p)
    else:
        build_preview(bg, fg, comp_p)
    paths["composite_preview"] = str(comp_p)

    return paths


def _is_valid_cache_entry(cache_dir: Path) -> bool:
    """Return True if cache_dir contains non-empty bg.jpg and fg.png."""
    bg_path = cache_dir / "bg.jpg"
    fg_path = cache_dir / "fg.png"
    return (
        bg_path.is_file()
        and fg_path.is_file()
        and bg_path.stat().st_size > 0
        and fg_path.stat().st_size > 0
    )


def _promote_staging_dir(staging_dir: Path, cache_dir: Path) -> None:
    """Atomically replace cache_dir with staging_dir on the same filesystem."""
    if not cache_dir.exists():
        os.replace(staging_dir, cache_dir)
        return
    old_dir = cache_dir.parent / f".old-{cache_dir.name}-{os.getpid()}"
    if old_dir.exists():
        shutil.rmtree(old_dir, ignore_errors=True)
    os.replace(cache_dir, old_dir)
    try:
        os.replace(staging_dir, cache_dir)
    except Exception:
        if not cache_dir.exists() and old_dir.exists():
            os.replace(old_dir, cache_dir)
        raise
    finally:
        if old_dir.exists():
            shutil.rmtree(old_dir, ignore_errors=True)


def generate_layers(
    wallpaper_path: Path,
    model_path: Path,
    cache_root: Path,
    mode: str = "depth",
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    near_threshold: float = DEFAULT_NEAR_THRESHOLD,
    far_threshold: float = DEFAULT_FAR_THRESHOLD,
    feather_radius: float = DEFAULT_FEATHER_RADIUS,
    force: bool = False,
    make_preview: bool = True,
    preview_copy_path: Path | None = None,
    diagnostics_dir: Path | None = None,
    lock_blocking: bool = True,
    max_cache_entries: int | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not wallpaper_path.is_file():
        raise FileNotFoundError(f"Wallpaper file does not exist: {wallpaper_path}")
    resolved_max_entries = get_max_cache_entries(max_cache_entries)

    settings = (
        f"mode={mode}:near={near_threshold:.3f}:far={far_threshold:.3f}:feather={feather_radius:.2f}"
        if mode == "depth"
        else f"mode={mode}"
    )
    cache_key = compute_cache_key(wallpaper_path, width, height, model_path.name, settings=settings)
    cache_dir = cache_root / cache_key
    raw_depth_root = cache_root / ".raw_depth"
    raw_depth_key = compute_raw_depth_key(wallpaper_path, width, height, model_path.name)
    raw_depth_dir = raw_depth_root / raw_depth_key

    with acquire_generation_lock(cache_root, blocking=lock_blocking):
        bg_path = cache_dir / "bg.jpg"
        fg_path = cache_dir / "fg.png"
        preview_path = cache_dir / "preview.jpg"

        if not force and diagnostics_dir is None and _is_valid_cache_entry(cache_dir):
            if mode == "depth" and raw_depth_dir.is_dir():
                touch_cache_entry(raw_depth_dir)
                prune_cache_entries(raw_depth_root, max_entries=resolved_max_entries)
            if make_preview and not preview_path.is_file():
                with Image.open(bg_path) as bg_img, Image.open(fg_path) as fg_img:
                    build_preview(bg_img, fg_img, preview_path)
            if make_preview and preview_copy_path and preview_path.is_file():
                preview_copy_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(preview_path, preview_copy_path)
            update_current_symlink(cache_root, cache_dir)
            touch_cache_entry(cache_dir)
            prune_cache_entries(cache_root, max_entries=resolved_max_entries)
            elapsed = time.perf_counter() - t0
            return {
                "cache_hit": True,
                "mode": mode,
                "cache_dir": str(cache_dir),
                "raw_depth_dir": str(raw_depth_dir) if raw_depth_dir.is_dir() else None,
                "bg_path": str(bg_path),
                "fg_path": str(fg_path),
                "preview_path": str(preview_path) if make_preview else None,
                "elapsed_seconds": round(elapsed, 4),
            }

        staging_dir = cache_root / f".staging-{cache_key}-{os.getpid()}"
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        staging_dir.mkdir(parents=True, exist_ok=True)

        try:
            with Image.open(wallpaper_path) as src:
                bg = fit_cover(src, width, height)

            depth_norm: np.ndarray | None = None
            extra_meta: dict[str, Any] = {}

            if mode == "depth":
                cached_raw_depth = raw_depth_dir / "depth_preview.npy"
                d_res = estimate_depth_foreground(
                    bg=bg,
                    model_path=model_path,
                    near_threshold=near_threshold,
                    far_threshold=far_threshold,
                    feather_radius=feather_radius,
                )
                fg = d_res.foreground
                mask_img = d_res.mask
                coverage = d_res.coverage
                status = d_res.status
                depth_norm = d_res.depth_norm
                if force or not cached_raw_depth.is_file() or not (raw_depth_dir / "bg_preview.jpg").is_file():
                    raw_depth_root.mkdir(parents=True, exist_ok=True)
                    _save_raw_depth_preview(raw_depth_dir, bg, depth_norm)
                touch_cache_entry(raw_depth_dir)
                prune_cache_entries(raw_depth_root, max_entries=resolved_max_entries)
                _copy_raw_preview_next_to_layers(raw_depth_dir, staging_dir)
                extra_meta = {
                    "near_threshold": near_threshold,
                    "far_threshold": far_threshold,
                    "feather_radius": feather_radius,
                    "raw_depth_min": round(d_res.raw_min, 4),
                    "raw_depth_max": round(d_res.raw_max, 4),
                    "raw_depth_dir": str(raw_depth_dir),
                }
            else:
                s_res = segment_foreground(bg, model_path)
                fg = s_res.foreground
                mask_img = fg.getchannel("A")
                coverage = s_res.coverage
                status = s_res.status

            staged_bg = staging_dir / "bg.jpg"
            staged_fg = staging_dir / "fg.png"
            staged_preview = staging_dir / "preview.jpg"
            staged_meta = staging_dir / "meta.json"

            bg.save(staged_bg, "JPEG", quality=95)
            fg.save(staged_fg, "PNG", optimize=False)

            if not _is_valid_cache_entry(staging_dir):
                raise RuntimeError("Generated layer files are missing or empty after save")

            if make_preview:
                build_preview(bg, fg, staged_preview)

            diag_paths = None
            if diagnostics_dir is not None:
                diag_paths = save_diagnostics(
                    diagnostics_dir, bg, fg, mask_img, staged_preview, depth_norm=depth_norm
                )

            elapsed = time.perf_counter() - t0
            peak_rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0

            meta: dict[str, Any] = {
                "cache_hit": False,
                "mode": mode,
                "source": str(wallpaper_path),
                "cache_key": cache_key,
                "cache_dir": str(cache_dir),
                "bg_path": str(bg_path),
                "fg_path": str(fg_path),
                "preview_path": str(preview_path) if make_preview else None,
                "resolution": f"{width}x{height}",
                "model": model_path.name,
                "status": status,
                "foreground_coverage": round(coverage, 4),
                "elapsed_seconds": round(elapsed, 3),
                "peak_rss_mb": round(peak_rss_mb, 1),
                **extra_meta,
            }
            if diag_paths is not None:
                meta["diagnostics"] = diag_paths

            staged_meta.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
            _promote_staging_dir(staging_dir, cache_dir)
            update_current_symlink(cache_root, cache_dir)
            touch_cache_entry(cache_dir)
            prune_cache_entries(cache_root, max_entries=resolved_max_entries)

            if make_preview and preview_copy_path and preview_path.is_file():
                preview_copy_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(preview_path, preview_copy_path)

            return meta
        finally:
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
