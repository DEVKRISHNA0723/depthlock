import QtQuick
import QtQuick.Controls

Button {
    id: btn
    required property var tokens

    // "secondary" | "primary" | "ghost"
    property string variant: highlighted ? "primary" : (flat ? "ghost" : "secondary")
    // "sm" | "md"
    property string size: "md"
    property bool mono: false

    hoverEnabled: true
    implicitHeight: size === "sm" ? 30 : 34
    implicitWidth: Math.max(size === "sm" ? 56 : 72, labelItem.implicitWidth + (size === "sm" ? 22 : 28))
    leftPadding: size === "sm" ? 11 : 14
    rightPadding: size === "sm" ? 11 : 14

    opacity: enabled ? 1.0 : 0.42
    Behavior on opacity {
        NumberAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
    }

    contentItem: Text {
        id: labelItem
        text: btn.text
        font.family: btn.mono ? tokens.monoFont : tokens.sansFont
        font.pixelSize: btn.size === "sm" ? 12 : 13
        font.weight: btn.variant === "primary" ? Font.DemiBold : Font.Medium
        color: {
            if (btn.variant === "primary")
                return tokens.accentText
            if (btn.variant === "ghost")
                return btn.hovered || btn.activeFocus ? tokens.textPrimary : tokens.textSecondary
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
        border.width: btn.variant === "ghost" && !(btn.hovered || btn.activeFocus) ? 0 : 1
        border.color: {
            if (btn.activeFocus)
                return btn.variant === "primary" ? tokens.accentText : tokens.accentBorder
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

        // Subtle 1px top-edge inner highlight on solid buttons
        Rectangle {
            visible: btn.variant !== "ghost"
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.topMargin: 1
            anchors.leftMargin: 2
            anchors.rightMargin: 2
            height: 1
            color: btn.variant === "primary" ? Qt.rgba(1, 1, 1, 0.22) : tokens.innerHighlight
        }
    }
}
