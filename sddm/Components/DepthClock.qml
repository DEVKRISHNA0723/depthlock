import QtQuick 2.15
import QtQuick.Controls 2.15

Column {
    id: clockRoot
    spacing: Math.max(2, Math.round(referenceHeight * 0.004))
    enabled: false
    focus: false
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

    property date currentTime: new Date()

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

    Label {
        id: dateLabel
        visible: clockRoot.dateVisible
        anchors.horizontalCenter: parent.horizontalCenter
        text: Qt.formatDateTime(clockRoot.currentTime, clockRoot.dateFormat)
        color: clockRoot.dateColor
        font.family: clockRoot.fontFamily
        font.pixelSize: Math.max(12, Math.round(clockRoot.referenceHeight * 0.028 * Math.max(0.75, Math.min(1.3, clockRoot.clockScale))))
        font.weight: Font.DemiBold
        renderType: Text.QtRendering
    }

    Label {
        id: timeLabel
        anchors.horizontalCenter: parent.horizontalCenter
        text: Qt.formatDateTime(clockRoot.currentTime, clockRoot.timeFormat)
        color: clockRoot.clockColor
        font.family: clockRoot.fontFamily
        font.pixelSize: Math.max(24, Math.round(clockRoot.referenceHeight * 0.21 * clockRoot.clockScale))
        font.weight: clockRoot.resolveFontWeight(clockRoot.clockFontWeight)
        lineHeight: 0.92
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
