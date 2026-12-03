import QtQuick
import QtQuick.Layouts

// "Checking 3 new models…" while just-added (or just-edited) models are being
// checked on their own, then the outcome ("New models: 3 connected") for a
// few seconds. Check all is never needed for a new model.
Rectangle {
    id: chip
    readonly property bool busy: backend.autoChecking > 0
    // theme.* are hex strings; typed colours expose .r/.g/.b for the tints
    readonly property color accentC: theme.accent
    readonly property color okC: theme.success
    readonly property color warnC: theme.warn
    property string shownSummary: ""
    readonly property string label: busy
        ? "Checking " + backend.autoChecking + " new model" + (backend.autoChecking === 1 ? "" : "s") + "\u2026"
        : shownSummary
    readonly property bool allGood: shownSummary.indexOf("not connected") < 0
                                    && shownSummary.indexOf("couldn't") < 0

    visible: opacity > 0.01
    opacity: label.length > 0 ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 220 } }
    Layout.preferredWidth: row.implicitWidth + 20
    Layout.maximumWidth: 360
    implicitHeight: 26
    radius: 13
    color: busy ? Qt.rgba(chip.accentC.r, chip.accentC.g, chip.accentC.b, 0.12)
         : allGood ? Qt.rgba(chip.okC.r, chip.okC.g, chip.okC.b, 0.14)
         : Qt.rgba(chip.warnC.r, chip.warnC.g, chip.warnC.b, 0.14)
    border.width: 1
    border.color: busy ? Qt.rgba(chip.accentC.r, chip.accentC.g, chip.accentC.b, 0.35)
                : allGood ? Qt.rgba(chip.okC.r, chip.okC.g, chip.okC.b, 0.4)
                : Qt.rgba(chip.warnC.r, chip.warnC.g, chip.warnC.b, 0.4)
    Behavior on color { ColorAnimation { duration: 200 } }

    Connections {
        target: backend
        function onAutoCheckChanged() {
            if (backend.autoChecking > 0) { hold.stop(); chip.shownSummary = "" }
            else if (backend.autoSummary.length > 0) { chip.shownSummary = backend.autoSummary; hold.restart() }
        }
    }
    Timer { id: hold; interval: 7000; onTriggered: chip.shownSummary = "" }

    RowLayout {
        id: row
        anchors.centerIn: parent
        width: Math.min(implicitWidth, chip.width - 20)
        spacing: 7
        Item {                                   // spinner while checking, a dot after
            Layout.preferredWidth: 12; Layout.preferredHeight: 12
            Rectangle {
                anchors.centerIn: parent
                visible: !chip.busy
                width: 7; height: 7; radius: 3.5
                color: chip.allGood ? theme.success : theme.warn
            }
            Item {
                anchors.fill: parent
                visible: chip.busy
                RotationAnimation on rotation { running: chip.busy; from: 0; to: 360; duration: 900; loops: Animation.Infinite }
                Repeater {
                    model: 8
                    Rectangle {
                        required property int index
                        width: 2; height: 4; radius: 1
                        x: 5 + 4 * Math.sin(index * Math.PI / 4)
                        y: 4 - 4 * Math.cos(index * Math.PI / 4)
                        rotation: index * 45
                        color: theme.accent
                        opacity: 0.25 + 0.75 * index / 7
                    }
                }
            }
        }
        Text {
            text: chip.label
            color: theme.fg
            font.pixelSize: 11
            elide: Text.ElideRight
            Layout.fillWidth: true
            Layout.maximumWidth: 320
        }
    }
}
