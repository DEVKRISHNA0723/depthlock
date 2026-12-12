import QtQuick
import QtQuick.Controls

TextField {
    id: field
    required property var tokens
    property bool mono: false

    hoverEnabled: true
    implicitHeight: 34
    leftPadding: 11
    rightPadding: 11
    topPadding: 6
    bottomPadding: 6

    font.family: mono ? tokens.monoFont : tokens.sansFont
    font.pixelSize: mono ? 12 : 13
    color: enabled ? tokens.textPrimary : tokens.textMuted
    placeholderTextColor: tokens.textMuted
    selectionColor: tokens.accentMuted
    selectedTextColor: tokens.textPrimary
    verticalAlignment: TextInput.AlignVCenter

    background: Rectangle {
        radius: tokens.radiusSm
        color: field.activeFocus ? tokens.surfaceElevatedBg : tokens.inputBg
        border.width: 1
        border.color: {
            if (field.activeFocus) return tokens.accent
            if (field.hovered) return tokens.borderHover
            return tokens.border
        }

        Behavior on color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
        Behavior on border.color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
    }
}
