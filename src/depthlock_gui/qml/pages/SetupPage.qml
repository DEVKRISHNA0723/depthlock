import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../components"

ScrollView {
    id: page
    required property var tokens
    signal copiedCommand()
    contentWidth: availableWidth
    clip: true

    ScrollBar.vertical: MinimalScrollBar { tokens: page.tokens }

    Item {
        width: page.availableWidth
        implicitHeight: centerColumn.implicitHeight + page.tokens.spaceLg * 2

        ColumnLayout {
            id: centerColumn
            width: Math.min(parent.width, page.tokens.maxColumnWidth)
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: page.tokens.spaceSection

            RowLayout {
                Layout.fillWidth: true
                spacing: page.tokens.spaceSm

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Label {
                        text: "Setup"
                        color: tokens.textPrimary
                        font.family: tokens.sansFont
                        font.pixelSize: tokens.fontTitle
                        font.weight: Font.DemiBold
                    }
                    Label {
                        text: "Check models, system helpers, dependencies, and background services."
                        color: tokens.textSecondary
                        font.family: tokens.sansFont
                        font.pixelSize: tokens.fontSm
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }

                MinimalButton {
                    tokens: page.tokens
                    text: setupChecker.busy ? setupChecker.busyLabel : "Refresh Checks"
                    variant: "secondary"
                    size: "sm"
                    enabled: !setupChecker.busy
                    onClicked: setupChecker.refresh()
                }
            }

            SectionBlock {
                tokens: page.tokens
                title: "Environment Health Checks"
                subtitle: "User-space items can be fixed directly. System-wide items provide a copyable sudo command."

                Repeater {
                    model: setupChecker.checks

                    delegate: Rectangle {
                        id: checkCard
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: rowLayout.implicitHeight + 20
                        radius: page.tokens.radiusSm
                        color: page.tokens.surfaceAltBg
                        border.width: 1
                        border.color: {
                            if (modelData.status === "ok") return page.tokens.border
                            if (modelData.status === "warn") return page.tokens.warningBorder
                            return page.tokens.dangerBorder
                        }

                        RowLayout {
                            id: rowLayout
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: page.tokens.spaceSm

                            Rectangle {
                                width: 10
                                height: 10
                                radius: 5
                                color: {
                                    if (modelData.status === "ok") return page.tokens.successText
                                    if (modelData.status === "warn") return page.tokens.warningText
                                    return page.tokens.dangerText
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2

                                Label {
                                    text: modelData.title
                                    color: page.tokens.textPrimary
                                    font.family: page.tokens.sansFont
                                    font.pixelSize: page.tokens.fontMd
                                    font.weight: Font.Medium
                                    Layout.fillWidth: true
                                }

                                Label {
                                    text: modelData.detail
                                    color: page.tokens.textSecondary
                                    font.family: page.tokens.sansFont
                                    font.pixelSize: page.tokens.fontXs
                                    wrapMode: Text.WordWrap
                                    Layout.fillWidth: true
                                }

                                Label {
                                    visible: modelData.command !== ""
                                    text: modelData.command
                                    color: page.tokens.textMuted
                                    font.family: page.tokens.monoFont
                                    font.pixelSize: page.tokens.fontXs
                                    elide: Text.ElideMiddle
                                    Layout.fillWidth: true
                                }
                            }

                            MinimalButton {
                                tokens: page.tokens
                                visible: modelData.fixKind === "action"
                                enabled: !setupChecker.busy
                                text: modelData.fixLabel
                                variant: "primary"
                                size: "sm"
                                onClicked: {
                                    if (modelData.actionId === "add_include") {
                                        if (hyprlockModel.ensureIncludeInMainConf())
                                            setupChecker.refresh()
                                    } else {
                                        setupChecker.runAction(modelData.actionId)
                                    }
                                }
                            }

                            MinimalButton {
                                tokens: page.tokens
                                visible: modelData.command !== ""
                                text: modelData.fixKind === "copy" ? modelData.fixLabel : "Copy"
                                variant: "secondary"
                                size: "sm"
                                onClicked: {
                                    if (setupChecker.copyCommand(modelData.command))
                                        page.copiedCommand()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
