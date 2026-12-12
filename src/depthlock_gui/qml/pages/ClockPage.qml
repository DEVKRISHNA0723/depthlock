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

    property date sampleNow: new Date()
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: page.sampleNow = new Date()
    }

    readonly property var timePresets: [
        { label: "24-hour (14:30)", fmt: "HH:mm" },
        { label: "24-hour with seconds (14:30:05)", fmt: "HH:mm:ss" },
        { label: "12-hour (02:30 PM)", fmt: "hh:mm AP" },
        { label: "12-hour with seconds (02:30:05 PM)", fmt: "hh:mm:ss AP" },
        { label: "12-hour compact (02:30)", fmt: "hh:mm" }
    ]

    readonly property var datePresets: [
        { label: "Full weekday & month (Saturday, December 12)", fmt: "dddd, MMMM d" },
        { label: "Weekday & day first (Saturday 12 December)", fmt: "dddd d MMMM" },
        { label: "Short date (Sat Dec 12)", fmt: "ddd MMM d" },
        { label: "Numeric ISO (2026-12-12)", fmt: "yyyy-MM-dd" }
    ]

    function findPresetIndex(presets, currentFmt) {
        for (var i = 0; i < presets.length; i++) {
            if (presets[i].fmt === currentFmt)
                return i
        }
        return presets.length
    }

    function presetLabels(presets) {
        var out = []
        for (var i = 0; i < presets.length; i++)
            out.push(presets[i].label)
        out.push("Custom…")
        return out
    }

    property bool forceCustomTime: false
    property bool forceCustomDate: false

    readonly property int timePresetIdx: forceCustomTime
        ? timePresets.length
        : findPresetIndex(timePresets, settingsModel.timeFormat)
    readonly property int datePresetIdx: forceCustomDate
        ? datePresets.length
        : findPresetIndex(datePresets, settingsModel.dateFormat)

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
                    text: "Clock"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontTitle
                    font.weight: Font.DemiBold
                }
                Label {
                    text: "Configure the SDDM clock visibility, placement, font, date format, and colors."
                    color: tokens.textSecondary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontSm
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Visibility & Placement"
                subtitle: "Move the clock with sliders or drag it directly on the live preview."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: settingsModel.resetSection([
                    "clockVisible",
                    "dateVisible",
                    "clockXRatio",
                    "clockYRatio",
                    "clockScale",
                    "clockOpacity"
                ])

                ControlRow {
                    tokens: page.tokens
                    label: "Show clock"
                    helperText: "Hide the clock and date if you prefer a minimal wallpaper-only greeter."
                    tooltipText: "Writes ClockVisible in SDDM theme.conf.user"
                    canReset: settingsModel.clockVisible !== settingsModel.keySpecs.clockVisible["default"]
                    onResetRequested: settingsModel.resetField("clockVisible")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.clockVisible
                        onToggled: settingsModel.clockVisible = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Show date"
                    helperText: "Toggle the date line displayed above the clock digits."
                    canReset: settingsModel.dateVisible !== settingsModel.keySpecs.dateVisible["default"]
                    onResetRequested: settingsModel.resetField("dateVisible")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.dateVisible
                        enabled: settingsModel.clockVisible
                        onToggled: settingsModel.dateVisible = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Clock scale"
                    helperText: "Adjust clock size relative to screen height."
                    canReset: Math.abs(settingsModel.clockScale - settingsModel.keySpecs.clockScale["default"]) > 0.01
                    onResetRequested: settingsModel.resetField("clockScale")

                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        from: settingsModel.keySpecs.clockScale.min
                        to: settingsModel.keySpecs.clockScale.max
                        stepSize: 0.05
                        value: settingsModel.clockScale
                        enabled: settingsModel.clockVisible
                        onMoved: settingsModel.clockScale = value
                    }

                    Label {
                        text: Math.round(settingsModel.clockScale * 100) + "%"
                        color: settingsModel.clockVisible ? tokens.textPrimary : tokens.textMuted
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        Layout.preferredWidth: 42
                        horizontalAlignment: Text.AlignRight
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Clock opacity"
                    helperText: "Blend the clock subtly into the wallpaper."
                    canReset: Math.abs(settingsModel.clockOpacity - settingsModel.keySpecs.clockOpacity["default"]) > 0.01
                    onResetRequested: settingsModel.resetField("clockOpacity")

                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        from: settingsModel.keySpecs.clockOpacity.min
                        to: settingsModel.keySpecs.clockOpacity.max
                        stepSize: 0.05
                        value: settingsModel.clockOpacity
                        enabled: settingsModel.clockVisible
                        onMoved: settingsModel.clockOpacity = value
                    }

                    Label {
                        text: Math.round(settingsModel.clockOpacity * 100) + "%"
                        color: settingsModel.clockVisible ? tokens.textPrimary : tokens.textMuted
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        Layout.preferredWidth: 42
                        horizontalAlignment: Text.AlignRight
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Horizontal position"
                    helperText: "Left-to-right placement across the screen."
                    tooltipText: "Clamped safely inside screen edges (5%–95%)"
                    canReset: Math.abs(settingsModel.clockXRatio - settingsModel.keySpecs.clockXRatio["default"]) > 0.001
                    onResetRequested: settingsModel.resetField("clockXRatio")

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
                        font.pixelSize: tokens.fontXs
                        Layout.preferredWidth: 42
                        horizontalAlignment: Text.AlignRight
                    }

                    MinimalButton {
                        tokens: page.tokens
                        text: "Center"
                        variant: "secondary"
                        size: "sm"
                        enabled: settingsModel.clockVisible && Math.abs(settingsModel.clockXRatio - 0.5) > 0.001
                        onClicked: settingsModel.clockXRatio = 0.5
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Vertical position"
                    helperText: "Top-to-bottom placement above the login dock."
                    tooltipText: "Clamped between 10% and 85% and kept above the login dock"
                    canReset: Math.abs(settingsModel.clockYRatio - settingsModel.keySpecs.clockYRatio["default"]) > 0.001
                    onResetRequested: settingsModel.resetField("clockYRatio")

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
                        font.pixelSize: tokens.fontXs
                        Layout.preferredWidth: 42
                        horizontalAlignment: Text.AlignRight
                    }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Typography & Formats"
                subtitle: "Choose a font and pick how time and date are formatted."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: {
                    page.forceCustomTime = false
                    page.forceCustomDate = false
                    settingsModel.resetSection(["fontFamily", "clockFontWeight", "timeFormat", "dateFormat"])
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Font family"
                    helperText: "Installed system font used for clock, date, and login dock."
                    tooltipText: "Allowed characters: letters, digits, spaces, . _ - , + ( )"
                    errorText: settingsModel.validationErrors.fontFamily || ""
                    canReset: settingsModel.fontFamily !== settingsModel.keySpecs.fontFamily["default"]
                    onResetRequested: settingsModel.resetField("fontFamily")

                    SearchableFontCombo {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        currentFont: settingsModel.fontFamily
                        errorText: settingsModel.validationErrors.fontFamily || ""
                        onFontSelected: function(family) { settingsModel.fontFamily = family }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Clock weight"
                    helperText: "Stroke thickness of the large clock digits."
                    canReset: settingsModel.clockFontWeight !== settingsModel.keySpecs.clockFontWeight["default"]
                    onResetRequested: settingsModel.resetField("clockFontWeight")

                    MinimalComboBox {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        model: ["Light", "Regular", "Medium", "Bold"]
                        currentIndex: {
                            var idx = ["light", "regular", "medium", "bold"].indexOf(settingsModel.clockFontWeight)
                            return idx >= 0 ? idx : 1
                        }
                        onActivated: settingsModel.clockFontWeight = ["light", "regular", "medium", "bold"][currentIndex]
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Time format"
                    helperText: "Live example: " + Qt.formatDateTime(page.sampleNow, settingsModel.timeFormat)
                    tooltipText: "Qt date/time format tokens (for example HH:mm or hh:mm AP)"
                    errorText: settingsModel.validationErrors.timeFormat || ""
                    canReset: settingsModel.timeFormat !== settingsModel.keySpecs.timeFormat["default"]
                    onResetRequested: {
                        page.forceCustomTime = false
                        settingsModel.resetField("timeFormat")
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        MinimalComboBox {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            model: page.presetLabels(page.timePresets)
                            currentIndex: page.timePresetIdx
                            onActivated: {
                                if (currentIndex < page.timePresets.length) {
                                    page.forceCustomTime = false
                                    settingsModel.timeFormat = page.timePresets[currentIndex].fmt
                                } else {
                                    page.forceCustomTime = true
                                }
                            }
                        }

                        MinimalTextField {
                            tokens: page.tokens
                            mono: true
                            visible: page.timePresetIdx === page.timePresets.length
                            invalid: (settingsModel.validationErrors.timeFormat || "") !== ""
                            Layout.fillWidth: true
                            text: settingsModel.timeFormat
                            placeholderText: "Custom Qt format (e.g. HH:mm:ss)"
                            onTextEdited: settingsModel.timeFormat = text
                        }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Date format"
                    helperText: "Live example: " + Qt.formatDateTime(page.sampleNow, settingsModel.dateFormat)
                    tooltipText: "Qt date format tokens (for example dddd, MMMM d)"
                    errorText: settingsModel.validationErrors.dateFormat || ""
                    canReset: settingsModel.dateFormat !== settingsModel.keySpecs.dateFormat["default"]
                    onResetRequested: {
                        page.forceCustomDate = false
                        settingsModel.resetField("dateFormat")
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        MinimalComboBox {
                            tokens: page.tokens
                            Layout.fillWidth: true
                            model: page.presetLabels(page.datePresets)
                            currentIndex: page.datePresetIdx
                            onActivated: {
                                if (currentIndex < page.datePresets.length) {
                                    page.forceCustomDate = false
                                    settingsModel.dateFormat = page.datePresets[currentIndex].fmt
                                } else {
                                    page.forceCustomDate = true
                                }
                            }
                        }

                        MinimalTextField {
                            tokens: page.tokens
                            mono: true
                            visible: page.datePresetIdx === page.datePresets.length
                            invalid: (settingsModel.validationErrors.dateFormat || "") !== ""
                            Layout.fillWidth: true
                            text: settingsModel.dateFormat
                            placeholderText: "Custom Qt format (e.g. dddd d MMMM)"
                            onTextEdited: settingsModel.dateFormat = text
                        }
                    }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Clock Colors"
                subtitle: "Supports #RRGGBB and translucent #AARRGGBB hex colors."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: settingsModel.resetSection(["clockColor", "dateColor"])

                ControlRow {
                    tokens: page.tokens
                    label: "Clock color"
                    helperText: "Primary color of the large clock digits."
                    errorText: settingsModel.validationErrors.clockColor || ""
                    canReset: settingsModel.clockColor.toUpperCase() !== settingsModel.keySpecs.clockColor["default"]
                    onResetRequested: settingsModel.resetField("clockColor")

                    ColorPickerField {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        value: settingsModel.clockColor
                        errorText: settingsModel.validationErrors.clockColor || ""
                        onColorEdited: function(v) { settingsModel.clockColor = v }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Date color"
                    helperText: "Color of the date line above the clock."
                    errorText: settingsModel.validationErrors.dateColor || ""
                    canReset: settingsModel.dateColor.toUpperCase() !== settingsModel.keySpecs.dateColor["default"]
                    onResetRequested: settingsModel.resetField("dateColor")

                    ColorPickerField {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        value: settingsModel.dateColor
                        errorText: settingsModel.validationErrors.dateColor || ""
                        onColorEdited: function(v) { settingsModel.dateColor = v }
                    }
                }
            }
        }
    }
}
