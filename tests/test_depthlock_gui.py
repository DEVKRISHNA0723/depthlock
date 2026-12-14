"""Unit and QML integration tests for DepthLock Control Center (Stages 1 & 2)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PyQt6.QtCore import QAbstractListModel, QEvent, QEventLoop, QModelIndex, QObject, QTimer, Qt, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtDBus import QDBusVariant
from PyQt6.QtQml import QQmlApplicationEngine, QQmlComponent
from PyQt6.QtQuickControls2 import QQuickStyle
from PyQt6.QtWidgets import QApplication

QQuickStyle.setStyle("Fusion")

from depthlock_gui.app import create_engine
from depthlock_gui.gallery_model import GalleryModel, scan_folders
from depthlock_gui.hyprlock_config import HyprlockSettingsModel
from depthlock_gui.key_specs import KEY_SPECS_SCHEMA, get_helper_sddm_specs, load_key_specs, validate_state_value
from depthlock_gui.live_slicer import LiveSliceImageProvider, LiveSlicer
from depthlock_gui.processor_bridge import ProcessorBridge
from depthlock_gui.sddm_apply import SddmApplyCoordinator
from depthlock_gui.state import DEFAULT_SETTINGS, StagedSettingsModel
from depthlock_gui.theme import APPEARANCE_NS, COLOR_SCHEME_KEY, ThemeDetector
from depthlock_gui.ui_prefs import UiPreferencesModel

REPO_ROOT = Path(__file__).resolve().parents[1]
SDDM_COMPONENTS_DIR = REPO_ROOT / "sddm" / "Components"


class _MockSddmSpy(QObject):
    loginSucceeded = pyqtSignal()
    loginFailed = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    @pyqtProperty(bool, constant=True)
    def canPowerOff(self) -> bool:
        return True

    @pyqtProperty(bool, constant=True)
    def canReboot(self) -> bool:
        return True

    @pyqtProperty(bool, constant=True)
    def canSuspend(self) -> bool:
        return True

    @pyqtSlot(str, str, int)
    def login(self, user: str, password: str, session_index: int) -> None:
        self.calls.append(("login", (user, password, session_index)))

    @pyqtSlot()
    def powerOff(self) -> None:
        self.calls.append(("powerOff", ()))

    @pyqtSlot()
    def reboot(self) -> None:
        self.calls.append(("reboot", ()))

    @pyqtSlot()
    def suspend(self) -> None:
        self.calls.append(("suspend", ()))


class _MockListModel(QAbstractListModel):
    NAME_ROLE = int(Qt.ItemDataRole.UserRole) + 1

    def __init__(self, items: list[str], last_index: int = 0) -> None:
        super().__init__()
        self._items = items
        self._last_index = last_index

    @pyqtProperty(int, constant=True)
    def lastIndex(self) -> int:
        return self._last_index

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = int(Qt.ItemDataRole.DisplayRole)) -> object:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        if role in (self.NAME_ROLE, int(Qt.ItemDataRole.DisplayRole)):
            return self._items[index.row()]
        return None

    def roleNames(self) -> dict[int, bytes]:
        return {self.NAME_ROLE: b"name"}


class _MockTextConstants(QObject):
    @pyqtProperty(str, constant=True)
    def password(self) -> str:
        return "Password"

    @pyqtProperty(str, constant=True)
    def login(self) -> str:
        return "Login"

    @pyqtProperty(str, constant=True)
    def loginFailed(self) -> str:
        return "Login failed"

    @pyqtProperty(str, constant=True)
    def capslockWarning(self) -> str:
        return "Caps Lock"

    @pyqtProperty(str, constant=True)
    def shutdown(self) -> str:
        return "Shutdown"

    @pyqtProperty(str, constant=True)
    def reboot(self) -> str:
        return "Reboot"

    @pyqtProperty(str, constant=True)
    def suspend(self) -> str:
        return "Suspend"


class DepthlockGuiStage1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_staged_settings_dirty_apply_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            model = StagedSettingsModel(state_file=Path(tmp) / "state.json")
            self.assertFalse(model.dirty)
            self.assertEqual(model.changedKeys(), [])

            model.fontFamily = "Inter"
            self.assertTrue(model.dirty)
            self.assertEqual(model.changedKeys(), ["fontFamily"])

            model.reset()
            self.assertFalse(model.dirty)
            self.assertEqual(model.fontFamily, DEFAULT_SETTINGS["fontFamily"])

            model.clockYRatio = 0.45
            model.nearThreshold = 0.08
            self.assertTrue(model.dirty)
            model.apply()
            self.assertFalse(model.dirty)
            self.assertAlmostEqual(model.clockYRatio, 0.45)

            model.restoreDefaults()
            self.assertTrue(model.dirty)
            model.apply()
            self.assertFalse(model.dirty)

    def test_theme_detector_live_portal_switch(self) -> None:
        detector = ThemeDetector()
        detector._on_portal_setting_changed(APPEARANCE_NS, COLOR_SCHEME_KEY, QDBusVariant(1))
        self.assertTrue(detector.isDark)
        self.assertEqual(detector.source, "xdg-portal")

        detector._on_portal_setting_changed(APPEARANCE_NS, COLOR_SCHEME_KEY, QDBusVariant(2))
        self.assertFalse(detector.isDark)
        self.assertEqual(detector.source, "xdg-portal")

    def test_qml_load_navigation_and_reopen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            detector = ThemeDetector()
            model = StagedSettingsModel(state_file=Path(tmp) / "state.json")

            for _ in range(2):
                engine = create_engine(self.app, detector, model)
                roots = engine.rootObjects()
                self.assertEqual(len(roots), 1)
                win = roots[0]

                for idx in range(8):
                    win.setProperty("currentPage", idx)
                    self.assertEqual(win.property("currentPage"), idx)

                detector._on_portal_setting_changed(APPEARANCE_NS, COLOR_SCHEME_KEY, QDBusVariant(2))
                self.app.processEvents()
                detector._on_portal_setting_changed(APPEARANCE_NS, COLOR_SCHEME_KEY, QDBusVariant(1))
                self.app.processEvents()

                win.close()
                self.app.processEvents()
                del engine


class DepthlockGuiStage2SharedComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_depth_clock_independent_of_root(self) -> None:
        engine = QQmlApplicationEngine()
        comp = QQmlComponent(engine, QUrl.fromLocalFile(str(SDDM_COMPONENTS_DIR / "DepthClock.qml")))
        self.assertFalse(comp.isError(), [e.toString() for e in comp.errors()])

        clock = comp.create()
        self.assertIsNotNone(clock)
        time_label = clock.children()[1]
        clock.setProperty("referenceHeight", 1080)
        px_1080 = time_label.property("font").pixelSize()
        clock.setProperty("referenceHeight", 540)
        px_540 = time_label.property("font").pixelSize()
        self.assertEqual(px_1080, round(1080 * 0.21))
        self.assertEqual(px_540, round(540 * 0.21))
        self.assertGreater(px_1080, px_540)

    def test_login_dock_view_independent_of_sddm(self) -> None:
        engine = QQmlApplicationEngine()
        comp = QQmlComponent(engine, QUrl.fromLocalFile(str(SDDM_COMPONENTS_DIR / "LoginDockView.qml")))
        self.assertFalse(comp.isError(), [e.toString() for e in comp.errors()])

        dock_view = comp.create()
        self.assertIsNotNone(dock_view)

        events: list[str] = []
        dock_view.loginRequested.connect(lambda u, _p, s: events.append(f"login:{u}:{s}"))
        dock_view.powerOffRequested.connect(lambda: events.append("powerOff"))
        dock_view.rebootRequested.connect(lambda: events.append("reboot"))
        dock_view.suspendRequested.connect(lambda: events.append("suspend"))

        dock_view.setProperty("userModel", [{"name": "mockuser"}])
        dock_view.setProperty("sessionModel", [{"name": "MockSession"}])
        dock_view.submitLogin()
        dock_view.powerOffRequested.emit()
        dock_view.rebootRequested.emit()
        dock_view.suspendRequested.emit()

        self.assertEqual(events, ["login:mockuser:0", "powerOff", "reboot", "suspend"])

    def test_login_dock_sddm_wrapper_with_mock_sddm(self) -> None:
        engine = QQmlApplicationEngine()
        spy = _MockSddmSpy()
        tc = _MockTextConstants()
        mock_user_model = _MockListModel(["alice", "dev"], last_index=1)
        mock_session_model = _MockListModel(["Hyprland", "Plasma"], last_index=1)
        root_stub = QObject()
        root_stub.setProperty("width", 1920)

        ctx = engine.rootContext()
        ctx.setContextProperty("sddm", spy)
        ctx.setContextProperty("textConstants", tc)
        ctx.setContextProperty("userModel", mock_user_model)
        ctx.setContextProperty("sessionModel", mock_session_model)
        ctx.setContextProperty("root", root_stub)

        comp = QQmlComponent(engine, QUrl.fromLocalFile(str(SDDM_COMPONENTS_DIR / "LoginDock.qml")))
        self.assertFalse(comp.isError(), [e.toString() for e in comp.errors()])
        wrapper = comp.create()
        self.assertIsNotNone(wrapper)

        views = [
            obj for obj in wrapper.findChildren(QObject)
            if obj.metaObject().className().startswith("LoginDockView")
        ]
        self.assertEqual(len(views), 1)
        view = views[0]

        self.assertIsNotNone(view.property("userModel"))
        self.assertIsNotNone(view.property("sessionModel"))
        self.assertEqual(view.property("initialUserIndex"), 1)
        self.assertEqual(view.property("initialSessionIndex"), 1)

        password_fields = [
            obj for obj in view.findChildren(QObject)
            if obj.property("placeholderText") == "Password"
        ]
        self.assertEqual(len(password_fields), 1)
        password_fields[0].setProperty("text", "secret")

        view.submitLogin()
        view.powerOffRequested.emit()
        view.rebootRequested.emit()
        view.suspendRequested.emit()

        self.assertEqual(
            spy.calls,
            [
                ("login", ("dev", "secret", 1)),
                ("powerOff", ()),
                ("reboot", ()),
                ("suspend", ()),
            ],
        )

    def test_preview_page_never_invokes_sddm_actions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            detector = ThemeDetector()
            model = StagedSettingsModel(state_file=Path(tmp) / "state.json")
            warnings: list[str] = []

            engine = create_engine(self.app, detector, model)
        engine.warnings.connect(lambda w: warnings.extend([str(x.toString()) for x in w]))

        roots = engine.rootObjects()
        self.assertEqual(len(roots), 1)
        win = roots[0]
        win.setProperty("currentPage", win.property("previewPageIndex"))
        self.app.processEvents()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

        # Verify no sddm context property exists in Control Center engine
        self.assertIsNone(engine.rootContext().contextProperty("sddm"))

        # Find PreviewPage and simulate dock signals
        preview_page = win.findChild(QObject, "")
        self.assertIsNotNone(preview_page)

        # Trigger mock dock signals via child LoginDockView
        dock_views = [
            obj for obj in win.findChildren(QObject)
            if obj.metaObject().className().startswith("LoginDockView")
        ]
        self.assertEqual(len(dock_views), 1)
        dock_view = dock_views[0]
        dock_view.loginRequested.emit("dev", "pass", 0)
        dock_view.powerOffRequested.emit()
        dock_view.rebootRequested.emit()
        dock_view.suspendRequested.emit()
        self.app.processEvents()

        self.assertEqual(warnings, [])
        win.close()
        self.app.processEvents()


class DepthlockGuiStage3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_gallery_scan_filters_and_custom_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            d1 = tmp_path / "dir1"
            d2 = tmp_path / "dir2"
            d1.mkdir()
            d2.mkdir()
            Image.new("RGB", (64, 36), (10, 20, 30)).save(d1 / "a.jpg")
            Image.new("RGB", (64, 36), (20, 30, 40)).save(d1 / "b.png")
            (d1 / "notes.txt").write_text("not an image", encoding="utf-8")
            (d1 / "corrupt.webp").write_bytes(b"bad-webp-bytes")
            Image.new("RGB", (64, 36), (30, 40, 50)).save(d2 / "c.bmp")
            extra = tmp_path / "extra.jpeg"
            Image.new("RGB", (64, 36), (40, 50, 60)).save(extra)

            items = scan_folders([d1], [])
            names = [it["name"] for it in items]
            self.assertEqual(names, ["a.jpg", "b.png", "corrupt.webp"])

            gm = GalleryModel(default_dir=d1)
            self.assertTrue(gm.addFolder(str(d2)))
            self.assertEqual(gm.addImageFile(str(extra)), str(extra.resolve()))
            self.assertEqual(gm.addImageFile(str(d1 / "notes.txt")), "")

            # Wait briefly for async scan thread
            loop = QEventLoop()
            QTimer.singleShot(250, loop.quit)
            loop.exec()
            self.assertEqual(gm.count, 5)

    def test_independent_sddm_state_persistence_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            state_file = tmp_path / "sddm-wallpaper.json"
            wall = tmp_path / "wall.png"
            Image.new("RGB", (100, 100), (80, 90, 100)).save(wall)

            m1 = StagedSettingsModel(state_file=state_file)
            m1.selectedWallpaper = str(wall)
            self.assertEqual(m1.selectedWallpaper, str(wall.resolve()))
            m1.apply()
            self.assertTrue(state_file.is_file())

            # Invalid/unsupported file is rejected
            bad = tmp_path / "readme.txt"
            bad.write_text("hello", encoding="utf-8")
            m1.selectedWallpaper = str(bad)
            self.assertEqual(m1.selectedWallpaper, str(wall.resolve()))

            # Reload in fresh instance
            m2 = StagedSettingsModel(state_file=state_file)
            self.assertEqual(m2.selectedWallpaper, str(wall.resolve()))

    def test_processor_bridge_isolated_run_and_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cache_root = tmp_path / "sddm-cache"
            wall = tmp_path / "wall.jpg"
            Image.new("RGB", (320, 180), (20, 60, 120)).save(wall)

            bridge = ProcessorBridge(sddm_cache_root=cache_root)
            results: list[tuple[bool, str]] = []
            bridge.finishedWithResult.connect(lambda ok, msg: results.append((ok, msg)))

            # Missing file -> immediate error
            bridge.generate(str(tmp_path / "missing.jpg"))
            self.assertEqual(len(results), 1)
            self.assertFalse(results[0][0])

            # Corrupt file -> QProcess exits non-zero cleanly without blocking
            corrupt = tmp_path / "corrupt.jpg"
            corrupt.write_bytes(b"not-an-image")
            loop = QEventLoop()
            bridge.finishedWithResult.connect(lambda *_: loop.quit())
            bridge.generate(str(corrupt))
            QTimer.singleShot(10000, loop.quit)
            loop.exec()
            self.assertEqual(len(results), 2)
            self.assertFalse(results[1][0])
            self.assertFalse(bridge.running)

    def test_processor_bridge_real_isolated_generation_and_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cache_root = tmp_path / "sddm-cache"
            wall = tmp_path / "scene.jpg"
            # Create a gradient image so depth model produces valid non-flat depth
            img = Image.new("RGB", (640, 360))
            px = img.load()
            for y in range(360):
                for x in range(640):
                    px[x, y] = (int(x * 255 / 640), int(y * 255 / 360), 120)
            img.save(wall)

            bridge = ProcessorBridge(sddm_cache_root=cache_root)
            results: list[tuple[bool, str]] = []
            ticks = 0

            def _tick() -> None:
                nonlocal ticks
                ticks += 1

            timer = QTimer()
            timer.setInterval(50)
            timer.timeout.connect(_tick)
            timer.start()

            loop = QEventLoop()
            bridge.finishedWithResult.connect(lambda ok, msg: (results.append((ok, msg)), loop.quit()))
            bridge.generate(str(wall), "depth", 0.035, 0.012, 0.4, True)
            QTimer.singleShot(30000, loop.quit)
            loop.exec()
            timer.stop()

            self.assertEqual(len(results), 1)
            self.assertTrue(results[0][0], results[0][1])
            self.assertGreater(ticks, 5)  # GUI event loop stayed responsive during QProcess
            self.assertTrue(bridge.hasGeneratedLayers)
            self.assertTrue((cache_root / "current" / "bg.jpg").is_file())
            self.assertTrue((cache_root / "current" / "fg.png").is_file())

    def test_processor_bridge_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cache_root = tmp_path / "sddm-cache"
            wall = tmp_path / "scene.jpg"
            Image.new("RGB", (640, 360), (40, 80, 120)).save(wall)

            bridge = ProcessorBridge(sddm_cache_root=cache_root)
            results: list[tuple[bool, str]] = []
            loop = QEventLoop()
            bridge.finishedWithResult.connect(lambda ok, msg: (results.append((ok, msg)), loop.quit()))
            bridge.generate(str(wall), "depth", 0.035, 0.012, 0.4, True)
            QTimer.singleShot(150, bridge.cancel)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()

            self.assertEqual(len(results), 1)
            self.assertFalse(results[0][0])
            self.assertEqual(results[0][1], "Cancelled")
            self.assertFalse(bridge.running)


class DepthlockGuiStage4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_privileged_helper_validation_symlink_and_preservation(self) -> None:
        import json
        import subprocess

        helper = REPO_ROOT / "scripts" / "depthlock-sddm-config"
        with tempfile.TemporaryDirectory() as tmp:
            theme_dir = Path(tmp) / "theme"
            theme_dir.mkdir()
            conf_user = theme_dir / "theme.conf.user"
            conf_user.write_text(
                "# User comment\n[General]\nCustomKey=keep-me\nFont=OldFont\n\n[Custom]\nFoo=bar\n",
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_dir)

            # 1. Reject unknown/dangerous keys
            for bad_payload in [
                {"SharedCacheDir": "/tmp/evil"},
                {"BackgroundOverride": "/etc/passwd"},
                {"ClockYRatio": 0.99},
                {"ClockColor": "not-hex"},
                {"Font": "Bad\n[Section]"},
                {"Font": "Bad=Value"},
            ]:
                r = subprocess.run(
                    [str(helper)],
                    input=json.dumps(bad_payload),
                    text=True,
                    capture_output=True,
                    env=env,
                    check=False,
                )
                self.assertNotEqual(r.returncode, 0, f"Should reject {bad_payload}")

            # 2. Valid update preserves unrelated keys, comments, and sections
            r_ok = subprocess.run(
                [str(helper)],
                input=json.dumps({"Font": "Google Sans", "ClockYRatio": 0.40, "AccentColor": "#b7cef1"}),
                text=True,
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertIn('"ok": true', r_ok.stdout)
            updated = conf_user.read_text(encoding="utf-8")
            self.assertIn("# User comment", updated)
            self.assertIn("CustomKey=keep-me", updated)
            self.assertIn("Font=Google Sans", updated)
            self.assertIn("ClockYRatio=0.400", updated)
            self.assertIn("AccentColor=#B7CEF1", updated)
            self.assertIn("[Custom]\nFoo=bar", updated)

            # 3. Symlink safety: refuse symlinked theme.conf.user
            conf_user.unlink()
            secret = Path(tmp) / "secret.txt"
            secret.write_text("untouched", encoding="utf-8")
            conf_user.symlink_to(secret)
            r_sym = subprocess.run(
                [str(helper)],
                input=json.dumps({"Font": "Sans"}),
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(r_sym.returncode, 0)
            self.assertEqual(secret.read_text(encoding="utf-8"), "untouched")

    def test_helper_installer_test_mode(self) -> None:
        import subprocess

        install_helper = REPO_ROOT / "scripts" / "install-sddm-helper.sh"
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_DST"] = str(Path(tmp) / "libexec" / "depthlock-sddm-config")
            env["DEPTHLOCK_POLICY_DST"] = str(Path(tmp) / "polkit" / "org.depthlock.sddm.configure.policy")
            subprocess.run(["bash", str(install_helper)], env=env, check=True, capture_output=True, text=True)
            self.assertTrue(Path(env["DEPTHLOCK_HELPER_DST"]).is_file())
            self.assertTrue(Path(env["DEPTHLOCK_POLICY_DST"]).is_file())

    def test_sddm_apply_coordinator_preserves_last_good_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            sddm_cache = t / "sddm-cache"
            shared_cache = t / "shared-cache"
            wall_good = t / "good.jpg"
            img = Image.new("RGB", (640, 360))
            px = img.load()
            for y in range(360):
                for x in range(640):
                    px[x, y] = (int(x * 255 / 640), int(y * 255 / 360), 100)
            img.save(wall_good)

            coord = SddmApplyCoordinator(sddm_cache_root=sddm_cache, shared_cache_root=shared_cache)
            results: list[tuple[bool, str]] = []
            loop = QEventLoop()
            coord.applyCompleted.connect(lambda ok, msg: (results.append((ok, msg)), loop.quit()))

            # 1. Valid wallpaper publish
            coord.startApply(str(wall_good), True, "depth", 0.035, 0.012, 0.4, {}, True, False)
            QTimer.singleShot(30000, loop.quit)
            loop.exec()
            self.assertEqual(len(results), 1)
            self.assertTrue(results[0][0], results[0][1])
            good_target = (shared_cache / "current").resolve()
            self.assertTrue((good_target / "bg.jpg").is_file())

            # 2. Failed generation preserves previous working SDDM wallpaper
            corrupt = t / "corrupt.jpg"
            corrupt.write_bytes(b"bad-image")
            coord.startApply(str(corrupt), False if False else True, "depth", 0.035, 0.012, 0.4, {}, True, False)
            QTimer.singleShot(10000, loop.quit)
            loop.exec()
            self.assertEqual(len(results), 2)
            self.assertFalse(results[1][0])
            self.assertEqual((shared_cache / "current").resolve(), good_target)


class DepthlockGuiStage5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_clock_position_persistence_reset_and_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "state.json"
            m1 = StagedSettingsModel(state_file=state_file)
            m1.clockXRatio = 0.25
            m1.clockYRatio = 0.22
            m1.clockVisible = False
            self.assertTrue(m1.dirty)

            # Reset restores applied position
            m1.reset()
            self.assertFalse(m1.dirty)
            self.assertAlmostEqual(m1.clockXRatio, 0.500)
            self.assertAlmostEqual(m1.clockYRatio, 0.380)
            self.assertTrue(m1.clockVisible)

            # Bounds clamping
            m1.clockXRatio = -1.0
            m1.clockYRatio = 2.0
            self.assertAlmostEqual(m1.clockXRatio, 0.05)
            self.assertAlmostEqual(m1.clockYRatio, 0.85)

            # Commit via completeApply and verify persistence across restart
            m1.clockXRatio = 0.72
            m1.clockYRatio = 0.30
            m1.completeApply(True, "Applied")
            self.assertFalse(m1.dirty)

            # Uncommitted staged edit should not overwrite persisted applied position
            m1.clockXRatio = 0.15
            self.assertTrue(m1.dirty)

            m2 = StagedSettingsModel(state_file=state_file)
            self.assertAlmostEqual(m2.clockXRatio, 0.72)
            self.assertAlmostEqual(m2.clockYRatio, 0.30)

    def test_preview_clock_sync_and_scaling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            detector = ThemeDetector()
            model = StagedSettingsModel(state_file=t / "state.json")
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=t / "shared")
            warnings: list[str] = []

            engine = create_engine(self.app, detector, model, gallery, bridge, coord)
            engine.warnings.connect(lambda w: warnings.extend([str(x.toString()) for x in w]))
            win = engine.rootObjects()[0]
            win.setProperty("currentPage", win.property("previewPageIndex"))
            self.app.processEvents()
            self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.app.processEvents()

            clocks = [
                obj for obj in win.findChildren(QObject)
                if obj.metaObject().className().startswith("DepthClock")
            ]
            self.assertEqual(len(clocks), 1)
            clock = clocks[0]

            model.clockXRatio = 0.25
            model.clockYRatio = 0.25
            self.app.processEvents()
            x_left = clock.property("x")
            y_top = clock.property("y")

            model.clockXRatio = 0.75
            model.clockYRatio = 0.45
            self.app.processEvents()
            self.assertGreater(clock.property("x"), x_left)
            self.assertGreater(clock.property("y"), y_top)

            win.setProperty("width", 900)
            win.setProperty("height", 600)
            self.app.processEvents()
            self.assertEqual(warnings, [])
            win.close()
            self.app.processEvents()

    def test_helper_validates_clock_x_y_and_visible(self) -> None:
        import json
        import subprocess

        helper = REPO_ROOT / "scripts" / "depthlock-sddm-config"
        with tempfile.TemporaryDirectory() as tmp:
            theme_dir = Path(tmp) / "theme"
            theme_dir.mkdir()
            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_dir)

            r = subprocess.run(
                [str(helper)],
                input=json.dumps({"ClockVisible": False, "ClockXRatio": 0.33, "ClockYRatio": 0.75}),
                text=True,
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertIn('"ok": true', r.stdout)
            txt = (theme_dir / "theme.conf.user").read_text(encoding="utf-8")
            self.assertIn("ClockVisible=false", txt)
            self.assertIn("ClockXRatio=0.330", txt)
            self.assertIn("ClockYRatio=0.750", txt)

            for bad in [{"ClockVisible": "yes"}, {"ClockXRatio": 0.01}, {"ClockYRatio": 0.95}]:
                r_bad = subprocess.run(
                    [str(helper)], input=json.dumps(bad), text=True, capture_output=True, env=env, check=False
                )
                self.assertNotEqual(r_bad.returncode, 0)

    def test_depth_disabled_publishes_transparent_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            wall = t / "wall.jpg"
            Image.new("RGB", (320, 180), (10, 80, 140)).save(wall)
            shared = t / "shared"
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=shared)
            res = []
            loop = QEventLoop()
            coord.applyCompleted.connect(lambda ok, msg: (res.append((ok, msg)), loop.quit()))
            coord.startApply(str(wall), False, "depth", 0.035, 0.012, 0.4, {}, True, False)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
            self.assertEqual(len(res), 1)
            self.assertTrue(res[0][0], res[0][1])
            self.assertTrue((shared / "current" / "bg.jpg").is_file())
            self.assertTrue((shared / "current" / "fg.png").is_file())


class DepthlockPhase1FoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_key_specs_schema_parity_and_helper_enforcement(self) -> None:
        import importlib.util
        import json
        import subprocess
        from importlib.machinery import SourceFileLoader

        helper_path = REPO_ROOT / "scripts" / "depthlock-sddm-config"
        loader = SourceFileLoader("depthlock_sddm_config_mod", str(helper_path))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        helper_mod = importlib.util.module_from_spec(spec)
        loader.exec_module(helper_mod)

        repo_schema = load_key_specs(REPO_ROOT / "configs" / "key_specs.json")
        self.assertEqual(repo_schema["schema_version"], KEY_SPECS_SCHEMA["schema_version"])
        self.assertEqual(repo_schema, helper_mod.load_key_specs(REPO_ROOT / "configs" / "key_specs.json"))

        helper_allowed_from_state = set(get_helper_sddm_specs().keys())
        self.assertEqual(
            helper_allowed_from_state,
            {
                "Font",
                "TimeFormat",
                "DateFormat",
                "ClockVisible",
                "ClockXRatio",
                "ClockYRatio",
                "ClockColor",
                "DateColor",
                "AccentColor",
                "ClockScale",
                "ClockOpacity",
                "ClockFontWeight",
                "DateVisible",
                "DockOpacity",
                "DockRadius",
                "DockBottomMargin",
                "ShowUserSelector",
                "ShowSessionSelector",
                "ShowPowerButtons",
                "ShowPasswordToggle",
                "ClockLayout",
                "ClockAlignment",
                "ClockLineSpacing",
                "DatePosition",
                "ClockUse12Hour",
                "ClockLeadingZero",
                "DockTintMode",
                "DockCustomColor",
                "DockBgColor",
                "DockTextColor",
                "DockMutedTextColor",
                "DockBorderColor",
                "DockFieldBgColor",
                "DockAccentColor",
            },
        )
        for forbidden in ("SharedCacheDir", "BackgroundOverride", "ForegroundOverride"):
            self.assertIn(forbidden, repo_schema["forbidden_keys"])
            self.assertNotIn(forbidden, helper_allowed_from_state)

        self.assertNotEqual(validate_state_value("fontFamily", "Inter;rm -rf /"), "")
        self.assertEqual(validate_state_value("fontFamily", "Google Sans Flex"), "")

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            theme_dir = t / "theme"
            theme_dir.mkdir()
            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_dir)

            bad_font = subprocess.run(
                [str(helper_path)],
                input=json.dumps({"Font": "Inter;echo pwned"}),
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(bad_font.returncode, 0)

            env_repo = env.copy()
            env_repo["DEPTHLOCK_HELPER_TEST_KEY_SPECS"] = str(REPO_ROOT / "configs" / "key_specs.json")
            invalid_stacked_payloads = [
                '{"ClockLayout": "diagonal"}',
                '{"ClockAlignment": "justify"}',
                '{"ClockLineSpacing": 0.50}',
                '{"ClockLineSpacing": 1.50}',
                '{"ClockLineSpacing": "tight"}',
                '{"ClockLineSpacing": NaN}',
                '{"ClockLineSpacing": Infinity}',
                '{"DatePosition": "side"}',
                '{"ClockUse12Hour": "yes"}',
                '{"ClockLeadingZero": 1}',
                '{"DockTintMode": "rainbow"}',
                '{"DockCustomColor": "red"}',
                '{"DockBgColor": "#123"}',
                '{"DockTextColor": "#GGGGGG"}',
                '{"DockMutedTextColor": ""}',
                '{"DockBorderColor": 123}',
                '{"DockFieldBgColor": "#12345"}',
                '{"DockAccentColor": "blue"}',
            ]
            for raw_bad in invalid_stacked_payloads:
                r_bad = subprocess.run(
                    [str(helper_path)],
                    input=raw_bad,
                    text=True,
                    capture_output=True,
                    env=env_repo,
                    check=False,
                )
                self.assertNotEqual(r_bad.returncode, 0, f"Should reject {raw_bad}")

            bad_specs = t / "bad_specs.json"
            bad_specs.write_text(json.dumps({"schema_version": 999, "keys": {}}), encoding="utf-8")
            env["DEPTHLOCK_HELPER_TEST_KEY_SPECS"] = str(bad_specs)
            r_bad_ver = subprocess.run(
                [str(helper_path)],
                input=json.dumps({"Font": "Inter"}),
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(r_bad_ver.returncode, 0)

            env["DEPTHLOCK_HELPER_TEST_KEY_SPECS"] = str(t / "missing.json")
            r_missing = subprocess.run(
                [str(helper_path)],
                input=json.dumps({"Font": "Inter"}),
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(r_missing.returncode, 0)

    def test_helper_installer_installs_key_specs(self) -> None:
        import subprocess

        install_helper = REPO_ROOT / "scripts" / "install-sddm-helper.sh"
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_DST"] = str(t / "libexec" / "depthlock-sddm-config")
            env["DEPTHLOCK_KEY_SPECS_DST"] = str(t / "libexec" / "depthlock-key-specs.json")
            env["DEPTHLOCK_POLICY_DST"] = str(t / "polkit" / "org.depthlock.sddm.configure.policy")
            subprocess.run(["bash", str(install_helper)], env=env, check=True, capture_output=True, text=True)
            self.assertTrue(Path(env["DEPTHLOCK_HELPER_DST"]).is_file())
            self.assertTrue(Path(env["DEPTHLOCK_KEY_SPECS_DST"]).is_file())
            self.assertTrue(Path(env["DEPTHLOCK_POLICY_DST"]).is_file())

    def test_startup_reconcile_from_theme_conf_and_user(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            state_file = t / "sddm-wallpaper.json"
            theme_dir = t / "sddm-theme"
            theme_dir.mkdir()
            (theme_dir / "theme.conf").write_text(
                "[General]\nFont=Google Sans\nClockVisible=true\nClockXRatio=0.500\n",
                encoding="utf-8",
            )
            (theme_dir / "theme.conf.user").write_text(
                "[General]\nFont=Inter\nClockVisible=false\nClockXRatio=0.650\nAccentColor=#112233\n",
                encoding="utf-8",
            )
            m1 = StagedSettingsModel(state_file=state_file)
            m1.fontFamily = "Roboto"
            m1.nearThreshold = 0.09
            m1.apply()

            m2 = StagedSettingsModel(state_file=state_file, sddm_theme_dir=theme_dir)
            self.assertFalse(m2.dirty)
            self.assertEqual(m2.fontFamily, "Inter")
            self.assertFalse(m2.clockVisible)
            self.assertAlmostEqual(m2.clockXRatio, 0.65)
            self.assertEqual(m2.accentColor, "#112233")
            self.assertAlmostEqual(m2.nearThreshold, 0.09)

    def test_ui_prefs_independent_of_sddm_dirty_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            state_file = t / "sddm-wallpaper.json"
            ui_file = t / "ui.json"
            settings = StagedSettingsModel(state_file=state_file)
            prefs = UiPreferencesModel(prefs_file=ui_file)

            prefs.themeMode = "light"
            prefs.windowWidth = 1200
            prefs.windowHeight = 760
            prefs.lastPage = 2
            prefs.gallerySort = "date"
            prefs.galleryRecursive = True
            prefs.previewPanelVisible = False
            prefs.maxCacheEntries = 35

            self.assertFalse(settings.dirty)
            self.assertTrue(ui_file.is_file())

            prefs2 = UiPreferencesModel(prefs_file=ui_file)
            self.assertEqual(prefs2.themeMode, "light")
            self.assertEqual(prefs2.windowWidth, 1200)
            self.assertEqual(prefs2.windowHeight, 760)
            self.assertEqual(prefs2.lastPage, 2)
            self.assertEqual(prefs2.gallerySort, "date")
            self.assertTrue(prefs2.galleryRecursive)
            self.assertFalse(prefs2.previewPanelVisible)
            self.assertEqual(prefs2.maxCacheEntries, 35)

    def test_missing_helper_inline_banner_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            detector = ThemeDetector()
            model = StagedSettingsModel(state_file=t / "state.json")
            prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            coord = SddmApplyCoordinator(
                sddm_cache_root=t / "sddm-cache",
                shared_cache_root=t / "shared",
                helper_bin=t / "nonexistent-helper",
            )
            self.assertFalse(coord.helperInstalled)
            self.assertFalse(coord.helperMissingAlert)
            model.fontFamily = "Inter"
            self.assertTrue(model.needsAppearanceWrite())

            coord.startApply("", False, "depth", 0.035, 0.012, 0.4, model.appearancePayload(), False, True)
            self.assertTrue(coord.helperMissingAlert)
            self.assertTrue(coord.copyHelperCommand())
            self.assertEqual(QApplication.clipboard().text(), coord.helperInstallCommand)

            engine = create_engine(self.app, detector, model, sddm_apply=coord, ui_prefs=prefs)
            win = engine.rootObjects()[0]
            self.app.processEvents()
            win.close()
            self.app.processEvents()


class DepthlockPhase2UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_gallery_search_sort_recursive_and_remove_extra(self) -> None:
        import os

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            root_dir = t / "walls"
            sub_dir = root_dir / "nested"
            sub_dir.mkdir(parents=True)
            f1 = root_dir / "alpha.jpg"
            f2 = root_dir / "beta.png"
            f3 = sub_dir / "gamma.jpg"
            extra = t / "single.webp"
            for p in (f1, f2, f3, extra):
                Image.new("RGB", (64, 36), (30, 60, 90)).save(p)
            os.utime(f1, (1000, 1000))
            os.utime(f2, (3000, 3000))
            os.utime(f3, (2000, 2000))
            os.utime(extra, (4000, 4000))

            gm = GalleryModel(default_dir=root_dir)
            self.assertEqual(gm.addImageFile(str(extra)), str(extra.resolve()))
            loop = QEventLoop()
            QTimer.singleShot(250, loop.quit)
            loop.exec()
            self.assertEqual(gm.count, 3)

            gm.recursive = True
            QTimer.singleShot(250, loop.quit)
            loop.exec()
            self.assertEqual(gm.count, 4)

            gm.sortBy = "date"
            QTimer.singleShot(250, loop.quit)
            loop.exec()
            first_name = gm.data(gm.index(0, 0), GalleryModel.NameRole)
            self.assertEqual(first_name, "single.webp")

            gm.searchQuery = "gam"
            self.assertEqual(gm.count, 1)
            self.assertEqual(gm.data(gm.index(0, 0), GalleryModel.NameRole), "gamma.jpg")

            gm.searchQuery = ""
            self.assertTrue(gm.removeImageFile(str(extra)))
            QTimer.singleShot(250, loop.quit)
            loop.exec()
            self.assertEqual(gm.count, 3)

    def test_mask_overlay_from_fg_alpha(self) -> None:
        from depthlock_gui.processor_bridge import build_mask_overlay_from_fg

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            fg = t / "fg.png"
            out = t / "mask_overlay.png"
            img = Image.new("RGBA", (20, 20), (10, 20, 30, 0))
            for y in range(10):
                for x in range(10):
                    img.putpixel((x, y), (10, 20, 30, 255))
            img.save(fg)
            build_mask_overlay_from_fg(fg, out)
            self.assertTrue(out.is_file())
            with Image.open(out) as res:
                self.assertEqual(res.getpixel((5, 5))[3], 140)
                self.assertEqual(res.getpixel((15, 15))[3], 0)

    def test_live_validation_and_section_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            m = StagedSettingsModel(state_file=t / "state.json")
            self.assertFalse(m.hasValidationErrors)

            m.clockColor = "not-a-hex"
            self.assertTrue(m.hasValidationErrors)
            self.assertNotEqual(m.fieldError("clockColor"), "")

            m.resetField("clockColor")
            self.assertFalse(m.hasValidationErrors)
            self.assertEqual(m.clockColor, DEFAULT_SETTINGS["clockColor"])

            m.fontFamily = "Bad;Font"
            self.assertTrue(m.hasValidationErrors)
            m.resetSection(["fontFamily", "timeFormat", "dateFormat"])
            self.assertFalse(m.hasValidationErrors)

    def test_side_preview_responsive_autohide_and_zero_qml_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            detector = ThemeDetector()
            model = StagedSettingsModel(state_file=t / "state.json")
            prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=t / "shared")
            warnings: list[str] = []

            engine = create_engine(self.app, detector, model, gallery, bridge, coord, prefs)
            engine.warnings.connect(lambda w: warnings.extend([str(x.toString()) for x in w]))
            win = engine.rootObjects()[0]
            win.setProperty("currentPage", 1)
            win.setProperty("width", 1220)
            self.app.processEvents()
            self.assertTrue(win.property("showSidePreview"))

            win.setProperty("width", 900)
            self.app.processEvents()
            self.assertFalse(win.property("showSidePreview"))

            win.setProperty("width", 1220)
            win.setProperty("currentPage", win.property("previewPageIndex"))
            self.app.processEvents()
            self.assertFalse(win.property("showSidePreview"))

            for idx in range(8):
                win.setProperty("currentPage", idx)
                self.app.processEvents()

            self.assertEqual(warnings, [])
            win.close()
            self.app.processEvents()


class DepthlockPhase3SddmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_new_sddm_keys_helper_roundtrip_and_reconcile(self) -> None:
        import json
        import subprocess

        helper = REPO_ROOT / "scripts" / "depthlock-sddm-config"
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            theme_dir = t / "theme"
            theme_dir.mkdir()
            state_file = t / "state.json"

            model = StagedSettingsModel(state_file=state_file)
            model.clockScale = 1.25
            model.clockOpacity = 0.85
            model.clockFontWeight = "bold"
            model.clockLayout = "stacked"
            model.clockAlignment = "left"
            model.clockLineSpacing = 0.80
            model.datePosition = "below"
            model.clockUse12Hour = True
            model.clockLeadingZero = False
            model.dockOpacity = 0.7
            model.dockRadius = 24
            model.dockBottomMargin = 56
            model.showUserSelector = False
            model.showSessionSelector = True
            model.showPowerButtons = False
            model.showPasswordToggle = False

            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_dir)
            env["DEPTHLOCK_HELPER_TEST_KEY_SPECS"] = str(REPO_ROOT / "configs" / "key_specs.json")
            r = subprocess.run(
                [str(helper)],
                input=json.dumps(model.appearancePayload()),
                text=True,
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertIn('"ok": true', r.stdout)

            reconciled = StagedSettingsModel(state_file=state_file, sddm_theme_dir=theme_dir)
            self.assertFalse(reconciled.dirty)
            self.assertAlmostEqual(reconciled.clockScale, 1.25)
            self.assertAlmostEqual(reconciled.clockOpacity, 0.85)
            self.assertEqual(reconciled.clockFontWeight, "bold")
            self.assertEqual(reconciled.clockLayout, "stacked")
            self.assertEqual(reconciled.clockAlignment, "left")
            self.assertAlmostEqual(reconciled.clockLineSpacing, 0.80)
            self.assertEqual(reconciled.datePosition, "below")
            self.assertTrue(reconciled.dateVisible)
            self.assertTrue(reconciled.clockUse12Hour)
            self.assertFalse(reconciled.clockLeadingZero)
            self.assertAlmostEqual(reconciled.dockOpacity, 0.70)
            self.assertEqual(reconciled.dockRadius, 24)
            self.assertEqual(reconciled.dockBottomMargin, 56)
            self.assertFalse(reconciled.showUserSelector)
            self.assertTrue(reconciled.showSessionSelector)
            self.assertFalse(reconciled.showPowerButtons)
            self.assertFalse(reconciled.showPasswordToggle)

            model.dateVisible = False
            self.assertEqual(model.datePosition, "hidden")
            subprocess.run(
                [str(helper)],
                input=json.dumps(model.appearancePayload()),
                text=True,
                capture_output=True,
                env=env,
                check=True,
            )
            reconciled_hidden = StagedSettingsModel(state_file=state_file, sddm_theme_dir=theme_dir)
            self.assertFalse(reconciled_hidden.dateVisible)
            self.assertEqual(reconciled_hidden.datePosition, "hidden")

            for bad in [
                {"ClockScale": 2.5},
                {"ClockOpacity": 0.05},
                {"ClockFontWeight": "black"},
                {"DockOpacity": 0.1},
                {"DockRadius": 40},
                {"DockBottomMargin": 200},
                {"ShowPowerButtons": "yes"},
            ]:
                r_bad = subprocess.run(
                    [str(helper)],
                    input=json.dumps(bad),
                    text=True,
                    capture_output=True,
                    env=env,
                    check=False,
                )
                self.assertNotEqual(r_bad.returncode, 0, f"Should reject {bad}")

    def test_style_presets_and_non_16_9_resolution_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            model = StagedSettingsModel(state_file=t / "state.json")
            model.applyStylePreset("Minimal")
            self.assertAlmostEqual(model.clockScale, 0.85)
            self.assertEqual(model.clockFontWeight, "light")
            self.assertFalse(model.showPowerButtons)

            model.applyStylePreset("Bold")
            self.assertAlmostEqual(model.clockScale, 1.20)
            self.assertEqual(model.clockFontWeight, "bold")
            self.assertEqual(model.dockRadius, 16)

            model.applyStylePreset("Soft")
            self.assertEqual(model.dockRadius, 24)
            self.assertAlmostEqual(model.dockOpacity, 0.72)

            wall = t / "ultrawide.jpg"
            Image.new("RGB", (800, 400), (30, 80, 130)).save(wall)
            shared = t / "shared"
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=shared)
            res = []
            loop = QEventLoop()
            coord.applyCompleted.connect(lambda ok, msg: (res.append((ok, msg)), loop.quit()))
            coord.startApplyWithResolution(
                str(wall), False, "depth", 0.035, 0.012, 0.4, {}, True, False, 2560, 1600
            )
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
            self.assertEqual(len(res), 1)
            self.assertTrue(res[0][0], res[0][1])
            with Image.open(shared / "current" / "bg.jpg") as bg_out:
                self.assertEqual(bg_out.size, (2560, 1600))

    def test_sddm_greeter_qt6_test_mode_loads_with_all_options(self) -> None:
        import shutil
        import subprocess

        greeter = shutil.which("sddm-greeter-qt6")
        if not greeter:
            self.skipTest("sddm-greeter-qt6 not installed")

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            theme_dir = t / "depthlock"
            shutil.copytree(REPO_ROOT / "sddm", theme_dir)
            shared = t / "shared"
            cur = shared / "current"
            cur.mkdir(parents=True)
            Image.new("RGB", (2560, 1600), (35, 70, 120)).save(cur / "bg.jpg")
            Image.new("RGBA", (2560, 1600), (200, 120, 60, 120)).save(cur / "fg.png")
            (theme_dir / "theme.conf.user").write_text(
                f"[General]\nSharedCacheDir={shared}\nClockScale=1.15\nClockOpacity=0.88\nClockFontWeight=medium\nDateVisible=true\nClockLayout=stacked\nClockAlignment=left\nClockLineSpacing=0.80\nDatePosition=below\nClockUse12Hour=true\nClockLeadingZero=false\nDockTintMode=auto\nDockCustomColor=#1E293B\nDockBgColor=#141C28\nDockTextColor=#F4F4F5\nDockMutedTextColor=#B4BCC8\nDockBorderColor=#2EFFFFFF\nDockFieldBgColor=#1AFFFFFF\nDockAccentColor=#A6C4EE\nDockOpacity=0.70\nDockRadius=22\nDockBottomMargin=64\nShowUserSelector=false\nShowSessionSelector=true\nShowPowerButtons=false\nShowPasswordToggle=false\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["QT_QPA_PLATFORM"] = "offscreen"
            proc = subprocess.run(
                ["timeout", "2s", greeter, "--test-mode", "--theme", str(theme_dir)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertIn("Main.qml", proc.stderr)
            self.assertNotIn("TypeError", proc.stderr)
            self.assertNotIn("ReferenceError", proc.stderr)
            self.assertNotIn("Cannot assign", proc.stderr)


class DepthlockPhase4LiveSlicingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_live_slicer_under_100ms_isnet_disabled_and_hash_invalidation(self) -> None:
        from unittest.mock import patch
        import numpy as np
        from PyQt6.QtCore import QSize
        from depthlock.depth import DepthResult
        from depthlock.processor import generate_layers

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            cache_root = t / "sddm-cache"
            wall = t / "scene.jpg"
            Image.new("RGB", (640, 360), (40, 90, 140)).save(wall)
            model_path = REPO_ROOT / "models" / "depth-anything-v2-small.onnx"
            if not model_path.is_file():
                model_path = t / "depth-anything-v2-small.onnx"
                model_path.write_bytes(b"stub")

            def fake_depth(bg, model_path, near_threshold, far_threshold, feather_radius):
                yy, _ = np.indices((bg.height, bg.width), dtype=np.float32)
                depth_norm = yy / max(1, bg.height - 1)
                mask = Image.new("L", bg.size, 180)
                fg = bg.convert("RGBA")
                fg.putalpha(mask)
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
                generate_layers(wall, model_path, cache_root, width=1920, height=1080, make_preview=False)

            provider = LiveSliceImageProvider()
            slicer = LiveSlicer(provider=provider, cache_root=cache_root)
            slicer.sync(str(wall), "depth", True, 1920, 1080, 0.4, 0.2, 0.4)
            self.assertTrue(slicer.available)
            self.assertTrue(slicer.active)
            self.assertLess(slicer.lastSliceMs, 100.0)
            old_rev = slicer.fgUrl

            files_before = set(cache_root.rglob("*"))
            slicer.reslice(0.7, 0.3, 1.0)
            files_after = set(cache_root.rglob("*"))
            self.assertEqual(files_before, files_after)
            self.assertNotEqual(slicer.fgUrl, old_rev)
            self.assertLess(slicer.lastSliceMs, 100.0)

            fg_img, fg_size = provider.requestImage(f"fg/1", QSize())
            mask_img, _ = provider.requestImage(f"mask/1", QSize())
            self.assertEqual((fg_size.width(), fg_size.height()), (640, 360))
            self.assertFalse(fg_img.isNull())
            self.assertFalse(mask_img.isNull())

            slicer.sync(str(wall), "isnet", True, 1920, 1080, 0.4, 0.2, 0.4)
            self.assertFalse(slicer.available)
            self.assertFalse(slicer.active)

            slicer.sync(str(wall), "depth", True, 2560, 1440, 0.4, 0.2, 0.4)
            self.assertFalse(slicer.available)

            Image.new("RGB", (640, 360), (200, 50, 50)).save(wall)
            slicer.sync(str(wall), "depth", True, 1920, 1080, 0.4, 0.2, 0.4)
            self.assertFalse(slicer.available)


class DepthlockPhase5HyprlockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_hyprlock_include_generation_sync_and_custom_format_guard(self) -> None:
        import json

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            sddm = StagedSettingsModel(state_file=t / "sddm.json")
            hypr = HyprlockSettingsModel(
                sddm,
                hypr_json=t / "hyprlock.json",
                watch_json=t / "watch.json",
                include_file=t / "hypr" / "depthlock.conf",
                main_file=t / "hypr" / "hyprlock.conf",
            )

            self.assertTrue(hypr.canSyncWithSddm)
            hypr.clockSize = 180
            hypr.watcherBackend = "swww"
            hypr.publishShared = True
            self.assertTrue(hypr.applyHyprlock(max_cache_entries=15))

            conf_txt = (t / "hypr" / "depthlock.conf").read_text(encoding="utf-8")
            self.assertIn("font_size = 180", conf_txt)
            self.assertNotIn("colors.conf", conf_txt)
            watch_data = json.loads((t / "watch.json").read_text(encoding="utf-8"))
            self.assertEqual(watch_data["backend"], "swww")
            self.assertTrue(watch_data["publish_shared"])
            self.assertEqual(watch_data["max_cache_entries"], 15)

            sddm.timeFormat = "hh:mm AP"
            sddm.dateFormat = "yyyy-MM-dd"
            sddm.clockScale = 1.2
            hypr.syncWithSddm = True
            self.assertTrue(hypr.syncWithSddm)
            self.assertTrue(hypr.applyHyprlock())
            synced_txt = (t / "hypr" / "depthlock.conf").read_text(encoding="utf-8")
            self.assertIn('date +"%Y-%m-%d"', synced_txt)
            self.assertIn('date +"%I:%M %p"', synced_txt)

            sddm.timeFormat = "HH 'hrs' mm"
            self.assertFalse(hypr.canSyncWithSddm)
            self.assertFalse(hypr.syncWithSddm)

            self.assertTrue(hypr.ensureIncludeInMainConf())
            self.assertTrue(hypr.hasIncludeLine)
            self.assertTrue(hypr.ensureIncludeInMainConf())
            self.assertEqual((t / "hypr" / "hyprlock.conf").read_text(encoding="utf-8").count("source = ~/.config/hypr/depthlock.conf"), 1)

    def test_helper_installer_creates_shared_cache_with_destdir(self) -> None:
        import subprocess

        install_helper = REPO_ROOT / "scripts" / "install-sddm-helper.sh"
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DESTDIR"] = str(t / "root")
            subprocess.run(["bash", str(install_helper)], env=env, check=True, capture_output=True, text=True)
            self.assertTrue((t / "root" / "usr" / "local" / "libexec" / "depthlock-sddm-config").is_file())
            self.assertTrue((t / "root" / "usr" / "local" / "libexec" / "depthlock-key-specs.json").is_file())
            self.assertTrue((t / "root" / "var" / "cache" / "depthlock" / "entries").is_dir())


class DepthlockPhase6SetupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_setup_checker_flags_missing_corrupt_and_healthy_items(self) -> None:
        import shutil
        from depthlock_gui.setup_checker import SetupChecker

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            model_dir = t / "models"
            model_dir.mkdir()
            helper_bin = t / "depthlock-sddm-config"
            key_specs = t / "depthlock-key-specs.json"
            policy = t / "org.depthlock.sddm.configure.policy"
            theme_dir = t / "sddm" / "depthlock"
            shared_dir = t / "var_cache"
            hypr_main = t / "hypr" / "hyprlock.conf"
            hypr_inc = t / "hypr" / "depthlock.conf"

            bad_depth = model_dir / "depth-anything-v2-small.onnx"
            bad_depth.write_bytes(b"corrupted")

            orig_env = os.environ.get("DEPTHLOCK_TEST_MODE")
            os.environ["DEPTHLOCK_TEST_MODE"] = "1"
            try:
                checker = SetupChecker(
                    repo_root=REPO_ROOT,
                    model_dir=model_dir,
                    helper_bin=helper_bin,
                    key_specs_file=key_specs,
                    policy_file=policy,
                    sddm_theme_dir=theme_dir,
                    shared_cache_dir=shared_dir,
                    hypr_main_file=hypr_main,
                    hypr_include_file=hypr_inc,
                )
                by_id = {c["id"]: c for c in checker.checks}
                self.assertEqual(by_id["model_download_depth"]["status"], "fail")
                self.assertEqual(by_id["model_download_isnet"]["status"], "warn")
                self.assertEqual(by_id["polkit_helper"]["status"], "fail")
                self.assertEqual(by_id["sddm_theme"]["status"], "fail")
                self.assertEqual(by_id["hyprlock_include"]["status"], "warn")

                helper_bin.write_text("#!/bin/sh\n", encoding="utf-8")
                shutil.copy2(REPO_ROOT / "configs" / "key_specs.json", key_specs)
                policy.write_text("<policyconfig/>", encoding="utf-8")
                theme_dir.mkdir(parents=True)
                (theme_dir / "Components").mkdir()
                for rel in (
                    "Main.qml",
                    "theme.conf",
                    "metadata.desktop",
                    "Components/DepthClock.qml",
                    "Components/LoginDock.qml",
                ):
                    (theme_dir / rel).write_text("ok", encoding="utf-8")
                shared_dir.mkdir()
                checker.refresh()
                by_id = {c["id"]: c for c in checker.checks}
                self.assertEqual(by_id["sddm_theme"]["status"], "fail")
                self.assertIn("LoginDockView.qml", by_id["sddm_theme"]["detail"])
                self.assertEqual(by_id["polkit_helper"]["status"], "ok")

                (theme_dir / "Components" / "LoginDockView.qml").write_text("ok", encoding="utf-8")
                hypr_main.parent.mkdir(parents=True, exist_ok=True)
                hypr_main.write_text("source = ~/.config/hypr/depthlock.conf\n", encoding="utf-8")
                hypr_inc.write_text("background {}\n", encoding="utf-8")
                checker.refresh()
                by_id = {c["id"]: c for c in checker.checks}
                self.assertEqual(by_id["sddm_theme"]["status"], "ok")
                self.assertEqual(by_id["hyprlock_include"]["status"], "ok")
                self.assertTrue(checker.copyCommand("sudo ./scripts/install-sddm.sh"))

                real_model = REPO_ROOT / "models" / "depth-anything-v2-small.onnx"
                if real_model.is_file():
                    bad_depth.unlink()
                    checker2 = SetupChecker(
                        repo_root=REPO_ROOT,
                        model_dir=REPO_ROOT / "models",
                        helper_bin=helper_bin,
                        key_specs_file=key_specs,
                        policy_file=policy,
                        sddm_theme_dir=theme_dir,
                        shared_cache_dir=shared_dir,
                        hypr_main_file=hypr_main,
                        hypr_include_file=hypr_inc,
                    )
                    by_id2 = {c["id"]: c for c in checker2.checks}
                    self.assertEqual(by_id2["model_download_depth"]["status"], "ok")
            finally:
                if orig_env is None:
                    os.environ.pop("DEPTHLOCK_TEST_MODE", None)
                else:
                    os.environ["DEPTHLOCK_TEST_MODE"] = orig_env

    def test_setup_page_and_version_in_qml(self) -> None:
        from depthlock_gui import __version__ as gui_version
        from depthlock_gui.setup_checker import SetupChecker

        self.assertEqual(gui_version, "0.2.0")
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            detector = ThemeDetector()
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            state = StagedSettingsModel(state_file=t / "state.json")
            gallery = GalleryModel(default_dir=t)
            hypr = HyprlockSettingsModel(
                state,
                hypr_json=t / "hyprlock.json",
                watch_json=t / "watch.json",
                include_file=t / "hypr" / "depthlock.conf",
                main_file=t / "hypr" / "hyprlock.conf",
            )
            checker = SetupChecker(
                repo_root=REPO_ROOT,
                model_dir=t / "models",
                helper_bin=t / "missing-helper",
                key_specs_file=t / "missing-specs.json",
                policy_file=t / "missing-policy",
                sddm_theme_dir=t / "missing-theme",
                shared_cache_dir=t / "missing-shared",
                hypr_main_file=t / "hypr" / "hyprlock.conf",
                hypr_include_file=t / "hypr" / "depthlock.conf",
            )
            warnings = []
            engine = create_engine(
                self.app,
                detector,
                state,
                gallery_model=gallery,
                ui_prefs=ui_prefs,
                hyprlock_model=hypr,
                setup_checker=checker,
            )
            engine.warnings.connect(lambda w: warnings.extend([x.toString() for x in w]))
            win = engine.rootObjects()[0]
            try:
                self.assertEqual(engine.rootContext().contextProperty("appVersion"), "0.2.0")
                win.setProperty("currentPage", 6)
                self.app.processEvents()
                win.setProperty("currentPage", 7)
                self.app.processEvents()
                self.assertEqual(warnings, [])
            finally:
                win.close()
                del engine
                self.app.processEvents()


class DepthlockPerfAndDragTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_clock_drag_200_moves_zero_reslice_single_commit_and_bounded_time(self) -> None:
        import numpy as np
        from PyQt6.QtCore import QPoint, QPointF
        from PyQt6.QtTest import QTest
        from depthlock.cache import compute_raw_depth_key, get_default_model_path
        from depthlock_gui.perf import PerfMonitor

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            wall = t / "wall.png"
            Image.new("RGB", (1920, 1080), (40, 80, 120)).save(wall)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            try:
                model_name = get_default_model_path(mode="depth").name
            except Exception:
                model_name = "depth-anything-v2-small.onnx"
            raw_key = compute_raw_depth_key(wall, 1920, 1080, model_name)
            raw_dir = bridge._cache_root / ".raw_depth" / raw_key
            raw_dir.mkdir(parents=True, exist_ok=True)
            depth = np.linspace(0.0, 1.0, 640 * 360, dtype=np.float32).reshape(360, 640)
            np.save(raw_dir / "depth_preview.npy", depth)
            Image.new("RGB", (640, 360), (40, 80, 120)).save(raw_dir / "bg_preview.jpg")

            detector = ThemeDetector()
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            state = StagedSettingsModel(state_file=t / "state.json")
            state.selectedWallpaper = str(wall)
            gallery = GalleryModel(default_dir=t)
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=t / "shared")

            orig_perf = os.environ.get("DEPTHLOCK_PERF")
            os.environ["DEPTHLOCK_PERF"] = "1"
            try:
                perf = PerfMonitor()
            finally:
                if orig_perf is None:
                    os.environ.pop("DEPTHLOCK_PERF", None)
                else:
                    os.environ["DEPTHLOCK_PERF"] = orig_perf

            engine = create_engine(
                self.app,
                detector,
                state,
                gallery_model=gallery,
                processor_bridge=bridge,
                sddm_apply=coord,
                ui_prefs=ui_prefs,
                perf_monitor=perf,
            )
            win = engine.rootObjects()[0]
            try:
                win.setWidth(1280)
                win.setHeight(800)
                win.setProperty("currentPage", win.property("previewPageIndex"))
                QTest.qWait(100)

                def walk(o, out=None, seen=None):
                    if out is None:
                        out, seen = [], set()
                    if id(o) in seen:
                        return out
                    seen.add(id(o))
                    out.append(o)
                    for c in o.children():
                        walk(c, out, seen)
                    if hasattr(o, "childItems"):
                        for c in o.childItems():
                            walk(c, out, seen)
                    return out

                drag_area = None
                for o in walk(win):
                    if hasattr(o, "isVisible") and o.isVisible() and "MouseArea" in o.metaObject().className():
                        if o.property("grabOffsetX") is not None:
                            drag_area = o
                            break
                self.assertIsNotNone(drag_area)

                init_x_ratio = state.clockXRatio
                init_y_ratio = state.clockYRatio
                perf.reset_records()

                center = drag_area.mapToItem(win.contentItem(), QPointF(drag_area.width() / 2, drag_area.height() / 2))
                sx, sy = int(round(center.x())), int(round(center.y()))
                QTest.mousePress(win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(sx, sy))
                for i in range(1, 201):
                    dx = int(round((i % 50) * 2 - 40))
                    dy = int(round((i // 50) * 15 - 20))
                    QTest.mouseMove(win, QPoint(sx + dx, sy + dy))
                QTest.mouseRelease(win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(sx + 38, sy + 25))
                self.app.processEvents()

                totals = perf.totals()
                self.assertEqual(totals["reslice_calls"], 0)
                self.assertLessEqual(totals["state_writes"], 1)
                self.assertEqual(totals["state_writes"], 1)

                records = [r for r in perf.records() if r["kind"] == "clock_drag"]
                self.assertGreaterEqual(len(records), 150)
                for rec in records:
                    self.assertEqual(rec["reslice_calls"], 0)
                    self.assertEqual(rec["state_writes"], 0)
                    self.assertLess(rec["handler_ms"], 10.0)

                self.assertTrue(
                    abs(state.clockXRatio - init_x_ratio) > 0.005 or abs(state.clockYRatio - init_y_ratio) > 0.005
                )
            finally:
                win.close()
                del engine
                self.app.processEvents()

    def test_hash_cache_depth_signature_skip_and_coalesced_reslice(self) -> None:
        from unittest.mock import patch
        import numpy as np
        from PyQt6.QtTest import QTest
        from depthlock.cache import compute_cache_key, compute_raw_depth_key, get_default_model_path
        from depthlock_gui.perf import PerfMonitor

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            wall = t / "wall.png"
            Image.new("RGB", (320, 180), (20, 60, 110)).save(wall)

            open_count = 0
            orig_open = Path.open

            def counting_open(self_path, *args, **kwargs):
                nonlocal open_count
                if self_path.resolve() == wall.resolve():
                    open_count += 1
                return orig_open(self_path, *args, **kwargs)

            with patch.object(Path, "open", counting_open):
                k1 = compute_cache_key(wall, 1920, 1080, "m.onnx", "s1")
                k2 = compute_cache_key(wall, 1920, 1080, "m.onnx", "s2")
                k3 = compute_cache_key(wall, 1920, 1080, "m.onnx", "s1")
            self.assertEqual(k1, k3)
            self.assertNotEqual(k1, k2)
            self.assertEqual(open_count, 1)

            Image.new("RGB", (320, 180), (200, 30, 30)).save(wall)
            k4 = compute_cache_key(wall, 1920, 1080, "m.onnx", "s1")
            self.assertNotEqual(k4, k1)

            cache_root = t / "sddm-cache"
            try:
                model_name = get_default_model_path(mode="depth").name
            except Exception:
                model_name = "depth-anything-v2-small.onnx"
            raw_key = compute_raw_depth_key(wall, 1920, 1080, model_name)
            raw_dir = cache_root / ".raw_depth" / raw_key
            raw_dir.mkdir(parents=True, exist_ok=True)
            depth = np.linspace(0.0, 1.0, 320 * 180, dtype=np.float32).reshape(180, 320)
            np.save(raw_dir / "depth_preview.npy", depth)
            Image.new("RGB", (320, 180), (40, 80, 120)).save(raw_dir / "bg_preview.jpg")

            orig_perf = os.environ.get("DEPTHLOCK_PERF")
            os.environ["DEPTHLOCK_PERF"] = "1"
            try:
                perf = PerfMonitor()
            finally:
                if orig_perf is None:
                    os.environ.pop("DEPTHLOCK_PERF", None)
                else:
                    os.environ["DEPTHLOCK_PERF"] = orig_perf

            provider = LiveSliceImageProvider()
            slicer = LiveSlicer(provider=provider, cache_root=cache_root)
            slicer.set_perf_monitor(perf)
            slicer.sync(str(wall), "depth", True, 1920, 1080, 0.35, 0.12, 0.4)
            self.assertEqual(perf.totals()["reslice_calls"], 1)

            for _ in range(10):
                slicer.sync(str(wall), "depth", True, 1920, 1080, 0.35, 0.12, 0.4)
                slicer.scheduleSync(str(wall), "depth", True, 1920, 1080, 0.35, 0.12, 0.4)
            self.assertEqual(perf.totals()["reslice_calls"], 1)

            perf.reset_records()
            for i in range(20):
                slicer.scheduleSync(str(wall), "depth", True, 1920, 1080, 0.10 + i * 0.01, 0.05, 0.4)
            QTest.qWait(250)
            self.assertLessEqual(perf.totals()["reslice_calls"], 3)
            self.assertGreaterEqual(perf.totals()["reslice_calls"], 1)


class DepthlockSliderGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_all_sliders_and_slots_keep_geometry_across_default_toggles(self) -> None:
        from PyQt6.QtCore import QPointF
        from PyQt6.QtTest import QTest

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            detector = ThemeDetector()
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            state = StagedSettingsModel(state_file=t / "state.json")
            state.restoreDefaults()
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=t / "shared")
            hypr = HyprlockSettingsModel(
                state,
                hypr_json=t / "hyprlock.json",
                watch_json=t / "watch.json",
                include_file=t / "hypr" / "depthlock.conf",
                main_file=t / "hypr" / "hyprlock.conf",
            )

            engine = create_engine(
                self.app,
                detector,
                state,
                gallery_model=gallery,
                processor_bridge=bridge,
                sddm_apply=coord,
                ui_prefs=ui_prefs,
                hyprlock_model=hypr,
            )
            win = engine.rootObjects()[0]
            try:
                win.setWidth(1280)
                win.setHeight(800)
                QTest.qWait(80)

                def walk(o, out=None, seen=None):
                    if out is None:
                        out, seen = [], set()
                    if id(o) in seen:
                        return out
                    seen.add(id(o))
                    out.append(o)
                    for c in o.children():
                        walk(c, out, seen)
                    if hasattr(o, "childItems"):
                        for c in o.childItems():
                            walk(c, out, seen)
                    return out

                def snapshot_page(page_idx: int):
                    win.setProperty("currentPage", page_idx)
                    QTest.qWait(60)
                    objs = walk(win)
                    if page_idx == 3:
                        for o in objs:
                            if "EffectPage" in o.metaObject().className():
                                o.setProperty("advancedExpanded", True)
                                break
                        QTest.qWait(60)
                        objs = walk(win)

                    rows = []
                    for o in objs:
                        if o.objectName() == "controlColumn" and hasattr(o, "isVisible") and o.isVisible():
                            sliders = [c for c in walk(o) if "MinimalSlider" in c.metaObject().className() and c.isVisible()]
                            if not sliders:
                                continue
                            s = sliders[0]
                            vs = [c for c in walk(o) if c.objectName() == "valueSlot"]
                            rs = [c for c in walk(o) if c.objectName() == "resetSlot"]
                            self.assertEqual(len(vs), 1)
                            self.assertEqual(len(rs), 1)
                            spt = s.mapToItem(win.contentItem(), QPointF(0, 0))
                            cpt = o.mapToItem(win.contentItem(), QPointF(0, 0))
                            rows.append(
                                (
                                    round(cpt.x(), 1),
                                    round(spt.x(), 1),
                                    round(s.width(), 1),
                                    round(vs[0].width(), 1),
                                    round(vs[0].height(), 1),
                                    round(rs[0].width(), 1),
                                    round(rs[0].height(), 1),
                                )
                            )
                    return rows

                page_cases = [
                    (1, [
                        ("clockScale", 1.55),
                        ("clockOpacity", 0.35),
                        ("clockXRatio", 0.12),
                        ("clockYRatio", 0.80),
                    ]),
                    (2, [
                        ("dockOpacity", 0.35),
                        ("dockRadius", 4),
                        ("dockBottomMargin", 110),
                    ]),
                    (3, [
                        ("nearThreshold", 0.250),
                        ("farThreshold", 0.120),
                        ("featherRadius", 9.50),
                    ]),
                    (4, [
                        ("clockSize", 250),
                        ("fgSize", 2000),
                    ]),
                    (7, [
                        ("maxCacheEntries", 45),
                    ]),
                ]

                control_xs = set()
                for page_idx, fields in page_cases:
                    before = snapshot_page(page_idx)
                    self.assertEqual(len(before), len(fields))
                    for item in before:
                        control_xs.add(item[0])

                    for idx, (attr, non_default) in enumerate(fields):
                        target = hypr if page_idx == 4 else (ui_prefs if page_idx == 7 else state)
                        orig_val = getattr(target, attr)
                        setattr(target, attr, non_default)
                        QTest.qWait(40)
                        mid = snapshot_page(page_idx)
                        self.assertEqual(mid[idx], before[idx], f"{attr} moved when set to non-default")

                        setattr(target, attr, orig_val)
                        QTest.qWait(40)
                        after = snapshot_page(page_idx)
                        self.assertEqual(after[idx], before[idx], f"{attr} moved when restored to default")

                self.assertEqual(len(control_xs), 1)
            finally:
                win.close()
                del engine
                self.app.processEvents()

    def test_minimal_slider_grab_offset_keyboard_wheel_track_step_and_focus(self) -> None:
        from PyQt6.QtCore import QPoint, QPointF
        from PyQt6.QtGui import QWheelEvent
        from PyQt6.QtTest import QTest

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            detector = ThemeDetector()
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            state = StagedSettingsModel(state_file=t / "state.json")
            state.restoreDefaults()
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=t / "shared")

            engine = create_engine(
                self.app,
                detector,
                state,
                gallery_model=gallery,
                processor_bridge=bridge,
                sddm_apply=coord,
                ui_prefs=ui_prefs,
            )
            win = engine.rootObjects()[0]
            try:
                win.setWidth(1280)
                win.setHeight(800)
                win.setProperty("currentPage", 1)
                QTest.qWait(80)

                def walk(o, out=None, seen=None):
                    if out is None:
                        out, seen = [], set()
                    if id(o) in seen:
                        return out
                    seen.add(id(o))
                    out.append(o)
                    for c in o.children():
                        walk(c, out, seen)
                    if hasattr(o, "childItems"):
                        for c in o.childItems():
                            walk(c, out, seen)
                    return out

                sliders = [
                    o for o in walk(win)
                    if hasattr(o, "isVisible") and o.isVisible() and "MinimalSlider" in o.metaObject().className()
                ]
                self.assertGreaterEqual(len(sliders), 1)
                slider = sliders[0]
                handle = slider.property("handle")
                self.assertAlmostEqual(slider.property("value"), 1.0, places=3)

                edge_pt = handle.mapToItem(win.contentItem(), QPointF(1.0, handle.height() / 2.0))
                QTest.mousePress(
                    win,
                    Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                    QPoint(int(round(edge_pt.x())), int(round(edge_pt.y()))),
                )
                QTest.qWait(20)
                self.assertAlmostEqual(slider.property("value"), 1.0, places=3)
                self.assertAlmostEqual(state.clockScale, 1.0, places=3)
                self.assertTrue(slider.property("activeFocus"))

                QTest.mouseMove(
                    win,
                    QPoint(int(round(edge_pt.x())) + 30, int(round(edge_pt.y()))),
                )
                QTest.qWait(20)
                dragged_val = float(slider.property("value"))
                self.assertGreater(dragged_val, 1.0)
                self.assertAlmostEqual(round(dragged_val / 0.05) * 0.05, dragged_val, places=5)
                QTest.mouseRelease(
                    win,
                    Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                    QPoint(int(round(edge_pt.x())) + 30, int(round(edge_pt.y()))),
                )
                QTest.qWait(20)

                track_left_pt = slider.mapToItem(win.contentItem(), QPointF(12.0, slider.height() / 2.0))
                QTest.mouseClick(
                    win,
                    Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                    QPoint(int(round(track_left_pt.x())), int(round(track_left_pt.y()))),
                )
                QTest.qWait(20)
                clicked_val = float(slider.property("value"))
                self.assertLess(clicked_val, 0.75)
                self.assertAlmostEqual(round(clicked_val / 0.05) * 0.05, clicked_val, places=5)

                before_arrow = float(slider.property("value"))
                QTest.keyClick(win, Qt.Key.Key_Right)
                QTest.qWait(20)
                after_right = float(slider.property("value"))
                self.assertAlmostEqual(after_right, before_arrow + 0.05, places=5)
                QTest.keyClick(win, Qt.Key.Key_Left)
                QTest.qWait(20)
                self.assertAlmostEqual(float(slider.property("value")), before_arrow, places=5)

                slider.setProperty("wheelEnabled", True)
                slider_center = slider.mapToItem(win.contentItem(), QPointF(slider.width() / 2.0, slider.height() / 2.0))
                wheel_ev = QWheelEvent(
                    slider_center,
                    win.mapToGlobal(QPoint(int(round(slider_center.x())), int(round(slider_center.y())))).toPointF(),
                    QPoint(0, 0),
                    QPoint(0, 120),
                    Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier,
                    Qt.ScrollPhase.NoScrollPhase,
                    False,
                )
                QApplication.sendEvent(win, wheel_ev)
                QTest.qWait(20)
                self.assertGreater(float(slider.property("value")), before_arrow)

                slider.setProperty("wheelEnabled", False)
            finally:
                win.close()
                del engine
                self.app.processEvents()


class DepthlockLayoutAndPolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_layout_alignment_live_presets_preview_toggle_and_overflow(self) -> None:
        from datetime import datetime
        from PyQt6.QtCore import QPointF
        from PyQt6.QtTest import QTest
        from depthlock_gui.ui_prefs import DEFAULT_UI_PREFS

        self.assertEqual(DEFAULT_UI_PREFS["windowWidth"], 1240)
        self.assertEqual(DEFAULT_UI_PREFS["windowHeight"], 740)

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            detector = ThemeDetector()
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            state = StagedSettingsModel(state_file=t / "state.json")
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=t / "shared")
            warnings: list[str] = []

            engine = create_engine(
                self.app,
                detector,
                state,
                gallery_model=gallery,
                processor_bridge=bridge,
                sddm_apply=coord,
                ui_prefs=ui_prefs,
            )
            engine.warnings.connect(lambda w: warnings.extend([x.toString() for x in w]))
            win = engine.rootObjects()[0]
            try:
                def walk(o, out=None, seen=None):
                    if out is None:
                        out, seen = [], set()
                    if id(o) in seen:
                        return out
                    seen.add(id(o))
                    out.append(o)
                    for c in o.children():
                        walk(c, out, seen)
                    if hasattr(o, "childItems"):
                        for c in o.childItems():
                            walk(c, out, seen)
                    return out

                win.setWidth(1440)
                win.setHeight(900)
                win.setProperty("currentPage", 0)
                QTest.qWait(60)
                wall_x = None
                for o in walk(win):
                    if "SectionCard" in o.metaObject().className() and o.isVisible():
                        wall_x = o.mapToItem(win.contentItem(), QPointF(0, 0)).x()
                        break
                grid = next(o for o in walk(win) if "GridView" in o.metaObject().className() and o.isVisible())
                self.assertGreaterEqual(int(grid.property("rightMargin")), 12)
                self.assertLessEqual(
                    int(grid.property("cols")) * int(grid.property("cellWidth")),
                    int(grid.width()) - int(grid.property("rightMargin")),
                )

                win.setProperty("currentPage", 1)
                QTest.qWait(60)
                clk_x = None
                for o in walk(win):
                    if "SectionCard" in o.metaObject().className() and o.isVisible():
                        clk_x = o.mapToItem(win.contentItem(), QPointF(0, 0)).x()
                        break
                self.assertIsNotNone(wall_x)
                self.assertIsNotNone(clk_x)
                self.assertAlmostEqual(wall_x, clk_x, delta=1.0)

                today_iso = datetime.now().strftime("%Y-%m-%d")
                date_combo = next(
                    o for o in walk(win)
                    if "MinimalComboBox" in o.metaObject().className()
                    and o.isVisible()
                    and isinstance(o.property("model"), list)
                    and any("Numeric ISO" in str(item) for item in o.property("model"))
                )
                self.assertTrue(any(today_iso in str(item) for item in date_combo.property("model")))
                self.assertFalse(any("Saturday, December 12" in str(item) for item in date_combo.property("model")))

                win.setWidth(1150)
                QTest.qWait(40)
                self.assertEqual(win.property("currentPreviewPanelWidth"), 336)
                win.setWidth(1280)
                QTest.qWait(40)
                self.assertEqual(win.property("currentPreviewPanelWidth"), 370)

                buttons = [o for o in walk(win) if "MinimalButton" in o.metaObject().className() and o.isVisible()]
                self.assertFalse(any(b.property("text") == "Hide Preview" for b in buttons))
                self.assertTrue(any(b.property("text") == "Full preview" for b in buttons))
                hide_btn = next(b for b in buttons if b.property("text") == "Hide")
                hide_btn.clicked.emit()
                QTest.qWait(40)
                self.assertFalse(win.property("showSidePreview"))
                buttons = [o for o in walk(win) if "MinimalButton" in o.metaObject().className() and o.isVisible()]
                show_btn = next(b for b in buttons if b.property("text") == "Show preview")
                show_btn.clicked.emit()
                QTest.qWait(40)
                self.assertTrue(win.property("showSidePreview"))

                win.setProperty("currentPage", 3)
                QTest.qWait(40)
                effect_checks = [
                    o for o in walk(win)
                    if "MinimalCheckBox" in o.metaObject().className()
                    and o.isVisible()
                    and o.mapToItem(win.contentItem(), QPointF(0, 0)).x() < 900
                ]
                self.assertFalse(any(c.property("text") == "Show mask" for c in effect_checks))

                full_btn = next(
                    b for b in walk(win)
                    if "MinimalButton" in b.metaObject().className()
                    and b.isVisible()
                    and b.property("text") == "Full preview"
                )
                full_btn.clicked.emit()
                QTest.qWait(40)
                self.assertEqual(win.property("currentPage"), win.property("previewPageIndex"))

                bridge.showMask = True
                QTest.qWait(20)
                mask_cb = next(
                    o for o in walk(win)
                    if "MinimalCheckBox" in o.metaObject().className()
                    and o.isVisible()
                    and o.property("text") == "Show mask"
                )
                self.assertTrue(mask_cb.property("checked"))
                bridge.showMask = False
                QTest.qWait(20)
                self.assertFalse(mask_cb.property("checked"))

                win.setWidth(900)
                win.setHeight(600)
                win.setProperty("currentPage", 5)
                QTest.qWait(50)
                for o in walk(win):
                    cn = o.metaObject().className()
                    if ("PreviewPage" in cn or "MinimalCheckBox" in cn) and hasattr(o, "isVisible") and o.isVisible():
                        pt = o.mapToItem(win.contentItem(), QPointF(0, 0))
                        self.assertLessEqual(pt.x() + o.width(), 900.1)

                for mode in ("dark", "light"):
                    ui_prefs.themeMode = mode
                    for w, h in [(900, 600), (1280, 800)]:
                        win.setWidth(w)
                        win.setHeight(h)
                        for p in range(8):
                            win.setProperty("currentPage", p)
                            QTest.qWait(30)

                self.assertEqual(warnings, [])
            finally:
                win.close()
                del engine
                self.app.processEvents()

    def test_shared_cache_drift_detection_and_apply_button_state(self) -> None:
        import json
        from depthlock.publisher import publish_pair_to_shared_cache
        from depthlock_gui.gallery_model import GalleryModel
        from depthlock_gui.hyprlock_config import HyprlockSettingsModel
        from depthlock_gui.perf import PerfMonitor
        from depthlock_gui.setup_checker import SetupChecker
        from depthlock_gui.ui_prefs import UiPreferencesModel

        def walk(obj: QObject):
            yield obj
            for ch in obj.children():
                yield from walk(ch)

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            wall_a = t / "wall_a.png"
            wall_b = t / "wall_b.png"
            Image.new("RGB", (64, 36), (30, 80, 140)).save(wall_a)
            Image.new("RGB", (64, 36), (140, 60, 30)).save(wall_b)

            state_file = t / "sddm-wallpaper.json"
            state_file.write_text(
                json.dumps({"selectedWallpaper": str(wall_a.resolve())}),
                encoding="utf-8",
            )

            shared_dir = t / "shared"
            bg = t / "bg.jpg"
            fg = t / "fg.png"
            Image.new("RGB", (64, 36), (140, 60, 30)).save(bg)
            Image.new("RGBA", (64, 36), (0, 0, 0, 0)).save(fg)

            publish_pair_to_shared_cache(
                bg, fg, shared_dir, entry_key="entry_b", meta={"source": str(wall_b.resolve())}
            )
            m_drift = StagedSettingsModel(state_file=state_file, shared_cache_dir=shared_dir)
            self.assertEqual(m_drift._applied["selectedWallpaper"], str(wall_a.resolve()))
            self.assertTrue(m_drift.needsRepublish)
            self.assertTrue(m_drift.dirty)
            self.assertTrue(m_drift.needsWallpaperPublish())
            self.assertIn("does not match", m_drift.driftMessage)

            publish_pair_to_shared_cache(bg, fg, shared_dir, entry_key="entry_no_meta", meta=None)
            m_nometa = StagedSettingsModel(state_file=state_file, shared_cache_dir=shared_dir)
            self.assertTrue(m_nometa.needsRepublish)
            self.assertTrue(m_nometa.dirty)
            self.assertTrue(m_nometa.needsWallpaperPublish())

            detector = ThemeDetector()
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=shared_dir)
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui_prefs.json")
            hyprlock_model = HyprlockSettingsModel(
                m_nometa,
                hypr_json=t / "hyprlock.json",
                watch_json=t / "watch.json",
                include_file=t / "depthlock.conf",
                main_file=t / "hyprlock.conf",
            )
            checker = SetupChecker(
                model_dir=t / "models",
                helper_bin=t / "helper",
                key_specs_file=t / "specs.json",
                policy_file=t / "policy",
                sddm_theme_dir=t / "theme",
                shared_cache_dir=shared_dir,
                hypr_main_file=t / "hyprlock.conf",
                hypr_include_file=t / "depthlock.conf",
            )
            engine = create_engine(
                self.app,
                detector,
                m_nometa,
                gallery_model=gallery,
                processor_bridge=bridge,
                sddm_apply=coord,
                ui_prefs=ui_prefs,
                hyprlock_model=hyprlock_model,
                setup_checker=checker,
                perf_monitor=PerfMonitor(),
            )
            roots = engine.rootObjects()
            self.assertEqual(len(roots), 1)
            win = roots[0]
            try:
                self.app.processEvents()
                apply_btn = next(o for o in walk(win) if o.objectName() == "applyChangesButton")
                drift_banner = next(o for o in walk(win) if o.objectName() == "driftNoticeBanner")
                drift_label = next(o for o in walk(win) if o.objectName() == "driftNoticeLabel")
                self.assertTrue(apply_btn.property("enabled"))
                self.assertTrue(drift_banner.property("visible"))
                self.assertEqual(drift_label.property("text"), m_nometa.driftMessage)

                m_nometa.completeApply(True, "Applied")
                self.app.processEvents()
                self.assertFalse(m_nometa.needsRepublish)
                self.assertFalse(m_nometa.dirty)
                self.assertFalse(apply_btn.property("enabled"))
                self.assertFalse(drift_banner.property("visible"))
            finally:
                win.close()
                del engine
                self.app.processEvents()

            publish_pair_to_shared_cache(
                bg, fg, shared_dir, entry_key="entry_a", meta={"source": str(wall_a.resolve())}
            )
            m_clean = StagedSettingsModel(state_file=state_file, shared_cache_dir=shared_dir)
            self.assertFalse(m_clean.needsRepublish)
            self.assertFalse(m_clean.dirty)
            self.assertFalse(m_clean.needsWallpaperPublish())


class DepthlockStackedClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_stacked_depth_clock_qml_no_clip_and_variants(self) -> None:
        engine = QQmlApplicationEngine()
        comp = QQmlComponent(engine, QUrl.fromLocalFile(str(SDDM_COMPONENTS_DIR / "DepthClock.qml")))
        self.assertFalse(comp.isError(), [e.toString() for e in comp.errors()])

        clock = comp.create()
        self.assertIsNotNone(clock)
        self.assertFalse(clock.property("clip"))

        date_above = clock.children()[0]
        time_label = clock.children()[1]
        stacked_label = clock.children()[2]
        date_below = clock.children()[3]

        for item in (date_above, time_label, stacked_label, date_below):
            self.assertFalse(item.property("clip"))

        clock.setProperty("referenceHeight", 1080)
        self.assertTrue(time_label.property("visible"))
        self.assertFalse(stacked_label.property("visible"))
        self.assertTrue(date_above.property("visible"))
        self.assertFalse(date_below.property("visible"))

        clock.setProperty("clockLayout", "stacked")
        self.assertFalse(time_label.property("visible"))
        self.assertTrue(stacked_label.property("visible"))

        parts = str(stacked_label.property("text")).split("\n")
        self.assertEqual(len(parts), 2)
        self.assertEqual(int(stacked_label.property("lineCount")), 2)
        self.assertGreater(len(parts[0]), 0)
        self.assertEqual(len(parts[1]), 2)

        heights = []
        for spacing in (0.70, 0.88, 1.00, 1.15):
            clock.setProperty("clockLineSpacing", spacing)
            h = float(stacked_label.property("implicitHeight"))
            self.assertGreater(h, 0.0)
            self.assertFalse(stacked_label.property("clip"))
            heights.append(h)
        self.assertEqual(heights, sorted(heights))
        self.assertGreater(heights[-1], heights[0])

        clock.setProperty("clockLineSpacing", 0.40)
        self.assertAlmostEqual(float(stacked_label.property("lineHeight")), 0.70, places=3)
        clock.setProperty("clockLineSpacing", 1.50)
        self.assertAlmostEqual(float(stacked_label.property("lineHeight")), 1.15, places=3)

        clock.setProperty("datePosition", "below")
        self.assertFalse(date_above.property("visible"))
        self.assertTrue(date_below.property("visible"))

        clock.setProperty("datePosition", "hidden")
        self.assertFalse(date_above.property("visible"))
        self.assertFalse(date_below.property("visible"))

        clock.setProperty("datePosition", "above")
        clock.setProperty("dateVisible", False)
        self.assertFalse(date_above.property("visible"))
        self.assertFalse(date_below.property("visible"))
        clock.setProperty("dateVisible", True)

        from PyQt6.QtQml import QQmlExpression, qmlContext

        ctx_s = qmlContext(stacked_label)
        ctx_d = qmlContext(date_above)
        for align_val, qt_enum_name in [
            ("left", "Text.AlignLeft"),
            ("center", "Text.AlignHCenter"),
            ("right", "Text.AlignRight"),
        ]:
            clock.setProperty("clockAlignment", align_val)
            res_s, undef_s = QQmlExpression(ctx_s, stacked_label, f"horizontalAlignment === {qt_enum_name}").evaluate()
            res_d, undef_d = QQmlExpression(ctx_d, date_above, f"horizontalAlignment === {qt_enum_name}").evaluate()
            self.assertFalse(undef_s)
            self.assertFalse(undef_d)
            self.assertTrue(res_s, f"stacked_label horizontalAlignment != {qt_enum_name}")
            self.assertTrue(res_d, f"date_above horizontalAlignment != {qt_enum_name}")

        for use12 in (False, True):
            for leading in (True, False):
                clock.setProperty("clockUse12Hour", use12)
                clock.setProperty("clockLeadingZero", leading)
                row_parts = str(stacked_label.property("text")).split("\n")
                self.assertEqual(len(row_parts), 2)
                self.assertTrue(row_parts[0].isdigit())
                self.assertTrue(row_parts[1].isdigit())

    def test_time_format_preset_vs_custom_and_toggles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            model = StagedSettingsModel(state_file=Path(tmp) / "state.json")
            self.assertEqual(model.timeFormat, "HH:mm")
            self.assertFalse(model.clockUse12Hour)
            self.assertTrue(model.clockLeadingZero)
            self.assertFalse(model.isCustomTimeFormat)

            model.clockUse12Hour = True
            self.assertEqual(model.timeFormat, "hh:mm AP")
            self.assertFalse(model.isCustomTimeFormat)

            model.clockLeadingZero = False
            self.assertEqual(model.timeFormat, "h:mm AP")

            model.clockUse12Hour = False
            self.assertEqual(model.timeFormat, "H:mm")

            model.clockLeadingZero = True
            self.assertEqual(model.timeFormat, "HH:mm")

            model.timeFormat = "HH:mm:ss"
            model.clockUse12Hour = True
            self.assertEqual(model.timeFormat, "hh:mm:ss AP")

            model.timeFormat = "hh:mm"
            model.clockLeadingZero = False
            self.assertEqual(model.timeFormat, "h:mm")

            model.timeFormat = "HH 'hrs' mm"
            self.assertTrue(model.isCustomTimeFormat)
            model.clockUse12Hour = False
            model.clockLeadingZero = True
            self.assertEqual(model.timeFormat, "HH 'hrs' mm")
            self.assertFalse(model.clockUse12Hour)
            self.assertTrue(model.clockLeadingZero)

    def test_old_helper_compatibility_and_outdated_banner(self) -> None:
        import json
        import subprocess
        from depthlock_gui.gallery_model import GalleryModel
        from depthlock_gui.perf import PerfMonitor
        from depthlock_gui.setup_checker import SetupChecker
        from depthlock_gui.theme import ThemeDetector
        from depthlock_gui.ui_prefs import UiPreferencesModel

        new_keys = {
            "ClockLayout",
            "ClockAlignment",
            "ClockLineSpacing",
            "DatePosition",
            "ClockUse12Hour",
            "ClockLeadingZero",
        }
        repo_specs = load_key_specs()
        old_specs = json.loads(json.dumps(repo_specs))
        for k in new_keys:
            old_specs["keys"].pop(k, None)

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            theme_dir = t / "theme"
            theme_dir.mkdir()
            old_specs_file = t / "old_specs.json"
            old_specs_file.write_text(json.dumps(old_specs), encoding="utf-8")
            repo_specs_file = t / "repo_specs.json"
            repo_specs_file.write_text(json.dumps(repo_specs), encoding="utf-8")

            model = StagedSettingsModel(state_file=t / "state.json", sddm_theme_dir=theme_dir)
            default_payload = model.appearancePayload()
            self.assertTrue(new_keys.isdisjoint(default_payload.keys()))

            helper = REPO_ROOT / "scripts" / "depthlock-sddm-config"
            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_dir)
            env["DEPTHLOCK_HELPER_TEST_KEY_SPECS"] = str(old_specs_file)

            r_default = subprocess.run(
                [str(helper)],
                input=json.dumps(default_payload),
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(r_default.returncode, 0, r_default.stderr)

            model.fontFamily = "Inter"
            old_only_payload = model.appearancePayload()
            self.assertTrue(new_keys.isdisjoint(old_only_payload.keys()))
            r_old_only = subprocess.run(
                [str(helper)],
                input=json.dumps(old_only_payload),
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(r_old_only.returncode, 0, r_old_only.stderr)

            model.clockLayout = "stacked"
            partial_new_payload = model.appearancePayload()
            self.assertIn("ClockLayout", partial_new_payload)
            for other in new_keys - {"ClockLayout"}:
                self.assertNotIn(other, partial_new_payload)

            (theme_dir / "theme.conf.user").write_text("[General]\nClockLayout=stacked\n", encoding="utf-8")
            reconciled = StagedSettingsModel(state_file=t / "state2.json", sddm_theme_dir=theme_dir)
            reconciled.clockLayout = "horizontal"
            self.assertIn("ClockLayout", reconciled.appearancePayload())
            self.assertEqual(reconciled.appearancePayload()["ClockLayout"], "horizontal")

            fake_helper = t / "depthlock-sddm-config"
            fake_helper.write_text("#!/bin/sh\n", encoding="utf-8")
            fake_policy = t / "policy"
            fake_policy.write_text("<policyconfig/>", encoding="utf-8")
            coord_old = SddmApplyCoordinator(
                sddm_cache_root=t / "sddm-cache",
                shared_cache_root=t / "shared",
                helper_bin=fake_helper,
                installed_key_specs=old_specs_file,
            )
            self.assertTrue(coord_old.helperOutdated)
            self.assertEqual(
                coord_old.helperOutdatedMessage,
                "The SDDM helper needs updating for the new options. Run the install command below.",
            )

            coord_new = SddmApplyCoordinator(
                sddm_cache_root=t / "sddm-cache",
                shared_cache_root=t / "shared",
                helper_bin=fake_helper,
                installed_key_specs=repo_specs_file,
            )
            self.assertFalse(coord_new.helperOutdated)

            checker = SetupChecker(
                model_dir=t / "models",
                helper_bin=fake_helper,
                key_specs_file=old_specs_file,
                policy_file=fake_policy,
                sddm_theme_dir=theme_dir,
                shared_cache_dir=t / "shared",
                hypr_main_file=t / "hyprlock.conf",
                hypr_include_file=t / "depthlock.conf",
            )
            helper_check = next(c for c in checker.checks if c["id"] == "polkit_helper")
            self.assertEqual(helper_check["status"], "warn")
            self.assertIn("SDDM helper needs updating", helper_check["detail"])

            def walk(o, out=None, seen=None):
                if out is None:
                    out, seen = [], set()
                if id(o) in seen:
                    return out
                seen.add(id(o))
                out.append(o)
                for c in o.children():
                    walk(c, out, seen)
                if hasattr(o, "childItems"):
                    for c in o.childItems():
                        walk(c, out, seen)
                return out

            detector = ThemeDetector()
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            checker_ui = checker
            perf = PerfMonitor()
            engine = create_engine(
                self.app,
                detector,
                model,
                gallery_model=gallery,
                processor_bridge=bridge,
                sddm_apply=coord_old,
                ui_prefs=ui_prefs,
                setup_checker=checker_ui,
                perf_monitor=perf,
            )
            win = engine.rootObjects()[0]
            try:
                self.app.processEvents()
                banner = next(o for o in walk(win) if o.objectName() == "outdatedHelperBanner")
                label = next(o for o in walk(win) if o.objectName() == "outdatedHelperLabel")
                self.assertTrue(banner.property("visible"))
                self.assertEqual(label.property("text"), coord_old.helperOutdatedMessage)

                win.setProperty("currentPage", 1)
                self.app.processEvents()
                custom_note = next(o for o in walk(win) if o.objectName() == "customTimeFormatNote")
                self.assertFalse(custom_note.property("visible"))
                model.timeFormat = "HH 'hrs' mm"
                self.app.processEvents()
                self.assertTrue(custom_note.property("visible"))
            finally:
                win.close()
                del engine
                self.app.processEvents()

    def test_hyprlock_stacked_clock_alignment_and_date_position(self) -> None:
        from depthlock_gui.hyprlock_config import HyprlockSettingsModel

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            sddm = StagedSettingsModel(state_file=t / "sddm.json")
            sddm.clockLayout = "stacked"
            sddm.clockAlignment = "left"
            sddm.clockLineSpacing = 0.85
            sddm.datePosition = "below"
            sddm.clockUse12Hour = True
            sddm.clockLeadingZero = False

            hypr = HyprlockSettingsModel(
                sddm,
                hypr_json=t / "hyprlock.json",
                watch_json=t / "watch.json",
                include_file=t / "hypr" / "depthlock.conf",
                main_file=t / "hypr" / "hyprlock.conf",
            )
            hypr.syncWithSddm = True
            txt = hypr.render_include_conf()
            self.assertIn("date +\"%-I\"", txt)
            self.assertIn("date +\"%M\"", txt)
            self.assertIn("halign = left", txt)
            self.assertIn("text_align = left", txt)

            self.assertEqual(txt.count("label {"), 6)
            sddm.datePosition = "hidden"
            txt_hidden = hypr.render_include_conf()
            self.assertEqual(txt_hidden.count("label {"), 5)


class DepthlockDockTintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_neutral_mode_payload_and_theme_conf_user_identical_and_strips_old_colors(self) -> None:
        import json
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            theme_clean = t / "theme_clean"
            theme_legacy = t / "theme_legacy"
            theme_clean.mkdir()
            theme_legacy.mkdir()

            model = StagedSettingsModel(state_file=t / "state.json", sddm_theme_dir=theme_clean)
            payload = model.appearancePayload()
            expected_legacy_keys = {
                "Font",
                "TimeFormat",
                "DateFormat",
                "ClockVisible",
                "ClockXRatio",
                "ClockYRatio",
                "ClockColor",
                "DateColor",
                "AccentColor",
                "ClockScale",
                "ClockOpacity",
                "ClockFontWeight",
                "DateVisible",
                "DockOpacity",
                "DockRadius",
                "DockBottomMargin",
                "ShowUserSelector",
                "ShowSessionSelector",
                "ShowPowerButtons",
                "ShowPasswordToggle",
            }
            self.assertEqual(set(payload.keys()), expected_legacy_keys)
            for k in (
                "DockTintMode",
                "DockCustomColor",
                "DockBgColor",
                "DockTextColor",
                "DockMutedTextColor",
                "DockBorderColor",
                "DockFieldBgColor",
                "DockAccentColor",
            ):
                self.assertNotIn(k, payload)

            helper = REPO_ROOT / "scripts" / "depthlock-sddm-config"
            env = os.environ.copy()
            env["DEPTHLOCK_TEST_MODE"] = "1"
            env["DEPTHLOCK_HELPER_TEST_KEY_SPECS"] = str(REPO_ROOT / "configs" / "key_specs.json")

            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_clean)
            subprocess.run(
                [str(helper)],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                env=env,
                check=True,
            )

            legacy_only = {k: v for k, v in payload.items() if k in expected_legacy_keys}
            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_legacy)
            subprocess.run(
                [str(helper)],
                input=json.dumps(legacy_only),
                text=True,
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertEqual(
                (theme_clean / "theme.conf.user").read_text(encoding="utf-8"),
                (theme_legacy / "theme.conf.user").read_text(encoding="utf-8"),
            )

            theme_dirty = t / "theme_dirty"
            theme_dirty.mkdir()
            (theme_dirty / "theme.conf.user").write_text(
                "[General]\n"
                "Font=Inter\n"
                "DockTintMode=custom\n"
                "DockCustomColor=#334455\n"
                "DockBgColor=#223344\n"
                "DockTextColor=#F4F4F5\n"
                "DockMutedTextColor=#C0C8D2\n"
                "DockBorderColor=#2EFFFFFF\n"
                "DockFieldBgColor=#14FFFFFF\n"
                "DockAccentColor=#99CCFF\n",
                encoding="utf-8",
            )
            m2 = StagedSettingsModel(state_file=t / "state2.json", sddm_theme_dir=theme_dirty)
            m2.dockTintMode = "neutral"
            neutral_payload = m2.appearancePayload()
            self.assertEqual(neutral_payload.get("DockTintMode"), "neutral")
            for k in (
                "DockBgColor",
                "DockTextColor",
                "DockMutedTextColor",
                "DockBorderColor",
                "DockFieldBgColor",
                "DockAccentColor",
            ):
                self.assertNotIn(k, neutral_payload)

            env["DEPTHLOCK_HELPER_TEST_THEME_DIR"] = str(theme_dirty)
            subprocess.run(
                [str(helper)],
                input=json.dumps(neutral_payload),
                text=True,
                capture_output=True,
                env=env,
                check=True,
            )
            written = (theme_dirty / "theme.conf.user").read_text(encoding="utf-8")
            self.assertIn("DockTintMode=neutral", written)
            self.assertIn("Font=Inter", written)
            for k in (
                "DockBgColor",
                "DockTextColor",
                "DockMutedTextColor",
                "DockBorderColor",
                "DockFieldBgColor",
                "DockAccentColor",
            ):
                self.assertNotIn(k, written)

    def test_dock_contrast_enforced_across_wallpapers_and_low_opacity(self) -> None:
        from depthlock_gui.dock_tint import (
            composite_over,
            contrast_ratio,
            parse_hex_rgb,
            resolve_dock_palette,
            sample_dock_backdrop,
        )

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            cases = [
                ("bright", (245, 246, 250), "auto", "#1E293B", False),
                ("dark", (10, 14, 22), "auto", "#1E293B", False),
                ("grayscale", (132, 132, 132), "auto", "#1E293B", False),
                ("low_color", (82, 88, 92), "auto", "#1E293B", False),
                ("custom_white_on_dark", (8, 10, 14), "custom", "#FFFFFF", True),
                ("custom_black_on_bright", (248, 248, 250), "custom", "#050505", True),
                ("custom_midgray_on_midgray", (118, 118, 118), "custom", "#777777", True),
            ]
            for name, rgb, mode, custom_hex, expect_adjusted in cases:
                img_path = t / f"{name}.png"
                Image.new("RGB", (640, 360), rgb).save(img_path)
                sample = sample_dock_backdrop(str(img_path), 1920, 1080)
                self.assertIsNotNone(sample)
                backdrop_rgb = sample["backdrop_rgb"]

                for opacity in (0.30, 0.85):
                    pal = resolve_dock_palette(
                        mode=mode,
                        wallpaper_path=str(img_path),
                        custom_color=custom_hex,
                        dock_opacity=opacity,
                        output_width=1920,
                        output_height=1080,
                    )
                    bg_rgb = parse_hex_rgb(pal["dockBgColor"])
                    txt_rgb = parse_hex_rgb(pal["dockTextColor"])
                    muted_rgb = parse_hex_rgb(pal["dockMutedTextColor"])
                    accent_rgb = parse_hex_rgb(pal["dockAccentColor"])
                    self.assertIsNotNone(bg_rgb)
                    self.assertIsNotNone(txt_rgb)
                    self.assertIsNotNone(muted_rgb)
                    self.assertIsNotNone(accent_rgb)

                    comp_rgb = composite_over(bg_rgb, opacity, backdrop_rgb)
                    self.assertGreaterEqual(contrast_ratio(txt_rgb, bg_rgb), 4.5, f"{name}@{opacity} glass")
                    self.assertGreaterEqual(contrast_ratio(txt_rgb, comp_rgb), 4.5, f"{name}@{opacity} comp")
                    self.assertGreaterEqual(contrast_ratio(muted_rgb, bg_rgb), 4.5, f"{name}@{opacity} muted glass")
                    self.assertGreaterEqual(contrast_ratio(muted_rgb, comp_rgb), 4.5, f"{name}@{opacity} muted comp")

                    field_alpha = int(pal["dockFieldBgColor"][1:3], 16) / 255.0
                    field_rgb = parse_hex_rgb(pal["dockFieldBgColor"])
                    field_glass = composite_over(field_rgb, field_alpha, bg_rgb)
                    field_comp = composite_over(field_rgb, field_alpha, comp_rgb)
                    self.assertGreaterEqual(contrast_ratio(txt_rgb, field_glass), 4.5, f"{name}@{opacity} field glass")
                    self.assertGreaterEqual(contrast_ratio(txt_rgb, field_comp), 4.5, f"{name}@{opacity} field comp")

                    perceived = (0.299 * accent_rgb[0] + 0.587 * accent_rgb[1] + 0.114 * accent_rgb[2]) / 255.0
                    btn_txt = (9, 9, 11) if perceived > 0.58 else (244, 244, 245)
                    self.assertGreaterEqual(contrast_ratio(btn_txt, accent_rgb), 4.5, f"{name}@{opacity} button")

                    if name == "grayscale":
                        self.assertEqual(bg_rgb[0], bg_rgb[1])
                        self.assertEqual(bg_rgb[1], bg_rgb[2])
                    if expect_adjusted and opacity == 0.30:
                        self.assertTrue(pal["adjusted"], f"{name} expected contrast adjustment at 0.30 opacity")

    def test_login_dock_view_qml_hyprlock_and_ui_note(self) -> None:
        from depthlock_gui.gallery_model import GalleryModel
        from depthlock_gui.hyprlock_config import HyprlockSettingsModel
        from depthlock_gui.perf import PerfMonitor
        from depthlock_gui.theme import ThemeDetector
        from depthlock_gui.ui_prefs import UiPreferencesModel

        engine = QQmlApplicationEngine()
        comp = QQmlComponent(engine, QUrl.fromLocalFile(str(SDDM_COMPONENTS_DIR / "LoginDockView.qml")))
        self.assertFalse(comp.isError(), [e.toString() for e in comp.errors()])
        dock_view = comp.create()
        self.assertIsNotNone(dock_view)
        self.assertEqual(dock_view.property("dockTintMode"), "neutral")
        dock_view.setProperty("dockTintMode", "auto")
        dock_view.setProperty("dockBgColor", "#DDE4EE")
        dock_view.setProperty("dockTextColor", "#09090B")
        self.assertEqual(dock_view.property("dockTextColor").name().upper(), "#09090B")

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            wall = t / "blue.png"
            Image.new("RGB", (320, 180), (20, 60, 130)).save(wall)
            sddm = StagedSettingsModel(state_file=t / "sddm.json")
            hypr = HyprlockSettingsModel(
                sddm,
                hypr_json=t / "hypr.json",
                watch_json=t / "watch.json",
                include_file=t / "depthlock.conf",
                main_file=t / "hyprlock.conf",
            )
            hypr.syncWithSddm = True
            neutral_conf = hypr.render_include_conf()
            self.assertIn("inner_color = rgba(17, 17, 20, 0.72)", neutral_conf)

            sddm.selectedWallpaper = str(wall)
            sddm.dockTintMode = "auto"
            tinted_conf = hypr.render_include_conf()
            self.assertNotIn("inner_color = rgba(17, 17, 20, 0.72)", tinted_conf)

            detector = ThemeDetector()
            gallery = GalleryModel(default_dir=t)
            bridge = ProcessorBridge(sddm_cache_root=t / "sddm-cache")
            coord = SddmApplyCoordinator(sddm_cache_root=t / "sddm-cache", shared_cache_root=t / "shared")
            ui_prefs = UiPreferencesModel(prefs_file=t / "ui.json")
            perf = PerfMonitor()
            gui_engine = create_engine(
                self.app,
                detector,
                sddm,
                gallery_model=gallery,
                processor_bridge=bridge,
                sddm_apply=coord,
                ui_prefs=ui_prefs,
                hyprlock_model=hypr,
                perf_monitor=perf,
            )
            win = gui_engine.rootObjects()[0]
            try:
                win.setProperty("currentPage", 2)
                self.app.processEvents()

                def walk(o, out=None, seen=None):
                    if out is None:
                        out, seen = [], set()
                    if id(o) in seen:
                        return out
                    seen.add(id(o))
                    out.append(o)
                    for c in o.children():
                        walk(c, out, seen)
                    if hasattr(o, "childItems"):
                        for c in o.childItems():
                            walk(c, out, seen)
                    return out

                note = next(o for o in walk(win) if o.objectName() == "dockTintContrastNote")
                self.assertTrue(note.property("visible"))
                sddm.dockTintMode = "neutral"
                self.app.processEvents()
                self.assertFalse(note.property("visible"))
            finally:
                win.close()
                del gui_engine
                self.app.processEvents()



if __name__ == "__main__":
    unittest.main()
