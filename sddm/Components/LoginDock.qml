import QtQuick 2.15

Item {
    id: dockRoot
    width: view.width
    implicitHeight: view.implicitHeight
    height: view.height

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
    property real containerWidth: typeof root !== "undefined" && root && root.width ? root.width : 1920
    property bool loginFailed: false
    readonly property var sddmUserModel: typeof userModel !== "undefined" ? userModel : null
    readonly property var sddmSessionModel: typeof sessionModel !== "undefined" ? sessionModel : null

    function focusPassword() {
        view.focusPassword()
    }

    Connections {
        target: sddm
        function onLoginSucceeded() {
            dockRoot.loginFailed = false
        }
        function onLoginFailed() {
            dockRoot.loginFailed = true
            view.selectAllPassword()
            view.focusPassword()
            errorResetTimer.restart()
        }
    }

    Timer {
        id: errorResetTimer
        interval: 3500
        repeat: false
        onTriggered: dockRoot.loginFailed = false
    }

    LoginDockView {
        id: view
        containerWidth: dockRoot.containerWidth
        fontFamily: dockRoot.fontFamily
        accentColor: dockRoot.accentColor
        dockOpacity: dockRoot.dockOpacity
        dockRadius: dockRoot.dockRadius
        showUserSelector: dockRoot.showUserSelector
        showSessionSelector: dockRoot.showSessionSelector
        showPowerButtons: dockRoot.showPowerButtons
        showPasswordToggle: dockRoot.showPasswordToggle
        dockTintMode: dockRoot.dockTintMode
        dockBgColor: dockRoot.dockBgColor
        dockTextColor: dockRoot.dockTextColor
        dockMutedTextColor: dockRoot.dockMutedTextColor
        dockBorderColor: dockRoot.dockBorderColor
        dockFieldBgColor: dockRoot.dockFieldBgColor
        dockAccentColor: dockRoot.dockAccentColor

        userModel: dockRoot.sddmUserModel
        initialUserIndex: dockRoot.sddmUserModel && typeof dockRoot.sddmUserModel.lastIndex === "number" && dockRoot.sddmUserModel.lastIndex >= 0
            ? dockRoot.sddmUserModel.lastIndex
            : 0
        sessionModel: dockRoot.sddmSessionModel
        initialSessionIndex: dockRoot.sddmSessionModel && typeof dockRoot.sddmSessionModel.lastIndex === "number" && dockRoot.sddmSessionModel.lastIndex >= 0
            ? dockRoot.sddmSessionModel.lastIndex
            : 0

        passwordPlaceholder: textConstants.password
        loginButtonText: textConstants.login
        loginFailedText: textConstants.loginFailed
        capslockWarningText: textConstants.capslockWarning
        shutdownText: textConstants.shutdown
        rebootText: textConstants.reboot
        suspendText: textConstants.suspend

        canPowerOff: sddm.canPowerOff
        canReboot: sddm.canReboot
        canSuspend: sddm.canSuspend
        capsLockOn: typeof keyboard !== "undefined" && keyboard.capsLock
        loginFailed: dockRoot.loginFailed

        onPasswordEdited: {
            if (dockRoot.loginFailed) {
                dockRoot.loginFailed = false
            }
        }

        onLoginRequested: function(username, password, sessionIndex) {
            dockRoot.loginFailed = false
            sddm.login(username, password, sessionIndex)
        }
        onPowerOffRequested: sddm.powerOff()
        onRebootRequested: sddm.reboot()
        onSuspendRequested: sddm.suspend()
    }
}
