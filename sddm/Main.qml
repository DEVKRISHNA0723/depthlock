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

    readonly property string sharedCacheDir: config.SharedCacheDir ? config.SharedCacheDir : "/var/cache/depthlock"
    readonly property string bgSource: config.BackgroundOverride && config.BackgroundOverride !== ""
        ? Qt.resolvedUrl(config.BackgroundOverride)
        : "file://" + sharedCacheDir + "/current/bg.jpg"
    readonly property string fgSource: config.ForegroundOverride && config.ForegroundOverride !== ""
        ? Qt.resolvedUrl(config.ForegroundOverride)
        : "file://" + sharedCacheDir + "/current/fg.png"

    readonly property bool clockVisible: {
        if (config.ClockVisible === undefined || config.ClockVisible === "")
            return true
        return String(config.ClockVisible).toLowerCase() !== "false"
    }
    readonly property real clockXRatio: {
        var parsed = parseFloat(config.ClockXRatio)
        return isNaN(parsed) ? 0.50 : Math.max(0.05, Math.min(0.95, parsed))
    }
    readonly property real clockYRatio: {
        var parsed = parseFloat(config.ClockYRatio)
        return isNaN(parsed) ? 0.38 : Math.max(0.10, Math.min(0.85, parsed))
    }
    readonly property string themeFont: config.Font && config.Font !== "" ? config.Font : "Sans"

    // Z 0: Fallback gradient + full-screen wallpaper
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

    // Z 1: Large iOS-inspired depth-effect clock and date (exact proportional positioning)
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
    }

    // Z 2: Transparent foreground subject (exact same crop/alignment as background, non-interactive)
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

    // Z 3: Bottom-centre login UI, session selection, and power controls
    LoginDock {
        id: loginDock
        z: 3
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.max(24, Math.round(root.height * 0.04))
        fontFamily: root.themeFont
        accentColor: config.AccentColor && config.AccentColor !== "" ? config.AccentColor : "#B7CEF1"
    }

    Component.onCompleted: {
        loginDock.focusPassword()
    }
}
