import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "components"
import "pages"

ApplicationWindow {
    id: win
    visible: true
    width: appTokens.windowDefaultWidth
    height: appTokens.windowDefaultHeight
    minimumWidth: appTokens.windowMinWidth
    minimumHeight: appTokens.windowMinHeight
    title: "DepthLock Control Center" + (settingsModel.dirty ? " *" : "")
    color: appTokens.windowBg

    ThemeTokens {
        id: appTokens
    }

    property bool _ready: false
    readonly property int previewPageIndex: 5
    property int currentPage: 0
    readonly property bool isPreviewPage: currentPage === previewPageIndex
    readonly property bool canShowSidePreview: !isPreviewPage && width >= appTokens.previewAutoHideWidth
    readonly property bool showSidePreview: canShowSidePreview &&
        (typeof uiPrefs === "undefined" || uiPrefs.previewPanelVisible)
    readonly property int currentPreviewPanelWidth: width >= appTokens.previewWideThreshold
        ? appTokens.previewPanelWideWidth
        : appTokens.previewPanelWidth

    Component.onCompleted: {
        if (typeof uiPrefs !== "undefined") {
            var availW = Screen.desktopAvailableWidth > 0 ? Screen.desktopAvailableWidth : appTokens.windowDefaultWidth
            var availH = Screen.desktopAvailableHeight > 0 ? Screen.desktopAvailableHeight : appTokens.windowDefaultHeight
            width = Math.max(appTokens.windowMinWidth, Math.min(uiPrefs.windowWidth, availW))
            height = Math.max(appTokens.windowMinHeight, Math.min(uiPrefs.windowHeight, availH))
            currentPage = Math.max(0, Math.min(7, uiPrefs.lastPage))
        }
        _ready = true
    }

    onCurrentPageChanged: {
        if (_ready && typeof uiPrefs !== "undefined" && uiPrefs.lastPage !== currentPage)
            uiPrefs.lastPage = currentPage
    }
    onWidthChanged: {
        if (_ready && typeof uiPrefs !== "undefined" && visible && width >= minimumWidth)
            uiPrefs.windowWidth = width
    }
    onHeightChanged: {
        if (_ready && typeof uiPrefs !== "undefined" && visible && height >= minimumHeight)
            uiPrefs.windowHeight = height
    }

    Connections {
        target: sddmApply
        function onApplyCompleted(ok, message) {
            toastBanner.show(message, ok ? "success" : "error")
            if (ok) {
                settingsModel.completeApply(true, "All changes saved")
            }
        }
    }

    Connections {
        target: processorBridge
        function onFinishedWithResult(ok, message) {
            toastBanner.show(message, ok ? "success" : "error")
        }
    }

    Connections {
        target: hyprlockModel
        function onApplied(ok, message) {
            toastBanner.show(message, ok ? "success" : "error")
        }
    }

    Connections {
        target: setupChecker
        function onActionCompleted(ok, message) {
            toastBanner.show(message, ok ? "success" : "error")
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            id: sidebar
            Layout.fillHeight: true
            tokens: appTokens
            currentIndex: win.currentPage
            onNavigate: function(idx) {
                win.currentPage = idx
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0
            spacing: 0

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                spacing: 0

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0
                    spacing: 0

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: appTokens.spaceLg
                        Layout.rightMargin: appTokens.spaceLg
                        Layout.topMargin: appTokens.spaceMd
                        visible: win.canShowSidePreview && !win.showSidePreview
                        spacing: 0

                        Item { Layout.fillWidth: true }

                        MinimalButton {
                            id: showPreviewBtn
                            tokens: appTokens
                            text: "Show preview"
                            iconName: "panel"
                            variant: "secondary"
                            size: "sm"
                            tooltipText: "Open side live preview panel"
                            onClicked: {
                                if (typeof uiPrefs !== "undefined")
                                    uiPrefs.previewPanelVisible = true
                            }
                        }
                    }

                    StackLayout {
                        id: pageStack
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.leftMargin: appTokens.spaceLg
                        Layout.rightMargin: appTokens.spaceLg
                        Layout.topMargin: (win.canShowSidePreview && !win.showSidePreview) ? appTokens.spaceSm : appTokens.spaceLg
                        Layout.bottomMargin: appTokens.spaceMd
                        currentIndex: win.currentPage

                        WallpaperPage { tokens: appTokens }
                        ClockPage { tokens: appTokens }
                        LoginScreenPage { tokens: appTokens }
                        EffectPage { tokens: appTokens }
                        LockScreenPage { tokens: appTokens }
                        PreviewPage { tokens: appTokens }
                        SetupPage {
                            tokens: appTokens
                            onCopiedCommand: toastBanner.show("Copied command to clipboard", "info")
                        }
                        SettingsPage {
                            tokens: appTokens
                            onCacheCleared: toastBanner.show("Cleared SDDM preview cache", "info")
                            onPrefsReset: toastBanner.show("Reset UI preferences to defaults", "info")
                        }
                    }
                }

                Loader {
                    id: sidePreviewLoader
                    active: win.showSidePreview
                    visible: active
                    Layout.fillHeight: true
                    Layout.preferredWidth: win.currentPreviewPanelWidth
                    Layout.minimumWidth: win.currentPreviewPanelWidth
                    Layout.maximumWidth: win.currentPreviewPanelWidth
                    sourceComponent: Component {
                        LivePreviewPanel {
                            tokens: appTokens
                            onOpenFullPreview: win.currentPage = win.previewPageIndex
                            onHidePanel: {
                                if (typeof uiPrefs !== "undefined")
                                    uiPrefs.previewPanelVisible = false
                            }
                        }
                    }
                }
            }

            Rectangle {
                id: driftNoticeBanner
                objectName: "driftNoticeBanner"
                Layout.fillWidth: true
                visible: settingsModel.needsRepublish && !sddmApply.applying
                implicitHeight: driftBannerRow.implicitHeight + 16
                color: appTokens.surfaceElevatedBg

                Rectangle {
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: 1
                    color: appTokens.accentBorder
                }

                RowLayout {
                    id: driftBannerRow
                    anchors.fill: parent
                    anchors.leftMargin: appTokens.spaceLg
                    anchors.rightMargin: appTokens.spaceLg
                    anchors.topMargin: 8
                    anchors.bottomMargin: 8
                    spacing: appTokens.spaceSm

                    Rectangle {
                        width: 8
                        height: 8
                        radius: 4
                        color: appTokens.accentLabel
                    }

                    Label {
                        objectName: "driftNoticeLabel"
                        text: settingsModel.driftMessage
                        color: appTokens.textSecondary
                        font.family: appTokens.sansFont
                        font.pixelSize: appTokens.fontXs
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
            }

            Rectangle {
                id: missingHelperBanner
                Layout.fillWidth: true
                visible: sddmApply.helperMissingAlert || (!sddmApply.helperInstalled && settingsModel.needsAppearanceWrite())
                implicitHeight: helperBannerRow.implicitHeight + 16
                color: appTokens.warningBg

                Rectangle {
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: 1
                    color: appTokens.warningBorder
                }

                RowLayout {
                    id: helperBannerRow
                    anchors.fill: parent
                    anchors.leftMargin: appTokens.spaceLg
                    anchors.rightMargin: appTokens.spaceLg
                    anchors.topMargin: 8
                    anchors.bottomMargin: 8
                    spacing: appTokens.spaceSm

                    Label {
                        text: "SDDM helper not installed. Run in terminal: " + sddmApply.helperInstallCommand
                        color: appTokens.warningText
                        font.family: appTokens.sansFont
                        font.pixelSize: appTokens.fontXs
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }

                    MinimalButton {
                        id: copyHelperBtn
                        tokens: appTokens
                        text: "Copy Command"
                        variant: "secondary"
                        size: "sm"
                        onClicked: {
                            if (sddmApply.copyHelperCommand())
                                toastBanner.show("Copied install command to clipboard", "info")
                        }
                    }
                }
            }

            Rectangle {
                id: outdatedHelperBanner
                objectName: "outdatedHelperBanner"
                Layout.fillWidth: true
                visible: sddmApply.helperInstalled && sddmApply.helperOutdated
                implicitHeight: outdatedHelperRow.implicitHeight + 16
                color: appTokens.surfaceElevatedBg

                Rectangle {
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: 1
                    color: appTokens.accentBorder
                }

                RowLayout {
                    id: outdatedHelperRow
                    anchors.fill: parent
                    anchors.leftMargin: appTokens.spaceLg
                    anchors.rightMargin: appTokens.spaceLg
                    anchors.topMargin: 8
                    anchors.bottomMargin: 8
                    spacing: appTokens.spaceSm

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Label {
                            objectName: "outdatedHelperLabel"
                            text: sddmApply.helperOutdatedMessage
                            color: appTokens.textPrimary
                            font.family: appTokens.sansFont
                            font.pixelSize: appTokens.fontXs
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        Label {
                            objectName: "outdatedHelperCommandLabel"
                            text: sddmApply.helperInstallCommand
                            color: appTokens.textSecondary
                            font.family: appTokens.monoFont
                            font.pixelSize: appTokens.fontXs
                            elide: Text.ElideMiddle
                            Layout.fillWidth: true
                        }
                    }

                    MinimalButton {
                        id: copyOutdatedHelperBtn
                        tokens: appTokens
                        text: "Copy Command"
                        variant: "secondary"
                        size: "sm"
                        onClicked: {
                            if (sddmApply.copyHelperCommand())
                                toastBanner.show("Copied install command to clipboard", "info")
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: appTokens.footerHeight
                color: appTokens.surfaceBg

                Rectangle {
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: 1
                    color: appTokens.divider
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: appTokens.spaceLg
                    anchors.rightMargin: appTokens.spaceLg
                    spacing: appTokens.spaceSm

                    BusyIndicator {
                        visible: sddmApply.applying
                        running: sddmApply.applying
                        implicitWidth: 18
                        implicitHeight: 18
                    }

                    Rectangle {
                        visible: !sddmApply.applying
                        width: 8
                        height: 8
                        radius: 4
                        color: settingsModel.hasValidationErrors
                            ? appTokens.dangerText
                            : (settingsModel.dirty ? appTokens.accentLabel : appTokens.textMuted)
                    }

                    Label {
                        text: {
                            if (sddmApply.applying)
                                return sddmApply.status
                            if (settingsModel.hasValidationErrors)
                                return "Fix invalid fields before applying"
                            if (settingsModel.needsRepublish && settingsModel.changedKeys().length === 0)
                                return settingsModel.driftMessage
                            if (settingsModel.dirty)
                                return "Unsaved changes"
                            return "All changes saved"
                        }
                        color: {
                            if (settingsModel.hasValidationErrors)
                                return appTokens.dangerText
                            if (settingsModel.dirty || sddmApply.applying)
                                return appTokens.textPrimary
                            return appTokens.textSecondary
                        }
                        font.family: appTokens.sansFont
                        font.pixelSize: appTokens.fontSm
                        font.weight: settingsModel.dirty || sddmApply.applying ? Font.Medium : Font.Normal
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    MinimalButton {
                        tokens: appTokens
                        text: "Cancel"
                        variant: "secondary"
                        size: "sm"
                        visible: sddmApply.applying
                        onClicked: sddmApply.cancel()
                    }

                    MinimalButton {
                        tokens: appTokens
                        text: "Reset"
                        variant: "ghost"
                        size: "sm"
                        enabled: settingsModel.dirty && !sddmApply.applying
                        onClicked: {
                            settingsModel.reset()
                            toastBanner.show("Reverted unsaved changes", "info")
                        }
                    }

                    MinimalButton {
                        objectName: "applyChangesButton"
                        tokens: appTokens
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

    ToastBanner {
        id: toastBanner
        tokens: appTokens
        z: 50
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: appTokens.spaceLg
        anchors.bottomMargin: appTokens.footerHeight + appTokens.spaceSm
    }

    Dialog {
        id: confirmApplyDialog
        title: "Apply SDDM Changes"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: 460
        padding: 22

        background: Rectangle {
            color: appTokens.surfaceElevatedBg
            border.color: appTokens.borderHover
            border.width: 1
            radius: appTokens.radiusLg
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
                    color: appTokens.textPrimary
                    font.family: appTokens.sansFont
                    font.pixelSize: appTokens.fontLg
                    font.weight: Font.DemiBold
                }
            }
        }

        contentItem: Label {
            text: settingsModel.applySummary()
            color: appTokens.textSecondary
            font.family: appTokens.sansFont
            font.pixelSize: appTokens.fontSm
            lineHeight: 1.5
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
                    tokens: appTokens
                    text: "Cancel"
                    variant: "secondary"
                    size: "sm"
                    onClicked: confirmApplyDialog.reject()
                }

                MinimalButton {
                    tokens: appTokens
                    text: "Apply"
                    variant: "primary"
                    size: "sm"
                    onClicked: confirmApplyDialog.accept()
                }
            }
        }

        onAccepted: {
            sddmApply.startApplyWithResolution(
                settingsModel.selectedWallpaper,
                settingsModel.depthEnabled,
                settingsModel.mode,
                settingsModel.nearThreshold,
                settingsModel.farThreshold,
                settingsModel.featherRadius,
                settingsModel.appearancePayload(),
                settingsModel.needsWallpaperPublish(),
                settingsModel.needsAppearanceWrite(),
                settingsModel.outputWidth,
                settingsModel.outputHeight
            )
        }
    }
}
