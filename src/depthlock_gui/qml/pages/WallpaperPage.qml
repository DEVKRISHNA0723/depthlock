import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

import "../components"

Item {
    id: page
    required property var tokens

    FolderDialog {
        id: folderDialog
        title: "Add Wallpaper Folder"
        onAccepted: galleryModel.addFolder(selectedFolder.toString())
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

    ColumnLayout {
        id: centerColumn
        width: Math.min(parent.width, tokens.maxColumnWidth)
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: tokens.spaceMd

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: tokens.spaceSm

        RowLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: tokens.spaceSm

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 2

                RowLayout {
                    spacing: tokens.spaceSm
                    Label {
                        text: "Wallpaper"
                        color: tokens.textPrimary
                        font.family: tokens.sansFont
                        font.pixelSize: tokens.fontTitle
                        font.weight: Font.DemiBold
                    }
                    Rectangle {
                        implicitWidth: countLabel.implicitWidth + 16
                        implicitHeight: 24
                        radius: tokens.radiusSm
                        color: tokens.surfaceElevatedBg
                        border.width: 1
                        border.color: tokens.border

                        Label {
                            id: countLabel
                            anchors.centerIn: parent
                            text: galleryModel.count + (galleryModel.count === 1 ? " image" : " images")
                            color: tokens.textSecondary
                            font.family: tokens.monoFont
                            font.pixelSize: tokens.fontXs
                        }
                    }
                }

                Label {
                    text: "Pick the wallpaper shown on your SDDM login screen."
                    color: tokens.textSecondary
                    font.family: tokens.sansFont
                    font.pixelSize: tokens.fontSm
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }

            RowLayout {
                spacing: tokens.spaceXs

                MinimalButton {
                    tokens: page.tokens
                    text: "Add Folder…"
                    variant: "secondary"
                    size: "sm"
                    tooltipText: "Include another folder of images in the gallery"
                    onClicked: folderDialog.open()
                }

                MinimalButton {
                    tokens: page.tokens
                    text: "Add Image…"
                    variant: "secondary"
                    size: "sm"
                    tooltipText: "Pick a single image file without adding its whole folder"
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

        RowLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: tokens.spaceSm

            MinimalTextField {
                id: searchInput
                tokens: page.tokens
                Layout.fillWidth: true
                Layout.minimumWidth: 140
                placeholderText: "Search wallpapers…"
                text: galleryModel.searchQuery
                onTextEdited: galleryModel.searchQuery = text
            }

            MinimalComboBox {
                tokens: page.tokens
                Layout.preferredWidth: 140
                model: ["Name (A–Z)", "Newest first"]
                currentIndex: (typeof uiPrefs !== "undefined" ? uiPrefs.gallerySort : galleryModel.sortBy) === "date" ? 1 : 0
                onActivated: {
                    var nextSort = currentIndex === 1 ? "date" : "name"
                    if (typeof uiPrefs !== "undefined")
                        uiPrefs.gallerySort = nextSort
                    else
                        galleryModel.sortBy = nextSort
                }
            }

            MinimalCheckBox {
                tokens: page.tokens
                text: "Subfolders"
                checked: typeof uiPrefs !== "undefined" ? uiPrefs.galleryRecursive : galleryModel.recursive
                onToggled: {
                    if (typeof uiPrefs !== "undefined")
                        uiPrefs.galleryRecursive = checked
                    else
                        galleryModel.recursive = checked
                }
            }
        }

        Flow {
            Layout.fillWidth: true
            spacing: tokens.spaceXs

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

                    RowLayout {
                        id: chipRow
                        anchors.centerIn: parent
                        spacing: tokens.spaceXs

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
                            font.pixelSize: tokens.fontXs
                        }

                        Button {
                            visible: galleryModel.folders.length > 1
                            implicitWidth: 18
                            implicitHeight: 18
                            activeFocusOnTab: true
                            hoverEnabled: true
                            background: Item {}
                            contentItem: NavIcon {
                                anchors.centerIn: parent
                                width: 11
                                height: 11
                                name: "close"
                                color: parent.hovered || parent.activeFocus ? tokens.textPrimary : tokens.textMuted
                            }
                            MouseArea {
                                id: chipCloseMouse
                                anchors.fill: parent
                                acceptedButtons: Qt.NoButton
                                hoverEnabled: true
                            }
                            onClicked: galleryModel.removeFolder(modelData)
                        }
                    }
                }
            }

            Repeater {
                model: galleryModel.extraFiles

                delegate: Rectangle {
                    required property string modelData
                    implicitWidth: extraRow.implicitWidth + 18
                    implicitHeight: 28
                    radius: tokens.radiusSm
                    color: tokens.surfaceBg
                    border.color: tokens.border
                    border.width: 1

                    RowLayout {
                        id: extraRow
                        anchors.centerIn: parent
                        spacing: tokens.spaceXs

                        Label {
                            text: modelData.split("/").pop()
                            color: tokens.textSecondary
                            font.family: tokens.monoFont
                            font.pixelSize: tokens.fontXs
                        }

                        Button {
                            implicitWidth: 18
                            implicitHeight: 18
                            activeFocusOnTab: true
                            hoverEnabled: true
                            background: Item {}
                            contentItem: NavIcon {
                                anchors.centerIn: parent
                                width: 11
                                height: 11
                                name: "close"
                                color: parent.hovered || parent.activeFocus ? tokens.textPrimary : tokens.textMuted
                            }
                            onClicked: galleryModel.removeImageFile(modelData)
                        }
                    }
                }
            }
        }
    }

        SectionCard {
            tokens: page.tokens
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0

            GridView {
                id: grid
                anchors.fill: parent
                anchors.margins: 12
                rightMargin: 12
                clip: true

                readonly property int gridAreaWidth: Math.max(200, width - rightMargin)
                readonly property int cols: Math.max(2, Math.floor((gridAreaWidth + 12) / 210))
                cellWidth: Math.floor(gridAreaWidth / cols)
                cellHeight: 172

            model: galleryModel

            ScrollBar.vertical: MinimalScrollBar {
                tokens: page.tokens
            }

            delegate: Item {
                id: cardDelegate
                width: grid.cellWidth
                height: grid.cellHeight

                readonly property bool selected: settingsModel.selectedWallpaper === model.filePath

                Button {
                    id: cardBtn
                    anchors.fill: parent
                    anchors.margins: 6
                    activeFocusOnTab: true
                    hoverEnabled: true
                    onClicked: settingsModel.selectedWallpaper = model.filePath

                    background: Rectangle {
                        radius: tokens.radiusMd
                        color: cardDelegate.selected
                            ? tokens.surfaceElevatedBg
                            : (cardBtn.hovered ? tokens.hoverBg : tokens.surfaceAltBg)
                        border.color: {
                            if (cardBtn.activeFocus) return tokens.focusRing
                            if (cardDelegate.selected) return tokens.accent
                            if (cardBtn.hovered) return tokens.borderHover
                            return tokens.border
                        }
                        border.width: cardBtn.activeFocus || cardDelegate.selected ? 2 : 1
                    }

                    contentItem: ColumnLayout {
                        spacing: 8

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
                                cache: true
                                smooth: true
                                visible: status === Image.Ready
                            }

                            Rectangle {
                                visible: cardDelegate.selected
                                anchors.top: parent.top
                                anchors.right: parent.right
                                anchors.margins: 6
                                implicitWidth: selectedRow.implicitWidth + 12
                                implicitHeight: 22
                                radius: 11
                                color: tokens.accent

                                RowLayout {
                                    id: selectedRow
                                    anchors.centerIn: parent
                                    spacing: 4
                                    NavIcon {
                                        width: 11
                                        height: 11
                                        name: "check"
                                        color: tokens.accentText
                                        strokeWidth: 2.0
                                    }
                                    Label {
                                        text: "Selected"
                                        color: tokens.accentText
                                        font.family: tokens.sansFont
                                        font.pixelSize: tokens.fontXs
                                        font.weight: Font.DemiBold
                                    }
                                }
                            }

                            Label {
                                anchors.centerIn: parent
                                visible: thumb.status === Image.Loading
                                text: "Loading…"
                                color: tokens.textMuted
                                font.family: tokens.monoFont
                                font.pixelSize: tokens.fontXs
                            }

                            Label {
                                anchors.centerIn: parent
                                visible: thumb.status === Image.Error
                                text: "Invalid image"
                                color: tokens.dangerText
                                font.family: tokens.monoFont
                                font.pixelSize: tokens.fontXs
                            }
                        }

                        Label {
                            text: model.name
                            color: cardDelegate.selected || cardBtn.hovered ? tokens.textPrimary : tokens.textSecondary
                            font.family: tokens.sansFont
                            font.pixelSize: tokens.fontMd
                            font.weight: cardDelegate.selected ? Font.DemiBold : Font.Normal
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }
                }
            }
        }

        ColumnLayout {
            anchors.centerIn: parent
            width: Math.min(parent.width - 48, 360)
            visible: galleryModel.count === 0 && !galleryModel.scanning
            spacing: tokens.spaceSm

            NavIcon {
                Layout.alignment: Qt.AlignHCenter
                width: 28
                height: 28
                name: "wallpaper"
                color: tokens.textMuted
            }

            Label {
                Layout.alignment: Qt.AlignHCenter
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: galleryModel.searchQuery.trim() !== ""
                    ? "No wallpapers match \"" + galleryModel.searchQuery.trim() + "\"."
                    : "No supported images found. Add a folder or pick an image file."
                color: tokens.textSecondary
                font.family: tokens.sansFont
                font.pixelSize: tokens.fontMd
            }

            MinimalButton {
                Layout.alignment: Qt.AlignHCenter
                visible: galleryModel.searchQuery.trim() !== ""
                tokens: page.tokens
                text: "Clear search"
                variant: "secondary"
                size: "sm"
                onClicked: {
                    searchInput.text = ""
                    galleryModel.searchQuery = ""
                }
            }
        }
    }
    }
}
