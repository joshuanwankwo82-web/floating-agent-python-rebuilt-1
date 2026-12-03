import QtQuick
import QtWebEngine

// One tab: a Chromium page. It reports its state to the backend and runs the
// backend's commands (load, back, run a script for Friday, screenshot ...).
Item {
    id: tab
    required property int tabId
    required property string startUrl
    required property var profile          // the shared, persistent "Friday" profile
    readonly property alias view: view
    signal linkHovered(string url)

    function report() {
        backend.reportState(tab.tabId, {
            title: view.title, url: view.url.toString(), loading: view.loading,
            progress: view.loadProgress, icon: view.icon.toString(),
            canGoBack: view.canGoBack, canGoForward: view.canGoForward
        })
    }
    function statusName(s) {
        return s === WebEngineView.LoadStartedStatus ? "started"
             : s === WebEngineView.LoadSucceededStatus ? "succeeded"
             : s === WebEngineView.LoadFailedStatus ? "failed" : "stopped"
    }

    function run(req, action, arg) {
        switch (action) {
        case "load": view.url = arg; backend.reply(req, true, ""); break
        case "back": view.goBack(); backend.reply(req, true, ""); break
        case "forward": view.goForward(); backend.reply(req, true, ""); break
        case "reload": view.reload(); backend.reply(req, true, ""); break
        case "stop": view.stop(); backend.reply(req, true, ""); break
        case "focus": view.forceActiveFocus(); backend.reply(req, view.activeFocus, ""); break
        case "zoomIn": view.zoomFactor = Math.min(5, view.zoomFactor + 0.1); backend.reply(req, true, view.zoomFactor); break
        case "zoomOut": view.zoomFactor = Math.max(0.3, view.zoomFactor - 0.1); backend.reply(req, true, view.zoomFactor); break
        case "zoomReset": view.zoomFactor = 1.0; backend.reply(req, true, 1.0); break
        case "js":
            view.runJavaScript(arg, function(result) {
                backend.reply(req, true, result === undefined ? null : result)
            })
            break
        case "grab":
            view.grabToImage(function(result) { backend.reply(req, result.saveToFile(arg), arg) })
            break
        default:
            backend.reply(req, false, "unknown action " + action)
        }
    }

    Connections {
        target: backend
        function onTabCommand(id, req, action, arg) { if (id === tab.tabId) tab.run(req, action, arg) }
    }

    WebEngineView {
        id: view
        objectName: "webView"
        anchors.fill: parent
        profile: tab.profile
        settings.fullScreenSupportEnabled: true
        settings.focusOnNavigationEnabled: true
        settings.scrollAnimatorEnabled: true

        onTitleChanged: Qt.callLater(tab.report)
        onUrlChanged: Qt.callLater(tab.report)
        onIconChanged: Qt.callLater(tab.report)
        onLoadProgressChanged: Qt.callLater(tab.report)
        onCanGoBackChanged: Qt.callLater(tab.report)
        onCanGoForwardChanged: Qt.callLater(tab.report)
        onLoadingChanged: function(request) {
            tab.report()
            backend.reportLoad(tab.tabId, tab.statusName(request.status), request.url.toString(),
                               request.errorString || "")
        }
        onJavaScriptConsoleMessage: function(level, message, lineNumber, sourceID) {
            backend.reportConsole(tab.tabId, level, message, lineNumber, sourceID)
        }
        onLinkHovered: function(hoveredUrl) { tab.linkHovered(hoveredUrl.toString()) }
        onNewWindowRequested: function(request) {
            const background = request.destination === WebEngineNewWindowRequest.InNewBackgroundTab
            const id = backend.newTab("", !background)
            const target = win.viewFor(id)
            if (target) request.openIn(target)
            else backend.load(id, request.requestedUrl.toString())
        }
        onFullScreenRequested: function(request) {
            request.accept()
            win.pageFullScreen = request.toggleOn
        }
        onWindowCloseRequested: backend.closeTab(tab.tabId)
    }

    Component.onCompleted: {
        win.registerView(tab.tabId, view)
        if (tab.startUrl.length) view.url = tab.startUrl
    }
    Component.onDestruction: win.unregisterView(tab.tabId)
}
