import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: aboutDialog
    required property var tokens

    title: "About DepthLock Control Center"
    modal: true
    anchors.centerIn: Overlay.overlay
    width: 410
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
        implicitHeight: headerRow.implicitHeight + 22
        RowLayout {
            id: headerRow
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: 22
            anchors.rightMargin: 22
            anchors.topMargin: 20
            spacing: 10

            Rectangle {
                width: 28
                height: 28
                radius: tokens.radiusSm
                color: tokens.accentMuted
                border.width: 1
                border.color: tokens.accentBorder

                NavIcon {
                    anchors.centerIn: parent
                    width: 15
                    height: 15
                    name: "brand"
                    color: tokens.accentLabel
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Label {
                    text: "DepthLock Control Center"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.2
                }
                Label {
                    text: "v" + (typeof appVersion !== "undefined" ? appVersion : "0.1.0")
                    color: tokens.textMuted
                    font.family: tokens.monoFont
                    font.pixelSize: 11
                }
            }
        }
    }

    contentItem: ColumnLayout {
        spacing: 14

        Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: tokens.textSecondary
            font.family: tokens.sansFont
            font.pixelSize: 13
            lineHeight: 1.5
            text: "Standalone desktop utility for configuring the DepthLock SDDM login screen independently from your desktop wallpaper."
        }

        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: tokens.divider
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 16
            rowSpacing: 6

            Label {
                text: "Theme source"
                color: tokens.textMuted
                font.family: tokens.monoFont
                font.pixelSize: 11
            }
            Label {
                text: typeof themeDetector !== "undefined" ? themeDetector.source : "unknown"
                color: tokens.textSecondary
                font.family: tokens.monoFont
                font.pixelSize: 11
                Layout.fillWidth: true
            }

            Label {
                text: "Target"
                color: tokens.textMuted
                font.family: tokens.monoFont
                font.pixelSize: 11
            }
            Label {
                text: "SDDM theme.conf.user & /var/cache/depthlock"
                color: tokens.textSecondary
                font.family: tokens.monoFont
                font.pixelSize: 11
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
    }

    footer: Item {
        implicitHeight: footerRow.implicitHeight + 20
        RowLayout {
            id: footerRow
            anchors.right: parent.right
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.leftMargin: 22
            anchors.rightMargin: 22
            anchors.bottomMargin: 18

            Item { Layout.fillWidth: true }

            MinimalButton {
                tokens: aboutDialog.tokens
                text: "Close"
                variant: "secondary"
                size: "sm"
                onClicked: aboutDialog.close()
            }
        }
    }
}
