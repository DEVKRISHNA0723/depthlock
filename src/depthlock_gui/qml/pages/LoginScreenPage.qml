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
                    text: "Login Screen"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontTitle
                    font.weight: Font.DemiBold
                }
                Label {
                    text: "Customize the SDDM login dock highlight and interactive elements."
                    color: tokens.textSecondary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontSm
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Dock Accent"
                subtitle: "Highlight color for the Login button, active input focus, and selection."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: settingsModel.resetSection(["accentColor"])

                ControlRow {
                    tokens: page.tokens
                    label: "Accent color"
                    helperText: "Use #RRGGBB or #AARRGGBB hex format."
                    errorText: settingsModel.validationErrors.accentColor || ""
                    canReset: settingsModel.accentColor.toUpperCase() !== settingsModel.keySpecs.accentColor["default"]
                    onResetRequested: settingsModel.resetField("accentColor")

                    ColorPickerField {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        value: settingsModel.accentColor
                        errorText: settingsModel.validationErrors.accentColor || ""
                        onColorEdited: function(v) { settingsModel.accentColor = v }
                    }
                }
            }
        }
    }
}
