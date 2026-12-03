import QtQuick
import QtQuick.Layouts

// Collapsible section label inside a card (Chat's "CONVERSATIONS" style):
// bold chevron, small tracked caps, an optional count pill.
Item {
    id: sh
    property string title: ""
    property int count: -1
    property bool expanded: true
    implicitHeight: 28
    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: 6
        anchors.rightMargin: 6
        radius: 8
        color: hov.hovered ? ide.colors.hover : "transparent"
        Behavior on color { ColorAnimation { duration: 110 } }
    }
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 14
        spacing: 6
        Icon {
            Layout.preferredWidth: 12; Layout.preferredHeight: 12
            name: sh.expanded ? "chevron-down" : "chevron-right"
            color: ide.colors.fg_dim
        }
        Text {
            Layout.fillWidth: true
            text: sh.title.toUpperCase()
            color: ide.colors.fg_dim
            font.pixelSize: 11
            font.bold: true
            font.letterSpacing: 0.7
            elide: Text.ElideRight
        }
        Rectangle {
            visible: sh.count > 0
            Layout.preferredHeight: 16
            Layout.preferredWidth: Math.max(18, cnt.implicitWidth + 10)
            radius: 8
            color: ide.colors.accent_btn
            Text { id: cnt; anchors.centerIn: parent; text: sh.count; color: ide.colors.fg_dim; font.pixelSize: 10; font.bold: true }
        }
    }
    HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: sh.expanded = !sh.expanded }
}
