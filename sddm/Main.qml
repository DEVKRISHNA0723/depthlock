import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import SddmComponents 2.0 as SDDM

import "Components"

Item {
    id: root
    width: Screen.width
    height: Screen.height

    SDDM.TextConstants { id: textConstants }

    function _cfgBool(val, fallback) {
        if (val === undefined || val === "")
            return fallback
        return String(val).toLowerCase() !== "false"
    }

    function _cfgFloat(val, fallback, minVal, maxVal) {
        var parsed = parseFloat(val)
        return isNaN(parsed) ? fallback : Math.max(minVal, Math.min(maxVal, parsed))
    }

    function _cfgInt(val, fallback, minVal, maxVal) {
        var parsed = parseInt(val, 10)
        return isNaN(parsed) ? fallback : Math.max(minVal, Math.min(maxVal, parsed))
    }

    readonly property string sharedCacheDir: config.SharedCacheDir ? config.SharedCacheDir : "/var/cache/depthlock"
    readonly property string bgSource: config.BackgroundOverride && config.BackgroundOverride !== ""
        ? Qt.resolvedUrl(config.BackgroundOverride)
        : "file://" + sharedCacheDir + "/current/bg.jpg"
    readonly property string fgSource: config.ForegroundOverride && config.ForegroundOverride !== ""
        ? Qt.resolvedUrl(config.ForegroundOverride)
        : "file://" + sharedCacheDir + "/current/fg.png"

    readonly property bool clockVisible: _cfgBool(config.ClockVisible, true)
    readonly property real clockXRatio: _cfgFloat(config.ClockXRatio, 0.50, 0.05, 0.95)
    readonly property real clockYRatio: _cfgFloat(config.ClockYRatio, 0.38, 0.10, 0.85)
    readonly property real clockScale: _cfgFloat(config.ClockScale, 1.00, 0.50, 1.60)
    readonly property real clockOpacity: _cfgFloat(config.ClockOpacity, 1.00, 0.20, 1.00)
    readonly property string clockFontWeight: config.ClockFontWeight && config.ClockFontWeight !== "" ? String(config.ClockFontWeight) : "regular"
    readonly property bool dateVisible: _cfgBool(config.DateVisible, true)
    readonly property string clockLayout: String(config.ClockLayout || "").toLowerCase() === "stacked" ? "stacked" : "horizontal"
    readonly property string clockAlignment: {
        var a = String(config.ClockAlignment || "center").toLowerCase()
        return (a === "left" || a === "right") ? a : "center"
    }
    readonly property real clockLineSpacing: _cfgFloat(config.ClockLineSpacing, 0.88, 0.70, 1.15)
    readonly property string datePosition: {
        if (!dateVisible)
            return "hidden"
        var p = String(config.DatePosition || "above").toLowerCase()
        return (p === "below" || p === "hidden") ? p : "above"
    }
    readonly property bool clockUse12Hour: _cfgBool(config.ClockUse12Hour, false)
    readonly property bool clockLeadingZero: _cfgBool(config.ClockLeadingZero, true)
    readonly property string themeFont: config.Font && config.Font !== "" ? config.Font : "Sans"

    readonly property real dockOpacity: _cfgFloat(config.DockOpacity, 0.85, 0.30, 1.00)
    readonly property int dockRadius: _cfgInt(config.DockRadius, 18, 0, 28)
    readonly property int dockBottomMargin: _cfgInt(config.DockBottomMargin, 40, 12, 120)
    readonly property bool showUserSelector: _cfgBool(config.ShowUserSelector, true)
    readonly property bool showSessionSelector: _cfgBool(config.ShowSessionSelector, true)
    readonly property bool showPowerButtons: _cfgBool(config.ShowPowerButtons, true)
    readonly property bool showPasswordToggle: _cfgBool(config.ShowPasswordToggle, true)
    readonly property string dockTintMode: {
        var m = String(config.DockTintMode || "neutral").toLowerCase()
        return (m === "auto" || m === "custom") ? m : "neutral"
    }
    readonly property color dockBgColor: dockTintMode !== "neutral" && config.DockBgColor && config.DockBgColor !== "" ? config.DockBgColor : "#0D0E12"
    readonly property color dockTextColor: dockTintMode !== "neutral" && config.DockTextColor && config.DockTextColor !== "" ? config.DockTextColor : "#F4F4F5"
    readonly property color dockMutedTextColor: dockTintMode !== "neutral" && config.DockMutedTextColor && config.DockMutedTextColor !== "" ? config.DockMutedTextColor : "#A1A1AA"
    readonly property color dockBorderColor: dockTintMode !== "neutral" && config.DockBorderColor && config.DockBorderColor !== "" ? config.DockBorderColor : "#24FFFFFF"
    readonly property color dockFieldBgColor: dockTintMode !== "neutral" && config.DockFieldBgColor && config.DockFieldBgColor !== "" ? config.DockFieldBgColor : "#14FFFFFF"
    readonly property color dockAccentColor: dockTintMode !== "neutral" && config.DockAccentColor && config.DockAccentColor !== "" ? config.DockAccentColor : (config.AccentColor && config.AccentColor !== "" ? config.AccentColor : "#B7CEF1")

    Rectangle {
        id: fallbackBackdrop
        anchors.fill: parent
        z: 0
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0F172A" }
            GradientStop { position: 0.55; color: "#1E293B" }
            GradientStop { position: 1.0; color: "#090D16" }
        }
    }

    Image {
        id: backgroundImage
        anchors.fill: parent
        z: 0
        source: root.bgSource
        fillMode: Image.PreserveAspectCrop
        horizontalAlignment: Image.AlignHCenter
        verticalAlignment: Image.AlignVCenter
        asynchronous: true
        cache: false
        smooth: true
        mipmap: true
        visible: status === Image.Ready
    }

    DepthClock {
        id: depthClock
        z: 1
        visible: root.clockVisible
        referenceHeight: root.height
        x: Math.max(
            24,
            Math.min(
                Math.round(root.width * root.clockXRatio - width / 2),
                root.width - width - 24
            )
        )
        y: Math.max(
            24,
            Math.min(
                Math.round(root.height * root.clockYRatio - height / 2),
                loginDock.y - height - 24
            )
        )
        fontFamily: root.themeFont
        timeFormat: config.TimeFormat && config.TimeFormat !== "" ? String(config.TimeFormat) : "HH:mm"
        dateFormat: config.DateFormat && config.DateFormat !== "" ? String(config.DateFormat) : "dddd d MMMM"
        clockColor: config.ClockColor && config.ClockColor !== "" ? config.ClockColor : "#FFFFFF"
        dateColor: config.DateColor && config.DateColor !== "" ? config.DateColor : "#E6FFFFFF"
        clockScale: root.clockScale
        clockOpacity: root.clockOpacity
        clockFontWeight: root.clockFontWeight
        dateVisible: root.dateVisible
        clockLayout: root.clockLayout
        clockAlignment: root.clockAlignment
        clockLineSpacing: root.clockLineSpacing
        datePosition: root.datePosition
        clockUse12Hour: root.clockUse12Hour
        clockLeadingZero: root.clockLeadingZero
    }

    Image {
        id: foregroundImage
        anchors.fill: parent
        z: 2
        source: root.fgSource
        fillMode: Image.PreserveAspectCrop
        horizontalAlignment: Image.AlignHCenter
        verticalAlignment: Image.AlignVCenter
        asynchronous: true
        cache: false
        smooth: true
        mipmap: true
        enabled: false
        focus: false
        visible: status === Image.Ready && backgroundImage.status === Image.Ready
    }

    LoginDock {
        id: loginDock
        z: 3
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: root.dockBottomMargin
        fontFamily: root.themeFont
        accentColor: config.AccentColor && config.AccentColor !== "" ? config.AccentColor : "#B7CEF1"
        dockOpacity: root.dockOpacity
        dockRadius: root.dockRadius
        showUserSelector: root.showUserSelector
        showSessionSelector: root.showSessionSelector
        showPowerButtons: root.showPowerButtons
        showPasswordToggle: root.showPasswordToggle
        dockTintMode: root.dockTintMode
        dockBgColor: root.dockBgColor
        dockTextColor: root.dockTextColor
        dockMutedTextColor: root.dockMutedTextColor
        dockBorderColor: root.dockBorderColor
        dockFieldBgColor: root.dockFieldBgColor
        dockAccentColor: root.dockAccentColor
    }

    Component.onCompleted: {
        loginDock.focusPassword()
    }
}
