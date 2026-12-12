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

    // Font resolution: prefer modern geometric sans & crisp monospace when installed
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

    // Layered surfaces (no pure black #000000)
    readonly property color windowBg: dark ? "#09090B" : "#FAFAFA"
    readonly property color sidebarBg: dark ? "#111114" : "#F4F4F5"
    readonly property color surfaceBg: dark ? "#111114" : "#FFFFFF"
    readonly property color surfaceElevatedBg: dark ? "#18181B" : "#FFFFFF"
    readonly property color surfaceAltBg: dark ? "#16161A" : "#F4F4F5"
    readonly property color inputBg: dark ? "#0E0E11" : "#FAFAFA"
    readonly property color hoverBg: dark ? "#1C1D21" : "#EAEAEF"
    readonly property color activeNavBg: dark ? "#18181B" : "#FFFFFF"

    // Hairline borders & subtle top-edge inner highlights
    readonly property color border: dark ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(0, 0, 0, 0.09)
    readonly property color borderHover: dark ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(0, 0, 0, 0.18)
    readonly property color divider: dark ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(0, 0, 0, 0.07)
    readonly property color innerHighlight: dark ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(1, 1, 1, 0.80)

    // Typography contrast ladder (never pure white body text)
    readonly property color textPrimary: dark ? "#F4F4F5" : "#09090B"
    readonly property color textSecondary: dark ? "#A1A1AA" : "#52525B"
    readonly property color textMuted: dark ? "#71717A" : "#71717A"

    // Single high-contrast primary accent (90/9/1 discipline)
    readonly property color accent: dark ? "#5E6AD2" : "#4F46E5"
    readonly property color accentHover: dark ? "#6E79E0" : "#4338CA"
    readonly property color accentPressed: dark ? "#4F5AC0" : "#3730A3"
    readonly property color accentLabel: dark ? "#8B95F2" : "#4F46E5"
    readonly property color accentMuted: dark
        ? Qt.rgba(94 / 255, 106 / 255, 210 / 255, 0.14)
        : Qt.rgba(79 / 255, 70 / 255, 229 / 255, 0.10)
    readonly property color accentBorder: dark
        ? Qt.rgba(94 / 255, 106 / 255, 210 / 255, 0.48)
        : Qt.rgba(79 / 255, 70 / 255, 229 / 255, 0.38)
    readonly property color accentText: "#F4F4F5"

    // Restrained semantic tokens
    readonly property color warningBg: dark
        ? Qt.rgba(245 / 255, 158 / 255, 11 / 255, 0.10)
        : "#FEF3C7"
    readonly property color warningBorder: dark
        ? Qt.rgba(245 / 255, 158 / 255, 11 / 255, 0.28)
        : Qt.rgba(217 / 255, 119 / 255, 6 / 255, 0.35)
    readonly property color warningText: dark ? "#FBBF24" : "#92400E"
    readonly property color dangerText: dark ? "#F87171" : "#DC2626"
    readonly property color dangerBg: dark
        ? Qt.rgba(239 / 255, 68 / 255, 68 / 255, 0.12)
        : "#FEE2E2"
    readonly property color dangerBorder: dark
        ? Qt.rgba(239 / 255, 68 / 255, 68 / 255, 0.30)
        : Qt.rgba(220 / 255, 38 / 255, 38 / 255, 0.30)

    // Motion & geometry tokens
    readonly property int animFast: 135
    readonly property int animNormal: 170
    readonly property int radiusSm: 6
    readonly property int radiusMd: 8
    readonly property int radiusLg: 10
}
