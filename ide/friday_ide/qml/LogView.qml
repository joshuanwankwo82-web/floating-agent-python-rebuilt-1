import QtQuick
import QtQuick.Controls.Basic

// Monospace line list for terminal/output/debug text ({text, tag} rows).
// Follows the end unless the user scrolled up. Right-click: copy / clear.
ListView {
    id: log
    property var lineModel
    property string emptyText: ""
    signal clearRequested()
    model: lineModel
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    reuseItems: true
    property bool follow: true
    onMovementEnded: follow = atYEnd
    onCountChanged: if (follow) Qt.callLater(positionViewAtEnd)
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
    function tagColor(tag) {
        switch (tag) {
        case "err": return ide.colors.term_err
        case "info": return ide.colors.term_info
        case "cwd": return ide.colors.term_cwd
        case "ok": return ide.colors.success
        case "loc": return ide.colors.fg_dim
        default: return ide.colors.text_fg
        }
    }
    delegate: Text {
        required property var model
        width: log.width
        leftPadding: 10
        rightPadding: 10
        text: model.text
        color: log.tagColor(model.tag)
        font.family: ide.state.monoFamily
        font.pointSize: Math.max(8, ide.state.fontPt - 1)
        wrapMode: Text.WrapAnywhere
        textFormat: Text.PlainText
    }
    Text {
        anchors.centerIn: parent
        visible: log.count === 0 && log.emptyText !== ""
        text: log.emptyText
        color: ide.colors.fg_faint
        font.pixelSize: 12
    }
    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: logMenu.popup()
    }
    IdeMenu {
        id: logMenu
        IdeMenuItem {
            text: "Copy All"
            run: () => {
                let out = []
                for (let i = 0; i < log.count; i++) out.push(log.lineModel.get(i).text)
                ide.call("set_clipboard", [out.join("\n")])
            }
        }
        IdeMenuItem { text: "Clear"; run: () => log.clearRequested() }
    }
}
