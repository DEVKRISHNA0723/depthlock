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
    prune_cache_entries,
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
from depthlock.publisher import (
    is_shared_cache_ready,
    publish_fallback_wallpaper,
    publish_pair_to_shared_cache,
)
from depthlock.segmentation import postprocess_prediction
from depthlock.watcher import main as watcher_main, read_active_wallpaper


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

    def test_shared_cache_atomic_publish_and_prune(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shared_root = tmp_path / "shared"

            for idx in range(4):
                src_dir = tmp_path / f"src_{idx}"
                src_dir.mkdir()
                bg = src_dir / "bg.jpg"
                fg = src_dir / "fg.png"
                Image.new("RGB", (64, 36), (idx * 50, 100, 150)).save(bg)
                Image.new("RGBA", (64, 36), (0, 0, 0, 0)).save(fg)
                publish_pair_to_shared_cache(
                    bg, fg, shared_root, entry_key=f"entry_{idx}", keep_entries=3
                )

            self.assertTrue(is_shared_cache_ready(shared_root))
            self.assertEqual((shared_root / "current").resolve().name, "entry_3")
            remaining = [p.name for p in (shared_root / "entries").iterdir() if p.is_dir()]
            self.assertIn("entry_3", remaining)
            self.assertLessEqual(len(remaining), 3)
            self.assertEqual((shared_root / "current" / "bg.jpg").stat().st_mode & 0o777, 0o640)

    def test_shared_cache_preserves_previous_on_publish_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shared_root = tmp_path / "shared"
            bg = tmp_path / "bg.jpg"
            fg = tmp_path / "fg.png"
            Image.new("RGB", (64, 36), (10, 20, 30)).save(bg)
            Image.new("RGBA", (64, 36), (0, 0, 0, 0)).save(fg)
            publish_pair_to_shared_cache(bg, fg, shared_root, entry_key="good_entry")

            with self.assertRaises(FileNotFoundError):
                publish_pair_to_shared_cache(
                    tmp_path / "missing.jpg", fg, shared_root, entry_key="bad_entry"
                )

            self.assertEqual((shared_root / "current").resolve().name, "good_entry")
            self.assertTrue(is_shared_cache_ready(shared_root))

    def test_shared_cache_fallback_and_spaces_in_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shared_root = tmp_path / "shared"
            wall = tmp_path / "my test wallpaper.jpg"
            Image.new("RGB", (400, 300), (20, 90, 140)).save(wall)

            publish_fallback_wallpaper(wall, shared_root, width=320, height=180)
            self.assertTrue(is_shared_cache_ready(shared_root))
            with Image.open(shared_root / "current" / "bg.jpg") as bg_out:
                self.assertEqual(bg_out.size, (320, 180))
            with Image.open(shared_root / "current" / "fg.png") as fg_out:
                self.assertEqual(fg_out.size, (320, 180))
                self.assertEqual(fg_out.mode, "RGBA")
                self.assertEqual(np.asarray(fg_out)[:, :, 3].max(), 0)

    def test_watcher_publishes_to_shared_cache_and_falls_back(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            state_dir = tmp_path / "state"
            cache_dir = tmp_path / "user_cache"
            shared_dir = tmp_path / "shared_cache"
            state_dir.mkdir()
            wall = tmp_path / "space wall.jpg"
            Image.new("RGB", (320, 180), (50, 100, 150)).save(wall)
            (state_dir / "path.txt").write_text(str(wall), encoding="utf-8")

            # 1. Generation fails on empty shared cache -> fallback wallpaper published
            with patch(
                "depthlock.watcher.run_generation_subprocess",
                return_value=(False, {"error": "mock failure"}),
            ):
                rc = watcher_main(
                    [
                        "--once",
                        "--state-dir",
                        str(state_dir),
                        "--cache-dir",
                        str(cache_dir),
                        "--shared-cache-dir",
                        str(shared_dir),
                        "--width",
                        "320",
                        "--height",
                        "180",
                    ]
                )
            self.assertEqual(rc, 1)
            self.assertTrue(is_shared_cache_ready(shared_dir))
            fallback_target = (shared_dir / "current").resolve()

            # 2. Generation succeeds -> atomic switch to generated pair
            gen_dir = cache_dir / "entry_abc"
            gen_dir.mkdir(parents=True)
            bg_gen = gen_dir / "bg.jpg"
            fg_gen = gen_dir / "fg.png"
            Image.new("RGB", (320, 180), (200, 10, 10)).save(bg_gen)
            Image.new("RGBA", (320, 180), (200, 10, 10, 255)).save(fg_gen)
            with patch(
                "depthlock.watcher.run_generation_subprocess",
                return_value=(
                    True,
                    {
                        "cache_key": "entry_abc",
                        "bg_path": str(bg_gen),
                        "fg_path": str(fg_gen),
                        "cache_hit": False,
                    },
                ),
            ):
                rc2 = watcher_main(
                    [
                        "--once",
                        "--state-dir",
                        str(state_dir),
                        "--cache-dir",
                        str(cache_dir),
                        "--shared-cache-dir",
                        str(shared_dir),
                    ]
                )
            self.assertEqual(rc2, 0)
            self.assertNotEqual((shared_dir / "current").resolve(), fallback_target)
            self.assertEqual((shared_dir / "current").resolve().name, "entry_abc")

            # 3. Subsequent failure preserves existing successful shared pair
            with patch(
                "depthlock.watcher.run_generation_subprocess",
                return_value=(False, {"error": "mock failure 2"}),
            ):
                rc3 = watcher_main(
                    [
                        "--once",
                        "--state-dir",
                        str(state_dir),
                        "--cache-dir",
                        str(cache_dir),
                        "--shared-cache-dir",
                        str(shared_dir),
                    ]
                )
            self.assertEqual(rc3, 1)
            self.assertEqual((shared_dir / "current").resolve().name, "entry_abc")

    def test_installer_and_rollback_exact_backup_restoration(self) -> None:
        import os
        import subprocess

        repo_root = Path(__file__).resolve().parents[1]
        install_sh = repo_root / "scripts" / "install-sddm.sh"
        restore_sh = repo_root / "scripts" / "restore-sddm.sh"

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            conf_file = tmp_path / "etc" / "sddm.conf.d" / "theme.conf"
            conf_file.parent.mkdir(parents=True)
            original_content = (
                "[General]\n"
                "    InputMethod=\n"
                "    # Custom comment preserved\n\n"
                "[Theme]\n"
                "    Current=sddm-astronaut-theme\n"
                "    CursorTheme=breeze_cursors\n"
            )
            conf_file.write_text(original_content, encoding="utf-8")

            env = os.environ.copy()
            env.update(
                {
                    "DEPTHLOCK_TEST_MODE": "1",
                    "DEPTHLOCK_CONF_FILE": str(conf_file),
                    "DEPTHLOCK_STATE_DIR": str(tmp_path / "state"),
                    "DEPTHLOCK_THEME_DST": str(tmp_path / "themes" / "depthlock"),
                    "DEPTHLOCK_SHARED_CACHE": str(tmp_path / "shared_cache"),
                }
            )

            r1 = subprocess.run(["bash", str(install_sh)], env=env, capture_output=True, text=True, check=True)
            self.assertIn("Current=depthlock", conf_file.read_text(encoding="utf-8"))
            self.assertIn("systemctl --user restart depthlock-watch.service", r1.stdout)
            theme_dst = tmp_path / "themes" / "depthlock"
            self.assertTrue((theme_dst / "Components" / "LoginDockView.qml").is_file())
            user_conf = theme_dst / "theme.conf.user"
            user_conf.write_text("[General]\nFont=Inter\n", encoding="utf-8")
            backups_after_1 = list((tmp_path / "state" / "backups").glob("theme.conf.bak.*"))
            self.assertEqual(len(backups_after_1), 1)

            subprocess.run(["bash", str(install_sh)], env=env, capture_output=True, text=True, check=True)
            self.assertTrue(user_conf.is_file())
            self.assertEqual(user_conf.read_text(encoding="utf-8"), "[General]\nFont=Inter\n")
            backups_after_2 = list((tmp_path / "state" / "backups").glob("theme.conf.bak.*"))
            self.assertEqual(len(backups_after_2), 2)

            # Rollback must restore exact original content and keep all historical backups
            subprocess.run(["bash", str(restore_sh)], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(conf_file.read_text(encoding="utf-8"), original_content)
            self.assertEqual(len(list((tmp_path / "state" / "backups").glob("theme.conf.bak.*"))), 2)

            (tmp_path / "state" / "last-backup-ref").write_text("/nonexistent/backup.conf\n", encoding="utf-8")
            r_bad = subprocess.run(["bash", str(restore_sh)], env=env, capture_output=True, text=True, check=False)
            self.assertNotEqual(r_bad.returncode, 0)
            self.assertEqual(conf_file.read_text(encoding="utf-8"), original_content)

    def test_lru_cache_pruning_protects_current_and_refreshes_hit(self) -> None:
        import os
        import time
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cache_root = tmp_path / "cache"
            model_path = tmp_path / "depth-anything-v2-small.onnx"
            model_path.write_bytes(b"stub")
            walls = []
            for idx in range(4):
                w = tmp_path / f"w_{idx}.jpg"
                Image.new("RGB", (120, 80), (idx * 60, 40, 80)).save(w)
                walls.append(w)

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

            with patch("depthlock.processor.estimate_depth_foreground", side_effect=fake_depth):
                keys = []
                for idx, w in enumerate(walls):
                    res = generate_layers(
                        w,
                        model_path,
                        cache_root,
                        width=120,
                        height=80,
                        make_preview=False,
                        max_cache_entries=10,
                    )
                    entry_dir = Path(res["cache_dir"])
                    os.utime(entry_dir, (1000 + idx * 10, 1000 + idx * 10))
                    keys.append(entry_dir)

                hit_res = generate_layers(
                    walls[0],
                    model_path,
                    cache_root,
                    width=120,
                    height=80,
                    make_preview=False,
                    max_cache_entries=2,
                )
                self.assertTrue(hit_res["cache_hit"])

            remaining = [p for p in cache_root.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith(".")]
            self.assertEqual(len(remaining), 2)
            self.assertIn(keys[0], remaining)
            self.assertIn(keys[3], remaining)

            removed = prune_cache_entries(cache_root, max_entries=1)
            self.assertEqual(len(removed), 1)
            self.assertEqual((cache_root / "current").resolve(), keys[0].resolve())

    def test_hyprlock_install_and_restore_scripts_in_temp_home(self) -> None:
        import os
        import subprocess

        repo_root = Path(__file__).resolve().parents[1]
        install_sh = repo_root / "scripts" / "install-hyprlock.sh"
        restore_sh = repo_root / "scripts" / "restore-hyprlock.sh"

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_home = tmp_path / "config"
            hypr_conf = cfg_home / "hypr" / "hyprlock.conf"
            hypr_conf.parent.mkdir(parents=True)
            hypr_conf.write_text("# original hyprlock\n", encoding="utf-8")

            env = os.environ.copy()
            env.update(
                {
                    "HOME": str(tmp_path / "home"),
                    "XDG_CONFIG_HOME": str(cfg_home),
                    "DEPTHLOCK_TEST_MODE": "1",
                }
            )
            subprocess.run(["bash", str(install_sh), "--enable-service"], env=env, check=True, capture_output=True, text=True)
            self.assertIn("depthlock", hypr_conf.read_text(encoding="utf-8"))
            svc_file = cfg_home / "systemd" / "user" / "depthlock-watch.service"
            self.assertTrue(svc_file.is_file())
            self.assertNotIn("%h/dev/depthlock", svc_file.read_text(encoding="utf-8"))

            subprocess.run(["bash", str(restore_sh)], env=env, check=True, capture_output=True, text=True)
            self.assertEqual(hypr_conf.read_text(encoding="utf-8"), "# original hyprlock\n")

    def test_raw_depth_preview_saved_and_content_hashed(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            cache_root = t / "cache"
            wall = t / "wall.jpg"
            Image.new("RGB", (800, 450), (20, 60, 120)).save(wall)
            model_path = t / "depth-anything-v2-small.onnx"
            model_path.write_bytes(b"stub")

            def fake_depth(bg, model_path, near_threshold, far_threshold, feather_radius):
                mask = Image.new("L", bg.size, 200)
                fg = bg.convert("RGBA")
                fg.putalpha(mask)
                depth_norm = np.linspace(0.0, 1.0, bg.width * bg.height, dtype=np.float32).reshape(bg.height, bg.width)
                return DepthResult(
                    depth_norm=depth_norm,
                    mask=mask,
                    foreground=fg,
                    coverage=0.5,
                    status="ok",
                    raw_min=0.0,
                    raw_max=1.0,
                )

            with patch("depthlock.processor.estimate_depth_foreground", side_effect=fake_depth):
                res = generate_layers(wall, model_path, cache_root, width=1920, height=1080, make_preview=False)

            entry_dir = Path(res["cache_dir"])
            self.assertTrue((entry_dir / "depth_preview.npy").is_file())
            self.assertTrue((entry_dir / "bg_preview.jpg").is_file())
            arr = np.load(entry_dir / "depth_preview.npy")
            self.assertEqual(arr.dtype, np.float16)
            self.assertEqual(arr.shape, (360, 640))
            raw_dir = Path(res["raw_depth_dir"])
            self.assertTrue((raw_dir / "depth_preview.npy").is_file())

    def test_hyprlock_include_only_mode_idempotent_and_reversible(self) -> None:
        import os
        import subprocess

        repo_root = Path(__file__).resolve().parents[1]
        install_sh = repo_root / "scripts" / "install-hyprlock.sh"
        restore_sh = repo_root / "scripts" / "restore-hyprlock.sh"

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_home = tmp_path / "config"
            hypr_conf = cfg_home / "hypr" / "hyprlock.conf"
            hypr_conf.parent.mkdir(parents=True)
            hypr_conf.write_text("# user custom hyprlock\n", encoding="utf-8")

            env = os.environ.copy()
            env.update(
                {
                    "HOME": str(tmp_path / "home"),
                    "XDG_CONFIG_HOME": str(cfg_home),
                    "DEPTHLOCK_TEST_MODE": "1",
                }
            )
            subprocess.run(["bash", str(install_sh), "--include-only"], env=env, check=True)
            subprocess.run(["bash", str(install_sh), "--include-only"], env=env, check=True)

            text = hypr_conf.read_text(encoding="utf-8")
            self.assertEqual(text.count("source = ~/.config/hypr/depthlock.conf"), 1)
            self.assertIn("# user custom hyprlock", text)
            inc_text = (cfg_home / "hypr" / "depthlock.conf").read_text(encoding="utf-8")
            self.assertNotIn("colors.conf", inc_text)
            self.assertNotIn("check-capslock.sh", inc_text)

            subprocess.run(["bash", str(restore_sh)], env=env, check=True)
            self.assertIn("# user custom hyprlock", hypr_conf.read_text(encoding="utf-8"))

    def test_watcher_backends_and_watch_json_reload(self) -> None:
        import json
        from unittest.mock import patch
        from depthlock.watcher import (
            parse_hyprpaper_output,
            parse_swww_query_output,
            resolve_wallpaper_for_backend,
        )

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            w_file = t / "hook.jpg"
            w_swww = t / "swww.jpg"
            w_hypr = t / "hypr.jpg"
            w_cael = t / "cael.jpg"
            for p in (w_file, w_swww, w_hypr, w_cael):
                Image.new("RGB", (64, 36), (10, 20, 30)).save(p)

            state_dir = t / "state"
            state_dir.mkdir()
            (state_dir / "path.txt").write_text(str(w_cael), encoding="utf-8")

            self.assertEqual(
                parse_swww_query_output(f"eDP-1: 1920x1080, scale: 1, currently displaying: image: {w_swww}\n"),
                w_swww.resolve(),
            )
            self.assertEqual(
                parse_hyprpaper_output(f"DP-1 = {w_hypr}\n"),
                w_hypr.resolve(),
            )

            with patch("depthlock.watcher.query_swww_wallpaper", return_value=w_swww.resolve()), patch(
                "depthlock.watcher.query_hyprpaper_wallpaper", return_value=w_hypr.resolve()
            ):
                self.assertEqual(resolve_wallpaper_for_backend("auto", str(w_file), state_dir), w_file.resolve())
                self.assertEqual(resolve_wallpaper_for_backend("auto", "", state_dir), w_swww.resolve())
                self.assertEqual(resolve_wallpaper_for_backend("hyprpaper", "", state_dir), w_hypr.resolve())
                self.assertEqual(resolve_wallpaper_for_backend("caelestia", "", state_dir), w_cael.resolve())

            with patch("depthlock.watcher.query_swww_wallpaper", return_value=None), patch(
                "depthlock.watcher.query_hyprpaper_wallpaper", return_value=w_hypr.resolve()
            ):
                self.assertEqual(resolve_wallpaper_for_backend("auto", "", state_dir), w_hypr.resolve())

            watch_json = t / "watch.json"
            watch_json.write_text(
                json.dumps(
                    {
                        "backend": "file",
                        "wallpaper_file": str(w_file),
                        "mode": "isnet",
                        "width": 1280,
                        "height": 720,
                        "publish_shared": True,
                    }
                ),
                encoding="utf-8",
            )
            cache_dir = t / "cache"
            shared_dir = t / "shared"
            with patch(
                "depthlock.watcher.run_generation_subprocess",
                return_value=(True, {"cache_key": "k1", "bg_path": str(w_file), "fg_path": str(w_file), "cache_hit": False}),
            ) as mock_run:
                rc = watcher_main(
                    [
                        "--once",
                        "--config",
                        str(watch_json),
                        "--cache-dir",
                        str(cache_dir),
                        "--shared-cache-dir",
                        str(shared_dir),
                    ]
                )
                self.assertEqual(rc, 0)
                called_settings = mock_run.call_args[0][1]
                self.assertEqual(called_settings.mode, "isnet")
                self.assertEqual((called_settings.width, called_settings.height), (1280, 720))

    def test_install_sddm_preserves_existing_current_and_verifies_meta_on_seed(self) -> None:
        import json
        import os
        import subprocess
        from PIL import Image

        repo_root = Path(__file__).resolve().parents[1]
        install_sh = repo_root / "scripts" / "install-sddm.sh"

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            conf_file = t / "etc" / "sddm.conf.d" / "theme.conf"
            conf_file.parent.mkdir(parents=True)
            shared_cache = t / "shared_cache"
            user_current = t / "user_cache" / "current"
            user_current.mkdir(parents=True)

            bg_user = user_current / "bg.jpg"
            fg_user = user_current / "fg.png"
            Image.new("RGB", (64, 36), (10, 80, 160)).save(bg_user)
            Image.new("RGBA", (64, 36), (255, 0, 0, 128)).save(fg_user)

            src_wall = t / "wall_a.jpg"
            Image.new("RGB", (64, 36), (10, 80, 160)).save(src_wall)
            (user_current / "meta.json").write_text(
                json.dumps(
                    {
                        "source": str(src_wall),
                        "bg_path": str(bg_user),
                        "fg_path": str(fg_user),
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "DEPTHLOCK_TEST_MODE": "1",
                    "DEPTHLOCK_CONF_FILE": str(conf_file),
                    "DEPTHLOCK_STATE_DIR": str(t / "state"),
                    "DEPTHLOCK_THEME_DST": str(t / "themes" / "depthlock"),
                    "DEPTHLOCK_SHARED_CACHE": str(shared_cache),
                    "DEPTHLOCK_USER_CACHE_CURRENT": str(user_current),
                }
            )

            subprocess.run(["bash", str(install_sh)], env=env, capture_output=True, text=True, check=True)
            seeded_meta = shared_cache / "current" / "meta.json"
            self.assertTrue(seeded_meta.is_file())
            self.assertEqual(json.loads(seeded_meta.read_text(encoding="utf-8"))["source"], str(src_wall))
            first_target = (shared_cache / "current").resolve()

            Image.new("RGB", (64, 36), (220, 40, 20)).save(bg_user)
            Image.new("RGBA", (64, 36), (0, 255, 0, 128)).save(fg_user)
            subprocess.run(["bash", str(install_sh)], env=env, capture_output=True, text=True, check=True)
            self.assertEqual((shared_cache / "current").resolve(), first_target)
            self.assertEqual(json.loads((shared_cache / "current" / "meta.json").read_text(encoding="utf-8"))["source"], str(src_wall))

            shared_cache_mismatch = t / "shared_cache_mismatch"
            other_bg = t / "other_bg.jpg"
            Image.new("RGB", (64, 36), (99, 99, 99)).save(other_bg)
            (user_current / "meta.json").write_text(
                json.dumps(
                    {
                        "source": str(src_wall),
                        "bg_path": str(other_bg),
                        "fg_path": str(fg_user),
                    }
                ),
                encoding="utf-8",
            )
            env["DEPTHLOCK_SHARED_CACHE"] = str(shared_cache_mismatch)
            subprocess.run(["bash", str(install_sh)], env=env, capture_output=True, text=True, check=True)
            self.assertTrue((shared_cache_mismatch / "current" / "bg.jpg").is_file())
            self.assertTrue((shared_cache_mismatch / "current" / "fg.png").is_file())
            self.assertFalse((shared_cache_mismatch / "current" / "meta.json").exists())


if __name__ == "__main__":
    unittest.main()
