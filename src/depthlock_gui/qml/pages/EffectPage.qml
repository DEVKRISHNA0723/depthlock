import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../components"

ScrollView {
    id: page
    required property var tokens
    contentWidth: availableWidth
    clip: true

    ScrollBar.vertical: MinimalScrollBar { tokens: page.tokens }

    property bool advancedExpanded: false
    property bool forceRegenerate: false

    readonly property var effectPresets: [
        { name: "Subtle", desc: "Only closest foreground elements overlap", near: 0.080, far: 0.030, feather: 0.60 },
        { name: "Balanced", desc: "Recommended depth layering for most wallpapers", near: 0.035, far: 0.012, feather: 0.40 },
        { name: "Strong", desc: "Includes deeper mid-ground subjects in front of clock", near: 0.018, far: 0.005, feather: 0.25 }
    ]

    function matchesPreset(p) {
        return settingsModel.mode === "depth" &&
            Math.abs(settingsModel.nearThreshold - p.near) < 0.001 &&
            Math.abs(settingsModel.farThreshold - p.far) < 0.001 &&
            Math.abs(settingsModel.featherRadius - p.feather) < 0.02
    }

    function applyPreset(p) {
        settingsModel.mode = "depth"
        settingsModel.nearThreshold = p.near
        settingsModel.farThreshold = p.far
        settingsModel.featherRadius = p.feather
    }

    Item {
        width: page.availableWidth
        implicitHeight: centerColumn.implicitHeight + page.tokens.spaceLg * 2

        ColumnLayout {
            id: centerColumn
            width: Math.min(parent.width, page.tokens.maxColumnWidth)
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: page.tokens.spaceSection

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4

                Label {
                    text: "Effect"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontTitle
                    font.weight: Font.DemiBold
                }
                Label {
                    text: "Control how the subject cutout separates the foreground from the clock."
                    color: tokens.textSecondary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontSm
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Depth Separation"
                subtitle: "Pick a simple preset or open Advanced tuning for exact values."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: settingsModel.resetSection(["depthEnabled", "mode", "nearThreshold", "farThreshold", "featherRadius"])

                ControlRow {
                    tokens: page.tokens
                    label: "Enable depth effect"
                    helperText: "Turn off to show the wallpaper flat behind the clock without a cutout."
                    canReset: settingsModel.depthEnabled !== settingsModel.keySpecs.depthEnabled["default"]
                    onResetRequested: settingsModel.resetField("depthEnabled")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.depthEnabled
                        enabled: !processorBridge.running
                        onToggled: settingsModel.depthEnabled = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Depth preset"
                    helperText: "Controls how much of the foreground stands in front of the clock."
                    tooltipText: "Sets subject reach, background cutoff, and edge softness together"

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        Repeater {
                            model: page.effectPresets
                            delegate: MinimalButton {
                                required property var modelData
                                tokens: page.tokens
                                text: modelData.name
                                size: "sm"
                                variant: page.matchesPreset(modelData) ? "primary" : "secondary"
                                enabled: settingsModel.depthEnabled && !processorBridge.running
                                tooltipText: modelData.desc
                                Layout.fillWidth: true
                                onClicked: page.applyPreset(modelData)
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: tokens.divider
                }

                MinimalButton {
                    tokens: page.tokens
                    text: page.advancedExpanded ? "Hide advanced tuning" : "Show advanced tuning"
                    variant: "ghost"
                    size: "sm"
                    onClicked: page.advancedExpanded = !page.advancedExpanded
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    visible: page.advancedExpanded
                    spacing: page.tokens.spaceMd

                    ControlRow {
                        tokens: page.tokens
                        label: "Extraction method"
                        helperText: "Depth works best for scenery; Subject cutout isolates people or objects."
                        tooltipText: "depth = Depth Anything V2 Small; isnet = ISNet General Use"
                        canReset: settingsModel.mode !== settingsModel.keySpecs.mode["default"]
                        onResetRequested: settingsModel.resetField("mode")

                        MinimalComboBox {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            model: ["Depth map (scenery & layers)", "Subject cutout (portraits & objects)"]
                            currentIndex: settingsModel.mode === "isnet" ? 1 : 0
                            enabled: settingsModel.depthEnabled && !processorBridge.running
                            onActivated: settingsModel.mode = currentIndex === 1 ? "isnet" : "depth"
                        }
                    }

                    ControlRow {
                        tokens: page.tokens
                        label: "Subject reach"
                        helperText: "Lower values pull more midground objects in front of the clock."
                        tooltipText: "Raw nearThreshold parameter (0.000–1.000)"
                        canReset: Math.abs(settingsModel.nearThreshold - settingsModel.keySpecs.nearThreshold["default"]) > 0.0005
                        onResetRequested: settingsModel.resetField("nearThreshold")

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
                            font.pixelSize: tokens.fontXs
                            Layout.preferredWidth: 50
                            horizontalAlignment: Text.AlignRight
                        }
                    }

                    ControlRow {
                        tokens: page.tokens
                        label: "Background cutoff"
                        helperText: "Depth level below which pixels stay behind the clock."
                        tooltipText: "Raw farThreshold parameter (0.000–1.000)"
                        canReset: Math.abs(settingsModel.farThreshold - settingsModel.keySpecs.farThreshold["default"]) > 0.0005
                        onResetRequested: settingsModel.resetField("farThreshold")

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
                            font.pixelSize: tokens.fontXs
                            Layout.preferredWidth: 50
                            horizontalAlignment: Text.AlignRight
                        }
                    }

                    ControlRow {
                        tokens: page.tokens
                        label: "Edge softness"
                        helperText: "Feather blur radius around the cutout edge in pixels."
                        tooltipText: "Raw featherRadius parameter (0.0–10.0 px)"
                        canReset: Math.abs(settingsModel.featherRadius - settingsModel.keySpecs.featherRadius["default"]) > 0.005
                        onResetRequested: settingsModel.resetField("featherRadius")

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
                            font.pixelSize: tokens.fontXs
                            Layout.preferredWidth: 54
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                }
            }

            SectionBlock {
                tokens: page.tokens
                elevated: true
                title: "Preview Layer Generation"
                subtitle: "Build preview layers for the selected wallpaper: " + settingsModel.selectedWallpaperName

                RowLayout {
                    Layout.fillWidth: true
                    spacing: page.tokens.spaceMd

                    MinimalCheckBox {
                        tokens: page.tokens
                        text: "Force regenerate"
                        checked: page.forceRegenerate
                        enabled: settingsModel.depthEnabled && !processorBridge.running
                        onToggled: page.forceRegenerate = checked
                    }

                    MinimalCheckBox {
                        tokens: page.tokens
                        text: "Show mask"
                        checked: processorBridge.showMask
                        enabled: settingsModel.depthEnabled && processorBridge.hasGeneratedLayers && processorBridge.generatedMaskUrl !== ""
                        onToggled: processorBridge.showMask = checked
                    }

                    Item { Layout.fillWidth: true }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: page.tokens.spaceMd

                    BusyIndicator {
                        running: processorBridge.running
                        visible: processorBridge.running
                        implicitWidth: 20
                        implicitHeight: 20
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Label {
                            text: settingsModel.depthEnabled
                                ? processorBridge.statusText
                                : "Depth separation is disabled."
                            color: processorBridge.errorText !== "" ? tokens.dangerText : tokens.textPrimary
                            font.family: tokens.sansFont
                            font.pixelSize: tokens.fontMd
                            font.weight: Font.Medium
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        Label {
                            visible: processorBridge.errorText !== ""
                            text: processorBridge.errorText
                            color: tokens.dangerText
                            font.family: tokens.monoFont
                            font.pixelSize: tokens.fontXs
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
                            page.forceRegenerate
                        )
                    }
                }
            }
        }
    }
}
