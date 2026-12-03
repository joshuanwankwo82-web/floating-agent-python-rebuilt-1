import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// RUN AND DEBUG: run/build/tasks, debugger controls, variables, call
// stack and breakpoints.
Item {
    readonly property string dstate: ide.state.debugState
    Flickable {
        anchors.fill: parent
        contentHeight: col.implicitHeight + 20
        clip: true
        ScrollBar.vertical: ScrollBar { }
        ColumnLayout {
            id: col
            width: parent.width
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 14
                Layout.rightMargin: 14
                spacing: 6
                FlatButton { Layout.fillWidth: true; primary: true; text: "Run File  (F5)"; onClicked: ide.call("run_file", []) }
                RowLayout {
                    Layout.fillWidth: true
                    FlatButton { Layout.fillWidth: true; text: "Run Project"; onClicked: ide.call("run_project", []) }
                    FlatButton { Layout.fillWidth: true; text: "Build"; onClicked: ide.call("build_project", []) }
                }
                FlatButton { Layout.fillWidth: true; text: "Tasks…"; onClicked: ide.call("show_tasks", []) }
                FlatButton {
                    Layout.fillWidth: true
                    visible: (ide.state.taskLabel || "") !== ""
                    danger: true
                    text: "Stop " + (ide.state.taskLabel || "")
                    onClicked: ide.call("stop_task", [])
                }
            }
            SectionHeader { Layout.fillWidth: true; title: "Debugger"; expanded: true; id: dbgHead }
            ColumnLayout {
                visible: dbgHead.expanded
                Layout.fillWidth: true
                Layout.leftMargin: 14
                Layout.rightMargin: 14
                spacing: 6
                Text {
                    visible: dstate !== "idle"
                    Layout.fillWidth: true
                    text: dstate === "paused" ? "Paused at " + ide.state.debugDetail
                        : dstate === "running" ? "Running " + ide.state.debugDetail
                        : dstate === "ended" ? "Ended (" + ide.state.debugDetail + ")"
                        : "Error " + ide.state.debugDetail
                    color: dstate === "paused" ? ide.colors.warn : ide.colors.fg_dim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
                RowLayout {
                    spacing: 2
                    IconButton { icon: "run"; tip: dstate === "paused" ? "Continue (F6)" : "Start Debugging (F6)"; iconColor: ide.colors.success; onClicked: ide.call("debug_continue_or_start", []) }
                    IconButton { icon: "step-over"; tip: "Step Over (F10)"; enabled: dstate === "paused"; opacity: enabled ? 1 : 0.4; onClicked: ide.call("debug_command", ["next"]) }
                    IconButton { icon: "step-into"; tip: "Step Into (F11)"; enabled: dstate === "paused"; opacity: enabled ? 1 : 0.4; onClicked: ide.call("debug_command", ["step"]) }
                    IconButton { icon: "step-out"; tip: "Step Out (Shift+F11)"; enabled: dstate === "paused"; opacity: enabled ? 1 : 0.4; onClicked: ide.call("debug_command", ["out"]) }
                    IconButton { icon: "stop"; tip: "Stop (Shift+F5)"; iconColor: ide.colors.danger; enabled: dstate === "running" || dstate === "paused"; opacity: enabled ? 1 : 0.4; onClicked: ide.call("debug_command", ["stop"]) }
                }
            }
            SectionHeader { id: varHead; Layout.fillWidth: true; title: "Variables"; count: variablesModel.count }
            Repeater {
                model: varHead.expanded ? variablesModel : null
                delegate: RowLayout {
                    required property string name
                    required property string value
                    Layout.fillWidth: true
                    Layout.leftMargin: 22
                    Layout.rightMargin: 10
                    Text { text: name; color: ide.colors.kw; font.family: ide.state.monoFamily; font.pixelSize: 11 }
                    Text { Layout.fillWidth: true; text: value; color: ide.colors.fg_dim; font.family: ide.state.monoFamily; font.pixelSize: 11; elide: Text.ElideRight }
                }
            }
            SectionHeader { id: stackHead; Layout.fillWidth: true; title: "Call Stack"; count: callStackModel.count }
            Repeater {
                model: stackHead.expanded ? callStackModel : null
                delegate: Item {
                    required property string file
                    required property string name
                    required property int line
                    required property string func
                    Layout.fillWidth: true
                    Layout.preferredHeight: 20
                    Text {
                        anchors.fill: parent; anchors.leftMargin: 22
                        text: func + "   " + name + ":" + line
                        color: ide.colors.fg; font.pixelSize: 11; elide: Text.ElideRight
                    }
                    TapHandler { onTapped: ide.call("open_problem", [file, line, 0]) }
                }
            }
            SectionHeader { id: bpHead; Layout.fillWidth: true; title: "Breakpoints"; count: breakpointsModel.count }
            Repeater {
                model: bpHead.expanded ? breakpointsModel : null
                delegate: RowLayout {
                    required property string path
                    required property string name
                    required property int line
                    Layout.fillWidth: true
                    Layout.leftMargin: 22
                    Layout.rightMargin: 8
                    Rectangle { width: 8; height: 8; radius: 4; color: "#e51400" }
                    Text {
                        Layout.fillWidth: true; text: name + ":" + line; color: ide.colors.fg; font.pixelSize: 11
                        TapHandler { onTapped: ide.call("open_problem", [path, line, 0]) }
                    }
                    IconButton { width: 18; height: 18; iconSize: 10; icon: "close"; onClicked: ide.call("toggle_breakpoint", [path, line]) }
                }
            }
        }
    }
}
