import QtQuick
import QtQuick.Controls.Basic

// Themed push button. primary = accent fill.
Button {
    id: b
    property bool primary: false
    property bool danger: false
    implicitHeight: 30
    font.pixelSize: 12
    hoverEnabled: true
    contentItem: Text {
        text: b.text
        color: b.primary ? (ide.state.theme === "white" ? "#ffffff" : ide.colors.editor)
             : b.danger ? ide.colors.danger : b.flat ? ide.colors.fg_faint : ide.colors.fg
        font: b.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        opacity: b.enabled ? 1 : 0.5
    }
    background: Rectangle {
        radius: 10
        color: b.primary ? ide.colors.accent
             : b.flat ? (b.hovered ? ide.colors.hover : "transparent")
             : (b.hovered ? ide.colors.accent_hover : ide.colors.accent_btn)
        border.color: b.primary || b.flat ? "transparent" : ide.colors.border
        opacity: b.primary && b.hovered ? 0.88 : 1
        Behavior on color { ColorAnimation { duration: 110 } }
    }
}
