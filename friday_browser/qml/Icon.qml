import QtQuick
import QtQuick.Shapes

// A crisp, tintable line icon (24-unit artboard, scaled to `size`).
Item {
    id: root
    property string name: "globe"
    property color color: theme.fg_dim
    property real size: 16
    property real stroke: 1.9
    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        "back": "M15 5l-7 7 7 7",
        "forward": "M9 5l7 7-7 7",
        "reload": "M19.5 12a7.5 7.5 0 1 1-2.2-5.3M19.5 4.5v4.2h-4.2",
        "stop": "M6.5 6.5l11 11M17.5 6.5l-11 11",
        "x": "M7 7l10 10M17 7L7 17",
        "plus": "M12 5v14M5 12h14",
        "lock": "M7 10.5h10a1.5 1.5 0 0 1 1.5 1.5v6.5A1.5 1.5 0 0 1 17 20H7a1.5 1.5 0 0 1-1.5-1.5V12A1.5 1.5 0 0 1 7 10.5zM9 10.5V8a3 3 0 0 1 6 0v2.5",
        "unlock": "M7 10.5h10a1.5 1.5 0 0 1 1.5 1.5v6.5A1.5 1.5 0 0 1 17 20H7a1.5 1.5 0 0 1-1.5-1.5V12A1.5 1.5 0 0 1 7 10.5zM9 10.5V8a3 3 0 0 1 5.8-1",
        "search": "M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13zM15.5 15.5L20 20",
        "globe": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17zM3.5 12h17M12 3.5c2.4 2.3 3.6 5.1 3.6 8.5s-1.2 6.2-3.6 8.5c-2.4-2.3-3.6-5.1-3.6-8.5s1.2-6.2 3.6-8.5z",
        "history": "M4.5 12a7.5 7.5 0 1 0 2.2-5.3M4.5 4.5v4h4M12 8v4.3l3 1.8",
        "clock": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17zM12 7.5V12l3 2",
        "trash": "M4.5 7h15M10 11v6M14 11v6M6.5 7l.8 12a1.5 1.5 0 0 0 1.5 1.5h6.4a1.5 1.5 0 0 0 1.5-1.5l.8-12M9.5 7V4.5h5V7",
        "spark": "M12 3C12.6 8 16 11.4 21 12C16 12.6 12.6 16 12 21C11.4 16 8 12.6 3 12C8 11.4 11.4 8 12 3Z",
        "home": "M4.5 11L12 4.5l7.5 6.5M6.5 9.5V19h11V9.5",
        "arrow_right": "M5 12h13.5M13 6.5l5.5 5.5-5.5 5.5",
        "zoom_in": "M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13zM15.5 15.5L20 20M10.5 8v5M8 10.5h5",
        "more": "M6 11.8v.4M12 11.8v.4M18 11.8v.4",
        "copy": "M9.5 9h9a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 8 19.5v-9A1.5 1.5 0 0 1 9.5 9zM5 15h-.5A1.5 1.5 0 0 1 3 13.5v-9A1.5 1.5 0 0 1 4.5 3h9A1.5 1.5 0 0 1 15 4.5V5",
        "warning": "M12 4l9 15.5H3zM12 10v4.5M12 17.2v.3"
    })
    readonly property bool filled: name === "spark"
    readonly property real strokeWidth: name === "more" ? 3.2 : stroke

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
