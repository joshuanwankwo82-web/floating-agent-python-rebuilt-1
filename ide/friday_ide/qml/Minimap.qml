import QtQuick

// Code overview at 3 px per line with the visible region marked.
// Click or drag to scroll the editor there.
Rectangle {
    id: mini
    property var editor            // EditorView
    readonly property real rowH: 3
    readonly property var flick: editor.flick
    readonly property real docH: editor.textEdit.lineCount * rowH
    readonly property real viewY: flick.contentY / editor.lineH * rowH
    readonly property real viewH: Math.max(12, flick.height / editor.lineH * rowH)
    // when the overview is taller than the panel, it scrolls with the editor
    readonly property real offset: docH <= height ? 0
        : Math.max(0, Math.min(docH - height,
              (flick.contentY / Math.max(1, flick.contentHeight - flick.height)) * (docH - height)))
    color: ide.colors.editor
    clip: true

    Rectangle { width: 1; height: parent.height; color: ide.colors.border_soft; opacity: 0.6 }

    Timer {
        id: refresh
        interval: 350
        onTriggered: overview.text = editor.textEdit.length > 400000 ? "" : editor.textEdit.text
    }
    Connections {
        target: mini.editor.textEdit
        function onTextChanged() { refresh.restart() }
    }

    Text {
        id: overview
        x: 6
        y: -mini.offset
        width: mini.width - 8
        font.family: ide.state.monoFamily
        font.pixelSize: 2
        lineHeightMode: Text.FixedHeight
        lineHeight: mini.rowH
        color: ide.colors.fg_faint
        textFormat: Text.PlainText
        wrapMode: Text.NoWrap
        clip: true
        renderType: Text.QtRendering
    }

    Rectangle {
        id: viewport
        x: 0
        y: mini.viewY - mini.offset
        width: mini.width
        height: mini.viewH
        color: ide.colors.fg
        opacity: vh.hovered || drag.pressed ? 0.12 : 0.07
    }

    HoverHandler { id: vh }
    MouseArea {
        id: drag
        anchors.fill: parent
        function scrollTo(my) {
            const line = (my + mini.offset - mini.viewH / 2) / mini.rowH
            const maxY = Math.max(0, mini.flick.contentHeight - mini.flick.height)
            mini.flick.contentY = Math.max(0, Math.min(maxY, line * mini.editor.lineH))
        }
        onPressed: (m) => scrollTo(m.y)
        onPositionChanged: (m) => { if (pressed) scrollTo(m.y) }
    }
}
