import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: lightingRoot
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    property var theme
    property int subPage: 0
    function openDetails() {
        if (bridge.busy) return
        bridge.prepareAdvancedForSelection()
        subPage = 1
        details.resetScroll()
    }
    onSubPageChanged: {
        bridge.setAdvancedVisible(subPage === 1)
        if (visible) tabFade.restart()
    }
    NumberAnimation {
        id: tabFade
        target: lightingStack
        property: "opacity"
        from: 0.8
        to: 1
        duration: theme.reducedMotion ? 0 : 125
        easing.type: Easing.OutQuad
    }
    signal openOverview()

    function anyDraftDirty() {
        return bridge.snapshot.standardDirty || bridge.snapshot.ltcDirty
            || bridge.snapshot.ltrxDirty || bridge.snapshot.animationDirty
    }


    Dialog {
        id: copyDialog
        modal: true
        anchors.centerIn: parent
        title: tr("Копирование черновика")
        width: 420
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: bridge.copyPreviousProfileDraft()
        contentItem: Label {
            wrapMode: Text.WordWrap
            color: theme.textMain
            text: tr("Копировать изменения из другого профиля в текущий черновик? Его изменённые слои будут заменены. Запись произойдёт только по кнопке применения.")
        }
    }
    Popup {
        id: saveDialog
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 410
        height: saveBody.implicitHeight + 40
        padding: 20
        modal: true
        focus: true
        property bool overwrite: false
        onOpened: {
            presetName.clear()
            overwrite = false
            presetName.forceActiveFocus()
        }
        function save() {
            if (!presetName.text.trim()) return
            if (!overwrite && bridge.hasLightingPreset(presetName.text)) {
                overwrite = true
                return
            }
            if (bridge.saveLightingPreset(presetName.text, overwrite)) {
                close()
                presets.tileFilter = "local"
                lightingRoot.subPage = 0
            }
        }
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: theme.reducedMotion ? 0 : 110 } }
        background: Rectangle { radius: 14; color: theme.surface; border.color: theme.border }
        contentItem: ColumnLayout {
            id: saveBody
            spacing: 14
            Label { text: tr("Сохранить пресет"); font.pixelSize: 18; font.bold: true; color: theme.textMain }
            TextField {
                id: presetName
                objectName: "presetName"
                Layout.fillWidth: true
                implicitHeight: 40
                maximumLength: 64
                placeholderText: tr("Название пресета")
                color: theme.textMain
                background: Rectangle { radius: 8; color: theme.bg; border.color: theme.accent }
                onTextChanged: saveDialog.overwrite = false
                onAccepted: saveDialog.save()
            }
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: saveDialog.overwrite ? tr("Пресет с таким именем уже есть. Заменить его?")
                      : tr("Пресет появится в разделе «Локальные». Настройки на геймпаде останутся прежними.")
                color: saveDialog.overwrite ? theme.warnColor : theme.textDim
                font.pixelSize: 13
            }
            Label { visible: !!bridge.error; text: bridge.error; color: theme.badColor; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            RowLayout {
                Repeater {
                    model: [tr("Отмена"), saveDialog.overwrite ? tr("Заменить") : tr("Сохранить")]
                    delegate: ActionButton {
                        Layout.fillWidth: true
                        implicitHeight: 36
                        enabled: index === 0 || (presetName.text.trim().length > 0 && !bridge.busy)
                        text: modelData
                        onClicked: index === 0 ? saveDialog.close() : saveDialog.save()
                        background: Rectangle { radius: 8; color: index && parent.enabled ? theme.accent : theme.surfaceRaised }
                        contentItem: Label { text: parent.text; color: index && parent.enabled ? "#07182b" : theme.textMain; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    }
                }
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Compact top toolbar: two separate lighting pages + explicit read command
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 58
            color: "#131722"
            border.color: "#202636"
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 24
                anchors.rightMargin: 24
                spacing: 10

                Rectangle {
                    radius: 10
                    color: "#0e121b"
                    border.color: "#283044"
                    implicitWidth: tabsRow.implicitWidth + 8
                    implicitHeight: 38

                    RowLayout {
                        id: tabsRow
                        anchors.centerIn: parent
                        spacing: 4

                        ActionButton {
                            objectName: "lightingPresetsTab"
                            text: tr("Пресеты")
                            onClicked: lightingRoot.subPage = 0
                            implicitHeight: 32
                            background: Rectangle {
                                radius: 8
                                color: lightingRoot.subPage === 0 ? theme.accentSoft : "transparent"
                                border.color: lightingRoot.subPage === 0 ? theme.accent : "transparent"
                            }
                            contentItem: Label {
                                text: parent.text
                                color: lightingRoot.subPage === 0 ? "#d6e8ff" : theme.textDim
                                font.pixelSize: 13
                                font.bold: lightingRoot.subPage === 0
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 16
                                rightPadding: 16
                            }
                        }
                        ActionButton {
                            text: tr("Продвинутые")
                            onClicked: lightingRoot.openDetails()
                            implicitHeight: 32
                            background: Rectangle {
                                radius: 8
                                color: lightingRoot.subPage === 1 ? theme.accentSoft : "transparent"
                                border.color: lightingRoot.subPage === 1 ? theme.accent : "transparent"
                            }
                            contentItem: Label {
                                text: parent.text
                                color: lightingRoot.subPage === 1 ? "#d6e8ff" : theme.textDim
                                font.pixelSize: 13
                                font.bold: lightingRoot.subPage === 1
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 16
                                rightPadding: 16
                            }
                        }
                    }
                }

                Rectangle {
                    radius: 7
                    visible: lightingRoot.width > 870
                    color: anyDraftDirty() ? "#352d1b" : "#182a24"
                    border.color: anyDraftDirty() ? theme.warnColor : theme.okColor
                    implicitWidth: draftChipLabel.implicitWidth + 16
                    implicitHeight: 26
                    Label {
                        id: draftChipLabel
                        anchors.centerIn: parent
                        text: anyDraftDirty() ? tr("Есть изменения") : tr("Без изменений")
                        color: anyDraftDirty() ? theme.warnColor : theme.okColor
                        font.pixelSize: 11
                        font.bold: true
                    }
                }

                Item { Layout.fillWidth: true }

                ActionButton {
                    objectName: "saveLighting"
                    enabled: !bridge.busy
                    text: tr("Сохранить пресет")
                    implicitHeight: 34
                    leftPadding: 12
                    rightPadding: 12
                    onClicked: saveDialog.open()
                    background: Rectangle { radius: 9; color: parent.hovered ? "#28476b" : theme.accentSoft; border.color: "#47648b" }
                    contentItem: Label { text: parent.text; color: "#b9dcff"; font.pixelSize: 12; font.bold: true; verticalAlignment: Text.AlignVCenter }
                }

                ActionButton {
                    implicitWidth:180
                    text: bridge.reading ? tr("Чтение…") : tr("Считать с устройства")
                    enabled: !bridge.busy
                    onClicked: bridge.readDevice()
                    implicitHeight: 34
                    background: Rectangle {
                        radius: 9
                        color: parent.enabled ? "#26314a" : "#1c2230"
                        border.color: parent.enabled ? "#4b5f8f" : theme.border
                    }
                    contentItem: Label {
                        text: parent.text
                        color: parent.enabled ? theme.textMain : theme.textDim
                        font.pixelSize: 12
                        font.bold: true
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        leftPadding: 14
                        rightPadding: 14
                    }
                }
            }
        }

        RowLayout {
            visible: bridge.copySourceProfile.length > 0
            Layout.fillWidth: true
            Layout.leftMargin: 24
            Layout.rightMargin: 24
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: theme.warnColor
                text: tr("Есть черновик другого профиля:") + " " + bridge.copySourceProfile
            }
            ActionButton {
                enabled: !bridge.busy
                text: tr("Копировать в активный профиль…")
                onClicked: copyDialog.open()
            }
        }
        StackLayout {
            id: lightingStack
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: lightingRoot.subPage

            PresetsPage {
                id: presets
                theme: lightingRoot.theme
                onOpenAdvanced: lightingRoot.openDetails()
            }
            AdvancedPage {
                id: details
                theme: lightingRoot.theme
            }
        }
    }
}
