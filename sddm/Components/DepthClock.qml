import QtQuick 2.15
import QtQuick.Controls 2.15

Column {
    id: clockRoot
    spacing: Math.max(2, Math.round(referenceHeight * 0.004))
    enabled: false
    focus: false
    clip: false
    opacity: clockOpacity

    property real referenceHeight: parent ? parent.height : 1080
    property string fontFamily: "Sans"
    property string timeFormat: "HH:mm"
    property string dateFormat: "dddd d MMMM"
    property color clockColor: "#FFFFFF"
    property color dateColor: "#E6FFFFFF"
    property real clockScale: 1.0
    property real clockOpacity: 1.0
    property string clockFontWeight: "regular"
    property bool dateVisible: true
    property string clockLayout: "horizontal"
    property string clockAlignment: "center"
    property real clockLineSpacing: 0.88
    property string datePosition: "above"
    property bool clockUse12Hour: false
    property bool clockLeadingZero: true

    property date currentTime: new Date()

    readonly property string effectiveDatePosition: !dateVisible
        ? "hidden"
        : ((datePosition === "below" || datePosition === "hidden") ? datePosition : "above")

    readonly property int _qtAlign: clockAlignment === "left"
        ? Text.AlignLeft
        : (clockAlignment === "right" ? Text.AlignRight : Text.AlignHCenter)

    readonly property int stackedPixelSize: Math.max(20, Math.round(referenceHeight * 0.16 * clockScale))

    readonly property real contentWidth: Math.max(
        effectiveDatePosition === "above" ? dateLabelAbove.implicitWidth : 0,
        effectiveDatePosition === "below" ? dateLabelBelow.implicitWidth : 0,
        clockLayout === "stacked" ? stackedLabel.implicitWidth : timeLabel.implicitWidth
    )

    function resolveFontWeight(name) {
        var w = String(name || "regular").toLowerCase()
        if (w === "light")
            return Font.Light
        if (w === "medium")
            return Font.Medium
        if (w === "bold")
            return Font.Bold
        return Font.Normal
    }

    function formatStackedHours(dt, use12, leadingZero) {
        var h = dt.getHours()
        if (use12) {
            h = h % 12
            if (h === 0)
                h = 12
        }
        var s = String(h)
        if (leadingZero && s.length < 2)
            s = "0" + s
        return s
    }

    function formatStackedMinutes(dt) {
        var m = dt.getMinutes()
        return (m < 10 ? "0" : "") + String(m)
    }

    Label {
        id: dateLabelAbove
        visible: clockRoot.effectiveDatePosition === "above"
        width: clockRoot.contentWidth
        text: Qt.formatDateTime(clockRoot.currentTime, clockRoot.dateFormat)
        color: clockRoot.dateColor
        font.family: clockRoot.fontFamily
        font.pixelSize: Math.max(12, Math.round(clockRoot.referenceHeight * 0.028 * Math.max(0.75, Math.min(1.3, clockRoot.clockScale))))
        font.weight: Font.DemiBold
        horizontalAlignment: clockRoot._qtAlign
        clip: false
        renderType: Text.QtRendering
    }

    Label {
        id: timeLabel
        visible: clockRoot.clockLayout !== "stacked"
        width: clockRoot.contentWidth
        text: Qt.formatDateTime(clockRoot.currentTime, clockRoot.timeFormat)
        color: clockRoot.clockColor
        font.family: clockRoot.fontFamily
        font.pixelSize: Math.max(24, Math.round(clockRoot.referenceHeight * 0.21 * clockRoot.clockScale))
        font.weight: clockRoot.resolveFontWeight(clockRoot.clockFontWeight)
        lineHeight: 0.92
        horizontalAlignment: clockRoot._qtAlign
        clip: false
        renderType: Text.QtRendering
    }

    Label {
        id: stackedLabel
        visible: clockRoot.clockLayout === "stacked"
        width: clockRoot.contentWidth
        text: clockRoot.formatStackedHours(clockRoot.currentTime, clockRoot.clockUse12Hour, clockRoot.clockLeadingZero)
            + "\n"
            + clockRoot.formatStackedMinutes(clockRoot.currentTime)
        color: clockRoot.clockColor
        font.family: clockRoot.fontFamily
        font.pixelSize: clockRoot.stackedPixelSize
        font.weight: clockRoot.resolveFontWeight(clockRoot.clockFontWeight)
        lineHeightMode: Text.ProportionalHeight
        lineHeight: Math.max(0.70, Math.min(1.15, clockRoot.clockLineSpacing))
        horizontalAlignment: clockRoot._qtAlign
        clip: false
        renderType: Text.QtRendering
    }

    Label {
        id: dateLabelBelow
        visible: clockRoot.effectiveDatePosition === "below"
        width: clockRoot.contentWidth
        text: Qt.formatDateTime(clockRoot.currentTime, clockRoot.dateFormat)
        color: clockRoot.dateColor
        font.family: clockRoot.fontFamily
        font.pixelSize: Math.max(12, Math.round(clockRoot.referenceHeight * 0.028 * Math.max(0.75, Math.min(1.3, clockRoot.clockScale))))
        font.weight: Font.DemiBold
        horizontalAlignment: clockRoot._qtAlign
        clip: false
        renderType: Text.QtRendering
    }

    Timer {
        interval: 1000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: clockRoot.currentTime = new Date()
    }
}
