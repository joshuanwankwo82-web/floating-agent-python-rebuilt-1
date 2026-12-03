import QtQuick
import QtQuick.Shapes

// A bold, tintable line icon (24-unit artboard scaled to `size`), drawn as a
// vector Shape so it stays sharp at any DPI and can animate its colour.
Item {
    id: root
    property string name: "check"
    property color color: theme.fg_dim
    property real size: 18
    property real weight: 2.2
    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        "check": "M5.5 12.5l4.2 4.2 8.8-9.2",
        "plus": "M12 5v14M5 12h14",
        "x": "M6.5 6.5l11 11M17.5 6.5l-11 11",
        "trash": "M4.5 7h15M10 11v6M14 11v6M6.5 7l.8 12a1.5 1.5 0 0 0 1.5 1.5h6.4a1.5 1.5 0 0 0 1.5-1.5l.8-12M9.5 7V4.5h5V7",
        "pen": "M4.5 19.5h3.8L19 8.8a2.7 2.7 0 0 0-3.8-3.8L4.5 15.7zM13.6 6.6l3.8 3.8",
        "search": "M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13zM15.5 15.5L20 20",
        "chevron": "M7 10l5 5 5-5",
        "chevron_right": "M10 7l5 5-5 5",
        "left": "M14.5 6.5L9 12l5.5 5.5",
        "right": "M9.5 6.5L15 12l-5.5 5.5",
        "sun": "M12 8.5a3.5 3.5 0 1 0 0 7a3.5 3.5 0 1 0 0-7zM12 2.5v2M12 19.5v2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M2.5 12h2M19.5 12h2M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4",
        "calendar": "M5 5.5h14a1.5 1.5 0 0 1 1.5 1.5v11.5a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5V7A1.5 1.5 0 0 1 5 5.5zM3.5 10h17M8 3.5v4M16 3.5v4",
        "inbox": "M3.5 13.5l2.6-7.2a1.5 1.5 0 0 1 1.4-1h9a1.5 1.5 0 0 1 1.4 1l2.6 7.2v4.5a1.5 1.5 0 0 1-1.5 1.5h-14A1.5 1.5 0 0 1 3.5 18zM3.5 13.5h4.5l1.5 2.5h5l1.5-2.5h4.5",
        "done_all": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17zM8.2 12.3l2.6 2.6 5-5.2",
        "list": "M9.5 6.5h10M9.5 12h10M9.5 17.5h10M4.8 6.5h.4M4.8 12h.4M4.8 17.5h.4",
        "flag": "M5.5 20.5V4.5M5.5 4.5h11.5l-2.6 4 2.6 4H5.5",
        "bell": "M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15zM10 20.5h4",
        "note": "M6 4.5h12a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 18V6A1.5 1.5 0 0 1 6 4.5zM8 9h8M8 12.5h8M8 16h5",
        "grip": "M9 6.3h.4M14.6 6.3h.4M9 12h.4M14.6 12h.4M9 17.7h.4M14.6 17.7h.4",
        "more": "M5.8 12h.4M11.8 12h.4M17.8 12h.4",
        "clock": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17zM12 7.5V12l3 2",
        "subtask": "M5.5 4.5v8.5a2.5 2.5 0 0 0 2.5 2.5h9.5M14 12l3.5 3.5L14 19",
        "undo": "M8.5 5.5L4 10l4.5 4.5M4.5 10h10a5 5 0 0 1 0 10H11",
        "repeat": "M17 3.5l3 3-3 3M20 6.5H8a4 4 0 0 0-4 4v1M7 20.5l-3-3 3-3M4 17.5h12a4 4 0 0 0 4-4v-1",
        "sidebar": "M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 18V6A1.5 1.5 0 0 1 5 4.5zM9.5 4.5v15",
        "sweep": "M4.5 19.5h15M7 15.5l3-9 4 1.4-3 9M14.5 6.5l1.2-3.2",
        "dot": "M11.8 12h.4",
        "board": "M5 4.5h3a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-13a1 1 0 0 1 1-1zM10.5 4.5h3a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1h-3a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1zM16 4.5h3a1 1 0 0 1 1 1v10.5a1 1 0 0 1-1 1h-3a1 1 0 0 1-1-1V5.5a1 1 0 0 1 1-1z",
        "progress": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17zM12 7.5a4.5 4.5 0 0 1 0 9z"
    })
    readonly property bool dotty: name === "grip" || name === "more" || name === "dot"

    Shape {
        width: 24
        height: 24
        anchors.centerIn: parent
        scale: root.size / 24
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: root.color
            strokeWidth: root.dotty ? 3.4 : root.weight
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
