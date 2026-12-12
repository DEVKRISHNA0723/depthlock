"""Adaptive light/dark theme detector using XDG Desktop Portal D-Bus + Qt fallback."""

from __future__ import annotations

from PyQt6.QtCore import QObject, Qt, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage, QDBusVariant
from PyQt6.QtGui import QGuiApplication, QPalette

PORTAL_SERVICE = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
PORTAL_IFACE = "org.freedesktop.portal.Settings"
APPEARANCE_NS = "org.freedesktop.appearance"
COLOR_SCHEME_KEY = "color-scheme"


def _unwrap_dbus_value(val: object) -> int | None:
    """Extract an integer color-scheme value from a D-Bus reply or QDBusVariant."""
    if isinstance(val, QDBusVariant):
        val = val.variant()
    if isinstance(val, int) and not isinstance(val, bool):
        return val
    return None


class ThemeDetector(QObject):
    """Detects and tracks system light/dark preference with live D-Bus updates."""

    isDarkChanged = pyqtSignal()
    sourceChanged = pyqtSignal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._is_dark = False
        self._source = "qt-fallback"
        self._portal_connected = False

        self._detect_initial()
        self._subscribe_portal()
        app = QGuiApplication.instance()
        if app is not None:
            app.styleHints().colorSchemeChanged.connect(self._on_qt_color_scheme_changed)

    @pyqtProperty(bool, notify=isDarkChanged)
    def isDark(self) -> bool:
        return self._is_dark

    @pyqtProperty(str, notify=sourceChanged)
    def source(self) -> str:
        return self._source

    def _set_state(self, is_dark: bool, source: str) -> None:
        dark_changed = self._is_dark != is_dark
        source_changed = self._source != source
        self._is_dark = is_dark
        self._source = source
        if dark_changed:
            self.isDarkChanged.emit()
        if source_changed:
            self.sourceChanged.emit()

    def _query_portal(self) -> int | None:
        bus = QDBusConnection.sessionBus()
        if not bus.isConnected():
            return None
        msg = QDBusMessage.createMethodCall(
            PORTAL_SERVICE, PORTAL_PATH, PORTAL_IFACE, "ReadOne"
        )
        msg.setArguments([APPEARANCE_NS, COLOR_SCHEME_KEY])
        reply = bus.call(msg)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage:
            return None
        args = reply.arguments()
        if not args:
            return None
        return _unwrap_dbus_value(args[0])

    def _qt_fallback_is_dark(self) -> bool:
        app = QGuiApplication.instance()
        if app is None:
            return False
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False
        win = app.palette().color(QPalette.ColorRole.Window)
        return win.lightness() < 128

    def _detect_initial(self) -> None:
        portal_val = self._query_portal()
        if portal_val == 1:
            self._set_state(True, "xdg-portal")
            return
        if portal_val == 2:
            self._set_state(False, "xdg-portal")
            return
        self._set_state(self._qt_fallback_is_dark(), "qt-fallback")

    def _subscribe_portal(self) -> None:
        bus = QDBusConnection.sessionBus()
        if not bus.isConnected():
            return
        self._portal_connected = bus.connect(
            PORTAL_SERVICE,
            PORTAL_PATH,
            PORTAL_IFACE,
            "SettingChanged",
            self._on_portal_setting_changed,
        )

    @pyqtSlot(str, str, QDBusVariant)
    def _on_portal_setting_changed(
        self, namespace: str, key: str, value: QDBusVariant
    ) -> None:
        if namespace != APPEARANCE_NS or key != COLOR_SCHEME_KEY:
            return
        scheme_val = _unwrap_dbus_value(value)
        if scheme_val == 1:
            self._set_state(True, "xdg-portal")
        elif scheme_val == 2:
            self._set_state(False, "xdg-portal")
        elif scheme_val == 0:
            self._set_state(self._qt_fallback_is_dark(), "qt-fallback")

    @pyqtSlot()
    def _on_qt_color_scheme_changed(self) -> None:
        if self._source == "qt-fallback":
            self._set_state(self._qt_fallback_is_dark(), "qt-fallback")

    @pyqtSlot()
    def refresh(self) -> None:
        """Re-query portal and Qt fallback state."""
        self._detect_initial()
