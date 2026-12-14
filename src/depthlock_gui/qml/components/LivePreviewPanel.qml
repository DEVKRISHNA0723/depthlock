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
                text: "Full preview"
                iconName: "expand"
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
            Layout.preferredHeight: Math.round(width * settingsModel.outputHeight / Math.max(1, settingsModel.outputWidth))
            Layout.maximumHeight: 280
        }

        RowLayout {
            id: statusRow
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                width: 7
                height: 7
                radius: 3.5
                color: !settingsModel.depthEnabled
                    ? tokens.textMuted
                    : (scene.layersMatchSelection ? tokens.accentLabel : tokens.warningText)
            }

            Label {
                text: !settingsModel.depthEnabled
                    ? "Depth disabled (flat wallpaper)"
                    : (scene.liveSliceActive
                        ? "Live depth preview (" + liveSlicer.lastSliceMs.toFixed(1) + " ms)"
                        : (scene.layersMatchSelection ? "Depth layers up to date" : "Preview uses unprocessed wallpaper"))
                color: !settingsModel.depthEnabled
                    ? tokens.textMuted
                    : (scene.layersMatchSelection ? tokens.textSecondary : tokens.warningText)
                font.family: tokens.sansFont
                font.pixelSize: tokens.fontXs
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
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
