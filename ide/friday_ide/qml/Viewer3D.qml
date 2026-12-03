import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtWebEngine

// Friday's 3D model viewer pane (GLB / glTF / FBX / OBJ), shown when a
// 3D file is open (currentKind === "3d", EditorArea's 4th page).
//
// The rendering happens on a bundled local page (../assets/viewer3d/
// viewer3d.html) running three.js inside this WebEngineView -- the same
// Qt WebEngine stack as Friday's Browser panel, so it works on any
// machine PySide6 supports, with no extra native dependencies. The page
// reports progress through window.__V3D__; the poll below surfaces it
// in the status bar (set_media_info) and in this pane's chrome.
//
// Layout mirrors MediaView.qml: full-bleed viewer + 36px footer bar.
Rectangle {
    id: v3d
    objectName: "viewer3dPane"
    color: ide.colors.editor

    readonly property string modelUrl: ide.state.modelUrl
    readonly property string modelFile: ide.state.modelPath.split(/[\\/]/).pop()
    property string loadState: "idle"   // idle | loading | ready | error
    property string loadError: ""
    property string formatLabel: ""
    property int parts: 0
    property string readyFor: ""        // modelUrl whose ready was reported
    property string lightingJson: "{}"

    onModelUrlChanged: {
        v3d.loadState = modelUrl ? "loading" : "idle"
        v3d.loadError = ""
        v3d.parts = 0
        v3d.formatLabel = ""
        v3d.readyFor = ""
        v3d.lightingJson = "{}"
    }

    WebEngineView {
        id: view
        objectName: "viewer3dWeb"
        anchors.fill: parent
        anchors.bottomMargin: 36
        visible: v3d.loadState !== "error"
        url: v3d.modelUrl
             ? Qt.resolvedUrl("../assets/viewer3d/viewer3d.html")
               + "?model=" + encodeURIComponent(v3d.modelUrl)
               + "&name=" + encodeURIComponent(v3d.modelFile)
               + "&bg=" + encodeURIComponent(ide.colors.editor || "#1e1e1e")
             : ""
    }

    // the page's progress -> this pane + the status bar
    Timer {
        interval: 350
        running: view.url.toString() !== ""
        repeat: true
        onTriggered: view.runJavaScript(
            "window.__V3D__ ? JSON.stringify(window.__V3D__) : 'null'",
            function (r) {
                var s = null
                try { s = JSON.parse(String(r)) } catch (e) { return }
                if (!s) return
                // a stale report from the PREVIOUS model's in-flight
                // callback must not touch the current pane/buffer
                if (s.name !== "" && s.name !== v3d.modelFile) return
                v3d.formatLabel = s.format || ""
                v3d.parts = s.parts || 0
                if (s.lighting) v3d.lightingJson = JSON.stringify(s.lighting)
                if (s.status === "ready" && v3d.readyFor !== v3d.modelUrl) {
                    v3d.readyFor = v3d.modelUrl
                    v3d.loadState = "ready"
                    ide.call("set_media_info", ["3D · " + v3d.parts
                              + (v3d.parts === 1 ? " part" : " parts")
                              + (v3d.formatLabel ? " · " + v3d.formatLabel : "")])
                } else if (s.status === "ready") {
                    v3d.loadState = "ready"
                } else if (s.status === "error") {
                    v3d.loadState = "error"
                    v3d.loadError = s.error || "the model could not be opened"
                    ide.call("set_media_info", ["3D · failed to load"])
                } else if (s.status === "loading"
                           && v3d.loadState === "idle") {
                    v3d.loadState = "loading"
                }
            })
    }

    // ---- loading ----------------------------------------------------------
    Text {
        anchors.centerIn: parent
        visible: v3d.loadState === "loading"
        text: "Loading 3D model…"
        color: ide.colors.fg_dim
        font.pixelSize: 13
    }

    // ---- error card (mirrors the PDF pane's fallback) ----------------------
    ColumnLayout {
        anchors.centerIn: parent
        visible: v3d.loadState === "error"
        spacing: 12
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "Can't open this 3D model."
            color: ide.colors.fg
            font.pixelSize: 14
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            visible: v3d.loadError !== ""
            text: v3d.loadError
            color: ide.colors.fg_dim
            font.pixelSize: 12
            width: Math.min(parent.width - 80, 460)
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 8
            FlatButton { text: "Try again"; primary: true; onClicked: { v3d.loadState = "loading"; v3d.loadError = ""; view.reload() } }
            FlatButton { text: "Open with the system viewer"; onClicked: ide.call("open_externally", []) }
        }
    }

    // ---- footer bar ----------------------------------------------------------
    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 36
        color: ide.colors.panel
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 10
            spacing: 8
            Text {
                text: v3d.modelFile
                color: ide.colors.fg
                font.pixelSize: 12
                elide: Text.ElideMiddle
                Layout.fillWidth: true
            }
            Text {
                text: v3d.loadState === "ready"
                      ? (v3d.parts + (v3d.parts === 1 ? " part" : " parts")
                         + (v3d.formatLabel ? " · " + v3d.formatLabel : ""))
                      : (v3d.loadState === "loading" ? "loading…" : "")
                color: ide.colors.fg_dim
                font.pixelSize: 12
            }
            IconButton { icon: "refresh"; tip: "Reload the model"; onClicked: view.reload() }
            IconButton { icon: "external"; tip: "Open with the system viewer"; onClicked: ide.call("open_externally", []) }
        }
    }
}
