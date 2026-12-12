import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: picker
    required property var tokens
    property string value: "#FFFFFF"
    property string errorText: ""
    signal colorEdited(string newValue)

    spacing: tokens.spaceXs

    function _parseHexColor(hex) {
        var s = String(hex || "").trim()
        if (!/^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/.test(s))
            return null
        if (s.length === 7) {
            return {
                a: 255,
                r: parseInt(s.slice(1, 3), 16),
                g: parseInt(s.slice(3, 5), 16),
                b: parseInt(s.slice(5, 7), 16)
            }
        }
        return {
            a: parseInt(s.slice(1, 3), 16),
            r: parseInt(s.slice(3, 5), 16),
            g: parseInt(s.slice(5, 7), 16),
            b: parseInt(s.slice(7, 9), 16)
        }
    }

    function _toHex2(n) {
        var clamped = Math.max(0, Math.min(255, Math.round(n)))
        var h = clamped.toString(16).toUpperCase()
        return h.length < 2 ? "0" + h : h
    }

    function _formatHex(a, r, g, b) {
        if (Math.round(a) >= 255)
            return "#" + _toHex2(r) + _toHex2(g) + _toHex2(b)
        return "#" + _toHex2(a) + _toHex2(r) + _toHex2(g) + _toHex2(b)
    }

    readonly property var _parsed: _parseHexColor(value)
    readonly property color _previewColor: _parsed
        ? Qt.rgba(_parsed.r / 255, _parsed.g / 255, _parsed.b / 255, _parsed.a / 255)
        : "transparent"

    MinimalTextField {
        id: hexInput
        tokens: picker.tokens
        mono: true
        invalid: picker.errorText !== ""
        Layout.fillWidth: true
        text: picker.value
        placeholderText: "#FFFFFF or #E6FFFFFF"
        onTextEdited: picker.colorEdited(text)
    }

    Button {
        id: swatchBtn
        Layout.preferredWidth: 36
        Layout.preferredHeight: 34
        activeFocusOnTab: true
        hoverEnabled: true
        onClicked: {
            var c = picker._parseHexColor(picker.value) || { a: 255, r: 255, g: 255, b: 255 }
            redSlider.value = c.r
            greenSlider.value = c.g
            blueSlider.value = c.b
            alphaSlider.value = c.a
            swatchPopup.open()
        }

        ToolTip.visible: hovered || activeFocus
        ToolTip.delay: 400
        ToolTip.text: "Open color swatch picker"

        background: Rectangle {
            radius: picker.tokens.radiusSm
            color: picker._previewColor
            border.width: swatchBtn.activeFocus ? 2 : 1
            border.color: swatchBtn.activeFocus
                ? picker.tokens.focusRing
                : (swatchBtn.hovered ? picker.tokens.borderHover : picker.tokens.border)
        }

        contentItem: Item {}
    }

    Popup {
        id: swatchPopup
        y: swatchBtn.height + 6
        x: Math.max(-240, picker.width - width)
        width: 276
        padding: picker.tokens.spaceMd
        modal: true
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

        readonly property var presets: [
            "#FFFFFF", "#E6FFFFFF", "#F4F4F5", "#B7CEF1",
            "#818CF8", "#60A5FA", "#34D399", "#FBBF24",
            "#F87171", "#F472B6", "#0F172A", "#D90D0E12"
        ]

        background: Rectangle {
            radius: picker.tokens.radiusMd
            color: picker.tokens.surfaceElevatedBg
            border.color: picker.tokens.borderHover
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: picker.tokens.spaceSm

            Label {
                text: "Pick color"
                color: picker.tokens.textPrimary
                font.family: picker.tokens.sansFont
                font.pixelSize: picker.tokens.fontMd
                font.weight: Font.DemiBold
            }

            GridLayout {
                Layout.fillWidth: true
                columns: 6
                columnSpacing: 6
                rowSpacing: 6

                Repeater {
                    model: swatchPopup.presets
                    delegate: Rectangle {
                        required property string modelData
                        width: 34
                        height: 26
                        radius: 4
                        color: modelData
                        border.width: picker.value.toUpperCase() === modelData ? 2 : 1
                        border.color: picker.value.toUpperCase() === modelData
                            ? picker.tokens.focusRing
                            : picker.tokens.borderHover

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                var c = picker._parseHexColor(modelData)
                                if (c) {
                                    redSlider.value = c.r
                                    greenSlider.value = c.g
                                    blueSlider.value = c.b
                                    alphaSlider.value = c.a
                                }
                                picker.colorEdited(modelData)
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4

                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "R"; color: picker.tokens.textMuted; font.family: picker.tokens.monoFont; font.pixelSize: picker.tokens.fontXs; Layout.preferredWidth: 18 }
                    MinimalSlider {
                        id: redSlider
                        tokens: picker.tokens
                        from: 0; to: 255; stepSize: 1
                        Layout.fillWidth: true
                        onMoved: picker.colorEdited(picker._formatHex(alphaSlider.value, value, greenSlider.value, blueSlider.value))
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "G"; color: picker.tokens.textMuted; font.family: picker.tokens.monoFont; font.pixelSize: picker.tokens.fontXs; Layout.preferredWidth: 18 }
                    MinimalSlider {
                        id: greenSlider
                        tokens: picker.tokens
                        from: 0; to: 255; stepSize: 1
                        Layout.fillWidth: true
                        onMoved: picker.colorEdited(picker._formatHex(alphaSlider.value, redSlider.value, value, blueSlider.value))
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "B"; color: picker.tokens.textMuted; font.family: picker.tokens.monoFont; font.pixelSize: picker.tokens.fontXs; Layout.preferredWidth: 18 }
                    MinimalSlider {
                        id: blueSlider
                        tokens: picker.tokens
                        from: 0; to: 255; stepSize: 1
                        Layout.fillWidth: true
                        onMoved: picker.colorEdited(picker._formatHex(alphaSlider.value, redSlider.value, greenSlider.value, value))
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: "A"; color: picker.tokens.textMuted; font.family: picker.tokens.monoFont; font.pixelSize: picker.tokens.fontXs; Layout.preferredWidth: 18 }
                    MinimalSlider {
                        id: alphaSlider
                        tokens: picker.tokens
                        from: 0; to: 255; stepSize: 1
                        Layout.fillWidth: true
                        onMoved: picker.colorEdited(picker._formatHex(value, redSlider.value, greenSlider.value, blueSlider.value))
                    }
                }
            }
        }
    }
}
