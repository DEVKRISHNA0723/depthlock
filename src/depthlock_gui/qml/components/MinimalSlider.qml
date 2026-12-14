import QtQuick
import QtQuick.Controls

Slider {
    id: slider
    required property var tokens

    hoverEnabled: true
    activeFocusOnTab: true
    implicitHeight: 28
    opacity: enabled ? 1.0 : 0.45

    readonly property bool _pressedState: slider.pressed || dragArea.pressed

    function _valueFromCenterX(centerX) {
        var handleW = handle ? handle.width : 16
        var usableW = Math.max(1, slider.availableWidth - handleW)
        var norm = Math.max(0, Math.min(1, (centerX - slider.leftPadding - handleW / 2) / usableW))
        var raw = slider.from + norm * (slider.to - slider.from)
        if (slider.stepSize > 0) {
            var steps = Math.round((raw - slider.from) / slider.stepSize)
            var snapped = Number((slider.from + steps * slider.stepSize).toFixed(6))
            return Math.max(slider.from, Math.min(slider.to, snapped))
        }
        return Math.max(slider.from, Math.min(slider.to, raw))
    }

    function _applyValue(nextVal) {
        if (Math.abs(nextVal - slider.value) > 1e-7) {
            slider.value = nextVal
            slider.moved()
        }
    }

    onMoved: {
        if (typeof perfMonitor !== "undefined" && perfMonitor.enabled)
            perfMonitor.scheduleSliderMoveSample()
    }

    MouseArea {
        id: dragArea
        anchors.fill: parent
        enabled: slider.enabled
        acceptedButtons: Qt.LeftButton
        hoverEnabled: false
        preventStealing: true

        property real grabOffset: 0

        onPressed: function(mouse) {
            slider.forceActiveFocus(Qt.MouseFocusReason)
            var handleW = slider.handle ? slider.handle.width : 16
            var usableW = Math.max(0, slider.availableWidth - handleW)
            var handleLeft = slider.leftPadding + slider.visualPosition * usableW
            var handleRight = handleLeft + handleW
            if (mouse.x >= handleLeft && mouse.x <= handleRight) {
                grabOffset = mouse.x - (handleLeft + handleW / 2)
                return
            }
            grabOffset = 0
            slider._applyValue(slider._valueFromCenterX(mouse.x))
        }

        onPositionChanged: function(mouse) {
            if (!pressed)
                return
            slider._applyValue(slider._valueFromCenterX(mouse.x - grabOffset))
        }

        onWheel: function(wheel) {
            wheel.accepted = false
        }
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
            color: slider.hovered || slider._pressedState || slider.activeFocus ? tokens.accentHover : tokens.accent
        }
    }

    handle: Rectangle {
        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
        y: slider.topPadding + slider.availableHeight / 2 - height / 2
        implicitWidth: 16
        implicitHeight: 16
        radius: 8
        color: "#FFFFFF"
        border.width: slider.activeFocus || slider._pressedState || slider.hovered ? 2 : 1
        border.color: slider.activeFocus ? tokens.focusRing : (slider._pressedState || slider.hovered ? tokens.accent : tokens.borderHover)

        Rectangle {
            anchors.centerIn: parent
            width: parent.width + 8
            height: parent.height + 8
            radius: width / 2
            color: tokens.accentMuted
            visible: slider.hovered || slider._pressedState || slider.activeFocus
            z: -1
        }
    }
}
