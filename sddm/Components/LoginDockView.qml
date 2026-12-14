import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: dockView
    width: Math.min(480, Math.max(300, containerWidth - 48))
    implicitHeight: dockColumn.implicitHeight
    height: implicitHeight

    property real containerWidth: parent ? parent.width : 1920
    property string fontFamily: "Sans"
    property color accentColor: "#B7CEF1"
    property real dockOpacity: 0.85
    property int dockRadius: 18
    property bool showUserSelector: true
    property bool showSessionSelector: true
    property bool showPowerButtons: true
    property bool showPasswordToggle: true
    property string dockTintMode: "neutral"
    property color dockBgColor: "#0D0E12"
    property color dockTextColor: "#F4F4F5"
    property color dockMutedTextColor: "#A1A1AA"
    property color dockBorderColor: "#24FFFFFF"
    property color dockFieldBgColor: "#14FFFFFF"
    property color dockAccentColor: "#B7CEF1"

    // Data models (generic list/QAbstractItemModel with a `name` role)
    property var userModel: null
    property int initialUserIndex: 0
    property var sessionModel: null
    property int initialSessionIndex: 0

    // Localized strings
    property string passwordPlaceholder: "Password"
    property string loginButtonText: "Login"
    property string loginFailedText: "Login failed"
    property string capslockWarningText: "Caps Lock is on"
    property string shutdownText: "Shutdown"
    property string rebootText: "Reboot"
    property string suspendText: "Suspend"

    // State flags
    property bool canPowerOff: false
    property bool canReboot: false
    property bool canSuspend: false
    property bool capsLockOn: false
    property bool loginFailed: false
    property bool showPassword: false

    // Pure signals — host decides whether to execute real SDDM actions or mock preview
    signal loginRequested(string username, string password, int sessionIndex)
    signal powerOffRequested()
    signal rebootRequested()
    signal suspendRequested()
    signal passwordEdited()

    function focusPassword() {
        passwordField.forceActiveFocus()
    }

    function selectAllPassword() {
        passwordField.selectAll()
    }

    function clearPassword() {
        passwordField.text = ""
    }

    function submitLogin() {
        var user = userSelect.currentText
        if (!user && userSelect.count > 0) {
            var idx = userSelect.currentIndex >= 0 ? userSelect.currentIndex : 0
            user = userSelect.textAt(idx) || ""
        }
        loginRequested(user, passwordField.text, sessionSelect.currentIndex)
    }

    readonly property bool _neutralTint: dockTintMode === "neutral"
    readonly property color _effectiveAccent: _neutralTint ? accentColor : dockAccentColor
    readonly property color _effectiveBgColor: _neutralTint
        ? Qt.rgba(13 / 255, 14 / 255, 18 / 255, dockView.dockOpacity)
        : Qt.rgba(dockBgColor.r, dockBgColor.g, dockBgColor.b, dockView.dockOpacity)
    readonly property color _effectiveTextColor: _neutralTint ? "#F4F4F5" : dockTextColor
    readonly property color _effectiveMutedTextColor: _neutralTint ? "#A1A1AA" : dockMutedTextColor
    readonly property color _effectiveSecondaryTextColor: _neutralTint ? "#D4D4D8" : dockTextColor
    readonly property color _effectivePlaceholderColor: _neutralTint ? "#71717A" : dockMutedTextColor
    readonly property color _effectiveBorderColor: _neutralTint ? "#24FFFFFF" : dockBorderColor
    readonly property color _effectiveFieldBgColor: _neutralTint ? "#14FFFFFF" : dockFieldBgColor
    readonly property color _effectiveFieldHoverBgColor: _neutralTint
        ? "#1CFFFFFF"
        : Qt.rgba(dockFieldBgColor.r, dockFieldBgColor.g, dockFieldBgColor.b, Math.min(1.0, dockFieldBgColor.a + 0.08))
    readonly property color _effectiveComboBgColor: _neutralTint ? "#12FFFFFF" : dockFieldBgColor
    readonly property color _effectiveComboHoverBgColor: _neutralTint
        ? "#1FFFFFFF"
        : Qt.rgba(dockFieldBgColor.r, dockFieldBgColor.g, dockFieldBgColor.b, Math.min(1.0, dockFieldBgColor.a + 0.10))
    readonly property color _effectivePopupBgColor: _neutralTint
        ? "#F2141518"
        : Qt.rgba(dockBgColor.r, dockBgColor.g, dockBgColor.b, 0.95)
    readonly property color _accentHighlight: Qt.rgba(_effectiveAccent.r, _effectiveAccent.g, _effectiveAccent.b, 0.22)
    readonly property color _loginLabelColor: (0.299 * _effectiveAccent.r + 0.587 * _effectiveAccent.g + 0.114 * _effectiveAccent.b) > 0.58
        ? "#09090B"
        : "#F4F4F5"

    ColumnLayout {
        id: dockColumn
        anchors.fill: parent
        spacing: 10

        // Status / error banner above the dock
        Label {
            id: statusBanner
            Layout.alignment: Qt.AlignHCenter
            visible: dockView.loginFailed || dockView.capsLockOn
            text: dockView.loginFailed
                ? dockView.loginFailedText
                : (dockView.capsLockOn ? dockView.capslockWarningText : "")
            color: dockView.loginFailed ? "#FCA5A5" : "#FCD34D"
            font.family: dockView.fontFamily
            font.pixelSize: 13
            font.weight: Font.Medium
            leftPadding: 12
            rightPadding: 12
            topPadding: 6
            bottomPadding: 6
            background: Rectangle {
                radius: 8
                color: "#E6111114"
                border.color: dockView.loginFailed ? "#59EF4444" : "#59F59E0B"
                border.width: 1
            }
        }

        Rectangle {
            id: dockCard
            Layout.fillWidth: true
            implicitHeight: cardContent.implicitHeight + 28
            radius: dockView.dockRadius
            color: dockView._effectiveBgColor
            border.color: dockView._effectiveBorderColor
            border.width: 1

            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.topMargin: 1
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                height: 1
                color: dockView._neutralTint ? "#16FFFFFF" : dockView._effectiveBorderColor
            }

            ColumnLayout {
                id: cardContent
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    visible: dockView.showUserSelector || dockView.showSessionSelector

                    ComboBox {
                        id: userSelect
                        visible: dockView.showUserSelector
                        Layout.fillWidth: true
                        Layout.preferredHeight: 34
                        model: dockView.userModel
                        currentIndex: dockView.initialUserIndex >= 0 ? dockView.initialUserIndex : 0
                        textRole: "name"
                        hoverEnabled: true
                        font.family: dockView.fontFamily
                        font.pixelSize: 13

                        indicator: Canvas {
                            id: userIndicator
                            x: userSelect.width - width - 10
                            y: userSelect.topPadding + (userSelect.availableHeight - height) / 2
                            width: 12
                            height: 12
                            property color strokeColor: dockView._effectiveMutedTextColor
                            onStrokeColorChanged: requestPaint()
                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.reset()
                                ctx.strokeStyle = String(strokeColor)
                                ctx.lineWidth = 1.4
                                ctx.lineCap = "round"
                                ctx.lineJoin = "round"
                                ctx.beginPath()
                                ctx.moveTo(2.5, 4.5)
                                ctx.lineTo(6, 8)
                                ctx.lineTo(9.5, 4.5)
                                ctx.stroke()
                            }
                        }

                        contentItem: Text {
                            leftPadding: 11
                            rightPadding: 26
                            text: userSelect.displayText
                            font: userSelect.font
                            color: dockView._effectiveTextColor
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }

                        background: Rectangle {
                            radius: 9
                            color: userSelect.hovered || userSelect.activeFocus ? dockView._effectiveComboHoverBgColor : dockView._effectiveComboBgColor
                            border.color: userSelect.activeFocus
                                ? dockView._effectiveAccent
                                : (userSelect.hovered ? dockView._effectiveBorderColor : (dockView._neutralTint ? "#1CFFFFFF" : dockView._effectiveBorderColor))
                            border.width: 1

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                            Behavior on border.color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }

                        delegate: ItemDelegate {
                            width: userSelect.width - 8
                            height: 30
                            contentItem: Text {
                                text: model.name
                                color: highlighted ? dockView._effectiveTextColor : dockView._effectiveSecondaryTextColor
                                font.family: dockView.fontFamily
                                font.pixelSize: 13
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            background: Rectangle {
                                radius: 6
                                color: highlighted ? dockView._accentHighlight : "transparent"
                            }
                        }

                        popup: Popup {
                            y: -height - 6
                            width: userSelect.width
                            implicitHeight: Math.min(200, contentItem.implicitHeight + 8)
                            padding: 4
                            contentItem: ListView {
                                clip: true
                                implicitHeight: contentHeight
                                model: userSelect.popup.visible ? userSelect.delegateModel : null
                                currentIndex: userSelect.highlightedIndex
                                spacing: 2
                            }
                            background: Rectangle {
                                radius: 10
                                color: dockView._effectivePopupBgColor
                                border.color: dockView._neutralTint ? "#28FFFFFF" : dockView._effectiveBorderColor
                                border.width: 1
                            }
                        }

                        KeyNavigation.tab: sessionSelect
                        KeyNavigation.backtab: passwordField
                    }

                    ComboBox {
                        id: sessionSelect
                        visible: dockView.showSessionSelector
                        Layout.fillWidth: true
                        Layout.preferredHeight: 34
                        model: dockView.sessionModel
                        currentIndex: dockView.initialSessionIndex >= 0 ? dockView.initialSessionIndex : 0
                        textRole: "name"
                        hoverEnabled: true
                        font.family: dockView.fontFamily
                        font.pixelSize: 13

                        indicator: Canvas {
                            id: sessionIndicator
                            x: sessionSelect.width - width - 10
                            y: sessionSelect.topPadding + (sessionSelect.availableHeight - height) / 2
                            width: 12
                            height: 12
                            property color strokeColor: dockView._effectiveMutedTextColor
                            onStrokeColorChanged: requestPaint()
                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.reset()
                                ctx.strokeStyle = String(strokeColor)
                                ctx.lineWidth = 1.4
                                ctx.lineCap = "round"
                                ctx.lineJoin = "round"
                                ctx.beginPath()
                                ctx.moveTo(2.5, 4.5)
                                ctx.lineTo(6, 8)
                                ctx.lineTo(9.5, 4.5)
                                ctx.stroke()
                            }
                        }

                        contentItem: Text {
                            leftPadding: 11
                            rightPadding: 26
                            text: sessionSelect.displayText
                            font: sessionSelect.font
                            color: dockView._effectiveSecondaryTextColor
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }

                        background: Rectangle {
                            radius: 9
                            color: sessionSelect.hovered || sessionSelect.activeFocus ? dockView._effectiveComboHoverBgColor : dockView._effectiveComboBgColor
                            border.color: sessionSelect.activeFocus
                                ? dockView._effectiveAccent
                                : (sessionSelect.hovered ? dockView._effectiveBorderColor : (dockView._neutralTint ? "#1CFFFFFF" : dockView._effectiveBorderColor))
                            border.width: 1

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                            Behavior on border.color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }

                        delegate: ItemDelegate {
                            width: sessionSelect.width - 8
                            height: 30
                            contentItem: Text {
                                text: model.name
                                color: highlighted ? dockView._effectiveTextColor : dockView._effectiveSecondaryTextColor
                                font.family: dockView.fontFamily
                                font.pixelSize: 13
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            background: Rectangle {
                                radius: 6
                                color: highlighted ? dockView._accentHighlight : "transparent"
                            }
                        }

                        popup: Popup {
                            y: -height - 6
                            width: sessionSelect.width
                            implicitHeight: Math.min(220, contentItem.implicitHeight + 8)
                            padding: 4
                            contentItem: ListView {
                                clip: true
                                implicitHeight: contentHeight
                                model: sessionSelect.popup.visible ? sessionSelect.delegateModel : null
                                currentIndex: sessionSelect.highlightedIndex
                                spacing: 2
                            }
                            background: Rectangle {
                                radius: 10
                                color: dockView._effectivePopupBgColor
                                border.color: dockView._neutralTint ? "#28FFFFFF" : dockView._effectiveBorderColor
                                border.width: 1
                            }
                        }

                        KeyNavigation.tab: passwordField
                        KeyNavigation.backtab: userSelect
                    }
                }

                // Row 2: Password input + visibility toggle + Login button
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    TextField {
                        id: passwordField
                        Layout.fillWidth: true
                        Layout.preferredHeight: 40
                        focus: true
                        hoverEnabled: true
                        echoMode: dockView.showPassword ? TextInput.Normal : TextInput.Password
                        placeholderText: dockView.passwordPlaceholder
                        placeholderTextColor: dockView._effectivePlaceholderColor
                        color: dockView._effectiveTextColor
                        selectionColor: dockView._effectiveAccent
                        selectedTextColor: dockView._loginLabelColor
                        font.family: dockView.fontFamily
                        font.pixelSize: 14
                        leftPadding: 13
                        rightPadding: dockView.showPasswordToggle ? 44 : 13

                        background: Rectangle {
                            radius: 10
                            color: passwordField.activeFocus ? dockView._effectiveFieldHoverBgColor : dockView._effectiveFieldBgColor
                            border.color: passwordField.activeFocus
                                ? dockView._effectiveAccent
                                : (passwordField.hovered ? dockView._effectiveBorderColor : (dockView._neutralTint ? "#22FFFFFF" : dockView._effectiveBorderColor))
                            border.width: passwordField.activeFocus ? 1.5 : 1

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                            Behavior on border.color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }

                        Keys.onReturnPressed: dockView.submitLogin()
                        Keys.onEnterPressed: dockView.submitLogin()
                        onTextChanged: dockView.passwordEdited()

                        ToolButton {
                            id: togglePasswordBtn
                            visible: dockView.showPasswordToggle
                            anchors.right: parent.right
                            anchors.rightMargin: 4
                            anchors.verticalCenter: parent.verticalCenter
                            width: 36
                            height: 30
                            hoverEnabled: true
                            focusPolicy: Qt.NoFocus
                            onClicked: dockView.showPassword = !dockView.showPassword

                            contentItem: Text {
                                text: dockView.showPassword ? "Hide" : "Show"
                                color: togglePasswordBtn.hovered ? dockView._effectiveTextColor : dockView._effectiveMutedTextColor
                                font.family: dockView.fontFamily
                                font.pixelSize: 11
                                font.weight: Font.Medium
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }

                            background: Rectangle {
                                radius: 7
                                color: togglePasswordBtn.hovered ? dockView._effectiveFieldHoverBgColor : "transparent"

                                Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                            }
                        }

                        KeyNavigation.tab: loginButton
                        KeyNavigation.backtab: sessionSelect
                    }

                    Button {
                        id: loginButton
                        Layout.preferredHeight: 40
                        Layout.preferredWidth: 88
                        text: dockView.loginButtonText
                        hoverEnabled: true
                        onClicked: dockView.submitLogin()
                        Keys.onReturnPressed: dockView.submitLogin()
                        Keys.onEnterPressed: dockView.submitLogin()

                        contentItem: Text {
                            text: loginButton.text
                            font.family: dockView.fontFamily
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            color: dockView._loginLabelColor
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }

                        background: Rectangle {
                            radius: 10
                            color: loginButton.down
                                ? Qt.darker(dockView._effectiveAccent, 1.12)
                                : (loginButton.hovered || loginButton.activeFocus
                                    ? Qt.lighter(dockView._effectiveAccent, 1.07)
                                    : dockView._effectiveAccent)
                            border.width: loginButton.activeFocus ? 1.5 : 1
                            border.color: loginButton.activeFocus ? dockView._effectiveTextColor : dockView._effectiveBorderColor

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }

                        KeyNavigation.tab: shutdownBtn.visible ? shutdownBtn : userSelect
                        KeyNavigation.backtab: passwordField
                    }
                }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 8
                    visible: dockView.showPowerButtons && (dockView.canPowerOff || dockView.canReboot || dockView.canSuspend)

                    Button {
                        id: shutdownBtn
                        visible: dockView.canPowerOff
                        text: dockView.shutdownText
                        hoverEnabled: true
                        onClicked: dockView.powerOffRequested()
                        Keys.onReturnPressed: dockView.powerOffRequested()

                        contentItem: Text {
                            text: shutdownBtn.text
                            color: shutdownBtn.hovered || shutdownBtn.activeFocus ? dockView._effectiveTextColor : dockView._effectiveMutedTextColor
                            font.family: dockView.fontFamily
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }
                        background: Rectangle {
                            radius: 7
                            implicitHeight: 26
                            implicitWidth: 78
                            color: shutdownBtn.hovered || shutdownBtn.activeFocus ? dockView._effectiveFieldHoverBgColor : "transparent"
                            border.width: 1
                            border.color: shutdownBtn.hovered || shutdownBtn.activeFocus ? dockView._effectiveBorderColor : "transparent"

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                            Behavior on border.color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }
                        KeyNavigation.tab: rebootBtn.visible ? rebootBtn : (suspendBtn.visible ? suspendBtn : userSelect)
                        KeyNavigation.backtab: loginButton
                    }

                    Button {
                        id: rebootBtn
                        visible: dockView.canReboot
                        text: dockView.rebootText
                        hoverEnabled: true
                        onClicked: dockView.rebootRequested()
                        Keys.onReturnPressed: dockView.rebootRequested()

                        contentItem: Text {
                            text: rebootBtn.text
                            color: rebootBtn.hovered || rebootBtn.activeFocus ? dockView._effectiveTextColor : dockView._effectiveMutedTextColor
                            font.family: dockView.fontFamily
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }
                        background: Rectangle {
                            radius: 7
                            implicitHeight: 26
                            implicitWidth: 74
                            color: rebootBtn.hovered || rebootBtn.activeFocus ? dockView._effectiveFieldHoverBgColor : "transparent"
                            border.width: 1
                            border.color: rebootBtn.hovered || rebootBtn.activeFocus ? dockView._effectiveBorderColor : "transparent"

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                            Behavior on border.color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }
                        KeyNavigation.tab: suspendBtn.visible ? suspendBtn : userSelect
                        KeyNavigation.backtab: shutdownBtn.visible ? shutdownBtn : loginButton
                    }

                    Button {
                        id: suspendBtn
                        visible: dockView.canSuspend
                        text: dockView.suspendText
                        hoverEnabled: true
                        onClicked: dockView.suspendRequested()
                        Keys.onReturnPressed: dockView.suspendRequested()

                        contentItem: Text {
                            text: suspendBtn.text
                            color: suspendBtn.hovered || suspendBtn.activeFocus ? dockView._effectiveTextColor : dockView._effectiveMutedTextColor
                            font.family: dockView.fontFamily
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }
                        background: Rectangle {
                            radius: 7
                            implicitHeight: 26
                            implicitWidth: 74
                            color: suspendBtn.hovered || suspendBtn.activeFocus ? dockView._effectiveFieldHoverBgColor : "transparent"
                            border.width: 1
                            border.color: suspendBtn.hovered || suspendBtn.activeFocus ? dockView._effectiveBorderColor : "transparent"

                            Behavior on color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                            Behavior on border.color { ColorAnimation { duration: 135; easing.type: Easing.OutCubic } }
                        }
                        KeyNavigation.tab: userSelect
                        KeyNavigation.backtab: rebootBtn.visible ? rebootBtn : (shutdownBtn.visible ? shutdownBtn : loginButton)
                    }
                }
            }
        }
    }
}
