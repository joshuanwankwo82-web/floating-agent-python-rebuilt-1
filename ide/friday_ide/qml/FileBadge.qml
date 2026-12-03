import QtQuick

// File-type badge: coloured monogram (PY, JS, MD...) or a folder glyph.
Item {
    id: badge
    property string mono: ""
    property color tint: "#9aa0a6"
    property bool folder: false
    property bool open: false
    implicitWidth: 16
    implicitHeight: 16

    Icon {
        visible: badge.folder
        anchors.fill: parent
        objectName: "folderGlyph"
        name: badge.open ? "folder-open" : "folder"
        color: badge.tint
        stroke: 1.4
    }
    Rectangle {
        visible: !badge.folder
        anchors.centerIn: parent
        width: 14; height: 14; radius: 3
        color: "transparent"
        border.color: badge.tint
        border.width: 1
        opacity: badge.mono === "" ? 0.7 : 1
        Text {
            anchors.centerIn: parent
            text: badge.mono.length > 2 ? badge.mono.substring(0, 2) : badge.mono
            color: badge.tint
            font.pixelSize: 7
            font.bold: true
            font.family: ide.state.uiFamily
        }
    }
}
