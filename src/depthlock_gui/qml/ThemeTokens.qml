import QtQuick

QtObject {
    id: tokens

    property bool dark: {
        if (typeof uiPrefs !== "undefined") {
            if (uiPrefs.themeMode === "dark")
                return true
            if (uiPrefs.themeMode === "light")
                return false
        }
        return typeof themeDetector !== "undefined" ? themeDetector.isDark : true
    }

    readonly property var _installedFonts: Qt.fontFamilies()
    function _pickFont(candidates, fallback) {
        for (var i = 0; i < candidates.length; i++) {
            if (_installedFonts.indexOf(candidates[i]) !== -1)
                return candidates[i]
        }
        return fallback
    }

    readonly property string sansFont: _pickFont(
        ["Inter", "Geist", "Google Sans", "SF Pro Display", "Cantarell", "Noto Sans"],
        "Sans"
    )
    readonly property string monoFont: _pickFont(
        ["JetBrains Mono", "Geist Mono", "Fira Code", "IBM Plex Mono", "Cascadia Mono", "DejaVu Sans Mono"],
        "monospace"
    )

    readonly property color windowBg: dark ? "#09090B" : "#F8FAFC"
    readonly property color sidebarBg: dark ? "#111114" : "#F1F5F9"
    readonly property color surfaceBg: dark ? "#111114" : "#FFFFFF"
    readonly property color surfaceElevatedBg: dark ? "#18181B" : "#FFFFFF"
    readonly property color surfaceAltBg: dark ? "#16161A" : "#F1F5F9"
    readonly property color inputBg: dark ? "#0E0E11" : "#FFFFFF"
    readonly property color hoverBg: dark ? "#1C1D21" : "#E2E8F0"
    readonly property color activeNavBg: dark ? "#18181B" : "#FFFFFF"

    readonly property color border: dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(15 / 255, 23 / 255, 42 / 255, 0.12)
    readonly property color borderHover: dark ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(15 / 255, 23 / 255, 42 / 255, 0.24)
    readonly property color divider: dark ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(15 / 255, 23 / 255, 42 / 255, 0.09)
    readonly property color innerHighlight: dark ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(1, 1, 1, 0.85)

    readonly property color textPrimary: dark ? "#F4F4F5" : "#0F172A"
    readonly property color textSecondary: dark ? "#B4B4BC" : "#334155"
    readonly property color textMuted: dark ? "#94949E" : "#52525B"

    readonly property color accent: dark ? "#4F46E5" : "#4338CA"
    readonly property color accentHover: dark ? "#5B54EC" : "#3730A3"
    readonly property color accentPressed: dark ? "#4338CA" : "#312E81"
    readonly property color accentLabel: dark ? "#A5B4FC" : "#4338CA"
    readonly property color accentMuted: dark
        ? Qt.rgba(79 / 255, 70 / 255, 229 / 255, 0.18)
        : Qt.rgba(67 / 255, 56 / 255, 202 / 255, 0.10)
    readonly property color accentBorder: dark
        ? Qt.rgba(129 / 255, 140 / 255, 248 / 255, 0.55)
        : Qt.rgba(67 / 255, 56 / 255, 202 / 255, 0.45)
    readonly property color accentText: "#FFFFFF"
    readonly property color focusRing: dark ? "#818CF8" : "#4338CA"

    readonly property color warningBg: dark ? "#271F0A" : "#FEF3C7"
    readonly property color warningBorder: dark ? "#92400E" : "#D97706"
    readonly property color warningText: dark ? "#FCD34D" : "#92400E"
    readonly property color dangerBg: dark ? "#2A1215" : "#FEE2E2"
    readonly property color dangerBorder: dark ? "#991B1B" : "#DC2626"
    readonly property color dangerText: dark ? "#FCA5A5" : "#B91C1C"
    readonly property color successBg: dark ? "#0D2419" : "#DCFCE7"
    readonly property color successBorder: dark ? "#166534" : "#16A34A"
    readonly property color successText: dark ? "#6EE7B7" : "#166534"

    readonly property int animFast: 135
    readonly property int animNormal: 170
    readonly property int radiusSm: 6
    readonly property int radiusMd: 8
    readonly property int radiusLg: 10

    readonly property int spaceXs: 6
    readonly property int spaceSm: 10
    readonly property int spaceMd: 16
    readonly property int spaceLg: 20
    readonly property int spaceSection: 24

    readonly property int fontXs: 12
    readonly property int fontSm: 12
    readonly property int fontMd: 13
    readonly property int fontLg: 15
    readonly property int fontTitle: 20

    readonly property int maxColumnWidth: 720
    readonly property int controlColumnWidth: 388
    readonly property int resetSlotWidth: 60
    readonly property int sidebarWidth: 204
    readonly property int footerHeight: 58
    readonly property int previewPanelWidth: 336
    readonly property int previewPanelWideWidth: 370
    readonly property int previewWideThreshold: 1220
    readonly property int previewAutoHideWidth: 1120
    readonly property int windowDefaultWidth: 1240
    readonly property int windowDefaultHeight: 740
    readonly property int windowMinWidth: 900
    readonly property int windowMinHeight: 600
}
