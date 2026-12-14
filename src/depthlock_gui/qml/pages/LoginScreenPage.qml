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

    readonly property var stylePresets: [
        { name: "Minimal", desc: "Subtle compact clock and sleek translucent dock" },
        { name: "Bold", desc: "Large bold clock with near-opaque login dock" },
        { name: "Soft", desc: "Rounded translucent card with medium clock" }
    ]

    readonly property var dockTintModes: [
        { label: "Neutral", value: "neutral" },
        { label: "Auto", value: "auto" },
        { label: "Custom", value: "custom" }
    ]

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
                    text: "Customize the SDDM login dock style, spacing, and visible controls."
                    color: tokens.textSecondary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontSm
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Style Presets"
                subtitle: "Apply a balanced bundle of clock and dock settings, then tweak anything below."

                RowLayout {
                    Layout.fillWidth: true
                    spacing: page.tokens.spaceXs

                    Repeater {
                        model: page.stylePresets
                        delegate: MinimalButton {
                            required property var modelData
                            tokens: page.tokens
                            text: modelData.name
                            size: "sm"
                            variant: "secondary"
                            tooltipText: modelData.desc
                            Layout.fillWidth: true
                            onClicked: settingsModel.applyStylePreset(modelData.name)
                        }
                    }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Dock Appearance"
                subtitle: "Highlight color, translucent surface opacity, corner roundness, and bottom offset."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: settingsModel.resetSection([
                    "dockTintMode",
                    "dockCustomColor",
                    "accentColor",
                    "dockOpacity",
                    "dockRadius",
                    "dockBottomMargin"
                ])

                ControlRow {
                    tokens: page.tokens
                    label: "Dock tint"
                    helperText: "Neutral keeps the default dark glass. Auto tints from the wallpaper with >= 4.5:1 contrast."
                    canReset: settingsModel.dockTintMode !== settingsModel.keySpecs.dockTintMode["default"]
                    onResetRequested: settingsModel.resetField("dockTintMode")

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        Repeater {
                            model: page.dockTintModes
                            delegate: MinimalButton {
                                required property var modelData
                                tokens: page.tokens
                                text: modelData.label
                                size: "sm"
                                variant: settingsModel.dockTintMode === modelData.value ? "primary" : "secondary"
                                Layout.fillWidth: true
                                onClicked: settingsModel.dockTintMode = modelData.value
                            }
                        }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    visible: settingsModel.dockTintMode === "custom"
                    label: "Custom tint color"
                    helperText: "Use #RRGGBB or #AARRGGBB hex format; contrast is automatically enforced."
                    errorText: settingsModel.validationErrors.dockCustomColor || ""
                    canReset: settingsModel.dockCustomColor.toUpperCase() !== settingsModel.keySpecs.dockCustomColor["default"]
                    onResetRequested: settingsModel.resetField("dockCustomColor")

                    ColorPickerField {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        value: settingsModel.dockCustomColor
                        errorText: settingsModel.validationErrors.dockCustomColor || ""
                        onColorEdited: function(v) { settingsModel.dockCustomColor = v }
                    }
                }

                Label {
                    objectName: "dockTintContrastNote"
                    visible: settingsModel.dockTintMode !== "neutral"
                    text: settingsModel.dockTintWasAdjusted
                        ? "Tint brightness was adjusted to guarantee >= 4.5:1 text contrast on the translucent dock."
                        : "Resolved dock palette enforces >= 4.5:1 text contrast over both the glass and wallpaper."
                    color: tokens.textMuted
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontXs
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }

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

                ControlRow {
                    tokens: page.tokens
                    label: "Dock opacity"
                    helperText: "Transparency of the tinted login dock card."
                    canReset: Math.abs(settingsModel.dockOpacity - settingsModel.keySpecs.dockOpacity["default"]) > 0.01
                    valueText: Math.round(settingsModel.dockOpacity * 100) + "%"
                    longestValueText: "100%"
                    onResetRequested: settingsModel.resetField("dockOpacity")

                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        from: settingsModel.keySpecs.dockOpacity.min
                        to: settingsModel.keySpecs.dockOpacity.max
                        stepSize: 0.05
                        value: settingsModel.dockOpacity
                        onMoved: settingsModel.dockOpacity = value
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Corner radius"
                    helperText: "Roundness of the login dock card corners in pixels."
                    canReset: settingsModel.dockRadius !== settingsModel.keySpecs.dockRadius["default"]
                    valueText: settingsModel.dockRadius + " px"
                    longestValueText: "28 px"
                    onResetRequested: settingsModel.resetField("dockRadius")

                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        from: settingsModel.keySpecs.dockRadius.min
                        to: settingsModel.keySpecs.dockRadius.max
                        stepSize: 1
                        value: settingsModel.dockRadius
                        onMoved: settingsModel.dockRadius = Math.round(value)
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Bottom margin"
                    helperText: "Distance between the login dock and the bottom of the screen."
                    canReset: settingsModel.dockBottomMargin !== settingsModel.keySpecs.dockBottomMargin["default"]
                    valueText: settingsModel.dockBottomMargin + " px"
                    longestValueText: "120 px"
                    onResetRequested: settingsModel.resetField("dockBottomMargin")

                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        from: settingsModel.keySpecs.dockBottomMargin.min
                        to: settingsModel.keySpecs.dockBottomMargin.max
                        stepSize: 2
                        value: settingsModel.dockBottomMargin
                        onMoved: settingsModel.dockBottomMargin = Math.round(value)
                    }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Visible Controls"
                subtitle: "Show or hide individual widgets inside the login dock."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: settingsModel.resetSection([
                    "showUserSelector",
                    "showSessionSelector",
                    "showPowerButtons",
                    "showPasswordToggle"
                ])

                ControlRow {
                    tokens: page.tokens
                    label: "User selector"
                    helperText: "Allow picking between local accounts on login."
                    canReset: settingsModel.showUserSelector !== settingsModel.keySpecs.showUserSelector["default"]
                    onResetRequested: settingsModel.resetField("showUserSelector")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.showUserSelector
                        onToggled: settingsModel.showUserSelector = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Session selector"
                    helperText: "Allow switching desktop environments or window managers."
                    canReset: settingsModel.showSessionSelector !== settingsModel.keySpecs.showSessionSelector["default"]
                    onResetRequested: settingsModel.resetField("showSessionSelector")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.showSessionSelector
                        onToggled: settingsModel.showSessionSelector = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Power buttons"
                    helperText: "Show Shutdown, Reboot, and Suspend buttons under the password box."
                    canReset: settingsModel.showPowerButtons !== settingsModel.keySpecs.showPowerButtons["default"]
                    onResetRequested: settingsModel.resetField("showPowerButtons")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.showPowerButtons
                        onToggled: settingsModel.showPowerButtons = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Password reveal toggle"
                    helperText: "Show the Show/Hide button inside the password field."
                    canReset: settingsModel.showPasswordToggle !== settingsModel.keySpecs.showPasswordToggle["default"]
                    onResetRequested: settingsModel.resetField("showPasswordToggle")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.showPasswordToggle
                        onToggled: settingsModel.showPasswordToggle = checked
                    }
                    Item { Layout.fillWidth: true }
                }
            }
        }
    }
}
