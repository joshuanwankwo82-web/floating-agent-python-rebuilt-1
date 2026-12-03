import QtQuick
import QtQuick.Shapes

// A crisp, tintable line icon (24-unit artboard, scaled to `size`), drawn
// as a vector Shape so it stays sharp at any DPI and can animate its color.
Item {
    id: root
    property string name: "spark"
    property color color: chat.secondary
    property real size: 18
    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        "spark": "M12 3C12.6 8 16 11.4 21 12C16 12.6 12.6 16 12 21C11.4 16 8 12.6 3 12C8 11.4 11.4 8 12 3Z",
        "plus": "M12 5v14M5 12h14",
        "x": "M6.5 6.5l11 11M17.5 6.5l-11 11",
        "sidebar": "M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 18V6A1.5 1.5 0 0 1 5 4.5zM9.5 4.5v15",
        "download": "M12 4v11M7.5 10.5L12 15l4.5-4.5M5 19.5h14",
        "more": "M6 11.8v.4M12 11.8v.4M18 11.8v.4",
        "clip": "M20 11.2l-8 8a5 5 0 0 1-7.1-7.1l8.4-8.4a3.3 3.3 0 0 1 4.7 4.7l-8.4 8.4a1.7 1.7 0 0 1-2.4-2.4l7.7-7.7",
        "mic": "M12 3.5a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0v-5a3 3 0 0 1 3-3zM18.5 11a6.5 6.5 0 0 1-13 0M12 17.5v3",
        "speaker": "M11 5.5L6.5 9H3.5v6h3l4.5 3.5zM15.5 9a4.2 4.2 0 0 1 0 6M18.3 6.3a8.2 8.2 0 0 1 0 11.4",
        "arrow_up": "M12 19V5.5M6.5 11L12 5.5l5.5 5.5",
        "arrow_down": "M12 5v13.5M6.5 13l5.5 5.5 5.5-5.5",
        "copy": "M9.5 9h9a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 8 19.5v-9A1.5 1.5 0 0 1 9.5 9zM5 15h-.5A1.5 1.5 0 0 1 3 13.5v-9A1.5 1.5 0 0 1 4.5 3h9A1.5 1.5 0 0 1 15 4.5V5",
        "file": "M14 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V8zM14 3.5V8h4.5",
        "trash": "M4.5 7h15M10 11v6M14 11v6M6.5 7l.8 12a1.5 1.5 0 0 0 1.5 1.5h6.4a1.5 1.5 0 0 0 1.5-1.5l.8-12M9.5 7V4.5h5V7",
        "info": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17zM12 11v5M12 7.8v.4",
        "lock": "M6.5 10.5h11a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 19v-7a1.5 1.5 0 0 1 1.5-1.5zM8.5 10.5V7.5a3.5 3.5 0 0 1 7 0v3",
        "sun": "M12 8.5a3.5 3.5 0 1 0 0 7a3.5 3.5 0 1 0 0-7zM12 2.5v2M12 19.5v2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M2.5 12h2M19.5 12h2M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4",
        "pen": "M4.5 19.5h3.8L19 8.8a2.7 2.7 0 0 0-3.8-3.8L4.5 15.7zM13.6 6.6l3.8 3.8",
        "chevron": "M7 10l5 5 5-5",
        "check": "M5.5 12.5l4.2 4.2 8.8-9.2",
        "code": "M8.5 7.5L4 12l4.5 4.5M15.5 7.5L20 12l-4.5 4.5",
        "sliders": "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
        "search": "M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13zM15.5 15.5L20 20",
        "chat": "M5 5.5h14a1.5 1.5 0 0 1 1.5 1.5v8.5a1.5 1.5 0 0 1-1.5 1.5H10l-4.5 3.5V17H5a1.5 1.5 0 0 1-1.5-1.5V7A1.5 1.5 0 0 1 5 5.5z",
        "image": "M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 18V6A1.5 1.5 0 0 1 5 4.5zM3.8 16.5l4.7-4.7 4 4 2.5-2.5 5.2 5.2M15.5 8.6v.3",
        "film": "M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 18V6A1.5 1.5 0 0 1 5 4.5zM10 9l5 3-5 3z",
        "music": "M9 17.5V6l10.5-2.5v11.5M9 17.5a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0zM19.5 15a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0z",
        "table": "M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 18V6A1.5 1.5 0 0 1 5 4.5zM3.5 9.5h17M3.5 14.5h17M9.5 9.5v10",
        "slides": "M3.5 5h17v10.5h-17zM12 15.5v4M8.5 19.5h7",
        "archive": "M4 4.5h16v4H4zM5.5 8.5v10a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1v-10M10 12h4",
        "doc": "M14 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V8zM14 3.5V8h4.5M8.5 12.5h7M8.5 16h5",
        "pdf": "M14 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V8zM14 3.5V8h4.5M8.5 13h1.5a1.2 1.2 0 0 1 0 2.4H8.5V13v4.5",
        "folder": "M3.5 7a1.5 1.5 0 0 1 1.5-1.5h4.2l2 2.2H19a1.5 1.5 0 0 1 1.5 1.5v8.3a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5z",
        "expand": "M14.5 4.5h5v5M19.5 4.5l-6 6M9.5 19.5h-5v-5M4.5 19.5l6-6",
        "stop": "M8.5 7h7a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 7 15.5v-7A1.5 1.5 0 0 1 8.5 7z",
        "refresh": "M19.5 12a7.5 7.5 0 1 1-2.2-5.3M19.5 4.5v4.2h-4.2",
        "select": "M4.5 7.5v-3h3M16.5 4.5h3v3M19.5 16.5v3h-3M7.5 19.5h-3v-3M9 12h6"
    })
    readonly property bool filled: name === "spark" || name === "stop"
    readonly property real strokeWidth: name === "more" ? 3.2 : 1.9

    Shape {
        width: 24
        height: 24
        anchors.centerIn: parent
        scale: root.size / 24
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: root.filled ? "transparent" : root.color
            strokeWidth: root.filled ? 0 : root.strokeWidth
            fillColor: root.filled ? root.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
