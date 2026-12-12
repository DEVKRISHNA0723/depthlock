import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: section
    required property var tokens
    required property string title
    property string subtitle: ""
    property bool showRestoreDefaults: false
    property bool restoreEnabled: true
    property bool elevated: false
    signal restoreDefaultsRequested()

    default property alias sectionContent: bodyColumn.data

    Layout.fillWidth: true
    spacing: tokens.spaceSm

    RowLayout {
        Layout.fillWidth: true
        spacing: tokens.spaceSm

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            Label {
                text: section.title
                color: tokens.textPrimary
                font.family: tokens.sansFont
                font.pixelSize: tokens.fontLg
                font.weight: Font.DemiBold
            }

            Label {
                visible: section.subtitle !== ""
                text: section.subtitle
                color: tokens.textMuted
                font.family: tokens.sansFont
                font.pixelSize: tokens.fontXs
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }

        MinimalButton {
            tokens: section.tokens
            visible: section.showRestoreDefaults
            enabled: section.restoreEnabled
            text: "Restore section defaults"
            variant: "ghost"
            size: "sm"
            onClicked: section.restoreDefaultsRequested()
        }
    }

    SectionCard {
        tokens: section.tokens
        elevated: section.elevated
        Layout.fillWidth: true
        implicitHeight: bodyColumn.implicitHeight + section.tokens.spaceLg * 2

        ColumnLayout {
            id: bodyColumn
            anchors.fill: parent
            anchors.margins: section.tokens.spaceLg
            spacing: section.tokens.spaceMd
        }
    }
}
