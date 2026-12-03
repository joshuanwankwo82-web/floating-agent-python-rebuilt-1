import QtQuick
import QtQuick.Layouts

// Blank editor surface: the shortcut hint (core.EMPTY_HINT).
Item {
    objectName: "emptyState"
    ColumnLayout {
        anchors.centerIn: parent
        spacing: 18
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            width: 56; height: 56; radius: 18
            color: ide.colors.sidebar
            border.color: ide.colors.border
            Icon { anchors.centerIn: parent; width: 24; height: 24; name: "spark"; color: ide.colors.accent }
        }
        Text { Layout.alignment: Qt.AlignHCenter; text: "Friday IDE"; color: ide.colors.fg; font.pixelSize: 18; font.bold: true }
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 260; Layout.preferredHeight: 1
            color: ide.colors.border_soft
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: ide.state.emptyHint
            color: ide.colors.fg_faint
            font.family: ide.state.monoFamily
            font.pixelSize: 12
            lineHeight: 1.6
            horizontalAlignment: Text.AlignLeft
        }
    }
}
