import QtQuick
import QtQuick.Controls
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

    ColumnLayout {
        width: page.availableWidth
        spacing: 20

        // Page header
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            Label {
                text: "Depth Processing"
                color: tokens.textPrimary
                font.family: tokens.sansFont
                font.pixelSize: 20
                font.weight: Font.DemiBold
                font.letterSpacing: -0.3
            }
            Label {
                text: "Generates SDDM foreground/background layers into ~/.cache/depthlock/sddm-cache without touching Hyprlock."
                color: tokens.textSecondary
                font.family: tokens.sansFont
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }

        // Section 1: Extraction parameters
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: "EXTRACTION PARAMETERS"
                color: tokens.textMuted
                font.family: tokens.monoFont
                font.pixelSize: 10
                font.letterSpacing: 1.0
            }

            SectionCard {
                tokens: page.tokens
                Layout.fillWidth: true
                implicitHeight: depthGrid.implicitHeight + 36

                GridLayout {
                    id: depthGrid
                    anchors.fill: parent
                    anchors.margins: 18
                    columns: 2
                    columnSpacing: 24
                    rowSpacing: 16

                    Label {
                        text: "Enable Depth Separation"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 180
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        MinimalSwitch {
                            tokens: page.tokens
                            checked: settingsModel.depthEnabled
                            enabled: !processorBridge.running
                            onToggled: settingsModel.depthEnabled = checked
                        }
                        Item { Layout.fillWidth: true }
                    }

                    Label {
                        text: "Selected Wallpaper"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 180
                    }
                    Label {
                        Layout.fillWidth: true
                        text: settingsModel.selectedWallpaperName
                        color: settingsModel.selectedWallpaper !== "" ? tokens.textPrimary : tokens.textMuted
                        font.family: settingsModel.selectedWallpaper !== "" ? tokens.monoFont : tokens.sansFont
                        font.pixelSize: 12
                        elide: Text.ElideMiddle
                    }

                    Label {
                        text: "Extraction Mode"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 180
                    }
                    MinimalComboBox {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        model: ["depth", "isnet"]
                        currentIndex: settingsModel.mode === "isnet" ? 1 : 0
                        enabled: settingsModel.depthEnabled && !processorBridge.running
                        onActivated: settingsModel.mode = currentText
                    }

                    Label {
                        text: "Near Threshold"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 180
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        MinimalSlider {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            from: settingsModel.keySpecs.nearThreshold.min
                            to: settingsModel.keySpecs.nearThreshold.max
                            stepSize: 0.005
                            value: settingsModel.nearThreshold
                            enabled: settingsModel.depthEnabled && settingsModel.mode === "depth" && !processorBridge.running
                            onMoved: settingsModel.nearThreshold = value
                        }

                        Label {
                            text: settingsModel.nearThreshold.toFixed(3)
                            color: settingsModel.depthEnabled && settingsModel.mode === "depth" ? tokens.textPrimary : tokens.textMuted
                            font.family: tokens.monoFont
                            font.pixelSize: 12
                            Layout.preferredWidth: 56
                            horizontalAlignment: Text.AlignRight
                        }
                    }

                    Label {
                        text: "Far Threshold"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 180
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        MinimalSlider {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            from: settingsModel.keySpecs.farThreshold.min
                            to: settingsModel.keySpecs.farThreshold.max
                            stepSize: 0.005
                            value: settingsModel.farThreshold
                            enabled: settingsModel.depthEnabled && settingsModel.mode === "depth" && !processorBridge.running
                            onMoved: settingsModel.farThreshold = value
                        }

                        Label {
                            text: settingsModel.farThreshold.toFixed(3)
                            color: settingsModel.depthEnabled && settingsModel.mode === "depth" ? tokens.textPrimary : tokens.textMuted
                            font.family: tokens.monoFont
                            font.pixelSize: 12
                            Layout.preferredWidth: 56
                            horizontalAlignment: Text.AlignRight
                        }
                    }

                    Label {
                        text: "Edge Feather"
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        Layout.preferredWidth: 180
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        MinimalSlider {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            from: settingsModel.keySpecs.featherRadius.min
                            to: settingsModel.keySpecs.featherRadius.max
                            stepSize: 0.1
                            value: settingsModel.featherRadius
                            enabled: settingsModel.depthEnabled && settingsModel.mode === "depth" && !processorBridge.running
                            onMoved: settingsModel.featherRadius = value
                        }

                        Label {
                            text: settingsModel.featherRadius.toFixed(2) + " px"
                            color: settingsModel.depthEnabled && settingsModel.mode === "depth" ? tokens.textPrimary : tokens.textMuted
                            font.family: tokens.monoFont
                            font.pixelSize: 12
                            Layout.preferredWidth: 56
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                }
            }
        }

        // Section 2: Isolated processing action bar
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: "LAYER GENERATION"
                color: tokens.textMuted
                font.family: tokens.monoFont
                font.pixelSize: 10
                font.letterSpacing: 1.0
            }

            SectionCard {
                tokens: page.tokens
                elevated: true
                Layout.fillWidth: true
                implicitHeight: procRow.implicitHeight + 32

                RowLayout {
                    id: procRow
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 14

                    BusyIndicator {
                        running: processorBridge.running
                        visible: processorBridge.running
                        implicitWidth: 22
                        implicitHeight: 22
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        Label {
                            text: settingsModel.depthEnabled
                                ? processorBridge.statusText
                                : "Depth separation disabled — Apply will publish a transparent foreground."
                            color: processorBridge.errorText !== "" ? tokens.dangerText : tokens.textPrimary
                            font.family: tokens.sansFont
                            font.pixelSize: 13
                            font.weight: Font.Medium
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        Label {
                            visible: processorBridge.hasGeneratedLayers && settingsModel.depthEnabled
                            text: "Cached source: " + processorBridge.generatedSource
                            color: tokens.textMuted
                            font.family: tokens.monoFont
                            font.pixelSize: 11
                            elide: Text.ElideMiddle
                            Layout.fillWidth: true
                        }

                        Label {
                            visible: processorBridge.errorText !== ""
                            text: processorBridge.errorText
                            color: tokens.dangerText
                            font.family: tokens.monoFont
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }

                    MinimalButton {
                        tokens: page.tokens
                        text: "Cancel"
                        variant: "secondary"
                        size: "sm"
                        visible: processorBridge.running
                        onClicked: processorBridge.cancel()
                    }

                    MinimalButton {
                        tokens: page.tokens
                        text: "Generate Layers"
                        variant: "primary"
                        size: "md"
                        enabled: settingsModel.depthEnabled && !processorBridge.running && settingsModel.selectedWallpaper !== ""
                        onClicked: processorBridge.generate(
                            settingsModel.selectedWallpaper,
                            settingsModel.mode,
                            settingsModel.nearThreshold,
                            settingsModel.farThreshold,
                            settingsModel.featherRadius,
                            false
                        )
                    }
                }
            }
        }
    }
}
