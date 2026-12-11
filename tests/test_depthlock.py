"""Unit tests for depthlock."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from depthlock.cache import (
    GenerationLockedError,
    acquire_generation_lock,
    compute_cache_key,
    resolve_wallpaper_path,
    update_current_symlink,
)
from depthlock.depth import (
    DEFAULT_FAR_THRESHOLD,
    DEFAULT_FEATHER_RADIUS,
    DEFAULT_NEAR_THRESHOLD,
    DepthResult,
    colorize_depth,
    compute_model_input_size,
    depth_to_foreground,
)
from depthlock.processor import build_preview, fit_cover, generate_layers
from depthlock.segmentation import postprocess_prediction
from depthlock.watcher import read_active_wallpaper


class DepthlockTests(unittest.TestCase):
    def test_fit_cover_exact_dimensions(self) -> None:
        img = Image.new("RGB", (800, 1200), (10, 20, 30))
        fitted = fit_cover(img, 1920, 1080)
        self.assertEqual(fitted.size, (1920, 1080))
        self.assertEqual(fitted.mode, "RGB")

    def test_postprocess_empty_mask_fallback(self) -> None:
        bg = Image.new("RGB", (320, 180), (100, 150, 200))
        pred = np.zeros((1, 64, 64), dtype=np.float32)
        res = postprocess_prediction(pred, bg)
        self.assertEqual(res.status, "fallback_empty_mask")
        self.assertEqual(res.foreground.mode, "RGBA")
        self.assertEqual(np.asarray(res.foreground)[:, :, 3].max(), 0)

    def test_postprocess_valid_mask(self) -> None:
        bg = Image.new("RGB", (320, 180), (100, 150, 200))
        pred = np.zeros((1, 64, 64), dtype=np.float32)
        pred[0, 16:48, 20:44] = 1.0
        res = postprocess_prediction(pred, bg)
        self.assertEqual(res.status, "ok")
        self.assertGreater(res.coverage, 0.1)
        alpha = np.asarray(res.foreground)[:, :, 3]
        self.assertEqual(alpha.max(), 255)
        self.assertEqual(alpha.min(), 0)

    def test_depth_input_size_multiple_of_14(self) -> None:
        w, h = compute_model_input_size(1920, 1080, target_short=518)
        self.assertEqual(w % 14, 0)
        self.assertEqual(h % 14, 0)
        self.assertEqual((w, h), (924, 518))

    def test_depth_to_foreground_thresholds(self) -> None:
        bg = Image.new("RGB", (100, 100), (80, 120, 160))
        depth_norm = np.zeros((100, 100), dtype=np.float32)
        depth_norm[50:, :] = 0.8  # bottom half is near
        res = depth_to_foreground(bg, depth_norm, near_threshold=0.5, far_threshold=0.3, feather_radius=0.0)
        self.assertEqual(res.status, "ok")
        self.assertAlmostEqual(res.coverage, 0.5, places=2)
        alpha = np.asarray(res.foreground)[:, :, 3]
        self.assertEqual(alpha[10, 10], 0)
        self.assertEqual(alpha[80, 80], 255)

        color_img = colorize_depth(depth_norm)
        self.assertEqual(color_img.size, (100, 100))
        self.assertEqual(color_img.mode, "RGB")

    def test_cache_key_and_state_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wall = tmp_path / "wall.jpg"
            Image.new("RGB", (100, 100), (255, 0, 0)).save(wall)

            k1 = compute_cache_key(wall, 1920, 1080, "depth-anything-v2-small.onnx", "near=0.35")
            k2 = compute_cache_key(wall, 1920, 1080, "depth-anything-v2-small.onnx", "near=0.35")
            k3 = compute_cache_key(wall, 1920, 1080, "depth-anything-v2-small.onnx", "near=0.50")
            self.assertEqual(k1, k2)
            self.assertNotEqual(k1, k3)

            state_dir = tmp_path / "state"
            state_dir.mkdir()
            (state_dir / "path.txt").write_text(str(wall), encoding="utf-8")
            resolved = resolve_wallpaper_path(state_dir=state_dir)
            self.assertEqual(resolved, wall.resolve())

    def test_build_preview(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "preview.jpg"
            bg = Image.new("RGB", (640, 360), (20, 40, 60))
            fg = Image.new("RGBA", (640, 360), (0, 0, 0, 0))
            build_preview(bg, fg, out)
            self.assertTrue(out.is_file())
            with Image.open(out) as preview:
                self.assertEqual(preview.size, (640, 360))

    def test_v3_full_treeline_defaults(self) -> None:
        self.assertAlmostEqual(DEFAULT_NEAR_THRESHOLD, 0.035)
        self.assertAlmostEqual(DEFAULT_FAR_THRESHOLD, 0.012)
        self.assertAlmostEqual(DEFAULT_FEATHER_RADIUS, 0.4)

    def test_generation_lock_prevents_concurrent_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp) / "cache"
            with acquire_generation_lock(cache_root, blocking=False):
                with self.assertRaises(GenerationLockedError):
                    with acquire_generation_lock(cache_root, blocking=False):
                        pass

    def test_atomic_staging_preserves_current_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cache_root = tmp_path / "cache"
            good_dir = cache_root / "good_entry"
            good_dir.mkdir(parents=True)
            (good_dir / "bg.jpg").write_bytes(b"good-bg")
            (good_dir / "fg.png").write_bytes(b"good-fg")
            update_current_symlink(cache_root, good_dir)

            corrupt_wall = tmp_path / "corrupt.jpg"
            corrupt_wall.write_bytes(b"not-a-valid-image")
            model_path = tmp_path / "depth-anything-v2-small.onnx"
            model_path.write_bytes(b"stub")

            with self.assertRaises(Exception):
                generate_layers(
                    wallpaper_path=corrupt_wall,
                    model_path=model_path,
                    cache_root=cache_root,
                    mode="depth",
                    make_preview=False,
                )

            self.assertEqual((cache_root / "current").resolve(), good_dir.resolve())
            staging_leftovers = list(cache_root.glob(".staging-*"))
            self.assertEqual(staging_leftovers, [])

    def test_cache_hit_and_wallpaper_change_detection(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cache_root = tmp_path / "cache"
            wall1 = tmp_path / "wall1.jpg"
            wall2 = tmp_path / "wall2.jpg"
            Image.new("RGB", (320, 180), (40, 80, 120)).save(wall1)
            Image.new("RGB", (320, 180), (120, 40, 80)).save(wall2)
            model_path = tmp_path / "depth-anything-v2-small.onnx"
            model_path.write_bytes(b"stub")

            def fake_depth(bg, model_path, near_threshold, far_threshold, feather_radius):
                mask = Image.new("L", bg.size, 128)
                fg = bg.convert("RGBA")
                fg.putalpha(mask)
                return DepthResult(
                    depth_norm=np.zeros((bg.height, bg.width), dtype=np.float32),
                    mask=mask,
                    foreground=fg,
                    coverage=0.5,
                    status="ok",
                    raw_min=0.0,
                    raw_max=1.0,
                )

            with patch("depthlock.processor.estimate_depth_foreground", side_effect=fake_depth) as mock_est:
                res1 = generate_layers(wall1, model_path, cache_root, width=320, height=180, make_preview=False)
                self.assertFalse(res1["cache_hit"])
                self.assertEqual(mock_est.call_count, 1)

                res1_hit = generate_layers(wall1, model_path, cache_root, width=320, height=180, make_preview=False)
                self.assertTrue(res1_hit["cache_hit"])
                self.assertEqual(mock_est.call_count, 1)

                res2 = generate_layers(wall2, model_path, cache_root, width=320, height=180, make_preview=False)
                self.assertFalse(res2["cache_hit"])
                self.assertEqual(mock_est.call_count, 2)

                state_dir = tmp_path / "state"
                state_dir.mkdir()
                (state_dir / "path.txt").write_text(str(wall2), encoding="utf-8")
                self.assertEqual(read_active_wallpaper(state_dir), wall2.resolve())


if __name__ == "__main__":
    unittest.main()
