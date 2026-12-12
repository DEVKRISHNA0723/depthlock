import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "components"
import "pages"

ApplicationWindow {
    id: win
    visible: true
    width: typeof uiPrefs !== "undefined" ? uiPrefs.windowWidth : 1040
    height: typeof uiPrefs !== "undefined" ? uiPrefs.windowHeight : 680
    minimumWidth: 780
    minimumHeight: 520
    title: "DepthLock Control Center" + (settingsModel.dirty ? " *" : "")
    color: tokens.windowBg

    ThemeTokens {
        id: tokens
    }

    property int currentPage: typeof uiPrefs !== "undefined" ? Math.max(0, Math.min(3, uiPrefs.lastPage)) : 0
    onCurrentPageChanged: {
        if (typeof uiPrefs !== "undefined" && uiPrefs.lastPage !== currentPage)
            uiPrefs.lastPage = currentPage
    }
    onWidthChanged: {
        if (typeof uiPrefs !== "undefined" && visible && width >= minimumWidth)
            uiPrefs.windowWidth = width
    }
    onHeightChanged: {
        if (typeof uiPrefs !== "undefined" && visible && height >= minimumHeight)
            uiPrefs.windowHeight = height
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            id: sidebar
            Layout.fillHeight: true
            tokens: tokens
            currentIndex: win.currentPage
            onNavigate: function(idx) {
                win.currentPage = idx
            }
            onOpenAbout: aboutDialog.open()
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // Main content area with generous editorial spacing
            StackLayout {
                id: pageStack
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: 28
                Layout.rightMargin: 28
                Layout.topMargin: 24
                Layout.bottomMargin: 20
                currentIndex: win.currentPage

                WallpaperPage { tokens: tokens }
                AppearancePage { tokens: tokens }
                DepthPage { tokens: tokens }
                PreviewPage { tokens: tokens }
            }

            Rectangle {
                id: missingHelperBanner
                Layout.fillWidth: true
                visible: sddmApply.helperMissingAlert || (!sddmApply.helperInstalled && settingsModel.needsAppearanceWrite())
                implicitHeight: helperBannerRow.implicitHeight + 16
                color: tokens.warningBg

                Rectangle {
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: 1
                    color: tokens.warningBorder
                }

                RowLayout {
                    id: helperBannerRow
                    anchors.fill: parent
                    anchors.leftMargin: 28
                    anchors.rightMargin: 28
                    anchors.topMargin: 8
                    anchors.bottomMargin: 8
                    spacing: 12

                    Label {
                        text: "SDDM helper not installed. Run in terminal: " + sddmApply.helperInstallCommand
                        color: tokens.warningText
                        font.family: tokens.sansFont
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }

                    MinimalButton {
                        id: copyHelperBtn
                        tokens: tokens
                        text: copied ? "Copied" : "Copy Command"
                        variant: "secondary"
                        size: "sm"
                        property bool copied: false
                        onClicked: {
                            if (sddmApply.copyHelperCommand()) {
                                copied = true
                                copyResetTimer.restart()
                            }
                        }
                        Timer {
                            id: copyResetTimer
                            interval: 2000
                            onTriggered: copyHelperBtn.copied = false
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 56
                color: tokens.surfaceBg

                Rectangle {
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: 1
                    color: tokens.divider
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 28
                    anchors.rightMargin: 28
                    spacing: 12

                    BusyIndicator {
                        visible: sddmApply.applying
                        running: sddmApply.applying
                        implicitWidth: 18
                        implicitHeight: 18
                    }

                    Rectangle {
                        visible: !sddmApply.applying
                        width: 7
                        height: 7
                        radius: 3.5
                        color: settingsModel.dirty ? tokens.accent : tokens.textMuted
                        opacity: settingsModel.dirty ? 1.0 : 0.45

                        Behavior on color {
                            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                        }
                    }

                    Label {
                        text: sddmApply.applying ? sddmApply.status : settingsModel.statusMessage
                        color: settingsModel.dirty || sddmApply.applying ? tokens.textPrimary : tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: 12
                        font.weight: settingsModel.dirty || sddmApply.applying ? Font.Medium : Font.Normal
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    MinimalButton {
                        tokens: tokens
                        text: "Cancel"
                        variant: "secondary"
                        size: "sm"
                        visible: sddmApply.applying
                        onClicked: sddmApply.cancel()
                    }

                    MinimalButton {
                        tokens: tokens
                        text: "Reset"
                        variant: "ghost"
                        size: "sm"
                        enabled: settingsModel.dirty && !sddmApply.applying
                        onClicked: settingsModel.reset()
                    }

                    MinimalButton {
                        tokens: tokens
                        text: "Apply Changes"
                        variant: "primary"
                        size: "sm"
                        enabled: settingsModel.dirty && !settingsModel.hasValidationErrors && !sddmApply.applying
                        onClicked: confirmApplyDialog.open()
                    }
                }
            }
        }
    }

    Dialog {
        id: confirmApplyDialog
        title: "Apply SDDM Changes"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: 460
        padding: 22

        background: Rectangle {
            color: tokens.surfaceElevatedBg
            border.color: tokens.borderHover
            border.width: 1
            radius: tokens.radiusLg

            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.topMargin: 1
                anchors.leftMargin: 2
                anchors.rightMargin: 2
                height: 1
                color: tokens.innerHighlight
            }
        }

        header: Item {
            implicitHeight: applyHeaderCol.implicitHeight + 22
            ColumnLayout {
                id: applyHeaderCol
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: 22
                anchors.rightMargin: 22
                anchors.topMargin: 20
                spacing: 4

                Label {
                    text: "Apply SDDM Changes"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.2
                }
            }
        }

        contentItem: Label {
            text: settingsModel.applySummary()
            color: tokens.textSecondary
            font.family: tokens.sansFont
            font.pixelSize: 12
            lineHeight: 1.55
            wrapMode: Text.WordWrap
        }

        footer: Item {
            implicitHeight: applyFooterRow.implicitHeight + 22
            RowLayout {
                id: applyFooterRow
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.leftMargin: 22
                anchors.rightMargin: 22
                anchors.bottomMargin: 18
                spacing: 8

                Item { Layout.fillWidth: true }

                MinimalButton {
                    tokens: tokens
                    text: "Cancel"
                    variant: "secondary"
                    size: "sm"
                    onClicked: confirmApplyDialog.reject()
                }

                MinimalButton {
                    tokens: tokens
                    text: "Apply"
                    variant: "primary"
                    size: "sm"
                    onClicked: confirmApplyDialog.accept()
                }
            }
        }

        onAccepted: {
            sddmApply.startApply(
                settingsModel.selectedWallpaper,
                settingsModel.depthEnabled,
                settingsModel.mode,
                settingsModel.nearThreshold,
                settingsModel.farThreshold,
                settingsModel.featherRadius,
                settingsModel.appearancePayload(),
                settingsModel.needsWallpaperPublish(),
                settingsModel.needsAppearanceWrite()
            )
        }
    }

    AboutDialog {
        id: aboutDialog
        tokens: tokens
    }
}
