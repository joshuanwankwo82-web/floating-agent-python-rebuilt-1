import QtQuick
import QtQuick.Layouts

// EXTENSIONS: built-in IDE capabilities overview.
Item {
    ColumnLayout {
        x: 16
        width: parent.width - 32
        spacing: 8
        Item { height: 4 }
        Text { text: "BUILT-IN"; color: ide.colors.fg_dim; font.pixelSize: 10; font.bold: true }
        Repeater {
            model: ["Python & Syntax", "Run & Debugger", "Git & GitHub", "Live Web Preview", "3D Asset Viewer"]
            delegate: Rectangle {
                required property string modelData
                Layout.fillWidth: true
                height: 40
                radius: 9
                color: ide.colors.input
                Row {
                    anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
                    spacing: 9
                    Rectangle { width: 7; height: 7; radius: 3.5; color: ide.colors.success; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: modelData; color: ide.colors.fg; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                }
            }
        }
    }
}
