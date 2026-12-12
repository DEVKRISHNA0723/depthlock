import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

import "../components"

ColumnLayout {
    id: page
    required property var tokens
    spacing: 16

    FolderDialog {
        id: folderDialog
        title: "Add Wallpaper Folder"
        onAccepted: {
            galleryModel.addFolder(selectedFolder.toString())
        }
    }

    FileDialog {
        id: fileDialog
        title: "Select Wallpaper Image"
        nameFilters: ["Image files (*.jpg *.jpeg *.png *.webp *.bmp)"]
        onAccepted: {
            var added = galleryModel.addImageFile(selectedFile.toString())
            if (added !== "") {
                settingsModel.selectedWallpaper = added
            }
        }
    }

    // Page header
    RowLayout {
        Layout.fillWidth: true
        spacing: 16

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            RowLayout {
                spacing: 10
                Label {
                    text: "SDDM Wallpaper"
                    color: tokens.textPrimary
                    font.family: tokens.sansFont
                    font.pixelSize: 20
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.3
                }
                Rectangle {
                    implicitWidth: countLabel.implicitWidth + 14
                    implicitHeight: 22
                    radius: 4
                    color: tokens.surfaceElevatedBg
                    border.width: 1
                    border.color: tokens.border

                    Label {
                        id: countLabel
                        anchors.centerIn: parent
                        text: galleryModel.count + (galleryModel.count === 1 ? " image" : " images")
                        color: tokens.textMuted
                        font.family: tokens.monoFont
                        font.pixelSize: 11
                    }
                }
            }

            Label {
                text: "Selected for SDDM only. Desktop Caelestia wallpaper remains independent."
                color: tokens.textSecondary
                font.family: tokens.sansFont
                font.pixelSize: 12
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }

        RowLayout {
            spacing: 8

            MinimalButton {
                tokens: page.tokens
                text: "Add Folder…"
                variant: "secondary"
                size: "sm"
                onClicked: folderDialog.open()
            }

            MinimalButton {
                tokens: page.tokens
                text: "Select File…"
                variant: "secondary"
                size: "sm"
                onClicked: fileDialog.open()
            }

            MinimalButton {
                tokens: page.tokens
                text: galleryModel.scanning ? "Scanning…" : "Refresh"
                variant: "secondary"
                size: "sm"
                enabled: !galleryModel.scanning
                onClicked: galleryModel.rescan()
            }
        }
    }

    // Active folder chips
    Flow {
        Layout.fillWidth: true
        spacing: 8

        Repeater {
            model: galleryModel.folders

            delegate: Rectangle {
                id: folderChip
                required property string modelData
                implicitWidth: chipRow.implicitWidth + 18
                implicitHeight: 28
                radius: tokens.radiusSm
                color: tokens.surfaceBg
                border.color: chipCloseMouse.containsMouse ? tokens.borderHover : tokens.border
                border.width: 1

                Behavior on border.color {
                    ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                }

                RowLayout {
                    id: chipRow
                    anchors.centerIn: parent
                    spacing: 8

                    NavIcon {
                        width: 13
                        height: 13
                        name: "folder"
                        color: tokens.textMuted
                    }

                    Label {
                        text: modelData
                        color: tokens.textSecondary
                        font.family: tokens.monoFont
                        font.pixelSize: 11
                    }

                    Item {
                        visible: galleryModel.folders.length > 1
                        width: 14
                        height: 14

                        NavIcon {
                            anchors.centerIn: parent
                            width: 11
                            height: 11
                            name: "close"
                            color: chipCloseMouse.containsMouse ? tokens.textPrimary : tokens.textMuted
                        }

                        MouseArea {
                            id: chipCloseMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: galleryModel.removeFolder(modelData)
                        }
                    }
                }
            }
        }
    }

    // Virtualized GridView with asynchronous 320x180 thumbnails
    SectionCard {
        tokens: page.tokens
        Layout.fillWidth: true
        Layout.fillHeight: true

        GridView {
            id: grid
            anchors.fill: parent
            anchors.margins: 12
            clip: true

            readonly property int cols: Math.max(2, Math.floor((width + 12) / 220))
            cellWidth: Math.floor(width / cols)
            cellHeight: 164

            model: galleryModel

            ScrollBar.vertical: MinimalScrollBar {
                tokens: page.tokens
            }

            delegate: Item {
                width: grid.cellWidth
                height: grid.cellHeight

                readonly property bool selected: settingsModel.selectedWallpaper === model.filePath
                readonly property bool hovered: cardMouse.containsMouse

                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 6
                    radius: tokens.radiusMd
                    color: selected
                        ? tokens.surfaceElevatedBg
                        : (hovered ? tokens.hoverBg : tokens.surfaceAltBg)
                    border.color: selected
                        ? tokens.accent
                        : (hovered ? tokens.borderHover : tokens.border)
                    border.width: selected ? 1.5 : 1

                    Behavior on color {
                        ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                    }
                    Behavior on border.color {
                        ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                    }

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 7
                        spacing: 7

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: tokens.radiusSm - 1
                            color: tokens.windowBg
                            border.width: 1
                            border.color: tokens.divider
                            clip: true

                            Image {
                                id: thumb
                                anchors.fill: parent
                                source: model.fileUrl
                                sourceSize: Qt.size(320, 180)
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                                cache: false
                                smooth: true
                                visible: status === Image.Ready
                            }

                            // Subtle active checkmark badge on selected wallpaper
                            Rectangle {
                                visible: selected
                                anchors.top: parent.top
                                anchors.right: parent.right
                                anchors.margins: 6
                                width: 20
                                height: 20
                                radius: 10
                                color: tokens.accent
                                border.width: 1
                                border.color: Qt.rgba(1, 1, 1, 0.25)

                                NavIcon {
                                    anchors.centerIn: parent
                                    width: 12
                                    height: 12
                                    name: "check"
                                    color: tokens.accentText
                                    strokeWidth: 1.9
                                }
                            }

                            Label {
                                anchors.centerIn: parent
                                visible: thumb.status === Image.Loading
                                text: "Loading…"
                                color: tokens.textMuted
                                font.family: tokens.monoFont
                                font.pixelSize: 11
                            }

                            Label {
                                anchors.centerIn: parent
                                visible: thumb.status === Image.Error
                                text: "Invalid image"
                                color: tokens.dangerText
                                font.family: tokens.monoFont
                                font.pixelSize: 11
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.leftMargin: 2
                            Layout.rightMargin: 2
                            spacing: 6

                            Label {
                                text: model.name
                                color: selected || hovered ? tokens.textPrimary : tokens.textSecondary
                                font.family: tokens.sansFont
                                font.pixelSize: 12
                                font.weight: selected ? Font.DemiBold : Font.Normal
                                elide: Text.ElideRight
                                Layout.fillWidth: true

                                Behavior on color {
                                    ColorAnimation { duration: tokens.animFast; easing.type: Easing.OutCubic }
                                }
                            }

                            Rectangle {
                                visible: selected
                                width: 6
                                height: 6
                                radius: 3
                                color: tokens.accent
                            }
                        }
                    }

                    MouseArea {
                        id: cardMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: settingsModel.selectedWallpaper = model.filePath
                    }
                }
            }
        }

        ColumnLayout {
            anchors.centerIn: parent
            visible: galleryModel.count === 0 && !galleryModel.scanning
            spacing: 8

            NavIcon {
                Layout.alignment: Qt.AlignHCenter
                width: 24
                height: 24
                name: "wallpaper"
                color: tokens.textMuted
            }

            Label {
                Layout.alignment: Qt.AlignHCenter
                text: "No supported images found. Add a folder or select a file."
                color: tokens.textMuted
                font.family: tokens.sansFont
                font.pixelSize: 13
            }
        }
    }
}
