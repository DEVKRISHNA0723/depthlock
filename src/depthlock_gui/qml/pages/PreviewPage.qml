import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../components"

ColumnLayout {
    id: page
    required property var tokens
    property string lastPreviewEvent: "Drag the clock to reposition it. This preview is safe and runs no SDDM or power actions."
    spacing: tokens.spaceMd

    ColumnLayout {
        Layout.fillWidth: true
        spacing: tokens.spaceXs

        Flow {
            Layout.fillWidth: true
            spacing: tokens.spaceMd

            RowLayout {
                spacing: tokens.spaceSm
                height: 30

                Label {
                    text: "Preview"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontTitle
                    font.weight: Font.DemiBold
                }

                RowLayout {
                    id: badgeRow
                    spacing: 6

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
                            ? "Depth disabled"
                            : (scene.layersMatchSelection ? "Generated depth layers" : "Unprocessed fallback preview")
                        color: !settingsModel.depthEnabled
                            ? tokens.textMuted
                            : (scene.layersMatchSelection ? tokens.textSecondary : tokens.warningText)
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        font.weight: Font.Medium
                    }
                }
            }

            RowLayout {
                spacing: tokens.spaceSm
                height: 30

                MinimalCheckBox {
                    id: maskToggle
                    tokens: page.tokens
                    text: "Show mask"
                    checked: processorBridge.showMask
                    enabled: settingsModel.depthEnabled && scene.layersMatchSelection && (scene.liveSliceActive || processorBridge.generatedMaskUrl !== "")
                    onToggled: processorBridge.showMask = checked
                }

                MinimalCheckBox {
                    id: capsLockToggle
                    tokens: page.tokens
                    text: "Mock Caps Lock"
                    checked: false
                }

                MinimalCheckBox {
                    id: loginErrorToggle
                    tokens: page.tokens
                    text: "Mock Login Error"
                    checked: false
                }
            }
        }

        Label {
            text: page.lastPreviewEvent
            color: tokens.textSecondary
            font.family: tokens.sansFont
            font.pixelSize: tokens.fontSm
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
    }

    PreviewScene {
        id: scene
        tokens: page.tokens
        interactive: true
        capsLockOn: capsLockToggle.checked
        loginFailed: loginErrorToggle.checked
        showMask: processorBridge.showMask
        Layout.fillWidth: true
        Layout.fillHeight: true
        onPreviewEvent: function(msg) { page.lastPreviewEvent = msg }
        onLoginErrorCleared: {
            if (loginErrorToggle.checked)
                loginErrorToggle.checked = false
        }
    }
}
