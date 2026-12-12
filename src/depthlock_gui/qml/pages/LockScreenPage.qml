import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

import "../components"

ScrollView {
    id: page
    required property var tokens
    contentWidth: availableWidth
    clip: true

    ScrollBar.vertical: MinimalScrollBar { tokens: page.tokens }

    FileDialog {
        id: wallFileDialog
        title: "Select Desktop Wallpaper File"
        nameFilters: ["Image files (*.jpg *.jpeg *.png *.webp *.bmp)"]
        onAccepted: {
            var p = selectedFile.toString()
            if (p.indexOf("file://") === 0)
                p = decodeURIComponent(p.slice(7))
            hyprlockModel.watcherWallpaperFile = p
        }
    }

    readonly property var timePresetKeys: ["24h", "24h_sec", "12h", "12h_sec", "12h_compact"]
    readonly property var timePresetLabels: [
        "24-hour ($TIME)",
        "24-hour with seconds",
        "12-hour (AM/PM)",
        "12-hour with seconds",
        "12-hour compact"
    ]
    readonly property var datePresetKeys: ["full", "day_first", "short", "iso"]
    readonly property var datePresetLabels: [
        "Full weekday & month",
        "Weekday & day first",
        "Short date",
        "Numeric ISO"
    ]

    readonly property var backendKeys: ["auto", "file", "swww", "hyprpaper", "caelestia"]
    readonly property var backendLabels: [
        "Auto-detect (file, swww, hyprpaper, caelestia)",
        "Explicit wallpaper file",
        "swww daemon",
        "hyprpaper daemon",
        "Caelestia wallpaper state"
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
                    text: "Lock Screen"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontTitle
                    font.weight: Font.DemiBold
                }
                Label {
                    text: "Manages ~/.config/hypr/depthlock.conf and the background wallpaper watcher independently from SDDM."
                    color: tokens.textSecondary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontSm
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Hyprlock Integration"
                subtitle: "Keep your existing hyprlock.conf safe by sourcing depthlock.conf."

                ControlRow {
                    tokens: page.tokens
                    label: "Sync with SDDM"
                    helperText: hyprlockModel.canSyncWithSddm
                        ? "Mirror SDDM clock style, colors, and depth settings into Hyprlock."
                        : "Disabled because SDDM uses a custom Qt time/date format that cannot map to strftime."

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: hyprlockModel.syncWithSddm
                        enabled: hyprlockModel.canSyncWithSddm
                        onToggled: hyprlockModel.syncWithSddm = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Include file"
                    helperText: hyprlockModel.hasIncludeLine
                        ? "hyprlock.conf already sources ~/.config/hypr/depthlock.conf."
                        : "Add the source line to hyprlock.conf with an automatic backup."

                    MinimalButton {
                        tokens: page.tokens
                        text: hyprlockModel.hasIncludeLine ? "Included" : "Add Include to hyprlock.conf"
                        variant: "secondary"
                        size: "sm"
                        enabled: !hyprlockModel.hasIncludeLine
                        onClicked: hyprlockModel.ensureIncludeInMainConf()
                    }
                    Item { Layout.fillWidth: true }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Hyprlock Clock & Layout"
                subtitle: hyprlockModel.syncWithSddm
                    ? "Controlled by your SDDM Clock & Effect settings while Sync with SDDM is active."
                    : "Standalone Hyprlock appearance written to ~/.config/hypr/depthlock.conf."
                showRestoreDefaults: true
                onRestoreDefaultsRequested: hyprlockModel.restoreDefaults()

                ControlRow {
                    tokens: page.tokens
                    label: "Show clock"
                    helperText: "Render the time behind the foreground cutout."
                    MinimalSwitch {
                        tokens: page.tokens
                        checked: hyprlockModel.clockVisible
                        enabled: !hyprlockModel.syncWithSddm
                        onToggled: hyprlockModel.clockVisible = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Show date"
                    helperText: "Render the date above the clock."
                    MinimalSwitch {
                        tokens: page.tokens
                        checked: hyprlockModel.dateVisible
                        enabled: !hyprlockModel.syncWithSddm && hyprlockModel.clockVisible
                        onToggled: hyprlockModel.dateVisible = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Font family"
                    helperText: "Font used in Hyprlock clock and status labels."
                    SearchableFontCombo {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        enabled: !hyprlockModel.syncWithSddm
                        currentFont: hyprlockModel.fontFamily
                        onFontSelected: function(f) { hyprlockModel.fontFamily = f }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Time format"
                    helperText: "Preset Hyprlock time display."
                    MinimalComboBox {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        enabled: !hyprlockModel.syncWithSddm
                        model: page.timePresetLabels
                        currentIndex: Math.max(0, page.timePresetKeys.indexOf(hyprlockModel.timePreset))
                        onActivated: hyprlockModel.timePreset = page.timePresetKeys[currentIndex]
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Date format"
                    helperText: "Preset strftime date format."
                    MinimalComboBox {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        enabled: !hyprlockModel.syncWithSddm
                        model: page.datePresetLabels
                        currentIndex: Math.max(0, page.datePresetKeys.indexOf(hyprlockModel.datePreset))
                        onActivated: hyprlockModel.datePreset = page.datePresetKeys[currentIndex]
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Clock size"
                    helperText: "Font size in pixels."
                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        enabled: !hyprlockModel.syncWithSddm
                        from: 60; to: 260; stepSize: 5
                        value: hyprlockModel.clockSize
                        onMoved: hyprlockModel.clockSize = Math.round(value)
                    }
                    Label {
                        text: hyprlockModel.clockSize + " px"
                        color: tokens.textPrimary
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        Layout.preferredWidth: 52
                        horizontalAlignment: Text.AlignRight
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Foreground image size"
                    helperText: "Match the shorter edge of your Hyprland monitor (for example 1080 or 1440)."
                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        enabled: !hyprlockModel.syncWithSddm
                        from: 480; to: 2160; stepSize: 20
                        value: hyprlockModel.fgSize
                        onMoved: hyprlockModel.fgSize = Math.round(value)
                    }
                    Label {
                        text: hyprlockModel.fgSize + " px"
                        color: tokens.textPrimary
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        Layout.preferredWidth: 58
                        horizontalAlignment: Text.AlignRight
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Clock color"
                    helperText: "Hex color for the Hyprlock clock."
                    ColorPickerField {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        enabled: !hyprlockModel.syncWithSddm
                        value: hyprlockModel.clockColor
                        onColorEdited: function(v) { hyprlockModel.clockColor = v }
                    }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Desktop Wallpaper Watcher"
                subtitle: "Written to ~/.config/depthlock/watch.json and reloaded automatically."

                ControlRow {
                    tokens: page.tokens
                    label: "Wallpaper source"
                    helperText: "Order in Auto: explicit file, swww, hyprpaper, then Caelestia."
                    MinimalComboBox {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        model: page.backendLabels
                        currentIndex: Math.max(0, page.backendKeys.indexOf(hyprlockModel.watcherBackend))
                        onActivated: hyprlockModel.watcherBackend = page.backendKeys[currentIndex]
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Watched wallpaper file"
                    helperText: "Optional explicit image file used by the file backend or --wallpaper-file."
                    MinimalTextField {
                        tokens: page.tokens
                        mono: true
                        Layout.fillWidth: true
                        text: hyprlockModel.watcherWallpaperFile
                        placeholderText: "/path/to/wallpaper.jpg"
                        onTextEdited: hyprlockModel.watcherWallpaperFile = text
                    }
                    MinimalButton {
                        tokens: page.tokens
                        text: "Browse…"
                        variant: "secondary"
                        size: "sm"
                        onClicked: wallFileDialog.open()
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Sync SDDM shared cache"
                    helperText: "Opt-in: let desktop watcher also publish layers to /var/cache/depthlock."
                    MinimalSwitch {
                        tokens: page.tokens
                        checked: hyprlockModel.publishShared
                        onToggled: hyprlockModel.publishShared = checked
                    }
                    Item { Layout.fillWidth: true }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Label {
                        text: "Target: " + hyprlockModel.includeFilePath
                        color: tokens.textMuted
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        elide: Text.ElideMiddle
                        Layout.fillWidth: true
                    }
                    MinimalButton {
                        tokens: page.tokens
                        text: "Apply Hyprlock & Watcher"
                        variant: "primary"
                        size: "md"
                        onClicked: hyprlockModel.applyHyprlock(typeof uiPrefs !== "undefined" ? uiPrefs.maxCacheEntries : 20)
                    }
                }
            }
        }
    }
}
