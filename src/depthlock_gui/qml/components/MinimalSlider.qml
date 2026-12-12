import QtQuick
import QtQuick.Controls

Slider {
    id: slider
    required property var tokens

    hoverEnabled: true
    implicitHeight: 28
    opacity: enabled ? 1.0 : 0.42

    Behavior on opacity {
        NumberAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
    }

    background: Rectangle {
        x: slider.leftPadding
        y: slider.topPadding + slider.availableHeight / 2 - height / 2
        width: slider.availableWidth
        height: 4
        radius: 2
        color: tokens.dark ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(0, 0, 0, 0.10)

        Rectangle {
            width: slider.visualPosition * parent.width
            height: parent.height
            radius: 2
            color: slider.hovered || slider.pressed || slider.activeFocus ? tokens.accentHover : tokens.accent

            Behavior on color {
                ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
            }
        }
    }

    handle: Rectangle {
        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
        y: slider.topPadding + slider.availableHeight / 2 - height / 2
        implicitWidth: 14
        implicitHeight: 14
        radius: 7
        color: slider.pressed ? tokens.accentText : "#F4F4F5"
        border.width: slider.activeFocus || slider.pressed || slider.hovered ? 2 : 1
        border.color: slider.activeFocus || slider.pressed || slider.hovered ? tokens.accent : tokens.borderHover

        // Subtle focus/hover halo
        Rectangle {
            anchors.centerIn: parent
            width: parent.width + 8
            height: parent.height + 8
            radius: width / 2
            color: tokens.accentMuted
            visible: slider.hovered || slider.pressed || slider.activeFocus
            z: -1
        }
    }
}
