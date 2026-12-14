import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../../../../sddm/Components" as SddmShared

Rectangle {
    id: viewportFrame
    required property var tokens
    property bool interactive: true
    property bool capsLockOn: false
    property bool loginFailed: false
    property bool showMask: typeof processorBridge !== "undefined" ? processorBridge.showMask : false
    property bool draggingClock: false
    property real dragClockX: 0
    property real dragClockY: 0
    signal previewEvent(string message)
    signal loginErrorCleared()

    color: tokens.windowBg
    border.color: tokens.border
    border.width: 1
    radius: tokens.radiusMd
    clip: true

    readonly property bool _perfEnabled: typeof perfMonitor !== "undefined" && perfMonitor.enabled

    function _markSceneUpdate() {
        if (_perfEnabled)
            perfMonitor.recordSceneUpdate()
    }

    readonly property bool liveSliceActive:
        typeof liveSlicer !== "undefined" &&
        liveSlicer.active &&
        settingsModel.depthEnabled &&
        settingsModel.mode === "depth" &&
        settingsModel.selectedWallpaper !== ""

    readonly property bool layersMatchSelection:
        liveSliceActive || (
            settingsModel.depthEnabled &&
            processorBridge.hasGeneratedLayers &&
            settingsModel.selectedWallpaper !== "" &&
            processorBridge.generatedSource === settingsModel.selectedWallpaper &&
            processorBridge.generatedMode === settingsModel.mode &&
            processorBridge.generatedWidth === settingsModel.outputWidth &&
            processorBridge.generatedHeight === settingsModel.outputHeight &&
            (settingsModel.mode !== "depth" || (
                Math.abs(processorBridge.generatedNear - settingsModel.nearThreshold) < 0.0005 &&
                Math.abs(processorBridge.generatedFar - settingsModel.farThreshold) < 0.0005 &&
                Math.abs(processorBridge.generatedFeather - settingsModel.featherRadius) < 0.005
            ))
        )

    readonly property real virtualWidth: settingsModel.outputWidth
    readonly property real virtualHeight: settingsModel.outputHeight
    readonly property real fitScale: Math.min(
        Math.max(0.05, (width - 2) / virtualWidth),
        Math.max(0.05, (height - 2) / virtualHeight)
    )

    ListModel {
        id: mockUsers
        ListElement { name: "user" }
        ListElement { name: "guest" }
    }

    ListModel {
        id: mockSessions
        ListElement { name: "Hyprland" }
        ListElement { name: "Plasma (Wayland)" }
        ListElement { name: "Fallback Shell" }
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

        Rectangle {
            anchors.fill: parent
            z: 0
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#0F172A" }
                GradientStop { position: 0.55; color: "#1E293B" }
                GradientStop { position: 1.0; color: "#090D16" }
            }
        }

        Image {
            id: previewBg
            anchors.fill: parent
            z: 0
            source: viewportFrame.liveSliceActive
                ? liveSlicer.bgUrl
                : (viewportFrame.layersMatchSelection
                    ? processorBridge.generatedBgUrl
                    : settingsModel.selectedWallpaperUrl)
            fillMode: Image.PreserveAspectCrop
            horizontalAlignment: Image.AlignHCenter
            verticalAlignment: Image.AlignVCenter
            asynchronous: !viewportFrame.liveSliceActive
            cache: false
            smooth: true
            visible: status === Image.Ready
            onSourceChanged: viewportFrame._markSceneUpdate()
        }

        SddmShared.DepthClock {
            id: previewClock
            z: 1
            visible: settingsModel.clockVisible
            referenceHeight: virtualScreen.height
            onXChanged: viewportFrame._markSceneUpdate()
            onYChanged: viewportFrame._markSceneUpdate()
            onClockScaleChanged: viewportFrame._markSceneUpdate()
            onClockOpacityChanged: viewportFrame._markSceneUpdate()
            x: viewportFrame.draggingClock
                ? viewportFrame.dragClockX
                : Math.max(
                    24,
                    Math.min(
                        Math.round(virtualScreen.width * settingsModel.clockXRatio - width / 2),
                        virtualScreen.width - width - 24
                    )
                )
            y: viewportFrame.draggingClock
                ? viewportFrame.dragClockY
                : Math.max(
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
            clockScale: settingsModel.clockScale
            clockOpacity: settingsModel.clockOpacity
            clockFontWeight: settingsModel.clockFontWeight
            dateVisible: settingsModel.dateVisible
            clockLayout: settingsModel.clockLayout
            clockAlignment: settingsModel.clockAlignment
            clockLineSpacing: settingsModel.clockLineSpacing
            datePosition: settingsModel.datePosition
            clockUse12Hour: settingsModel.clockUse12Hour
            clockLeadingZero: settingsModel.clockLeadingZero
        }

        Image {
            id: previewFg
            anchors.fill: parent
            z: 2
            source: viewportFrame.liveSliceActive
                ? liveSlicer.fgUrl
                : (viewportFrame.layersMatchSelection ? processorBridge.generatedFgUrl : "")
            fillMode: Image.PreserveAspectCrop
            horizontalAlignment: Image.AlignHCenter
            verticalAlignment: Image.AlignVCenter
            asynchronous: !viewportFrame.liveSliceActive
            cache: false
            smooth: true
            enabled: false
            focus: false
            visible: viewportFrame.layersMatchSelection && status === Image.Ready && previewBg.status === Image.Ready
            onSourceChanged: viewportFrame._markSceneUpdate()
        }

        Image {
            id: previewMask
            anchors.fill: parent
            z: 2.2
            source: viewportFrame.showMask && viewportFrame.layersMatchSelection
                ? (viewportFrame.liveSliceActive ? liveSlicer.maskUrl : processorBridge.generatedMaskUrl)
                : ""
            fillMode: Image.PreserveAspectCrop
            horizontalAlignment: Image.AlignHCenter
            verticalAlignment: Image.AlignVCenter
            asynchronous: !viewportFrame.liveSliceActive
            cache: false
            smooth: true
            enabled: false
            focus: false
            visible: viewportFrame.showMask && viewportFrame.layersMatchSelection && status === Image.Ready
            onSourceChanged: viewportFrame._markSceneUpdate()
        }

        Rectangle {
            id: clockDragBox
            z: 2.5
            visible: viewportFrame.interactive && settingsModel.clockVisible
            x: previewClock.x
            y: previewClock.y
            width: previewClock.width
            height: previewClock.height
            color: clockDragArea.pressed ? Qt.rgba(79 / 255, 70 / 255, 229 / 255, 0.10) : "transparent"
            border.color: clockDragArea.containsMouse || clockDragArea.pressed ? Qt.rgba(1, 1, 1, 0.6) : "transparent"
            border.width: 2
            radius: 14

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
                    text: viewportFrame.draggingClock
                        ? (Math.round(((previewClock.x + previewClock.width / 2) / virtualScreen.width) * 100) + "%, " +
                           Math.round(((previewClock.y + previewClock.height / 2) / virtualScreen.height) * 100) + "%")
                        : (Math.round(settingsModel.clockXRatio * 100) + "%, " + Math.round(settingsModel.clockYRatio * 100) + "%")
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
                    viewportFrame.dragClockX = previewClock.x
                    viewportFrame.dragClockY = previewClock.y
                    viewportFrame.draggingClock = true
                }

                onPositionChanged: function(mouse) {
                    if (!pressed)
                        return
                    if (viewportFrame._perfEnabled)
                        perfMonitor.beginMoveSnapshot()
                    var pt = mapToItem(virtualScreen, mouse.x, mouse.y)
                    var newX = Math.max(24, Math.min(pt.x - grabOffsetX, virtualScreen.width - previewClock.width - 24))
                    var newY = Math.max(24, Math.min(pt.y - grabOffsetY, previewDock.y - previewClock.height - 24))
                    viewportFrame.dragClockX = newX
                    viewportFrame.dragClockY = newY
                    if (viewportFrame._perfEnabled)
                        perfMonitor.finishMove("clock_drag")
                }

                onReleased: function(_mouse) {
                    if (!viewportFrame.draggingClock)
                        return
                    var xRatio = (viewportFrame.dragClockX + previewClock.width / 2) / virtualScreen.width
                    var yRatio = (viewportFrame.dragClockY + previewClock.height / 2) / virtualScreen.height
                    settingsModel.setClockPosition(xRatio, yRatio)
                    viewportFrame.draggingClock = false
                }

                onCanceled: {
                    viewportFrame.draggingClock = false
                }
            }
        }

        SddmShared.LoginDockView {
            id: previewDock
            z: 3
            enabled: viewportFrame.interactive
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: settingsModel.dockBottomMargin

            containerWidth: virtualScreen.width
            fontFamily: settingsModel.fontFamily
            accentColor: settingsModel.accentColor
            dockOpacity: settingsModel.dockOpacity
            dockRadius: settingsModel.dockRadius
            showUserSelector: settingsModel.showUserSelector
            showSessionSelector: settingsModel.showSessionSelector
            showPowerButtons: settingsModel.showPowerButtons
            showPasswordToggle: settingsModel.showPasswordToggle
            dockTintMode: settingsModel.dockTintMode
            dockBgColor: settingsModel.dockBgColor
            dockTextColor: settingsModel.dockTextColor
            dockMutedTextColor: settingsModel.dockMutedTextColor
            dockBorderColor: settingsModel.dockBorderColor
            dockFieldBgColor: settingsModel.dockFieldBgColor
            dockAccentColor: settingsModel.dockAccentColor
            onDockOpacityChanged: viewportFrame._markSceneUpdate()
            onDockRadiusChanged: viewportFrame._markSceneUpdate()
            onYChanged: viewportFrame._markSceneUpdate()

            userModel: mockUsers
            initialUserIndex: 0
            sessionModel: mockSessions
            initialSessionIndex: 0

            canPowerOff: true
            canReboot: true
            canSuspend: true
            capsLockOn: viewportFrame.capsLockOn
            loginFailed: viewportFrame.loginFailed

            onPasswordEdited: viewportFrame.loginErrorCleared()
            onLoginRequested: function(username, _password, sessionIndex) {
                var sessionName = mockSessions.get(sessionIndex) ? mockSessions.get(sessionIndex).name : "Default"
                viewportFrame.previewEvent("Preview only: simulated login for '" + username + "' (" + sessionName + ").")
            }
            onPowerOffRequested: viewportFrame.previewEvent("Preview only: Shutdown clicked (no system action executed).")
            onRebootRequested: viewportFrame.previewEvent("Preview only: Reboot clicked (no system action executed).")
            onSuspendRequested: viewportFrame.previewEvent("Preview only: Suspend clicked (no system action executed).")
        }
    }
}
