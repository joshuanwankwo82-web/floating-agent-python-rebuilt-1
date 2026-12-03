import QtQuick
import QtQuick.Controls.Basic

// What an empty tab shows: a big search box and your most visited sites.
Rectangle {
    id: page
    color: theme.editor
    property var sites: []
    function refresh() { sites = backend.topSites(8) }
    function focusSearch() { box.forceActiveFocus() }
    onVisibleChanged: if (visible) { refresh(); box.text = "" }
    Component.onCompleted: refresh()
    Connections { target: backend; function onHistoryChanged() { if (page.visible) page.refresh() } }

    Column {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -40
        width: Math.min(640, page.width - 64)
        spacing: 22

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 12
            Rectangle {
                width: 40; height: 40; radius: 20
                color: theme.accent
                anchors.verticalCenter: parent.verticalCenter
                Icon { anchors.centerIn: parent; name: "spark"; size: 22; color: theme.editor }
                SequentialAnimation on scale {
                    loops: Animation.Infinite
                    running: page.visible
                    NumberAnimation { from: 1; to: 1.06; duration: 1600; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.06; to: 1; duration: 1600; easing.type: Easing.InOutSine }
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Friday Browser"
                color: theme.fg
                font.pixelSize: 26
                font.bold: true
            }
        }

        Rectangle {
            id: field
            width: parent.width
            height: 50
            radius: 25
            color: theme.input
            border.width: 1
            border.color: box.activeFocus ? theme.accent : theme.border
            Behavior on border.color { ColorAnimation { duration: 140 } }
            Icon {
                id: glass
                anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter }
                name: "search"; size: 18; color: theme.fg_faint
            }
            TextInput {
                id: box
                objectName: "newTabSearch"
                anchors { left: glass.right; leftMargin: 12; right: goBtn.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                color: theme.fg
                font.pixelSize: 15
                clip: true
                selectByMouse: true
                onAccepted: if (text.trim().length) backend.navigate(text)
                Text {
                    anchors.fill: parent
                    verticalAlignment: Text.AlignVCenter
                    visible: !box.text.length
                    text: "Search " + backend.searchEngine + " or type an address"
                    color: theme.fg_faint
                    font.pixelSize: 15
                }
            }
            Rectangle {
                id: goBtn
                anchors { right: parent.right; rightMargin: 7; verticalCenter: parent.verticalCenter }
                width: 36; height: 36; radius: 18
                color: box.text.trim().length ? theme.accent : "transparent"
                Behavior on color { ColorAnimation { duration: 160 } }
                Icon { anchors.centerIn: parent; name: "arrow_right"; size: 16; color: box.text.trim().length ? theme.editor : theme.fg_faint }
                TapHandler { onTapped: if (box.text.trim().length) backend.navigate(box.text) }
            }
            TapHandler { onTapped: box.forceActiveFocus() }
        }

        Item { width: 1; height: 8 }

        Flow {
            id: tiles
            visible: page.sites.length > 0
            width: parent.width
            spacing: 12
            Repeater {
                model: page.sites
                delegate: Rectangle {
                    required property var modelData
                    width: (tiles.width - 3 * tiles.spacing) / 4
                    height: 88
                    radius: 14
                    color: tileHover.hovered ? theme.hover : theme.panel
                    border.color: theme.border_soft
                    Behavior on color { ColorAnimation { duration: 120 } }
                    scale: tileTap.pressed ? 0.97 : 1
                    Behavior on scale { NumberAnimation { duration: 90 } }
                    Rectangle {
                        id: letter
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 14 }
                        width: 34; height: 34; radius: 17
                        color: Qt.hsla(((modelData.letter || "?").charCodeAt(0) * 37 % 360) / 360, 0.45, 0.55, 0.9)
                        Text {
                            anchors.centerIn: parent
                            text: modelData.letter || "?"
                            color: "#ffffff"
                            font.pixelSize: 15
                            font.bold: true
                        }
                    }
                    Text {
                        anchors { top: letter.bottom; topMargin: 8; left: parent.left; right: parent.right; leftMargin: 8; rightMargin: 8 }
                        horizontalAlignment: Text.AlignHCenter
                        text: modelData.title
                        color: theme.fg
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                    HoverHandler { id: tileHover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { id: tileTap; onTapped: backend.load(backend.currentTabId, modelData.url) }
                }
            }
        }
    }
}
