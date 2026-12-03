import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// OUTPUT: Run / Diagnostics / Debug / Friday channels.
Rectangle {
    color: ide.colors.panel
    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        Row {
            Layout.leftMargin: 8
            Layout.topMargin: 2
            spacing: 4
            Repeater {
                model: ide.state.outputChannels
                delegate: Rectangle {
                    required property string modelData
                    readonly property bool current: ide.state.outputChannel === modelData
                    width: cl.implicitWidth + 16; height: 22; radius: 5
                    color: current ? ide.colors.list_sel : (ch.hovered ? ide.colors.hover : "transparent")
                    Text { id: cl; anchors.centerIn: parent; text: modelData; color: current ? ide.colors.fg : ide.colors.fg_dim; font.pixelSize: 11 }
                    HoverHandler { id: ch }
                    TapHandler { onTapped: ide.call("set_output_channel", [modelData]) }
                }
            }
        }
        LogView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            lineModel: outputModel
            emptyText: "Nothing logged on this channel yet."
            onClearRequested: ide.call("clear_panel", ["output"])
        }
    }
}
