import QtQuick

// Resize handles for the frameless window (edges + corners).
Item {
    id: edges
    property var window
    property int grip: 5
    z: 100
    component Edge: Item {
        property int edgesFlag
        property int shape
        HoverHandler { cursorShape: parent ? shape : Qt.ArrowCursor }
        DragHandler {
            target: null
            onActiveChanged: if (active) edges.window.startSystemResize(edgesFlag)
        }
    }
    Edge { x: grip; y: 0; width: parent.width - 2 * grip; height: grip; edgesFlag: Qt.TopEdge; shape: Qt.SizeVerCursor }
    Edge { x: grip; y: parent.height - grip; width: parent.width - 2 * grip; height: grip; edgesFlag: Qt.BottomEdge; shape: Qt.SizeVerCursor }
    Edge { x: 0; y: grip; width: grip; height: parent.height - 2 * grip; edgesFlag: Qt.LeftEdge; shape: Qt.SizeHorCursor }
    Edge { x: parent.width - grip; y: grip; width: grip; height: parent.height - 2 * grip; edgesFlag: Qt.RightEdge; shape: Qt.SizeHorCursor }
    Edge { x: 0; y: 0; width: grip * 2; height: grip * 2; edgesFlag: Qt.TopEdge | Qt.LeftEdge; shape: Qt.SizeFDiagCursor }
    Edge { x: parent.width - grip * 2; y: 0; width: grip * 2; height: grip * 2; edgesFlag: Qt.TopEdge | Qt.RightEdge; shape: Qt.SizeBDiagCursor }
    Edge { x: 0; y: parent.height - grip * 2; width: grip * 2; height: grip * 2; edgesFlag: Qt.BottomEdge | Qt.LeftEdge; shape: Qt.SizeBDiagCursor }
    Edge { x: parent.width - grip * 2; y: parent.height - grip * 2; width: grip * 2; height: grip * 2; edgesFlag: Qt.BottomEdge | Qt.RightEdge; shape: Qt.SizeFDiagCursor }
}
