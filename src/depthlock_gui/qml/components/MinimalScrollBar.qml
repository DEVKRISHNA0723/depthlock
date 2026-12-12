import QtQuick
import QtQuick.Controls

ScrollBar {
    id: sb
    required property var tokens

    implicitWidth: 8
    implicitHeight: 8
    padding: 2

    contentItem: Rectangle {
        implicitWidth: 4
        implicitHeight: 4
        radius: 2
        color: sb.pressed
            ? tokens.textSecondary
            : (sb.hovered ? tokens.textMuted : tokens.borderHover)
        opacity: sb.active || sb.hovered || sb.pressed ? 0.9 : 0.4

        Behavior on opacity {
            NumberAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
    }

    background: Item {}
}
