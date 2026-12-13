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
    property string valueText: ""
    property string longestValueText: ""
    property bool valueDimmed: false
    property string secondaryActionText: ""
    property bool secondaryActionEnabled: true
    property string secondaryActionTooltip: ""
    signal resetRequested()
    signal secondaryActionRequested()

    default property alias controlContent: slotHolder.data

    Layout.fillWidth: true
    spacing: tokens.spaceXs

    TextMetrics {
        id: valueMetrics
        font.family: row.tokens.monoFont
        font.pixelSize: row.tokens.fontXs
        text: row.longestValueText !== "" ? row.longestValueText : row.valueText
    }

    TextMetrics {
        id: secondaryMetrics
        font.family: row.tokens.sansFont
        font.pixelSize: row.tokens.fontXs
        text: row.secondaryActionText
    }

    GridLayout {
        Layout.fillWidth: true
        columns: 2
        columnSpacing: row.tokens.spaceMd
        rowSpacing: 0

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 140
            Layout.alignment: Qt.AlignVCenter
            spacing: 2

            Label {
                id: titleLbl
                text: row.label
                color: row.tokens.textPrimary
                font.family: row.tokens.sansFont
                font.pixelSize: row.tokens.fontMd
                font.weight: Font.Medium
                elide: Text.ElideRight
                Layout.fillWidth: true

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

            Label {
                visible: row.helperText !== ""
                text: row.helperText
                color: row.tokens.textMuted
                font.family: row.tokens.sansFont
                font.pixelSize: row.tokens.fontXs
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }

        RowLayout {
            id: controlColumn
            objectName: "controlColumn"
            Layout.preferredWidth: row.tokens.controlColumnWidth
            Layout.minimumWidth: row.tokens.controlColumnWidth
            Layout.maximumWidth: row.tokens.controlColumnWidth
            Layout.fillWidth: false
            Layout.alignment: Qt.AlignVCenter
            spacing: row.tokens.spaceXs

            RowLayout {
                id: slotHolder
                objectName: "controlSlotHolder"
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: row.tokens.spaceXs
            }

            Item {
                id: valueSlot
                objectName: "valueSlot"
                visible: row.valueText !== "" || row.longestValueText !== ""
                readonly property int fixedWidth: Math.max(40, Math.ceil(valueMetrics.advanceWidth) + 10)
                Layout.preferredWidth: fixedWidth
                Layout.minimumWidth: fixedWidth
                Layout.maximumWidth: fixedWidth
                Layout.preferredHeight: 28

                Label {
                    id: valueLabel
                    anchors.fill: parent
                    text: row.valueText
                    color: row.valueDimmed ? row.tokens.textMuted : row.tokens.textPrimary
                    font.family: row.tokens.monoFont
                    font.pixelSize: row.tokens.fontXs
                    horizontalAlignment: Text.AlignRight
                    verticalAlignment: Text.AlignVCenter
                }
            }

            Item {
                id: secondarySlot
                objectName: "secondaryActionSlot"
                visible: row.secondaryActionText !== ""
                readonly property int fixedWidth: Math.max(64, Math.ceil(secondaryMetrics.advanceWidth) + 24)
                Layout.preferredWidth: fixedWidth
                Layout.minimumWidth: fixedWidth
                Layout.maximumWidth: fixedWidth
                Layout.preferredHeight: 30

                MinimalButton {
                    anchors.fill: parent
                    tokens: row.tokens
                    text: row.secondaryActionText
                    variant: "secondary"
                    size: "sm"
                    enabled: row.secondaryActionEnabled
                    tooltipText: row.secondaryActionTooltip
                    onClicked: row.secondaryActionRequested()
                }
            }

            Item {
                id: resetSlot
                objectName: "resetSlot"
                Layout.preferredWidth: row.tokens.resetSlotWidth
                Layout.minimumWidth: row.tokens.resetSlotWidth
                Layout.maximumWidth: row.tokens.resetSlotWidth
                Layout.preferredHeight: 30

                MinimalButton {
                    id: resetBtn
                    objectName: "resetButton"
                    anchors.fill: parent
                    tokens: row.tokens
                    text: "Reset"
                    variant: "ghost"
                    size: "sm"
                    visible: row.canReset
                    enabled: row.canReset
                    tooltipText: "Reset this setting to its default value"
                    onClicked: row.resetRequested()
                }
            }
        }
    }

    Label {
        visible: row.errorText !== ""
        text: row.errorText
        color: row.tokens.dangerText
        font.family: row.tokens.sansFont
        font.pixelSize: row.tokens.fontXs
        wrapMode: Text.WordWrap
        Layout.fillWidth: true
    }
}
