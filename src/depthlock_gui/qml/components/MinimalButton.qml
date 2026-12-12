import QtQuick
import QtQuick.Controls

Button {
    id: btn
    required property var tokens

    property string variant: highlighted ? "primary" : (flat ? "ghost" : "secondary")
    property string size: "md"
    property bool mono: false
    property string tooltipText: ""

    hoverEnabled: true
    activeFocusOnTab: true
    implicitHeight: size === "sm" ? 30 : 34
    implicitWidth: Math.max(size === "sm" ? 56 : 72, labelItem.implicitWidth + (size === "sm" ? 22 : 28))
    leftPadding: size === "sm" ? 11 : 14
    rightPadding: size === "sm" ? 11 : 14

    opacity: enabled ? 1.0 : 0.45
    Behavior on opacity {
        NumberAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
    }

    ToolTip.visible: tooltipText !== "" && (hovered || activeFocus)
    ToolTip.delay: 450
    ToolTip.text: tooltipText

    contentItem: Text {
        id: labelItem
        text: btn.text
        font.family: btn.mono ? tokens.monoFont : tokens.sansFont
        font.pixelSize: btn.size === "sm" ? tokens.fontXs : tokens.fontMd
        font.weight: btn.variant === "primary" ? Font.DemiBold : Font.Medium
        color: {
            if (btn.variant === "primary")
                return tokens.accentText
            return btn.hovered || btn.activeFocus ? tokens.textPrimary : tokens.textSecondary
        }
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight

        Behavior on color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
    }

    background: Rectangle {
        radius: tokens.radiusSm
        color: {
            if (btn.variant === "primary") {
                if (btn.down) return tokens.accentPressed
                if (btn.hovered || btn.activeFocus) return tokens.accentHover
                return tokens.accent
            }
            if (btn.variant === "ghost") {
                if (btn.down) return tokens.surfaceAltBg
                if (btn.hovered || btn.activeFocus) return tokens.hoverBg
                return "transparent"
            }
            if (btn.down) return tokens.surfaceAltBg
            if (btn.hovered || btn.activeFocus) return tokens.hoverBg
            return tokens.surfaceElevatedBg
        }
        border.width: btn.activeFocus ? 2 : (btn.variant === "ghost" && !btn.hovered ? 0 : 1)
        border.color: {
            if (btn.activeFocus)
                return tokens.focusRing
            if (btn.variant === "primary")
                return Qt.rgba(1, 1, 1, 0.14)
            if (btn.hovered)
                return tokens.borderHover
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
