import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property var tokens
    property string currentFont: "Google Sans"
    property string errorText: ""
    signal fontSelected(string family)

    implicitHeight: 34
    implicitWidth: 260

    readonly property var allFonts: Qt.fontFamilies()
    property string filterText: ""

    function filteredFonts() {
        var q = filterText.trim().toLowerCase()
        if (q === "")
            return allFonts
        var out = []
        for (var i = 0; i < allFonts.length; i++) {
            if (allFonts[i].toLowerCase().indexOf(q) !== -1)
                out.push(allFonts[i])
        }
        return out
    }

    RowLayout {
        anchors.fill: parent
        spacing: tokens.spaceXs

        MinimalTextField {
            id: fontInput
            tokens: root.tokens
            invalid: root.errorText !== ""
            Layout.fillWidth: true
            text: root.currentFont
            placeholderText: "Type or pick a font family"
            onTextEdited: root.fontSelected(text)
        }

        MinimalButton {
            id: browseBtn
            tokens: root.tokens
            text: "Choose"
            variant: "secondary"
            size: "sm"
            onClicked: {
                root.filterText = ""
                searchField.text = ""
                fontPopup.open()
                searchField.forceActiveFocus()
            }
        }
    }

    Popup {
        id: fontPopup
        y: root.height + 6
        width: Math.max(300, root.width)
        height: 290
        padding: tokens.spaceSm
        modal: true
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

        background: Rectangle {
            radius: tokens.radiusMd
            color: tokens.surfaceElevatedBg
            border.color: tokens.borderHover
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: tokens.spaceXs

            MinimalTextField {
                id: searchField
                tokens: root.tokens
                Layout.fillWidth: true
                placeholderText: "Search installed fonts…"
                onTextEdited: root.filterText = text
            }

            ListView {
                id: fontList
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 2
                model: root.filteredFonts()

                ScrollBar.vertical: MinimalScrollBar { tokens: root.tokens }

                delegate: ItemDelegate {
                    required property string modelData
                    width: fontList.width - 8
                    height: 32
                    highlighted: modelData === root.currentFont

                    contentItem: Text {
                        text: modelData
                        color: highlighted ? root.tokens.textPrimary : root.tokens.textSecondary
                        font.family: modelData
                        font.pixelSize: root.tokens.fontMd
                        elide: Text.ElideRight
                        verticalAlignment: Text.AlignVCenter
                    }

                    background: Rectangle {
                        radius: 4
                        color: highlighted ? root.tokens.accentMuted : (hovered ? root.tokens.hoverBg : "transparent")
                    }

                    onClicked: {
                        root.fontSelected(modelData)
                        fontPopup.close()
                    }
                }
            }
        }
    }
}
