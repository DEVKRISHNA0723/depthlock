"""Monocular depth estimation and thresholded foreground extraction using Depth Anything V2 Small."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageFilter

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
MIN_COVERAGE = 0.01
MAX_COVERAGE = 0.92
DEFAULT_NEAR_THRESHOLD = 0.035
DEFAULT_FAR_THRESHOLD = 0.012
DEFAULT_FEATHER_RADIUS = 0.4


@dataclass(frozen=True)
class DepthResult:
    """Outputs of monocular depth estimation and foreground slicing."""

    depth_norm: np.ndarray  # float32 [H, W] in [0, 1], 1.0 = nearest, 0.0 = farthest
    mask: Image.Image  # L mode [W, H]
    foreground: Image.Image  # RGBA mode [W, H]
    coverage: float
    status: str
    raw_min: float
    raw_max: float


def compute_model_input_size(width: int, height: int, target_short: int = 518) -> tuple[int, int]:
    """Compute aspect-preserving (W, H) multiples of 14 with shorter edge >= target_short."""
    scale = target_short / min(width, height)
    w = max(14, int(round((width * scale) / 14.0)) * 14)
    h = max(14, int(round((height * scale) / 14.0)) * 14)
    return w, h


def colorize_depth(depth_norm: np.ndarray) -> Image.Image:
    """Map normalized depth [0..1] (0=far, 1=near) to an RGB Inferno-like colormap."""
    d = np.clip(depth_norm, 0.0, 1.0)
    # Keyframes: 0.0=dark navy, 0.33=purple, 0.66=orange, 1.0=bright yellow
    xp = np.array([0.0, 0.33, 0.66, 1.0], dtype=np.float32)
    r = np.interp(d, xp, [12.0, 135.0, 240.0, 252.0])
    g = np.interp(d, xp, [16.0, 32.0, 115.0, 248.0])
    b = np.interp(d, xp, [58.0, 130.0, 38.0, 155.0])
    rgb = np.stack([r, g, b], axis=-1).clip(0, 255).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def depth_to_foreground(
    bg: Image.Image,
    depth_norm: np.ndarray,
    near_threshold: float = DEFAULT_NEAR_THRESHOLD,
    far_threshold: float = DEFAULT_FAR_THRESHOLD,
    feather_radius: float = DEFAULT_FEATHER_RADIUS,
    sharpen_edges: bool = True,
    raw_min: float = 0.0,
    raw_max: float = 1.0,
) -> DepthResult:
    """Slice a crisp foreground alpha mask from a normalized depth map (1.0=near)."""
    if far_threshold > near_threshold:
        far_threshold = near_threshold

    span = near_threshold - far_threshold
    if span < 1e-6:
        alpha_f = (depth_norm >= near_threshold).astype(np.float32)
    else:
        t = np.clip((depth_norm - far_threshold) / span, 0.0, 1.0)
        # Smoothstep for natural transition
        alpha_f = t * t * (3.0 - 2.0 * t)

    mask_img = Image.fromarray((alpha_f * 255.0).clip(0, 255).astype(np.uint8), mode="L")
    if sharpen_edges:
        # Tighten soft DPT transitions around rooftops, poles, and wires without blurring
        mask_img = mask_img.filter(ImageFilter.UnsharpMask(radius=2.0, percent=120, threshold=2))
    if feather_radius > 0:
        mask_img = mask_img.filter(ImageFilter.GaussianBlur(radius=feather_radius))

    alpha_arr = np.asarray(mask_img, dtype=np.uint8)
    coverage = float(np.mean(alpha_arr > 128))

    if coverage < MIN_COVERAGE or coverage > MAX_COVERAGE:
        empty = Image.new("RGBA", bg.size, (0, 0, 0, 0))
        return DepthResult(
            depth_norm=depth_norm,
            mask=mask_img,
            foreground=empty,
            coverage=coverage,
            status=f"fallback_invalid_coverage_{coverage:.3f}",
            raw_min=raw_min,
            raw_max=raw_max,
        )

    fg = bg.convert("RGBA")
    fg.putalpha(mask_img)
    return DepthResult(
        depth_norm=depth_norm,
        mask=mask_img,
        foreground=fg,
        coverage=coverage,
        status="ok",
        raw_min=raw_min,
        raw_max=raw_max,
    )


def estimate_depth_foreground(
    bg: Image.Image,
    model_path: Path,
    near_threshold: float = DEFAULT_NEAR_THRESHOLD,
    far_threshold: float = DEFAULT_FAR_THRESHOLD,
    feather_radius: float = DEFAULT_FEATHER_RADIUS,
) -> DepthResult:
    """Run Depth Anything V2 Small ONNX on CPU, unload model, and slice foreground."""
    if not model_path.is_file():
        raise FileNotFoundError(
            f"Depth model not found at {model_path}. Run ./scripts/download-model.sh depth"
        )

    in_w, in_h = compute_model_input_size(bg.width, bg.height, target_short=518)
    resized = bg.convert("RGB").resize((in_w, in_h), Image.Resampling.BICUBIC)
    arr = np.asarray(resized, dtype=np.float32) / 255.0
    arr = (arr - IMAGENET_MEAN) / IMAGENET_STD
    tensor = np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32)

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 4))
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(model_path),
        sess_options=opts,
        providers=["CPUExecutionProvider"],
    )
    try:
        input_name = session.get_inputs()[0].name
        raw_out = session.run(None, {input_name: tensor})[0]
    finally:
        # Ensure model is unloaded promptly after inference
        del session

    pred = np.squeeze(raw_out).astype(np.float32)
    raw_min = float(np.min(pred))
    raw_max = float(np.max(pred))

    if not np.isfinite(raw_min) or not np.isfinite(raw_max) or (raw_max - raw_min) < 1e-6:
        zeros = np.zeros((bg.height, bg.width), dtype=np.float32)
        empty_mask = Image.new("L", bg.size, 0)
        empty_fg = Image.new("RGBA", bg.size, (0, 0, 0, 0))
        return DepthResult(
            depth_norm=zeros,
            mask=empty_mask,
            foreground=empty_fg,
            coverage=0.0,
            status="fallback_empty_depth",
            raw_min=raw_min,
            raw_max=raw_max,
        )

    norm_small = (pred - raw_min) / (raw_max - raw_min)
    norm_img = Image.fromarray(norm_small, mode="F").resize(bg.size, Image.Resampling.BICUBIC)
    depth_norm = np.clip(np.asarray(norm_img, dtype=np.float32), 0.0, 1.0)

    return depth_to_foreground(
        bg=bg,
        depth_norm=depth_norm,
        near_threshold=near_threshold,
        far_threshold=far_threshold,
        feather_radius=feather_radius,
        raw_min=raw_min,
        raw_max=raw_max,
    )
