import QtQuick
import QtQuick.Controls

Switch {
    id: sw
    required property var tokens

    hoverEnabled: true
    implicitWidth: 38
    implicitHeight: 22
    padding: 0
    opacity: enabled ? 1.0 : 0.45

    Behavior on opacity {
        NumberAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
    }

    indicator: Rectangle {
        implicitWidth: 38
        implicitHeight: 22
        x: sw.leftPadding
        y: parent.height / 2 - height / 2
        radius: 11
        color: sw.checked
            ? (sw.hovered ? tokens.accentHover : tokens.accent)
            : (sw.hovered ? tokens.hoverBg : tokens.surfaceAltBg)
        border.width: 1
        border.color: sw.activeFocus
            ? tokens.accentBorder
            : (sw.checked ? Qt.rgba(1, 1, 1, 0.14) : tokens.borderHover)

        Behavior on color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
        Behavior on border.color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }

        Rectangle {
            x: sw.checked ? parent.width - width - 3 : 3
            y: (parent.height - height) / 2
            width: 16
            height: 16
            radius: 8
            color: sw.checked ? tokens.accentText : tokens.textSecondary

            Behavior on x {
                NumberAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
            }
            Behavior on color {
                ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
            }
        }
    }

    contentItem: Item {}
}
