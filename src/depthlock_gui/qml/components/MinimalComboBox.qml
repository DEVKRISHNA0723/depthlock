import QtQuick
import QtQuick.Controls

ComboBox {
    id: combo
    required property var tokens

    hoverEnabled: true
    activeFocusOnTab: true
    implicitHeight: 34
    font.family: tokens.sansFont
    font.pixelSize: tokens.fontMd
    opacity: enabled ? 1.0 : 0.45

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
        border.width: combo.activeFocus || combo.popup.visible ? 2 : 1
        border.color: {
            if (combo.activeFocus || combo.popup.visible) return tokens.focusRing
            if (combo.hovered) return tokens.borderHover
            return tokens.border
        }
    }

    delegate: ItemDelegate {
        width: combo.width - 8
        height: 32
        highlighted: combo.highlightedIndex === index

        contentItem: Text {
            text: modelData
            color: highlighted ? tokens.textPrimary : tokens.textSecondary
            font.family: tokens.sansFont
            font.pixelSize: tokens.fontMd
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
        implicitHeight: Math.min(220, contentItem.implicitHeight + 8)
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
        }
    }
}
