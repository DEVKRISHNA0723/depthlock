import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var tokens
    signal openFullPreview()
    signal hidePanel()

    color: tokens.sidebarBg
    clip: true

    Rectangle {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 1
        color: tokens.divider
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: tokens.spaceMd
        spacing: tokens.spaceSm

        RowLayout {
            Layout.fillWidth: true
            spacing: tokens.spaceXs

            Label {
                text: "Live Preview"
                color: tokens.textPrimary
                font.family: tokens.sansFont
                font.pixelSize: tokens.fontLg
                font.weight: Font.DemiBold
                Layout.fillWidth: true
            }

            MinimalButton {
                tokens: panel.tokens
                text: "Expand"
                variant: "ghost"
                size: "sm"
                tooltipText: "Open full-size Preview page"
                onClicked: panel.openFullPreview()
            }

            MinimalButton {
                tokens: panel.tokens
                text: "Hide"
                variant: "ghost"
                size: "sm"
                tooltipText: "Collapse side preview panel"
                onClicked: panel.hidePanel()
            }
        }

        PreviewScene {
            id: scene
            tokens: panel.tokens
            interactive: true
            Layout.fillWidth: true
            Layout.preferredHeight: Math.round((width) * 9 / 16)
            Layout.maximumHeight: 260
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: statusRow.implicitHeight + 14
            radius: tokens.radiusSm
            color: scene.layersMatchSelection ? tokens.accentMuted : tokens.warningBg
            border.width: 1
            border.color: scene.layersMatchSelection ? tokens.accentBorder : tokens.warningBorder

            RowLayout {
                id: statusRow
                anchors.fill: parent
                anchors.margins: 8
                spacing: 8

                Rectangle {
                    width: 7
                    height: 7
                    radius: 3.5
                    color: scene.layersMatchSelection ? tokens.accentLabel : tokens.warningText
                }

                Label {
                    text: !settingsModel.depthEnabled
                        ? "Depth disabled (flat wallpaper)"
                        : (scene.liveSliceActive
                            ? "Live depth preview (" + liveSlicer.lastSliceMs.toFixed(1) + " ms)"
                            : (scene.layersMatchSelection ? "Depth layers up to date" : "Preview uses unprocessed wallpaper"))
                    color: scene.layersMatchSelection ? tokens.accentLabel : tokens.warningText
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontXs
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }
        }

        MinimalCheckBox {
            tokens: panel.tokens
            text: "Show mask overlay"
            checked: processorBridge.showMask
            enabled: settingsModel.depthEnabled && scene.layersMatchSelection && (scene.liveSliceActive || processorBridge.generatedMaskUrl !== "")
            onToggled: processorBridge.showMask = checked
        }

        Label {
            text: "Drag the clock in the preview to adjust its position. Changes apply to SDDM when you click Apply."
            color: tokens.textMuted
            font.family: tokens.sansFont
            font.pixelSize: tokens.fontXs
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        Item { Layout.fillHeight: true }
    }
}
