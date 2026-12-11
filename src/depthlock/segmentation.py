"""ONNX salient-object segmentation using ISNet General Use."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

MODEL_INPUT_SIZE = (1024, 1024)
MIN_COVERAGE = 0.01
MAX_COVERAGE = 0.92


@dataclass(frozen=True)
class SegmentationResult:
    """Result of foreground subject segmentation."""

    foreground: Image.Image
    coverage: float
    status: str


def postprocess_prediction(
    pred: np.ndarray,
    bg: Image.Image,
    min_coverage: float = MIN_COVERAGE,
    max_coverage: float = MAX_COVERAGE,
) -> SegmentationResult:
    """Convert raw model prediction array into a validated RGBA foreground image."""
    ma = float(np.max(pred))
    mi = float(np.min(pred))
    if not np.isfinite(ma) or not np.isfinite(mi) or (ma - mi) < 1e-6:
        return SegmentationResult(
            foreground=Image.new("RGBA", bg.size, (0, 0, 0, 0)),
            coverage=0.0,
            status="fallback_empty_mask",
        )

    norm = np.squeeze((pred - mi) / (ma - mi))
    alpha_small = (norm * 255.0).clip(0, 255).astype(np.uint8)
    alpha_img = Image.fromarray(alpha_small, mode="L").resize(bg.size, Image.Resampling.LANCZOS)

    # Suppress faint background haze while preserving anti-aliased subject edges
    alpha_arr = np.asarray(alpha_img, dtype=np.uint8).copy()
    alpha_arr[alpha_arr < 12] = 0
    alpha_arr[alpha_arr > 245] = 255

    coverage = float(np.mean(alpha_arr > 128))
    if coverage < min_coverage or coverage > max_coverage:
        return SegmentationResult(
            foreground=Image.new("RGBA", bg.size, (0, 0, 0, 0)),
            coverage=coverage,
            status=f"fallback_invalid_coverage_{coverage:.3f}",
        )

    fg = bg.convert("RGBA")
    fg.putalpha(Image.fromarray(alpha_arr, mode="L"))
    return SegmentationResult(foreground=fg, coverage=coverage, status="ok")


def segment_foreground(bg: Image.Image, model_path: Path) -> SegmentationResult:
    """Run CPU ONNX inference on bg and return a transparent RGBA foreground cutout."""
    if not model_path.is_file():
        raise FileNotFoundError(
            f"ONNX model not found at {model_path}. Run scripts/download-model.sh first."
        )

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 4))
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(model_path),
        sess_options=opts,
        providers=["CPUExecutionProvider"],
    )

    resized = bg.resize(MODEL_INPUT_SIZE, Image.Resampling.LANCZOS)
    pixels = np.asarray(resized)
    levels = np.arange(256, dtype=np.float64) / max(float(pixels.max()), 1e-6)
    tensor = np.empty((1, 3, MODEL_INPUT_SIZE[1], MODEL_INPUT_SIZE[0]), dtype=np.float32)
    for c in range(3):
        lookup = (levels - 0.5).astype(np.float32)
        tensor[0, c] = lookup[pixels[:, :, c]]

    input_name = session.get_inputs()[0].name
    outputs = session.run(None, {input_name: tensor})
    pred = outputs[0][:, 0, :, :]
    return postprocess_prediction(pred, bg)
