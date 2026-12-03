import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// PROBLEMS: findings grouped by file; click to jump.
Rectangle {
    color: ide.colors.panel
    ListView {
        id: list
        anchors.fill: parent
        anchors.margins: 4
        model: problemsModel
        clip: true
        ScrollBar.vertical: ScrollBar { }
        header: Text {
            width: list.width
            leftPadding: 12
            height: 20
            text: ide.state.problemsBackend ? "Checked with " + ide.state.problemsBackend : ""
            color: ide.colors.fg_faint
            font.pixelSize: 10
        }
        delegate: Rectangle {
            id: pr
            required property string kind
            required property string path
            required property string name
            required property int line
            required property int col
            required property string severity
            required property string message
            required property string code
            required property int count
            width: list.width
            height: 24
            radius: 7
            color: ph.hovered ? ide.colors.hover : "transparent"
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: pr.kind === "file" ? 10 : 30
                anchors.rightMargin: 10
                spacing: 6
                Icon {
                    Layout.preferredWidth: 13; Layout.preferredHeight: 13
                    name: pr.kind === "file" ? "files" : (pr.severity === "error" ? "error" : "warning")
                    color: pr.kind === "file" ? ide.colors.fg_dim : (pr.severity === "error" ? ide.colors.danger : ide.colors.warn)
                }
                Text {
                    Layout.fillWidth: true
                    text: pr.kind === "file" ? pr.name : pr.message
                    color: ide.colors.fg
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
                Text {
                    text: pr.kind === "file" ? pr.count : (pr.code + "  [Ln " + pr.line + ", Col " + pr.col + "]")
                    color: ide.colors.fg_faint
                    font.pixelSize: 11
                }
            }
            HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: pr.kind === "file" ? ide.call("open_file", [pr.path]) : ide.call("open_problem", [pr.path, pr.line, pr.col]) }
        }
        Text {
            anchors.centerIn: parent
            visible: list.count === 0
            text: "No problems have been detected in the workspace."
            color: ide.colors.fg_faint
            font.pixelSize: 12
        }
    }
}
