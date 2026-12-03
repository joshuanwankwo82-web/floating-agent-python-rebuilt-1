import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Integrated terminal: output + an input line with history (Up/Down).
Rectangle {
    color: ide.colors.terminal
    property int hidx: -1
    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        LogView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            objectName: "terminalLog"
            lineModel: terminalModel
            onClearRequested: ide.call("clear_terminal", [])
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 8
            Layout.rightMargin: 8
            Layout.bottomMargin: 4
            spacing: 4
            Text {
                text: ide.state.termCwd.split(/[\\/]/).filter(s => s !== "").pop() + " $"
                color: ide.colors.term_cwd
                font.family: ide.state.monoFamily
                font.pointSize: Math.max(8, ide.state.fontPt - 1)
            }
            TextField {
                id: input
                objectName: "terminalInput"
                Layout.fillWidth: true
                color: ide.colors.text_fg
                font.family: ide.state.monoFamily
                font.pointSize: Math.max(8, ide.state.fontPt - 1)
                placeholderText: ide.state.termBusy ? "running… (Ctrl+C to stop)" : "type a command"
                placeholderTextColor: ide.colors.fg_faint
                background: Item { }
                selectByMouse: true
                onAccepted: { ide.call("terminal_submit", [text]); text = ""; hidx = -1 }
                Keys.onUpPressed: {
                    const n = ide.state.historyCount || 0
                    if (n === 0) return
                    hidx = hidx < 0 ? n - 1 : Math.max(0, hidx - 1)
                    text = ide.call("history_item", [hidx])
                }
                Keys.onDownPressed: {
                    const n = ide.state.historyCount || 0
                    if (hidx < 0) return
                    hidx = hidx + 1
                    if (hidx >= n) { hidx = -1; text = "" } else text = ide.call("history_item", [hidx])
                }
                Keys.onPressed: (e) => {
                    if (e.key === Qt.Key_C && (e.modifiers & Qt.ControlModifier) && selectedText === "") {
                        ide.call("interrupt_terminal", []); e.accepted = true
                    }
                }
            }
        }
    }
}
