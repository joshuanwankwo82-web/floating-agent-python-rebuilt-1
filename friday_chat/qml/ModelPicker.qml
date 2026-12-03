import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Header pill showing which model answers, with a menu of the chat models
// from Settings -> Keys & Connect (live: refreshed when Settings changes).
Rectangle {
    id: pill
    objectName: "modelPicker"
    signal manageRequested()

    function statusColor(s) {
        return s === "connected" ? chat.ok
             : s === "error" ? chat.error
             : s === "none" ? chat.warn
             : s === "auto" ? chat.accent : chat.muted
    }

    implicitWidth: Math.min(row.implicitWidth + 24, 240)
    implicitHeight: 30
    radius: 15
    color: menu.opened ? chat.selected : hover.hovered ? chat.hover : chat.surface
    border.color: menu.opened ? chat.focus : chat.border_soft
    Behavior on color { ColorAnimation { duration: 140 } }
    Behavior on border.color { ColorAnimation { duration: 140 } }

    RowLayout {
        id: row
        anchors { fill: parent; leftMargin: 11; rightMargin: 9 }
        spacing: 7
        Rectangle {
            width: 7; height: 7; radius: 4
            color: pill.statusColor(backend.modelStatus)
            Behavior on color { ColorAnimation { duration: 200 } }
        }
        Text {
            objectName: "modelPickerText"
            Layout.fillWidth: true
            Layout.maximumWidth: 170
            text: backend.isSettingsBacked
                  ? (backend.modelId.length ? backend.modelName
                     : backend.modelCount ? "Auto \u00b7 " + backend.responderLabel : "No models \u00b7 Settings")
                  : backend.responderLabel
            color: chat.secondary
            font.pixelSize: 11
            elide: Text.ElideRight
        }
        Icon {
            name: "chevron"; size: 13; color: chat.muted
            visible: backend.isSettingsBacked
            rotation: menu.opened ? 180 : 0
            Behavior on rotation { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        }
    }
    HoverHandler { id: hover; cursorShape: backend.isSettingsBacked ? Qt.PointingHandCursor : Qt.ArrowCursor }
    TapHandler { onTapped: if (backend.isSettingsBacked) { menu.opened ? menu.close() : menu.open() } }
    ToolTip.visible: hover.hovered && !menu.opened
    ToolTip.delay: 600
    ToolTip.text: backend.isSettingsBacked ? "Choose which model answers in this panel" : backend.aboutText

    Popup {
        id: menu
        objectName: "modelMenu"
        y: pill.height + 8
        x: pill.width - width
        width: 310
        padding: 6
        transformOrigin: Popup.TopRight
        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 }
                NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: 220; easing.type: Easing.OutCubic }
            }
        }
        exit: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; to: 0; duration: 120 }
                NumberAnimation { property: "scale"; to: 0.97; duration: 120 }
            }
        }
        background: Rectangle { radius: 13; color: chat.surface; border.color: chat.border }

        contentItem: ColumnLayout {
            spacing: 2
            Text {
                Layout.margins: 10
                Layout.bottomMargin: 4
                text: "Model"
                color: chat.text
                font.pixelSize: 12
                font.bold: true
            }
            ListView {
                id: options
                objectName: "modelOptions"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(contentHeight, 280)
                clip: true
                interactive: contentHeight > height
                boundsBehavior: Flickable.StopAtBounds
                model: backend.models
                delegate: Rectangle {
                    id: opt
                    required property var modelData
                    readonly property bool chosen: modelData.id === backend.modelId
                    width: ListView.view.width
                    height: 46
                    radius: 9
                    color: optHover.hovered ? chat.hover : chosen ? chat.selected : "transparent"
                    Behavior on color { ColorAnimation { duration: 120 } }
                    RowLayout {
                        anchors { fill: parent; leftMargin: 12; rightMargin: 10 }
                        spacing: 10
                        Rectangle {
                            width: 7; height: 7; radius: 4
                            color: pill.statusColor(opt.modelData.status)
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text { Layout.fillWidth: true; text: opt.modelData.name; color: chat.text; font.pixelSize: 12; elide: Text.ElideRight }
                            Text { Layout.fillWidth: true; text: opt.modelData.model; color: chat.muted; font.pixelSize: 10; elide: Text.ElideMiddle }
                        }
                        Icon { name: "check"; size: 15; color: chat.accent; opacity: opt.chosen ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 160 } } }
                    }
                    HoverHandler { id: optHover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: { backend.selectModel(opt.modelData.id); menu.close() } }
                }
            }
            Text {
                Layout.fillWidth: true
                Layout.margins: 10
                visible: backend.modelCount === 0
                text: "No chat models are set up yet. Add a key in Settings and Friday will reply here."
                color: chat.warn; font.pixelSize: 11; wrapMode: Text.WordWrap
            }
            Rectangle { Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 4; height: 1; color: chat.border_soft }
            Rectangle {
                objectName: "manageModels"
                Layout.fillWidth: true
                height: 38
                radius: 9
                color: manageHover.hovered ? chat.hover : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                RowLayout {
                    anchors { fill: parent; leftMargin: 12; rightMargin: 10 }
                    spacing: 10
                    Icon { name: "sliders"; size: 15; color: chat.secondary }
                    Text { Layout.fillWidth: true; text: "Manage models in Settings\u2026"; color: chat.body; font.pixelSize: 12 }
                }
                HoverHandler { id: manageHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: { menu.close(); pill.manageRequested() } }
            }
        }
    }
}
