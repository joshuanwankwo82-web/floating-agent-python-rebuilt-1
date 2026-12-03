import QtQuick
import QtQuick.Controls.Basic

// One attached file, in the composer (removable, may still be "reading")
// or in a sent message. Images with a thumbnail show as a photo tile;
// everything else as a compact card: kind icon, name, summary.
Item {
    id: tile
    property string fileId: ""
    property string name: ""
    property string kind: "file"
    property string summary: ""
    property string thumb: ""
    property string path: ""
    property string note: ""
    property string state_: "ready"          // "reading" | "ready"
    property bool removable: false
    property real maxWidth: 260
    signal removeRequested()
    signal openRequested()

    readonly property bool reading: state_ === "reading"
    readonly property bool photo: thumb.length > 0 && kind === "image"
    readonly property color tint: kind === "image" ? "#8FA9D6"
                                : kind === "pdf" ? "#D39B9E"
                                : kind === "spreadsheet" ? "#8FBF8A"
                                : kind === "presentation" ? "#D6B48F"
                                : kind === "audio" ? "#B49FD6"
                                : kind === "video" ? "#D69FC0"
                                : kind === "archive" ? "#C4B598"
                                : kind === "code" ? "#8FC4CC" : chat.secondary

    function iconFor(k) {
        return k === "image" ? "image" : k === "pdf" ? "pdf" : k === "spreadsheet" ? "table"
             : k === "presentation" ? "slides" : k === "audio" ? "music" : k === "video" ? "film"
             : k === "archive" ? "archive" : k === "code" ? "code" : k === "document" || k === "text" ? "doc"
             : "file"
    }

    // cards share one width so several of them line up as a tidy grid
    implicitWidth: photo ? 64 : Math.min(maxWidth, 236)
    implicitHeight: photo ? 64 : 46
    width: implicitWidth
    height: implicitHeight

    opacity: 0
    scale: 0.92
    Component.onCompleted: { opacity = 1; scale = 1 }
    Behavior on opacity { NumberAnimation { duration: 180 } }
    Behavior on scale { NumberAnimation { duration: 240; easing.type: Easing.OutBack } }

    ToolTip.visible: tileHover.hovered && (tile.note.length > 0 || tile.photo)
    ToolTip.delay: 500
    ToolTip.text: tile.name + (tile.summary.length ? "\n" + tile.summary : "")
                  + (tile.note.length ? "\n" + tile.note : "")

    // -- photo tile ------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        visible: tile.photo
        radius: 10
        color: chat.surface
        border.color: tileHover.hovered ? chat.focus : chat.border
        Behavior on border.color { ColorAnimation { duration: 140 } }
        Image {
            anchors { fill: parent; margins: 2 }
            source: tile.photo ? tile.thumb : ""
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            smooth: true
            mipmap: true
        }
    }

    // -- file card ---------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        visible: !tile.photo
        radius: 11
        color: tileHover.hovered ? chat.hover : chat.surface
        border.color: chat.border
        Behavior on color { ColorAnimation { duration: 120 } }

        Rectangle {
            id: glyph
            anchors { left: parent.left; leftMargin: 6; verticalCenter: parent.verticalCenter }
            width: 34; height: 34; radius: 8
            color: Qt.rgba(tile.tint.r, tile.tint.g, tile.tint.b, 0.16)
            Icon {
                anchors.centerIn: parent
                visible: !tile.reading
                name: tile.iconFor(tile.kind)
                size: 17
                color: tile.tint
            }
            BusyIndicator {
                anchors.centerIn: parent
                width: 22; height: 22
                running: tile.reading
                visible: tile.reading
            }
        }
        Column {
            id: textCol
            anchors { left: glyph.right; leftMargin: 9; right: parent.right; rightMargin: tile.removable ? 30 : 10; verticalCenter: parent.verticalCenter }
            spacing: 2
            Text {
                width: parent.width
                text: tile.name
                color: chat.text
                font.pixelSize: 12
                font.weight: Font.DemiBold
                elide: Text.ElideMiddle
            }
            Text {
                width: parent.width
                text: tile.reading ? "Reading\u2026" : tile.summary
                color: chat.muted
                font.pixelSize: 10
                elide: Text.ElideRight
            }
        }
    }

    HoverHandler { id: tileHover; cursorShape: tile.path.length && !tile.removable ? Qt.PointingHandCursor : Qt.ArrowCursor }
    TapHandler { onTapped: if (!tile.removable && tile.path.length) tile.openRequested() }

    // remove button (composer only)
    Rectangle {
        objectName: "removeAttachment"
        visible: tile.removable
        width: 20; height: 20; radius: 10
        anchors { right: parent.right; top: parent.top; rightMargin: tile.photo ? -6 : 6; topMargin: tile.photo ? -6 : (parent.height - height) / 2 }
        color: removeHover.hovered ? chat.text : (tile.photo ? chat.background : "transparent")
        border.color: tile.photo ? chat.border : "transparent"
        opacity: tile.photo ? (tileHover.hovered || removeHover.hovered ? 1 : 0) : 1
        Behavior on opacity { NumberAnimation { duration: 140 } }
        Behavior on color { ColorAnimation { duration: 120 } }
        Icon { anchors.centerIn: parent; name: "x"; size: 10; color: removeHover.hovered ? chat.background : chat.secondary }
        HoverHandler { id: removeHover; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: tile.removeRequested() }
    }
}
