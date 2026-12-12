import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../components"

ColumnLayout {
    id: page
    required property var tokens
    property string lastPreviewEvent: "Drag the clock to reposition it. This preview is safe and runs no SDDM or power actions."
    spacing: tokens.spaceMd

    RowLayout {
        Layout.fillWidth: true
        spacing: tokens.spaceMd

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            RowLayout {
                spacing: tokens.spaceSm
                Label {
                    text: "Preview"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontTitle
                    font.weight: Font.DemiBold
                }
                Rectangle {
                    implicitWidth: badgeRow.implicitWidth + 16
                    implicitHeight: 24
                    radius: tokens.radiusSm
                    color: scene.layersMatchSelection ? tokens.accentMuted : tokens.warningBg
                    border.width: 1
                    border.color: scene.layersMatchSelection ? tokens.accentBorder : tokens.warningBorder

                    RowLayout {
                        id: badgeRow
                        anchors.centerIn: parent
                        spacing: 6

                        Rectangle {
                            width: 7
                            height: 7
                            radius: 3.5
                            color: scene.layersMatchSelection ? tokens.accentLabel : tokens.warningText
                        }

                        Label {
                            text: !settingsModel.depthEnabled
                                ? "Depth disabled"
                                : (scene.layersMatchSelection ? "Generated depth layers" : "Unprocessed fallback preview")
                            color: scene.layersMatchSelection ? tokens.accentLabel : tokens.warningText
                            font.family: tokens.monoFont
                            font.pixelSize: tokens.fontXs
                            font.weight: Font.Medium
                        }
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

        RowLayout {
            spacing: tokens.spaceSm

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
