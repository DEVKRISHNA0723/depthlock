import QtQuick
import QtQuick.Controls

TextField {
    id: field
    required property var tokens
    property bool mono: false
    property bool invalid: false

    hoverEnabled: true
    activeFocusOnTab: true
    implicitHeight: 34
    leftPadding: 11
    rightPadding: 11
    topPadding: 6
    bottomPadding: 6

    font.family: mono ? tokens.monoFont : tokens.sansFont
    font.pixelSize: mono ? tokens.fontXs : tokens.fontMd
    color: enabled ? tokens.textPrimary : tokens.textMuted
    placeholderTextColor: tokens.textMuted
    selectionColor: tokens.accentMuted
    selectedTextColor: tokens.textPrimary
    verticalAlignment: TextInput.AlignVCenter

    background: Rectangle {
        radius: tokens.radiusSm
        color: field.activeFocus ? tokens.surfaceElevatedBg : tokens.inputBg
        border.width: field.activeFocus || field.invalid ? 2 : 1
        border.color: {
            if (field.invalid) return tokens.dangerBorder
            if (field.activeFocus) return tokens.focusRing
            if (field.hovered) return tokens.borderHover
            return tokens.border
        }
    }
}
