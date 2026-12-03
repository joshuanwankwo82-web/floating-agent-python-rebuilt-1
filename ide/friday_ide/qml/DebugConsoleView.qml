import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// DEBUG CONSOLE: session transcript + evaluate in the paused frame.
Rectangle {
    color: ide.colors.terminal
    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        LogView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            lineModel: debugModel
            emptyText: "Set breakpoints with F9 (or click the gutter) and press F6 to debug the open .py file."
            onClearRequested: ide.call("clear_panel", ["debug"])
        }
        TextField {
            Layout.fillWidth: true
            Layout.margins: 6
            enabled: ide.state.debugState === "paused"
            placeholderText: enabled ? "Evaluate an expression in the paused frame" : "Evaluation is available while paused"
            placeholderTextColor: ide.colors.fg_faint
            color: ide.colors.text_fg
            font.family: ide.state.monoFamily
            background: Rectangle { radius: 5; color: ide.colors.input; border.color: ide.colors.border_soft }
            onAccepted: { ide.call("debug_eval", [text]); text = "" }
        }
    }
}
