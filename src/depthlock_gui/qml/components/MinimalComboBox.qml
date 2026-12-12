import QtQuick
import QtQuick.Controls

ComboBox {
    id: combo
    required property var tokens

    hoverEnabled: true
    implicitHeight: 34
    font.family: tokens.sansFont
    font.pixelSize: 13
    opacity: enabled ? 1.0 : 0.45

    Behavior on opacity {
        NumberAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
    }

    indicator: NavIcon {
        x: combo.width - width - 10
        y: combo.topPadding + (combo.availableHeight - height) / 2
        width: 14
        height: 14
        name: "chevron"
        color: combo.hovered || combo.activeFocus ? tokens.textPrimary : tokens.textSecondary
    }

    contentItem: Text {
        leftPadding: 11
        rightPadding: 28
        text: combo.displayText
        font: combo.font
        color: tokens.textPrimary
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: tokens.radiusSm
        color: combo.hovered || combo.activeFocus ? tokens.hoverBg : tokens.inputBg
        border.width: 1
        border.color: {
            if (combo.activeFocus || combo.popup.visible) return tokens.accent
            if (combo.hovered) return tokens.borderHover
            return tokens.border
        }

        Behavior on color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
        Behavior on border.color {
            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
        }
    }

    delegate: ItemDelegate {
        width: combo.width - 8
        height: 30
        highlighted: combo.highlightedIndex === index

        contentItem: Text {
            text: modelData
            color: highlighted ? tokens.textPrimary : tokens.textSecondary
            font.family: tokens.sansFont
            font.pixelSize: 13
            font.weight: highlighted ? Font.Medium : Font.Normal
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: 4
            color: highlighted ? tokens.accentMuted : (hovered ? tokens.hoverBg : "transparent")
        }
    }

    popup: Popup {
        y: combo.height + 4
        width: combo.width
        implicitHeight: Math.min(200, contentItem.implicitHeight + 8)
        padding: 4

        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: combo.popup.visible ? combo.delegateModel : null
            currentIndex: combo.highlightedIndex
            spacing: 2
        }

        background: Rectangle {
            radius: tokens.radiusMd
            color: tokens.surfaceElevatedBg
            border.color: tokens.borderHover
            border.width: 1

            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.topMargin: 1
                anchors.leftMargin: 2
                anchors.rightMargin: 2
                height: 1
                color: tokens.innerHighlight
            }
        }
    }
}
