import QtQuick
import QtQuick.Controls

CheckBox {
    id: cb
    required property var tokens

    hoverEnabled: true
    spacing: 8
    padding: 4
    font.family: tokens.sansFont
    font.pixelSize: 13

    indicator: Rectangle {
        implicitWidth: 16
        implicitHeight: 16
        x: cb.leftPadding
        y: parent.height / 2 - height / 2
        radius: 4
        color: cb.checked ? tokens.accent : tokens.inputBg
        border.width: 1
        border.color: {
            if (cb.activeFocus) return tokens.accentBorder
            if (cb.checked) return Qt.rgba(1, 1, 1, 0.18)
            if (cb.hovered) return tokens.borderHover
            return tokens.border
        }

        Behavior on color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
        Behavior on border.color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }

        NavIcon {
            anchors.centerIn: parent
            width: 12
            height: 12
            name: "check"
            color: tokens.accentText
            strokeWidth: 1.8
            visible: cb.checked
        }
    }

    contentItem: Text {
        text: cb.text
        font: cb.font
        color: cb.checked || cb.hovered ? tokens.textPrimary : tokens.textSecondary
        verticalAlignment: Text.AlignVCenter
        leftPadding: cb.indicator.width + cb.spacing

        Behavior on color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
    }
}
