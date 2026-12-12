import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../components"

ScrollView {
    id: page
    required property var tokens
    signal cacheCleared()
    signal prefsReset()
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
                    text: "Settings"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontTitle
                    font.weight: Font.DemiBold
                }
                Label {
                    text: "Control Center appearance, cache limits, gallery defaults, and app info."
                    color: tokens.textSecondary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontSm
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Control Center Theme"
                subtitle: "Choose Dark, Light, or follow your desktop color scheme."

                ControlRow {
                    tokens: page.tokens
                    label: "Color mode"
                    helperText: "Stored in ~/.config/depthlock/ui.json without affecting SDDM."
                    canReset: typeof uiPrefs !== "undefined" && uiPrefs.themeMode !== "system"
                    onResetRequested: {
                        if (typeof uiPrefs !== "undefined")
                            uiPrefs.themeMode = "system"
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: page.tokens.spaceXs

                        Repeater {
                            model: [
                                { id: "system", label: "Follow System" },
                                { id: "dark", label: "Dark" },
                                { id: "light", label: "Light" }
                            ]
                            delegate: MinimalButton {
                                required property var modelData
                                tokens: page.tokens
                                text: modelData.label
                                size: "sm"
                                Layout.fillWidth: true
                                variant: (typeof uiPrefs !== "undefined" ? uiPrefs.themeMode : "system") === modelData.id ? "primary" : "secondary"
                                onClicked: {
                                    if (typeof uiPrefs !== "undefined")
                                        uiPrefs.themeMode = modelData.id
                                }
                            }
                        }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Side preview panel"
                    helperText: "Shows a live preview beside settings when the window is wide enough."
                    canReset: typeof uiPrefs !== "undefined" && !uiPrefs.previewPanelVisible
                    onResetRequested: {
                        if (typeof uiPrefs !== "undefined")
                            uiPrefs.previewPanelVisible = true
                    }

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: typeof uiPrefs !== "undefined" ? uiPrefs.previewPanelVisible : true
                        onToggled: {
                            if (typeof uiPrefs !== "undefined")
                                uiPrefs.previewPanelVisible = checked
                        }
                    }
                    Item { Layout.fillWidth: true }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Gallery & Cache"
                subtitle: "Manage default gallery behaviour and cached depth layers."

                ControlRow {
                    tokens: page.tokens
                    label: "Default sort"
                    helperText: "Order wallpapers by filename or newest file date."
                    canReset: typeof uiPrefs !== "undefined" && uiPrefs.gallerySort !== "name"
                    onResetRequested: {
                        if (typeof uiPrefs !== "undefined")
                            uiPrefs.gallerySort = "name"
                    }

                    MinimalComboBox {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        model: ["Name (A–Z)", "Newest first"]
                        currentIndex: (typeof uiPrefs !== "undefined" && uiPrefs.gallerySort === "date") ? 1 : 0
                        onActivated: {
                            if (typeof uiPrefs !== "undefined")
                                uiPrefs.gallerySort = currentIndex === 1 ? "date" : "name"
                        }
                    }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Include subfolders"
                    helperText: "Scan nested directories inside your wallpaper folders."
                    canReset: typeof uiPrefs !== "undefined" && uiPrefs.galleryRecursive
                    onResetRequested: {
                        if (typeof uiPrefs !== "undefined")
                            uiPrefs.galleryRecursive = false
                    }

                    MinimalSwitch {
                        tokens: page.tokens
                        checked: typeof uiPrefs !== "undefined" ? uiPrefs.galleryRecursive : false
                        onToggled: {
                            if (typeof uiPrefs !== "undefined")
                                uiPrefs.galleryRecursive = checked
                        }
                    }
                    Item { Layout.fillWidth: true }
                }

                ControlRow {
                    tokens: page.tokens
                    label: "Cache entry limit"
                    helperText: "Maximum cached wallpaper entries kept before pruning oldest (" + processorBridge.cacheEntryCount + " currently stored)."
                    canReset: typeof uiPrefs !== "undefined" && uiPrefs.maxCacheEntries !== 20
                    onResetRequested: {
                        if (typeof uiPrefs !== "undefined")
                            uiPrefs.maxCacheEntries = 20
                    }

                    MinimalSlider {
                        tokens: page.tokens
                        Layout.fillWidth: true
                        from: 5
                        to: 50
                        stepSize: 1
                        value: typeof uiPrefs !== "undefined" ? uiPrefs.maxCacheEntries : 20
                        onMoved: {
                            if (typeof uiPrefs !== "undefined")
                                uiPrefs.maxCacheEntries = Math.round(value)
                        }
                    }

                    Label {
                        text: String(typeof uiPrefs !== "undefined" ? uiPrefs.maxCacheEntries : 20)
                        color: tokens.textPrimary
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        Layout.preferredWidth: 36
                        horizontalAlignment: Text.AlignRight
                    }

                    MinimalButton {
                        tokens: page.tokens
                        text: "Clear Cache"
                        variant: "secondary"
                        size: "sm"
                        enabled: !processorBridge.running && processorBridge.cacheEntryCount > 0
                        onClicked: {
                            if (processorBridge.clearCache())
                                page.cacheCleared()
                        }
                    }
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "About & Preferences"

                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    columnSpacing: page.tokens.spaceMd
                    rowSpacing: page.tokens.spaceXs

                    Label {
                        text: "Version"
                        color: tokens.textMuted
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                    }
                    Label {
                        text: "DepthLock v" + (typeof appVersion !== "undefined" ? appVersion : "0.2.0")
                        color: tokens.textPrimary
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        Layout.fillWidth: true
                    }

                    Label {
                        text: "System theme source"
                        color: tokens.textMuted
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                    }
                    Label {
                        text: typeof themeDetector !== "undefined" ? themeDetector.source : "unknown"
                        color: tokens.textSecondary
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        Layout.fillWidth: true
                    }

                    Label {
                        text: "Preview cache"
                        color: tokens.textMuted
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                    }
                    Label {
                        text: processorBridge.cacheRootPath
                        color: tokens.textSecondary
                        font.family: tokens.monoFont
                        font.pixelSize: tokens.fontXs
                        elide: Text.ElideMiddle
                        Layout.fillWidth: true
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Item { Layout.fillWidth: true }
                    MinimalButton {
                        tokens: page.tokens
                        text: "Reset all UI preferences"
                        variant: "secondary"
                        size: "sm"
                        onClicked: {
                            if (typeof uiPrefs !== "undefined") {
                                uiPrefs.resetAll()
                                page.prefsReset()
                            }
                        }
                    }
                }
            }
        }
    }
}
