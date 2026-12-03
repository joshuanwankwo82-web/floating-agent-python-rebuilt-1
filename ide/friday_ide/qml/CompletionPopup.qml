import QtQuick
import QtQuick.Controls.Basic

// Autocomplete list under the caret (Up/Down, Enter/Tab, Esc).
Rectangle {
    id: cp
    visible: ide.state.completionVisible && completionModel.count > 0
    width: 240
    height: Math.min(8, completionModel.count) * 22 + 8
    radius: 6
    color: ide.colors.panel
    border.color: ide.colors.border
    z: 30
    ListView {
        id: lv
        anchors.fill: parent
        anchors.margins: 4
        clip: true
        model: completionModel
        currentIndex: ide.state.completionIndex
        onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
        delegate: Rectangle {
            required property int index
            required property string word
            required property string kind
            width: lv.width
            height: 22
            radius: 4
            color: index === ide.state.completionIndex ? ide.colors.list_sel : "transparent"
            Row {
                anchors.verticalCenter: parent.verticalCenter
                x: 6
                spacing: 8
                Text { text: kind === "kw" ? "K" : "W"; color: kind === "kw" ? ide.colors.kw : ide.colors.fg_faint; font.pixelSize: 10; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
                Text { text: word; color: ide.colors.fg; font.family: ide.state.monoFamily; font.pixelSize: 12 }
            }
            TapHandler { onTapped: ide.call("completion_accept", [index]) }
        }
    }
}
