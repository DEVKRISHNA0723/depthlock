from __future__ import annotations

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuickControls2 import QQuickStyle
from PyQt6.QtWidgets import QApplication

from depthlock_gui import __version__
from depthlock_gui.gallery_model import GalleryModel
from depthlock_gui.hyprlock_config import HyprlockSettingsModel
from depthlock_gui.live_slicer import LiveSliceImageProvider, LiveSlicer
from depthlock_gui.perf import PerfMonitor
from depthlock_gui.processor_bridge import ProcessorBridge
from depthlock_gui.sddm_apply import SddmApplyCoordinator
from depthlock_gui.setup_checker import SetupChecker
from depthlock_gui.state import StagedSettingsModel
from depthlock_gui.theme import ThemeDetector
from depthlock_gui.ui_prefs import UiPreferencesModel


def create_engine(
    app: QApplication,
    theme_detector: ThemeDetector,
    settings_model: StagedSettingsModel,
    gallery_model: GalleryModel | None = None,
    processor_bridge: ProcessorBridge | None = None,
    sddm_apply: SddmApplyCoordinator | None = None,
    ui_prefs: UiPreferencesModel | None = None,
    live_slicer: LiveSlicer | None = None,
    hyprlock_model: HyprlockSettingsModel | None = None,
    setup_checker: SetupChecker | None = None,
    perf_monitor: PerfMonitor | None = None,
) -> QQmlApplicationEngine:
    if gallery_model is None:
        gallery_model = GalleryModel(parent=app)
        gallery_model.sortBy = ui_prefs.gallerySort if ui_prefs is not None else "name"
        gallery_model.recursive = ui_prefs.galleryRecursive if ui_prefs is not None else False
        gallery_model.set_sources(settings_model.gallery_folders, settings_model.extra_files)
    if processor_bridge is None:
        processor_bridge = ProcessorBridge(parent=app)
    if sddm_apply is None:
        sddm_apply = SddmApplyCoordinator(parent=app)
        sddm_apply.applyCompleted.connect(settings_model.completeApply)
    if ui_prefs is None:
        ui_prefs = UiPreferencesModel(parent=app)
    if hyprlock_model is None:
        hyprlock_model = HyprlockSettingsModel(settings_model, parent=app)
    if setup_checker is None:
        setup_checker = SetupChecker(parent=app)
    if perf_monitor is None:
        perf_monitor = PerfMonitor(parent=app)

    settings_model.set_perf_monitor(perf_monitor)

    provider = LiveSliceImageProvider()
    if live_slicer is None:
        live_slicer = LiveSlicer(provider=provider, cache_root=processor_bridge._cache_root, parent=app)
    else:
        live_slicer._provider = provider
    live_slicer.set_perf_monitor(perf_monitor)

    def _sync_live() -> None:
        live_slicer.scheduleSync(
            settings_model.selectedWallpaper,
            settings_model.mode,
            settings_model.depthEnabled,
            settings_model.outputWidth,
            settings_model.outputHeight,
            settings_model.nearThreshold,
            settings_model.farThreshold,
            settings_model.featherRadius,
        )

    def _on_layers_changed() -> None:
        live_slicer.invalidate_signature()
        _sync_live()

    settings_model.stagedChanged.connect(_sync_live)
    processor_bridge.layersChanged.connect(_on_layers_changed)
    live_slicer.sync(
        settings_model.selectedWallpaper,
        settings_model.mode,
        settings_model.depthEnabled,
        settings_model.outputWidth,
        settings_model.outputHeight,
        settings_model.nearThreshold,
        settings_model.farThreshold,
        settings_model.featherRadius,
    )

    processor_bridge.maxCacheEntries = ui_prefs.maxCacheEntries
    sddm_apply.maxCacheEntries = ui_prefs.maxCacheEntries
    ui_prefs.prefsChanged.connect(lambda: setattr(processor_bridge, "maxCacheEntries", ui_prefs.maxCacheEntries))
    ui_prefs.prefsChanged.connect(lambda: setattr(sddm_apply, "maxCacheEntries", ui_prefs.maxCacheEntries))
    ui_prefs.prefsChanged.connect(lambda: setattr(gallery_model, "sortBy", ui_prefs.gallerySort))
    ui_prefs.prefsChanged.connect(lambda: setattr(gallery_model, "recursive", ui_prefs.galleryRecursive))

    gallery_model.foldersChanged.connect(
        lambda: settings_model.set_gallery_sources(
            gallery_model.folders,
            [str(p) for p in gallery_model._extra_files],
        )
    )

    engine = QQmlApplicationEngine()
    engine.addImageProvider("depthlive", provider)
    ctx = engine.rootContext()
    ctx.setContextProperty("themeDetector", theme_detector)
    ctx.setContextProperty("settingsModel", settings_model)
    ctx.setContextProperty("galleryModel", gallery_model)
    ctx.setContextProperty("processorBridge", processor_bridge)
    ctx.setContextProperty("sddmApply", sddm_apply)
    ctx.setContextProperty("uiPrefs", ui_prefs)
    ctx.setContextProperty("liveSlicer", live_slicer)
    ctx.setContextProperty("hyprlockModel", hyprlock_model)
    ctx.setContextProperty("setupChecker", setup_checker)
    ctx.setContextProperty("perfMonitor", perf_monitor)
    ctx.setContextProperty("appVersion", __version__)

    qml_dir = Path(__file__).resolve().parent / "qml"
    engine.addImportPath(str(qml_dir))
    main_qml = qml_dir / "MainWindow.qml"
    engine.load(QUrl.fromLocalFile(str(main_qml)))
    return engine


def main(argv: list[str] | None = None) -> int:
    QQuickStyle.setStyle("Fusion")
    QGuiApplication.setApplicationName("DepthLock Control Center")
    QGuiApplication.setOrganizationName("DepthLock")
    QGuiApplication.setDesktopFileName("depthlock-control-center")

    app = QApplication(argv if argv is not None else sys.argv)
    theme_detector = ThemeDetector(parent=app)
    ui_prefs = UiPreferencesModel(parent=app)
    settings_model = StagedSettingsModel(parent=app)
    gallery_model = GalleryModel(parent=app)
    gallery_model.sortBy = ui_prefs.gallerySort
    gallery_model.recursive = ui_prefs.galleryRecursive
    gallery_model.set_sources(settings_model.gallery_folders, settings_model.extra_files)
    processor_bridge = ProcessorBridge(parent=app)
    processor_bridge.maxCacheEntries = ui_prefs.maxCacheEntries

    engine = create_engine(
        app,
        theme_detector,
        settings_model,
        gallery_model,
        processor_bridge,
        ui_prefs=ui_prefs,
    )
    if not engine.rootObjects():
        return 1

    if os.environ.get("DEPTHLOCK_GUI_SMOKE_EXIT") == "1":
        return 0

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
