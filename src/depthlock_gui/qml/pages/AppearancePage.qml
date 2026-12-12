import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

import "../components"

ScrollView {
    id: page
    required property var tokens
    contentWidth: availableWidth
    clip: true

    ScrollBar.vertical: MinimalScrollBar {
        tokens: page.tokens
    }

    ColorDialog {
        id: colorPicker
        property string targetField: ""
        options: ColorDialog.ShowAlphaChannel
        onAccepted: {
            if (targetField === "clockColor") {
                settingsModel.clockColor = selectedColor.toString()
            } else if (targetField === "dateColor") {
                settingsModel.dateColor = selectedColor.toString()
            } else if (targetField === "accentColor") {
                settingsModel.accentColor = selectedColor.toString()
            }
        }
    }

    ColumnLayout {
        width: page.availableWidth
        spacing: 20

        // Page header
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            Label {
                text: "SDDM Appearance"
                color: tokens.textPrimary
                font.family: tokens.sansFont
                font.pixelSize: 20
                font.weight: Font.DemiBold
                font.letterSpacing: -0.3
            }
            Label {
                text: "Targets SDDM theme.conf.user only. Hyprlock configuration is never modified."
                color: tokens.textSecondary
                font.family: tokens.sansFont
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }

        // Section 1: Clock visibility & proportional positioning
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: "CLOCK LAYOUT"
                color: tokens.textMuted
                font.family: tokens.monoFont
                font.pixelSize: 10
                font.letterSpacing: 1.0
            }

            SectionCard {
                tokens: page.tokens
                Layout.fillWidth: true
                implicitHeight: posGrid.implicitHeight + 36

                GridLayout {
                    id: posGrid
                    anchors.fill: parent
                    anchors.margins: 18
                    columns: 2
                    columnSpacing: 24
                    rowSpacing: 16

                    Label {
                        text: "Show Clock"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        MinimalSwitch {
                            tokens: page.tokens
                            checked: settingsModel.clockVisible
                            onToggled: settingsModel.clockVisible = checked
                        }
                        Item { Layout.fillWidth: true }
                    }

                    Label {
                        text: "Horizontal Position"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        MinimalSlider {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            from: settingsModel.keySpecs.clockXRatio.min
                            to: settingsModel.keySpecs.clockXRatio.max
                            stepSize: 0.005
                            value: settingsModel.clockXRatio
                            enabled: settingsModel.clockVisible
                            onMoved: settingsModel.clockXRatio = value
                        }

                        Label {
                            text: Math.round(settingsModel.clockXRatio * 100) + "%"
                            color: settingsModel.clockVisible ? tokens.textPrimary : tokens.textMuted
                            font.family: tokens.monoFont
                            font.pixelSize: 12
                            Layout.preferredWidth: 40
                            horizontalAlignment: Text.AlignRight
                        }

                        MinimalButton {
                            tokens: page.tokens
                            text: "Center"
                            variant: "secondary"
                            size: "sm"
                            enabled: settingsModel.clockVisible && Math.abs(settingsModel.clockXRatio - 0.5) > 0.001
                            onClicked: settingsModel.clockXRatio = 0.500
                        }
                    }

                    Label {
                        text: "Vertical Position"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        MinimalSlider {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            from: settingsModel.keySpecs.clockYRatio.min
                            to: settingsModel.keySpecs.clockYRatio.max
                            stepSize: 0.005
                            value: settingsModel.clockYRatio
                            enabled: settingsModel.clockVisible
                            onMoved: settingsModel.clockYRatio = value
                        }

                        Label {
                            text: Math.round(settingsModel.clockYRatio * 100) + "%"
                            color: settingsModel.clockVisible ? tokens.textPrimary : tokens.textMuted
                            font.family: tokens.monoFont
                            font.pixelSize: 12
                            Layout.preferredWidth: 40
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                }
            }
        }

        // Section 2: Typography, format & palette
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: "TYPOGRAPHY & PALETTE"
                color: tokens.textMuted
                font.family: tokens.monoFont
                font.pixelSize: 10
                font.letterSpacing: 1.0
            }

            SectionCard {
                tokens: page.tokens
                Layout.fillWidth: true
                implicitHeight: formGrid.implicitHeight + 36

                GridLayout {
                    id: formGrid
                    anchors.fill: parent
                    anchors.margins: 18
                    columns: 2
                    columnSpacing: 24
                    rowSpacing: 14

                    Label {
                        text: "Font Family"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    MinimalTextField {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        text: settingsModel.fontFamily
                        onTextEdited: settingsModel.fontFamily = text
                    }

                    Label {
                        text: "Time Format"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        MinimalTextField {
                            tokens: page.tokens
                            mono: true
                            Layout.fillWidth: true
                            text: settingsModel.timeFormat
                            onTextEdited: settingsModel.timeFormat = text
                        }
                        MinimalButton {
                            tokens: page.tokens
                            text: "24h"
                            mono: true
                            size: "sm"
                            variant: settingsModel.timeFormat === "HH:mm" ? "primary" : "secondary"
                            onClicked: settingsModel.timeFormat = "HH:mm"
                        }
                        MinimalButton {
                            tokens: page.tokens
                            text: "12h"
                            mono: true
                            size: "sm"
                            variant: settingsModel.timeFormat === "hh:mm AP" ? "primary" : "secondary"
                            onClicked: settingsModel.timeFormat = "hh:mm AP"
                        }
                    }

                    Label {
                        text: "Date Format"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    MinimalTextField {
                        tokens: page.tokens
                        mono: true
                        Layout.fillWidth: true
                        text: settingsModel.dateFormat
                        onTextEdited: settingsModel.dateFormat = text
                    }

                    Label {
                        text: "Clock Color"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        MinimalTextField {
                            tokens: page.tokens
                            mono: true
                            Layout.fillWidth: true
                            text: settingsModel.clockColor
                            onTextEdited: settingsModel.clockColor = text
                        }
                        Rectangle {
                            width: 34
                            height: 34
                            radius: tokens.radiusSm
                            color: settingsModel.clockColor
                            border.color: clockSwatchMouse.containsMouse ? tokens.borderHover : tokens.border
                            border.width: 1

                            Behavior on border.color {
                                ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                            }

                            MouseArea {
                                id: clockSwatchMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    colorPicker.targetField = "clockColor"
                                    colorPicker.selectedColor = settingsModel.clockColor
                                    colorPicker.open()
                                }
                            }
                        }
                    }

                    Label {
                        text: "Date Color"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        MinimalTextField {
                            tokens: page.tokens
                            mono: true
                            Layout.fillWidth: true
                            text: settingsModel.dateColor
                            onTextEdited: settingsModel.dateColor = text
                        }
                        Rectangle {
                            width: 34
                            height: 34
                            radius: tokens.radiusSm
                            color: settingsModel.dateColor
                            border.color: dateSwatchMouse.containsMouse ? tokens.borderHover : tokens.border
                            border.width: 1

                            Behavior on border.color {
                                ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                            }

                            MouseArea {
                                id: dateSwatchMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    colorPicker.targetField = "dateColor"
                                    colorPicker.selectedColor = settingsModel.dateColor
                                    colorPicker.open()
                                }
                            }
                        }
                    }

                    Label {
                        text: "Login Dock Accent"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 168
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        MinimalTextField {
                            tokens: page.tokens
                            mono: true
                            Layout.fillWidth: true
                            text: settingsModel.accentColor
                            onTextEdited: settingsModel.accentColor = text
                        }
                        Rectangle {
                            width: 34
                            height: 34
                            radius: tokens.radiusSm
                            color: settingsModel.accentColor
                            border.color: accentSwatchMouse.containsMouse ? tokens.borderHover : tokens.border
                            border.width: 1

                            Behavior on border.color {
                                ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                            }

                            MouseArea {
                                id: accentSwatchMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    colorPicker.targetField = "accentColor"
                                    colorPicker.selectedColor = settingsModel.accentColor
                                    colorPicker.open()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
