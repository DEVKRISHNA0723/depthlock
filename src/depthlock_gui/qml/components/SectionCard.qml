import QtQuick

Rectangle {
    id: card
    required property var tokens
    property bool elevated: false

    color: elevated ? tokens.surfaceElevatedBg : tokens.surfaceBg
    border.color: tokens.border
    border.width: 1
    radius: tokens.radiusMd
    clip: true

    // Subtle 1px top-edge inner highlight
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.topMargin: 1
        anchors.leftMargin: 1
        anchors.rightMargin: 1
        height: 1
        color: tokens.innerHighlight
        z: 10
    }
}
