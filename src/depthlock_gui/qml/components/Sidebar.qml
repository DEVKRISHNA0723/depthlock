import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: sidebar
    required property var tokens
    property int currentIndex: 0
    signal navigate(int index)
    signal openAbout()

    readonly property var navItems: [
        { label: "Wallpaper", iconName: "wallpaper" },
        { label: "Appearance", iconName: "appearance" },
        { label: "Depth", iconName: "depth" },
        { label: "Preview", iconName: "preview" }
    ]

    implicitWidth: 204
    color: tokens.sidebarBg

    // Right 1px hairline border
    Rectangle {
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 1
        color: tokens.divider
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 4

        // Brand header
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            Layout.bottomMargin: 18
            Layout.leftMargin: 8
            Layout.rightMargin: 8
            spacing: 10

            Rectangle {
                width: 26
                height: 26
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
                    text: "DepthLock"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.25
                }

                Label {
                    text: "SDDM CONTROL"
                    color: tokens.textMuted
                    font.family: tokens.monoFont
                    font.pixelSize: 10
                    font.letterSpacing: 0.8
                }
            }
        }

        // Section eyebrow
        Label {
            text: "WORKSPACE"
            color: tokens.textMuted
            font.family: tokens.monoFont
            font.pixelSize: 10
            font.letterSpacing: 1.0
            Layout.leftMargin: 10
            Layout.bottomMargin: 4
        }

        // Navigation items
        Repeater {
            model: sidebar.navItems

            delegate: Rectangle {
                id: navBtn
                required property var modelData
                required property int index

                readonly property bool selected: sidebar.currentIndex === index

                Layout.fillWidth: true
                height: 36
                radius: tokens.radiusSm
                color: selected
                    ? tokens.activeNavBg
                    : (navMouse.containsMouse ? tokens.hoverBg : "transparent")
                border.width: selected ? 1 : 0
                border.color: tokens.borderHover

                Behavior on color {
                    ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                }

                // Subtle top inner highlight on active item
                Rectangle {
                    visible: navBtn.selected
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.topMargin: 1
                    anchors.leftMargin: 2
                    anchors.rightMargin: 2
                    height: 1
                    color: tokens.innerHighlight
                }

                // Left active indicator pill
                Rectangle {
                    visible: navBtn.selected
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 4
                    width: 3
                    height: 16
                    radius: 1.5
                    color: tokens.accent
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 10
                    spacing: 10

                    NavIcon {
                        width: 15
                        height: 15
                        name: modelData.iconName
                        color: navBtn.selected
                            ? tokens.accentLabel
                            : (navMouse.containsMouse ? tokens.textPrimary : tokens.textSecondary)
                    }

                    Label {
                        text: modelData.label
                        color: navBtn.selected
                            ? tokens.textPrimary
                            : (navMouse.containsMouse ? tokens.textPrimary : tokens.textSecondary)
                        font.family: tokens.sansFont
                        font.pixelSize: 13
                        font.weight: navBtn.selected ? Font.DemiBold : Font.Medium
                        Layout.fillWidth: true

                        Behavior on color {
                            ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                        }
                    }
                }

                MouseArea {
                    id: navMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sidebar.navigate(index)
                }
            }
        }

        Item { Layout.fillHeight: true }

        // Hairline footer divider
        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: tokens.divider
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 6
            Layout.leftMargin: 6
            Layout.rightMargin: 2
            spacing: 8

            Rectangle {
                width: 6
                height: 6
                radius: 3
                color: tokens.dark ? tokens.accentLabel : tokens.textMuted
            }

            Label {
                text: tokens.dark ? "Dark" : "Light"
                color: tokens.textMuted
                font.family: tokens.monoFont
                font.pixelSize: 11
                Layout.fillWidth: true
            }

            MinimalButton {
                tokens: sidebar.tokens
                text: "About"
                variant: "ghost"
                size: "sm"
                onClicked: sidebar.openAbout()
            }
        }
    }
}
