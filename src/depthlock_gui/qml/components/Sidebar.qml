import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: sidebar
    required property var tokens
    property int currentIndex: 0
    property var navItems: [
        { label: "Wallpaper", iconName: "wallpaper" },
        { label: "Clock", iconName: "clock" },
        { label: "Login Screen", iconName: "login" },
        { label: "Effect", iconName: "depth" },
        { label: "Lock Screen", iconName: "lockscreen" },
        { label: "Preview", iconName: "preview" },
        { label: "Setup", iconName: "setup" },
        { label: "Settings", iconName: "settings" }
    ]
    signal navigate(int index)

    implicitWidth: tokens.sidebarWidth
    color: tokens.sidebarBg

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

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            Layout.bottomMargin: 16
            Layout.leftMargin: 8
            Layout.rightMargin: 8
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
                    text: "DepthLock"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontLg
                    font.weight: Font.DemiBold
                }

                Label {
                    text: "v" + (typeof appVersion !== "undefined" ? appVersion : "0.2.0")
                    color: tokens.textMuted
                    font.family: tokens.monoFont
                    font.pixelSize: tokens.fontXs
                }
            }
        }

        Repeater {
            model: sidebar.navItems

            delegate: Button {
                id: navBtn
                required property var modelData
                required property int index

                readonly property bool selected: sidebar.currentIndex === index

                Layout.fillWidth: true
                implicitHeight: 38
                hoverEnabled: true
                activeFocusOnTab: true
                onClicked: sidebar.navigate(index)

                background: Rectangle {
                    radius: tokens.radiusSm
                    color: navBtn.selected
                        ? tokens.activeNavBg
                        : (navBtn.hovered ? tokens.hoverBg : "transparent")
                    border.width: navBtn.activeFocus ? 2 : (navBtn.selected ? 1 : 0)
                    border.color: navBtn.activeFocus ? tokens.focusRing : tokens.borderHover

                    Rectangle {
                        visible: navBtn.selected
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.leftMargin: 4
                        width: 3
                        height: 18
                        radius: 1.5
                        color: tokens.accent
                    }
                }

                contentItem: RowLayout {
                    spacing: 10

                    NavIcon {
                        width: 15
                        height: 15
                        name: navBtn.modelData.iconName
                        color: navBtn.selected
                            ? tokens.accentLabel
                            : (navBtn.hovered || navBtn.activeFocus ? tokens.textPrimary : tokens.textSecondary)
                    }

                    Label {
                        text: navBtn.modelData.label
                        color: navBtn.selected
                            ? tokens.textPrimary
                            : (navBtn.hovered || navBtn.activeFocus ? tokens.textPrimary : tokens.textSecondary)
                        font.family: tokens.sansFont
                        font.pixelSize: tokens.fontMd
                        font.weight: navBtn.selected ? Font.DemiBold : Font.Medium
                        Layout.fillWidth: true
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }
    }
}
