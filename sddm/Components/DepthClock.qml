import QtQuick 2.15
import QtQuick.Controls 2.15

Column {
    id: clockRoot
    spacing: Math.max(2, Math.round(referenceHeight * 0.004))
    enabled: false
    focus: false

    property real referenceHeight: parent ? parent.height : 1080
    property string fontFamily: "Sans"
    property string timeFormat: "HH:mm"
    property string dateFormat: "dddd d MMMM"
    property color clockColor: "#FFFFFF"
    property color dateColor: "#E6FFFFFF"

    property date currentTime: new Date()

    Label {
        id: dateLabel
        anchors.horizontalCenter: parent.horizontalCenter
        text: Qt.formatDateTime(clockRoot.currentTime, clockRoot.dateFormat)
        color: clockRoot.dateColor
        font.family: clockRoot.fontFamily
        font.pixelSize: Math.max(12, Math.round(clockRoot.referenceHeight * 0.028))
        font.weight: Font.DemiBold
        renderType: Text.QtRendering
    }

    Label {
        id: timeLabel
        anchors.horizontalCenter: parent.horizontalCenter
        text: Qt.formatDateTime(clockRoot.currentTime, clockRoot.timeFormat)
        color: clockRoot.clockColor
        font.family: clockRoot.fontFamily
        font.pixelSize: Math.max(36, Math.round(clockRoot.referenceHeight * 0.21))
        font.weight: Font.Bold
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
