import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../components"
import "../../../../sddm/Components" as SddmShared

ColumnLayout {
    id: page
    required property var tokens
    property string lastPreviewEvent: "Drag clock to position. Interactive mock login — no SDDM or power actions are executed."

    readonly property bool layersMatchSelection:
        settingsModel.depthEnabled &&
        processorBridge.hasGeneratedLayers &&
        settingsModel.selectedWallpaper !== "" &&
        processorBridge.generatedSource === settingsModel.selectedWallpaper

    spacing: 16

    RowLayout {
        Layout.fillWidth: true
        spacing: 16

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            RowLayout {
                spacing: 10
                Label {
                    text: "SDDM Preview"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: 20
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.3
                }
                Rectangle {
                    implicitWidth: badgeRow.implicitWidth + 14
                    implicitHeight: 22
                    radius: 4
                    color: page.layersMatchSelection ? tokens.accentMuted : tokens.warningBg
                    border.width: 1
                    border.color: page.layersMatchSelection ? tokens.accentBorder : tokens.warningBorder

                    RowLayout {
                        id: badgeRow
                        anchors.centerIn: parent
                        spacing: 6

                        Rectangle {
                            width: 6
                            height: 6
                            radius: 3
                            color: page.layersMatchSelection ? tokens.accentLabel : tokens.warningText
                        }

                        Label {
                            id: badgeLabel
                            text: !settingsModel.depthEnabled
                                ? "Depth disabled"
                                : (page.layersMatchSelection ? "Generated depth layers" : "Unprocessed fallback preview")
                            color: page.layersMatchSelection ? tokens.accentLabel : tokens.warningText
                            font.family: tokens.monoFont
                            font.pixelSize: 11
                            font.weight: Font.Medium
                        }
                    }
                }
            }

            Label {
                text: page.lastPreviewEvent
                color: tokens.textSecondary
                font.family: tokens.sansFont
                font.pixelSize: 12
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }

        RowLayout {
            spacing: 12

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

    // 16:9 scaled viewport frame
    Rectangle {
        id: viewportFrame
        Layout.fillWidth: true
        Layout.fillHeight: true
        color: tokens.windowBg
        border.color: tokens.border
        border.width: 1
        radius: tokens.radiusMd
        clip: true

        readonly property real virtualWidth: 1920
        readonly property real virtualHeight: 1080
        readonly property real fitScale: Math.min(
            Math.max(0.1, (width - 20) / virtualWidth),
            Math.max(0.1, (height - 20) / virtualHeight)
        )

        ListModel {
            id: mockUsers
            ListElement { name: "dev" }
            ListElement { name: "guest" }
        }

        ListModel {
            id: mockSessions
            ListElement { name: "Hyprland (UWSM)" }
            ListElement { name: "Plasma (Wayland)" }
            ListElement { name: "Fallback Shell" }
        }

        // Subtle inner bezel highlight
        Rectangle {
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.topMargin: 1
            anchors.leftMargin: 2
            anchors.rightMargin: 2
            height: 1
            color: tokens.innerHighlight
            z: 10
        }

        Item {
            id: virtualScreen
            width: viewportFrame.virtualWidth
            height: viewportFrame.virtualHeight
            x: Math.round((viewportFrame.width - width * viewportFrame.fitScale) / 2)
            y: Math.round((viewportFrame.height - height * viewportFrame.fitScale) / 2)
            transform: Scale {
                origin.x: 0
                origin.y: 0
                xScale: viewportFrame.fitScale
                yScale: viewportFrame.fitScale
            }

            // Z 0: Fallback gradient + background image
            Rectangle {
                anchors.fill: parent
                z: 0
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#0B0F19" }
                    GradientStop { position: 0.55; color: "#131A29" }
                    GradientStop { position: 1.0; color: "#09090B" }
                }
            }

            Image {
                id: previewBg
                anchors.fill: parent
                z: 0
                source: page.layersMatchSelection
                    ? processorBridge.generatedBgUrl
                    : settingsModel.selectedWallpaperUrl
                fillMode: Image.PreserveAspectCrop
                horizontalAlignment: Image.AlignHCenter
                verticalAlignment: Image.AlignVCenter
                asynchronous: true
                cache: false
                smooth: true
                visible: status === Image.Ready
            }

            // Z 1: Shared DepthClock component (exact same positioning logic as sddm/Main.qml)
            SddmShared.DepthClock {
                id: previewClock
                z: 1
                visible: settingsModel.clockVisible
                referenceHeight: virtualScreen.height
                x: Math.max(
                    24,
                    Math.min(
                        Math.round(virtualScreen.width * settingsModel.clockXRatio - width / 2),
                        virtualScreen.width - width - 24
                    )
                )
                y: Math.max(
                    24,
                    Math.min(
                        Math.round(virtualScreen.height * settingsModel.clockYRatio - height / 2),
                        previewDock.y - height - 24
                    )
                )
                fontFamily: settingsModel.fontFamily
                timeFormat: settingsModel.timeFormat
                dateFormat: settingsModel.dateFormat
                clockColor: settingsModel.clockColor
                dateColor: settingsModel.dateColor
            }

            // Z 2: Generated foreground cutout (only when depth enabled & layers match selected wallpaper)
            Image {
                id: previewFg
                anchors.fill: parent
                z: 2
                source: page.layersMatchSelection ? processorBridge.generatedFgUrl : ""
                fillMode: Image.PreserveAspectCrop
                horizontalAlignment: Image.AlignHCenter
                verticalAlignment: Image.AlignVCenter
                asynchronous: true
                cache: false
                smooth: true
                enabled: false
                focus: false
                visible: page.layersMatchSelection && status === Image.Ready && previewBg.status === Image.Ready
            }

            // Z 2.5: Transparent drag overlay for clock positioning (above fg so clock is always draggable)
            Rectangle {
                id: clockDragBox
                z: 2.5
                visible: settingsModel.clockVisible
                x: previewClock.x
                y: previewClock.y
                width: previewClock.width
                height: previewClock.height
                color: clockDragArea.pressed ? Qt.rgba(94 / 255, 106 / 255, 210 / 255, 0.08) : "transparent"
                border.color: clockDragArea.containsMouse || clockDragArea.pressed ? Qt.rgba(1, 1, 1, 0.55) : "transparent"
                border.width: 2
                radius: 14

                // Live coordinate readout while hovering or dragging clock
                Rectangle {
                    visible: clockDragArea.containsMouse || clockDragArea.pressed
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.margins: 10
                    width: coordReadout.implicitWidth + 24
                    height: coordReadout.implicitHeight + 12
                    radius: 8
                    color: "#D909090B"
                    border.color: Qt.rgba(1, 1, 1, 0.18)
                    border.width: 1

                    Label {
                        id: coordReadout
                        anchors.centerIn: parent
                        text: Math.round(settingsModel.clockXRatio * 100) + "%, " + Math.round(settingsModel.clockYRatio * 100) + "%"
                        color: "#F4F4F5"
                        font.family: tokens.monoFont
                        font.pixelSize: 20
                        font.weight: Font.Medium
                    }
                }

                MouseArea {
                    id: clockDragArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor

                    property real grabOffsetX: 0
                    property real grabOffsetY: 0

                    onPressed: function(mouse) {
                        var pt = mapToItem(virtualScreen, mouse.x, mouse.y)
                        grabOffsetX = pt.x - previewClock.x
                        grabOffsetY = pt.y - previewClock.y
                    }

                    onPositionChanged: function(mouse) {
                        if (!pressed)
                            return
                        var pt = mapToItem(virtualScreen, mouse.x, mouse.y)
                        var newX = Math.max(24, Math.min(pt.x - grabOffsetX, virtualScreen.width - previewClock.width - 24))
                        var newY = Math.max(24, Math.min(pt.y - grabOffsetY, previewDock.y - previewClock.height - 24))
                        settingsModel.clockXRatio = (newX + previewClock.width / 2) / virtualScreen.width
                        settingsModel.clockYRatio = (newY + previewClock.height / 2) / virtualScreen.height
                    }
                }
            }

            // Z 3: Shared LoginDockView component with mock data & no-op handlers
            SddmShared.LoginDockView {
                id: previewDock
                z: 3
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: Math.max(24, Math.round(virtualScreen.height * 0.04))

                containerWidth: virtualScreen.width
                fontFamily: settingsModel.fontFamily
                accentColor: settingsModel.accentColor

                userModel: mockUsers
                initialUserIndex: 0
                sessionModel: mockSessions
                initialSessionIndex: 0

                canPowerOff: true
                canReboot: true
                canSuspend: true
                capsLockOn: capsLockToggle.checked
                loginFailed: loginErrorToggle.checked

                onPasswordEdited: {
                    if (loginErrorToggle.checked) {
                        loginErrorToggle.checked = false
                    }
                }
                onLoginRequested: function(username, _password, sessionIndex) {
                    var sessionName = mockSessions.get(sessionIndex) ? mockSessions.get(sessionIndex).name : "Default"
                    page.lastPreviewEvent = "Preview only: simulated login for '" + username + "' (" + sessionName + ") — no SDDM action executed."
                }
                onPowerOffRequested: {
                    page.lastPreviewEvent = "Preview only: Shutdown button clicked (blocked — no system action executed)."
                }
                onRebootRequested: {
                    page.lastPreviewEvent = "Preview only: Reboot button clicked (blocked — no system action executed)."
                }
                onSuspendRequested: {
                    page.lastPreviewEvent = "Preview only: Suspend button clicked (blocked — no system action executed)."
                }
            }
        }
    }
}
