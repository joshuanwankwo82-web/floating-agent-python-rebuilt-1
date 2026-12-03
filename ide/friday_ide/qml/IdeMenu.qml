import QtQuick
import QtQuick.Controls.Basic

// Themed popup menu (menu bar + context menus), styled like the Chat
// panel's popups: radius 12, surface fill, soft scale-in.
Menu {
    id: m
    padding: 6
    implicitWidth: 268
    background: Rectangle {
        implicitWidth: 248
        radius: 12
        color: ide.colors.panel
        border.color: ide.colors.border
    }
    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120; easing.type: Easing.OutCubic }
            NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: 140; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 80 } }
}
