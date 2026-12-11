#!/usr/bin/env python3
"""Diagnostic and rembg-validation script for ISNet General Use ONNX."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from depthlock.processor import fit_cover  # noqa: E402
from depthlock.segmentation import segment_foreground  # noqa: E402

MODEL_PATH = PROJECT_ROOT / "models" / "isnet-general-use.onnx"
OUT_ROOT = PROJECT_ROOT / "previews" / "debug"

WALLPAPERS = [
    Path("/home/dev/Pictures/Wallpapers/wallhaven-ly298y.jpg"),
    Path("/home/dev/Pictures/Wallpapers/wallhaven-w5m1y7.jpg"),
    Path("/home/dev/Pictures/Wallpapers/wallhaven-5ymp23.jpg"),
]


def rembg_reference_predict(session: ort.InferenceSession, img: Image.Image) -> tuple[np.ndarray, Image.Image]:
    """Verbatim rembg BaseSession.normalize + DisSession.predict implementation."""
    im = img.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
    pixels = np.asarray(im)
    levels = np.arange(256, dtype=np.float64) / max(pixels.max(), 1e-6)
    tensor = np.empty((1, 3, im.height, im.width), dtype=np.float32)
    for c in range(3):
        lookup = ((levels - 0.5) / 1.0).astype(np.float32)
        tensor[0, c] = lookup[pixels[:, :, c]]

    ort_outs = session.run(None, {session.get_inputs()[0].name: tensor})
    pred = ort_outs[0][:, 0, :, :]
    raw_2d = np.squeeze(pred).copy()

    ma = np.max(pred)
    mi = np.min(pred)
    norm_pred = (pred - mi) / (ma - mi)
    norm_pred = np.squeeze(norm_pred)

    mask = Image.fromarray((norm_pred * 255).astype("uint8"), mode="L")
    mask = mask.resize(img.size, Image.Resampling.LANCZOS)
    return raw_2d, mask


def make_checkerboard(width: int, height: int, tile: int = 20) -> Image.Image:
    cb = np.zeros((height, width, 3), dtype=np.uint8)
    yy, xx = np.indices((height, width))
    squares = ((xx // tile) + (yy // tile)) % 2
    cb[squares == 0] = [200, 200, 200]
    cb[squares == 1] = [120, 120, 120]
    return Image.fromarray(cb, "RGB").convert("RGBA")


def main() -> None:
    session = ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])
    report = []

    for wall in WALLPAPERS:
        out_dir = OUT_ROOT / wall.stem
        out_dir.mkdir(parents=True, exist_ok=True)

        with Image.open(wall) as src:
            bg = fit_cover(src, 1920, 1080)

        # 1. Original (1920x1080)
        bg.save(out_dir / "1_original.jpg", "JPEG", quality=92)

        # Reference rembg prediction
        raw_2d, ref_mask = rembg_reference_predict(session, bg)

        # 2. Raw model output visualized (direct [0, 1] -> [0, 255])
        raw_vis = Image.fromarray((np.clip(raw_2d, 0.0, 1.0) * 255.0).astype(np.uint8), mode="L").resize(
            bg.size, Image.Resampling.LANCZOS
        )
        raw_vis.save(out_dir / "2_raw_output.png")

        # 3. Normalized grayscale mask
        ref_mask.save(out_dir / "3_norm_mask.png")
        mask_arr = np.asarray(ref_mask, dtype=np.uint8)

        # 4. Mask overlay in red on original
        red_arr = np.zeros((bg.height, bg.width, 4), dtype=np.uint8)
        red_arr[:, :, 0] = 255
        red_arr[:, :, 3] = (mask_arr.astype(np.float32) * 0.65).astype(np.uint8)
        Image.alpha_composite(bg.convert("RGBA"), Image.fromarray(red_arr, "RGBA")).convert("RGB").save(
            out_dir / "4_overlay.jpg", "JPEG", quality=92
        )

        # 5. Transparent foreground on checkerboard (using ref_mask directly)
        fg_raw = bg.convert("RGBA")
        fg_raw.putalpha(ref_mask)
        cb = make_checkerboard(bg.width, bg.height)
        Image.alpha_composite(cb, fg_raw).convert("RGB").save(out_dir / "5_checkerboard.png")

        # Compare against depthlock.segmentation.segment_foreground
        dl_res = segment_foreground(bg, MODEL_PATH)
        dl_alpha = np.asarray(dl_res.foreground)[:, :, 3]
        diff_vs_ref = np.abs(dl_alpha.astype(np.int16) - mask_arr.astype(np.int16))

        ys, xs = np.where(mask_arr > 128)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) > 0 else None

        entry = {
            "wallpaper": str(wall),
            "out_dir": str(out_dir),
            "raw_pred": {
                "min": round(float(raw_2d.min()), 6),
                "max": round(float(raw_2d.max()), 6),
                "mean": round(float(raw_2d.mean()), 6),
                "std": round(float(raw_2d.std()), 6),
            },
            "norm_mask_u8": {
                "min": int(mask_arr.min()),
                "max": int(mask_arr.max()),
                "mean": round(float(mask_arr.mean()), 2),
                "std": round(float(mask_arr.std()), 2),
                "coverage_gt128": round(float(np.mean(mask_arr > 128)), 4),
                "coverage_gt0": round(float(np.mean(mask_arr > 0)), 4),
                "bbox_gt128": bbox,
            },
            "depthlock_vs_rembg": {
                "depthlock_status": dl_res.status,
                "max_abs_diff_u8": int(diff_vs_ref.max()),
                "mean_abs_diff_u8": round(float(diff_vs_ref.mean()), 3),
            },
        }
        report.append(entry)

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
