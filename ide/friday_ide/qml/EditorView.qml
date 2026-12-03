import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The code editor: line-number gutter, current-line band, TextEdit
// (highlighted by friday_ide/highlighter.py) and the minimap.
Item {
    id: ev
    objectName: "editorView"
    readonly property real lineH: edit.lineCount > 0 && edit.contentHeight > 0
                                  ? edit.contentHeight / edit.lineCount : fm.lineSpacing
    readonly property int curLine: Math.floor(edit.cursorRectangle.y / lineH)
    property alias textEdit: edit
    property alias flick: flick
    // breakpoints of the open file (re-read when they or the tab change)
    readonly property var bpLines: { ide.state.bpVersion; ide.state.currentIndex; return ide.call("breakpoint_lines", []) || [] }
    readonly property string curPath: { ide.state.currentIndex; ide.state.crumb; return ide.call("current_path_str", []) || "" }
    readonly property int pausedLine: ide.state.pausedPath !== "" && ide.state.pausedPath === curPath ? ide.state.pausedLine : 0

    function focusEditor() { edit.forceActiveFocus() }
    function reveal() {
        const r = edit.cursorRectangle
        const top = r.y + edit.topPadding, bottom = top + r.height
        if (top < flick.contentY + lineH) flick.contentY = Math.max(0, top - lineH * 3)
        else if (bottom > flick.contentY + flick.height - lineH)
            flick.contentY = Math.min(Math.max(0, flick.contentHeight - flick.height), bottom - flick.height + lineH * 3)
        const x = r.x + edit.leftPadding
        if (x < flick.contentX + 20) flick.contentX = Math.max(0, x - 60)
        else if (x > flick.contentX + flick.width - 30) flick.contentX = x - flick.width + 60
    }

    Connections {
        target: ide
        function onEditorCommand(name, args) {
            if (name === "reveal") Qt.callLater(ev.reveal)
            else if (name === "scrollTop") { flick.contentY = 0; flick.contentX = 0 }
        }
    }

    FontMetrics { id: fm; font: edit.font }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---- gutter -------------------------------------------------------
        Rectangle {
            id: gutter
            Layout.fillHeight: true
            Layout.preferredWidth: Math.max(3, String(edit.lineCount).length) * fm.averageCharacterWidth + 30
            color: ide.colors.editor
            ListView {
                id: numbers
                anchors.fill: parent
                anchors.topMargin: edit.topPadding
                anchors.rightMargin: 14
                interactive: false
                model: edit.lineCount
                contentY: flick.contentY
                clip: true
                reuseItems: true
                delegate: Item {
                    required property int index
                    width: numbers.width
                    height: ev.lineH
                    Rectangle {
                        x: 4
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(10, ev.lineH - 4); height: width; radius: width / 2
                        color: "#e51400"
                        visible: ev.bpLines.indexOf(index + 1) >= 0
                    }
                    Text {
                        anchors.fill: parent
                        text: index + 1
                        horizontalAlignment: Text.AlignRight
                        verticalAlignment: Text.AlignVCenter
                        font.family: edit.font.family
                        font.pointSize: edit.font.pointSize
                        color: index + 1 === ev.pausedLine ? ide.colors.warn
                             : index === ev.curLine ? ide.colors.gutter_cur : ide.colors.gutter
                    }
                    TapHandler {
                        onTapped: if (ev.curPath !== "") ide.call("toggle_breakpoint", [ev.curPath, index + 1])
                    }
                }
            }
        }

        // ---- text ----------------------------------------------------------
        Flickable {
            id: flick
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: Math.max(width, edit.contentWidth + edit.leftPadding + 80)
            contentHeight: Math.max(height, edit.contentHeight + edit.topPadding + height * 0.6)
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.HorizontalAndVerticalFlick
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded; minimumSize: 0.04 }
            ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }

            Rectangle {                         // current line band
                x: 0
                y: edit.topPadding + ev.curLine * ev.lineH
                width: flick.contentWidth
                height: ev.lineH
                color: ide.colors.cur_line
                visible: edit.activeFocus || edit.selectionStart === edit.selectionEnd
            }

            Rectangle {                         // debugger's paused line
                y: edit.topPadding + (ev.pausedLine - 1) * ev.lineH
                width: flick.contentWidth
                height: ev.lineH
                visible: ev.pausedLine > 0
                color: ide.colors.warn
                opacity: 0.22
            }

            TextEdit {
                id: edit
                onActiveFocusChanged: if (!activeFocus) ide.call("completion_hide", [])
                objectName: "codeEdit"
                width: Math.max(flick.width, contentWidth + leftPadding + 40)
                height: Math.max(flick.height, contentHeight + topPadding)
                topPadding: 6
                leftPadding: 6
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.NoWrap
                font.family: ide.state.monoFamily
                font.pointSize: ide.state.fontPt
                color: ide.colors.text_fg
                selectionColor: ide.colors.sel
                selectedTextColor: ide.colors.fg_bright
                selectByMouse: true
                persistentSelection: true
                readOnly: ide.state.readOnly
                tabStopDistance: fm.averageCharacterWidth * 4
                cursorDelegate: Rectangle {
                    width: 2
                    color: ide.colors.caret
                    visible: edit.activeFocus
                    SequentialAnimation on opacity {
                        running: edit.activeFocus
                        loops: Animation.Infinite
                        PropertyAction { value: 1 }
                        PauseAnimation { duration: 530 }
                        PropertyAction { value: 0 }
                        PauseAnimation { duration: 530 }
                    }
                }
                Component.onCompleted: ide.call("attach_editor", [edit])
                onTextChanged: ide.call("_editor_edited", [])
                onCursorPositionChanged: { ide.call("_cursor_moved", []); ev.reveal() }
                onSelectionStartChanged: ide.call("_cursor_moved", [])
                Keys.onPressed: (event) => {
                    const ctrl = (event.modifiers & Qt.ControlModifier) !== 0
                    const shift = (event.modifiers & Qt.ShiftModifier) !== 0
                    let key = ""
                    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) key = "return"
                    else if (event.key === Qt.Key_Tab) key = "tab"
                    else if (event.key === Qt.Key_Backtab) { key = "tab" }
                    else if (event.key === Qt.Key_Backspace) key = "backspace"
                    const hook = ide.call("completion_key", [event.key, event.text, shift, ctrl])
                    if (hook === true) { event.accepted = true; return }
                    if (ide.call("handle_key", [key, event.text, shift || event.key === Qt.Key_Backtab, ctrl]) === true)
                        event.accepted = true
                }
                WheelHandler {
                    acceptedModifiers: Qt.ControlModifier
                    onWheel: (ev2) => ide.call("zoom", [ev2.angleDelta.y > 0 ? 1 : -1])
                }
            }
        }

        Minimap {
            id: minimap
            Layout.fillHeight: true
            Layout.preferredWidth: 86
            visible: ide.state.minimapVisible
            editor: ev
        }
    }

    FindBar {
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.topMargin: 4
        anchors.rightMargin: (minimap.visible ? minimap.width : 0) + 18
    }
    CompletionPopup {
        x: Math.min(ev.width - width - 8, gutter.width + edit.cursorRectangle.x + edit.leftPadding - flick.contentX)
        y: {
            const below = edit.cursorRectangle.y + edit.topPadding - flick.contentY + ev.lineH + 2
            return below + height > ev.height ? below - height - ev.lineH - 4 : below
        }
    }
}
