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
    property date presetNow: new Date()
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: {
            var now = new Date()
            page.sampleNow = now
            if (!timeCombo.popup.visible && !dateCombo.popup.visible) {
                if (now.getMinutes() !== page.presetNow.getMinutes() || now.getHours() !== page.presetNow.getHours())
                    page.presetNow = now
            }
        }
    }

    readonly property var timePresets: [
        { title: "24-hour", fmt: "HH:mm" },
        { title: "24-hour, no leading zero", fmt: "H:mm" },
        { title: "24-hour with seconds", fmt: "HH:mm:ss" },
        { title: "24-hour with seconds, no zero", fmt: "H:mm:ss" },
        { title: "12-hour", fmt: "hh:mm AP" },
        { title: "12-hour, no leading zero", fmt: "h:mm AP" },
        { title: "12-hour with seconds", fmt: "hh:mm:ss AP" },
        { title: "12-hour with seconds, no zero", fmt: "h:mm:ss AP" },
        { title: "12-hour compact", fmt: "hh:mm" },
        { title: "12-hour compact, no zero", fmt: "h:mm" }
    ]

    readonly property var layoutOptions: [
        { label: "Horizontal", value: "horizontal" },
        { label: "Stacked", value: "stacked" }
    ]

    readonly property var datePositionOptions: [
        { label: "Above", value: "above" },
        { label: "Below", value: "below" },
        { label: "Hidden", value: "hidden" }
    ]

    readonly property var alignmentOptions: [
        { label: "Left", value: "left" },
        { label: "Center", value: "center" },
        { label: "Right", value: "right" }
    ]

    readonly property var datePresets: [
        { title: "Full weekday & month", fmt: "dddd, MMMM d" },
        { title: "Weekday & day first", fmt: "dddd d MMMM" },
        { title: "Short date", fmt: "ddd MMM d" },
        { title: "Numeric ISO", fmt: "yyyy-MM-dd" }
    ]

    function findPresetIndex(presets, currentFmt) {
        for (var i = 0; i < presets.length; i++) {
            if (presets[i].fmt === currentFmt)
                return i
        }
        return presets.length
    }

    function presetLabels(presets, refDate) {
        var out = []
        for (var i = 0; i < presets.length; i++)
            out.push(presets[i].title + " (" + Qt.formatDateTime(refDate, presets[i].fmt) + ")")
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
                    "clockLayout",
                    "clockAlignment",
                    "clockLineSpacing",
                    "datePosition",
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
                    label: "Clock layout"
                    helperText: "Display hours and minutes side by side or stacked vertically."
                    canReset: settingsModel.clockLayout !== settingsModel.keySpecs.clockLayout["default"]
                    onResetRequested: settingsModel.resetField("clockLayout")

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        Repeater {
                            model: page.layoutOptions
                            delegate: MinimalButton {
                                required property var modelData
                                tokens: page.tokens
                                text: modelData.label
                                size: "sm"
                                variant: settingsModel.clockLayout === modelData.value ? "primary" : "secondary"
                                enabled: settingsModel.clockVisible
                                Layout.fillWidth: true
                                onClicked: settingsModel.clockLayout = modelData.value
                            }
                        }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Date position"
                    helperText: "Place the date above or below the clock, or hide it."
                    canReset: settingsModel.datePosition !== settingsModel.keySpecs.datePosition["default"]
                    onResetRequested: settingsModel.resetField("datePosition")

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        Repeater {
                            model: page.datePositionOptions
                            delegate: MinimalButton {
                                required property var modelData
                                tokens: page.tokens
                                text: modelData.label
                                size: "sm"
                                variant: settingsModel.datePosition === modelData.value ? "primary" : "secondary"
                                enabled: settingsModel.clockVisible
                                Layout.fillWidth: true
                                onClicked: settingsModel.datePosition = modelData.value
                            }
                        }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Alignment"
                    helperText: "Align digits and date together. In Hyprlock, left and right alignment is best-effort."
                    canReset: settingsModel.clockAlignment !== settingsModel.keySpecs.clockAlignment["default"]
                    onResetRequested: settingsModel.resetField("clockAlignment")

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        Repeater {
                            model: page.alignmentOptions
                            delegate: MinimalButton {
                                required property var modelData
                                tokens: page.tokens
                                text: modelData.label
                                size: "sm"
                                variant: settingsModel.clockAlignment === modelData.value ? "primary" : "secondary"
                                enabled: settingsModel.clockVisible
                                Layout.fillWidth: true
                                onClicked: settingsModel.clockAlignment = modelData.value
                            }
                        }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    visible: settingsModel.clockLayout === "stacked"
                    label: "Line spacing"
                    helperText: "Vertical spacing multiplier between stacked hour and minute rows."
                    canReset: Math.abs(settingsModel.clockLineSpacing - settingsModel.keySpecs.clockLineSpacing["default"]) > 0.005
                    valueText: Math.round(settingsModel.clockLineSpacing * 100) + "%"
                    longestValueText: "115%"
                    valueDimmed: !settingsModel.clockVisible
                    onResetRequested: settingsModel.resetField("clockLineSpacing")

                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        from: settingsModel.keySpecs.clockLineSpacing.min
                        to: settingsModel.keySpecs.clockLineSpacing.max
                        stepSize: 0.01
                        value: settingsModel.clockLineSpacing
                        enabled: settingsModel.clockVisible
                        onMoved: settingsModel.clockLineSpacing = Math.round(value * 100) / 100
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Clock scale"
                    helperText: "Adjust clock size relative to screen height."
                    canReset: Math.abs(settingsModel.clockScale - settingsModel.keySpecs.clockScale["default"]) > 0.01
                    valueText: Math.round(settingsModel.clockScale * 100) + "%"
                    longestValueText: "160%"
                    valueDimmed: !settingsModel.clockVisible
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
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Clock opacity"
                    helperText: "Blend the clock subtly into the wallpaper."
                    canReset: Math.abs(settingsModel.clockOpacity - settingsModel.keySpecs.clockOpacity["default"]) > 0.01
                    valueText: Math.round(settingsModel.clockOpacity * 100) + "%"
                    longestValueText: "100%"
                    valueDimmed: !settingsModel.clockVisible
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
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Horizontal position"
                    helperText: "Left-to-right placement across the screen."
                    tooltipText: "Clamped safely inside screen edges (5%–95%)"
                    canReset: Math.abs(settingsModel.clockXRatio - settingsModel.keySpecs.clockXRatio["default"]) > 0.001
                    valueText: Math.round(settingsModel.clockXRatio * 100) + "%"
                    longestValueText: "100%"
                    valueDimmed: !settingsModel.clockVisible
                    secondaryActionText: "Center"
                    secondaryActionEnabled: settingsModel.clockVisible && Math.abs(settingsModel.clockXRatio - 0.5) > 0.001
                    onSecondaryActionRequested: settingsModel.clockXRatio = 0.5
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
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Vertical position"
                    helperText: "Top-to-bottom placement above the login dock."
                    tooltipText: "Clamped between 10% and 85% and kept above the login dock"
                    canReset: Math.abs(settingsModel.clockYRatio - settingsModel.keySpecs.clockYRatio["default"]) > 0.001
                    valueText: Math.round(settingsModel.clockYRatio * 100) + "%"
                    longestValueText: "100%"
                    valueDimmed: !settingsModel.clockVisible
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
                    settingsModel.resetSection(["fontFamily", "clockFontWeight", "clockUse12Hour", "clockLeadingZero", "timeFormat", "dateFormat"])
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
                            id: timeCombo
                            tokens: page.tokens
                            Layout.fillWidth: true
                            model: page.presetLabels(page.timePresets, page.presetNow)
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
                    label: "12-hour clock"
                    helperText: settingsModel.isCustomTimeFormat
                        ? "Custom time format is kept; applies to stacked layout."
                        : "Switch between 12-hour and 24-hour digits."
                    canReset: settingsModel.clockUse12Hour !== settingsModel.keySpecs.clockUse12Hour["default"]
                    onResetRequested: settingsModel.resetField("clockUse12Hour")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.clockUse12Hour
                        onToggled: settingsModel.clockUse12Hour = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Leading zero"
                    helperText: settingsModel.isCustomTimeFormat
                        ? "Custom time format is kept; applies to stacked layout."
                        : "Pad single-digit hours with a leading zero."
                    canReset: settingsModel.clockLeadingZero !== settingsModel.keySpecs.clockLeadingZero["default"]
                    onResetRequested: settingsModel.resetField("clockLeadingZero")

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: settingsModel.clockLeadingZero
                        onToggled: settingsModel.clockLeadingZero = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                Label {
                    objectName: "customTimeFormatNote"
                    visible: settingsModel.isCustomTimeFormat
                    text: "Custom time format is kept unchanged; 12-hour and leading zero toggles apply to the stacked clock layout only."
                    color: tokens.textMuted
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontXs
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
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
                            id: dateCombo
                            tokens: page.tokens
                            Layout.fillWidth: true
                            model: page.presetLabels(page.datePresets, page.presetNow)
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
                    helperText: "Color of the date line."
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
