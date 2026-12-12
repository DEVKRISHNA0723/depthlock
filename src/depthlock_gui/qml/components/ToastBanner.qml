import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: toast
    required property var tokens
    property string message: ""
    property string kind: "info"
    property bool showing: false

    visible: showing && message !== ""
    implicitWidth: Math.min(460, row.implicitWidth + 28)
    implicitHeight: row.implicitHeight + 18
    radius: tokens.radiusMd
    color: {
        if (kind === "error") return tokens.dangerBg
        if (kind === "success") return tokens.successBg
        return tokens.surfaceElevatedBg
    }
    border.width: 1
    border.color: {
        if (kind === "error") return tokens.dangerBorder
        if (kind === "success") return tokens.successBorder
        return tokens.borderHover
    }

    function show(text, toastKind) {
        message = text
        kind = toastKind || "info"
        showing = true
        hideTimer.restart()
    }

    Timer {
        id: hideTimer
        interval: 3500
        onTriggered: toast.showing = false
    }

    RowLayout {
        id: row
        anchors.centerIn: parent
        width: Math.min(432, implicitWidth)
        spacing: tokens.spaceSm

        Label {
            text: toast.message
            color: {
                if (toast.kind === "error") return tokens.dangerText
                if (toast.kind === "success") return tokens.successText
                return tokens.textPrimary
            }
            font.family: tokens.sansFont
            font.pixelSize: tokens.fontSm
            font.weight: Font.Medium
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        MinimalButton {
            tokens: toast.tokens
            text: "Dismiss"
            variant: "ghost"
            size: "sm"
            onClicked: {
                hideTimer.stop()
                toast.showing = false
            }
        }
    }
}
