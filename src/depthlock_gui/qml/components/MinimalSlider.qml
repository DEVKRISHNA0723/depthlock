import QtQuick
import QtQuick.Controls

Slider {
    id: slider
    required property var tokens

    hoverEnabled: true
    activeFocusOnTab: true
    implicitHeight: 28
    opacity: enabled ? 1.0 : 0.45

    onMoved: {
        if (typeof perfMonitor !== "undefined" && perfMonitor.enabled)
            perfMonitor.scheduleSliderMoveSample()
    }

    background: Rectangle {
        x: slider.leftPadding
        y: slider.topPadding + slider.availableHeight / 2 - height / 2
        width: slider.availableWidth
        height: 4
        radius: 2
        color: tokens.dark ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(15 / 255, 23 / 255, 42 / 255, 0.14)

        Rectangle {
            width: slider.visualPosition * parent.width
            height: parent.height
            radius: 2
            color: slider.hovered || slider.pressed || slider.activeFocus ? tokens.accentHover : tokens.accent
        }
    }

    handle: Rectangle {
        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
        y: slider.topPadding + slider.availableHeight / 2 - height / 2
        implicitWidth: 16
        implicitHeight: 16
        radius: 8
        color: "#FFFFFF"
        border.width: slider.activeFocus || slider.pressed || slider.hovered ? 2 : 1
        border.color: slider.activeFocus ? tokens.focusRing : (slider.pressed || slider.hovered ? tokens.accent : tokens.borderHover)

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
