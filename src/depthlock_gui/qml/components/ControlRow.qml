import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: row
    required property var tokens
    required property string label
    property string helperText: ""
    property string tooltipText: ""
    property string errorText: ""
    property bool canReset: false
    signal resetRequested()

    default property alias controlContent: slotHolder.data

    Layout.fillWidth: true
    spacing: tokens.spaceXs

    RowLayout {
        Layout.fillWidth: true
        spacing: tokens.spaceMd

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 160
            Layout.preferredWidth: 210
            spacing: 2

            RowLayout {
                spacing: tokens.spaceXs
                Label {
                    id: titleLbl
                    text: row.label
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontMd
                    font.weight: Font.Medium
                    elide: Text.ElideRight

                    MouseArea {
                        id: labelHover
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.NoButton
                    }

                    ToolTip.visible: row.tooltipText !== "" && labelHover.containsMouse
                    ToolTip.delay: 400
                    ToolTip.text: row.tooltipText
                }
            }

            Label {
                visible: row.helperText !== ""
                text: row.helperText
                color: tokens.textMuted
                font.family: tokens.sansFont
                font.pixelSize: tokens.fontXs
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.maximumWidth: 380
            spacing: tokens.spaceXs

            RowLayout {
                id: slotHolder
                Layout.fillWidth: true
                spacing: tokens.spaceXs
            }

            MinimalButton {
                tokens: row.tokens
                text: "Reset"
                variant: "ghost"
                size: "sm"
                visible: row.canReset
                tooltipText: "Reset this setting to its default value"
                onClicked: row.resetRequested()
            }
        }
    }

    Label {
        visible: row.errorText !== ""
        text: row.errorText
        color: tokens.dangerText
        font.family: tokens.sansFont
        font.pixelSize: tokens.fontXs
        wrapMode: Text.WordWrap
        Layout.fillWidth: true
    }
}
