import QtQuick

// Bold line icons drawn with Canvas (no image assets, any theme colour).
// The default stroke (2.0 on a 20-unit artboard) is heavier than a typical
// hairline icon set, so the rail, tabs and buttons read clearly, matching
// the weight of the Chat / Settings / Browser panels' icons.
Canvas {
    id: icon
    property string name: "files"
    property color color: "#cccccc"
    property real stroke: 2.0
    implicitWidth: 20
    implicitHeight: 20
    onNameChanged: requestPaint()
    onColorChanged: requestPaint()
    onWidthChanged: requestPaint()
    onStrokeChanged: requestPaint()
    antialiasing: true

    onPaint: {
        const g = getContext("2d")
        g.reset()
        const s = Math.min(width, height) / 20
        g.save()
        g.translate((width - 20 * s) / 2, (height - 20 * s) / 2)
        g.scale(s, s)
        g.strokeStyle = icon.color
        g.fillStyle = icon.color
        g.lineWidth = icon.stroke
        g.lineCap = "round"
        g.lineJoin = "round"
        g.beginPath()
        switch (name) {
        case "files":
            g.moveTo(5, 2.5); g.lineTo(12, 2.5); g.lineTo(16, 6.5); g.lineTo(16, 17.5)
            g.lineTo(5, 17.5); g.closePath(); g.moveTo(12, 2.5); g.lineTo(12, 6.5); g.lineTo(16, 6.5)
            break
        case "search":
            g.arc(8.5, 8.5, 5.5, 0, Math.PI * 2); g.moveTo(12.5, 12.5); g.lineTo(17, 17)
            break
        case "git":
            g.arc(6, 4.5, 2, 0, Math.PI * 2); g.moveTo(8, 15.5); g.arc(6, 15.5, 2, 0, Math.PI * 2)
            g.moveTo(16, 6.5); g.arc(14, 6.5, 2, 0, Math.PI * 2)
            g.moveTo(6, 6.5); g.lineTo(6, 13.5); g.moveTo(14, 8.5); g.quadraticCurveTo(14, 12, 6, 13)
            break
        case "run":
            g.moveTo(6, 3.5); g.lineTo(16, 10); g.lineTo(6, 16.5); g.closePath()
            break
        case "debug":
            g.moveTo(5.5, 4); g.lineTo(15, 10); g.lineTo(5.5, 16); g.closePath()
            g.moveTo(16.5, 13); g.arc(15, 14.5, 2.2, 0, Math.PI * 2)
            break
        case "extensions":
            g.rect(3, 9, 7, 7); g.rect(10, 9, 7, 7); g.rect(3, 2, 7, 7); g.rect(11.5, 1.5, 6, 6)
            break
        case "chat":
            g.moveTo(3, 4.5); g.lineTo(17, 4.5); g.lineTo(17, 13.5); g.lineTo(9, 13.5)
            g.lineTo(5, 17); g.lineTo(5, 13.5); g.lineTo(3, 13.5); g.closePath()
            break
        case "settings":
            g.arc(10, 10, 3, 0, Math.PI * 2)
            for (let i = 0; i < 8; i++) {
                const a = i * Math.PI / 4
                g.moveTo(10 + Math.cos(a) * 5.5, 10 + Math.sin(a) * 5.5)
                g.lineTo(10 + Math.cos(a) * 7.5, 10 + Math.sin(a) * 7.5)
            }
            break
        case "close":
            g.moveTo(5.5, 5.5); g.lineTo(14.5, 14.5); g.moveTo(14.5, 5.5); g.lineTo(5.5, 14.5)
            break
        case "min":
            g.moveTo(5, 10.5); g.lineTo(15, 10.5)
            break
        case "max":
            g.rect(5, 5, 10, 10)
            break
        case "restore":
            g.rect(4.5, 7, 8.5, 8.5); g.moveTo(7, 7); g.lineTo(7, 4.5); g.lineTo(15.5, 4.5)
            g.lineTo(15.5, 13); g.lineTo(13, 13)
            break
        case "chevron-right":
            g.moveTo(8, 5); g.lineTo(13, 10); g.lineTo(8, 15)
            break
        case "chevron-down":
            g.moveTo(5, 8); g.lineTo(10, 13); g.lineTo(15, 8)
            break
        case "chevron-up":
            g.moveTo(5, 12); g.lineTo(10, 7); g.lineTo(15, 12)
            break
        case "folder":
            g.moveTo(2.5, 5); g.lineTo(8, 5); g.lineTo(9.5, 6.5); g.lineTo(17.5, 6.5)
            g.lineTo(17.5, 15.5); g.lineTo(2.5, 15.5); g.closePath()
            break
        case "folder-open":           // tab back, front flap tilted open
            g.moveTo(2.5, 15.5); g.lineTo(2.5, 5); g.lineTo(8, 5); g.lineTo(9.5, 6.5)
            g.lineTo(15.5, 6.5); g.lineTo(15.5, 9)
            g.moveTo(2.5, 15.5); g.lineTo(5.5, 9); g.lineTo(18, 9); g.lineTo(15, 15.5); g.closePath()
            break
        case "new-file":
            g.moveTo(5, 2.5); g.lineTo(11, 2.5); g.lineTo(15, 6.5); g.lineTo(15, 17.5); g.lineTo(5, 17.5)
            g.closePath(); g.moveTo(10, 9); g.lineTo(10, 15); g.moveTo(7, 12); g.lineTo(13, 12)
            break
        case "new-folder":
            g.moveTo(2.5, 5); g.lineTo(8, 5); g.lineTo(9.5, 6.5); g.lineTo(17.5, 6.5)
            g.lineTo(17.5, 15.5); g.lineTo(2.5, 15.5); g.closePath()
            g.moveTo(10, 8.5); g.lineTo(10, 13.5); g.moveTo(7.5, 11); g.lineTo(12.5, 11)
            break
        case "refresh":
            g.arc(10, 10, 6, -Math.PI * 0.25, Math.PI * 1.45); g.moveTo(14.5, 2.5); g.lineTo(14.5, 6.2)
            g.lineTo(10.8, 6.2)
            break
        case "collapse":
            g.rect(3.5, 3.5, 13, 13); g.moveTo(7, 10); g.lineTo(13, 10)
            break
        case "stop":
            g.rect(5, 5, 10, 10)
            break
        case "stop-solid":
            g.roundedRect(5.2, 5.2, 9.6, 9.6, 2.0, 2.0)
            g.fill()
            g.restore()
            return
        case "terminal":
            g.rect(2.5, 3.5, 15, 13); g.moveTo(6, 8); g.lineTo(9, 10.5); g.lineTo(6, 13)
            g.moveTo(10.5, 13); g.lineTo(14, 13)
            break
        case "trash":
            g.moveTo(4, 5.5); g.lineTo(16, 5.5); g.moveTo(8, 5.5); g.lineTo(8, 3.5); g.lineTo(12, 3.5)
            g.lineTo(12, 5.5); g.moveTo(5.5, 5.5); g.lineTo(6.5, 16.5); g.lineTo(13.5, 16.5); g.lineTo(14.5, 5.5)
            break
        case "plus":
            g.moveTo(10, 4); g.lineTo(10, 16); g.moveTo(4, 10); g.lineTo(16, 10)
            break
        case "dot":
            g.arc(10, 10, 3.5, 0, Math.PI * 2); g.fill()
            break
        case "check":
            g.moveTo(4.5, 10.5); g.lineTo(8.5, 14.5); g.lineTo(15.5, 6)
            break
        case "mic":
            g.rect(7.5, 2.5, 5, 9); g.moveTo(4.5, 9.5); g.quadraticCurveTo(4.5, 15, 10, 15)
            g.quadraticCurveTo(15.5, 15, 15.5, 9.5); g.moveTo(10, 15); g.lineTo(10, 17.5)
            break
        case "send":
            g.moveTo(3, 10); g.lineTo(17, 3); g.lineTo(12, 17); g.lineTo(9.5, 11); g.closePath()
            break
        case "branch":
            g.arc(6, 4.5, 2, 0, Math.PI * 2); g.moveTo(8, 15.5); g.arc(6, 15.5, 2, 0, Math.PI * 2)
            g.moveTo(16, 6.5); g.arc(14, 6.5, 2, 0, Math.PI * 2); g.moveTo(6, 6.5); g.lineTo(6, 13.5)
            g.moveTo(14, 8.5); g.quadraticCurveTo(14, 12, 6, 13)
            break
        case "error":
            g.arc(10, 10, 7, 0, Math.PI * 2); g.moveTo(7.5, 7.5); g.lineTo(12.5, 12.5)
            g.moveTo(12.5, 7.5); g.lineTo(7.5, 12.5)
            break
        case "warning":
            g.moveTo(10, 3); g.lineTo(17.5, 16.5); g.lineTo(2.5, 16.5); g.closePath()
            g.moveTo(10, 8); g.lineTo(10, 11.5); g.moveTo(10, 14); g.lineTo(10, 14.2)
            break
        case "globe":
            g.arc(10, 10, 7, 0, Math.PI * 2); g.moveTo(3, 10); g.lineTo(17, 10)
            g.moveTo(10, 3); g.quadraticCurveTo(5, 10, 10, 17); g.moveTo(10, 3); g.quadraticCurveTo(15, 10, 10, 17)
            break
        case "zoom-in":
            g.arc(8.5, 8.5, 5.5, 0, Math.PI * 2); g.moveTo(12.5, 12.5); g.lineTo(17, 17)
            g.moveTo(6, 8.5); g.lineTo(11, 8.5); g.moveTo(8.5, 6); g.lineTo(8.5, 11)
            break
        case "zoom-out":
            g.arc(8.5, 8.5, 5.5, 0, Math.PI * 2); g.moveTo(12.5, 12.5); g.lineTo(17, 17)
            g.moveTo(6, 8.5); g.lineTo(11, 8.5)
            break
        case "fit":
            g.moveTo(3, 7); g.lineTo(3, 3); g.lineTo(7, 3); g.moveTo(13, 3); g.lineTo(17, 3); g.lineTo(17, 7)
            g.moveTo(17, 13); g.lineTo(17, 17); g.lineTo(13, 17); g.moveTo(7, 17); g.lineTo(3, 17); g.lineTo(3, 13)
            break
        case "external":
            g.moveTo(11, 3.5); g.lineTo(16.5, 3.5); g.lineTo(16.5, 9); g.moveTo(16.5, 3.5); g.lineTo(9, 11)
            g.moveTo(14, 12); g.lineTo(14, 16.5); g.lineTo(3.5, 16.5); g.lineTo(3.5, 6); g.lineTo(8, 6)
            break
        case "step-over":
            g.moveTo(3, 11); g.quadraticCurveTo(10, 1, 17, 11); g.moveTo(17, 6); g.lineTo(17, 11); g.lineTo(12, 11)
            g.moveTo(10, 15.5); g.arc(10, 15.5, 1.5, 0, Math.PI * 2)
            break
        case "step-into":
            g.moveTo(10, 2.5); g.lineTo(10, 11); g.moveTo(6.5, 7.5); g.lineTo(10, 11); g.lineTo(13.5, 7.5)
            g.moveTo(11.5, 15.5); g.arc(10, 15.5, 1.5, 0, Math.PI * 2)
            break
        case "step-out":
            g.moveTo(10, 11); g.lineTo(10, 2.5); g.moveTo(6.5, 6); g.lineTo(10, 2.5); g.lineTo(13.5, 6)
            g.moveTo(11.5, 15.5); g.arc(10, 15.5, 1.5, 0, Math.PI * 2)
            break
        case "download":
            g.moveTo(10, 3); g.lineTo(10, 13); g.moveTo(6, 9); g.lineTo(10, 13); g.lineTo(14, 9)
            g.moveTo(4, 16.5); g.lineTo(16, 16.5)
            break
        case "upload":
            g.moveTo(10, 14); g.lineTo(10, 4); g.moveTo(6, 8); g.lineTo(10, 4); g.lineTo(14, 8)
            g.moveTo(4, 16.5); g.lineTo(16, 16.5)
            break
        case "arrow-up":
            g.moveTo(10, 16); g.lineTo(10, 4); g.moveTo(5, 9); g.lineTo(10, 4); g.lineTo(15, 9)
            break
        case "clip":
            g.moveTo(13.5, 6); g.lineTo(7.5, 12); g.quadraticCurveTo(6, 14, 7.8, 15.2); g.quadraticCurveTo(9.2, 16.2, 10.6, 14.8)
            g.lineTo(16, 9.2); g.quadraticCurveTo(18.6, 6, 16, 3.8); g.quadraticCurveTo(13.4, 1.8, 11, 4.2); g.lineTo(5, 10.4)
            g.quadraticCurveTo(1.8, 14, 4.8, 16.8); g.quadraticCurveTo(7.8, 19.2, 10.8, 16.4)
            break
        case "sync":
            g.arc(10, 10, 6, Math.PI * 1.1, Math.PI * 1.95); g.moveTo(15.6, 4.6); g.lineTo(15.9, 8); g.lineTo(12.6, 7.6)
            g.moveTo(16, 10); g.arc(10, 10, 6, Math.PI * 0.1, Math.PI * 0.95); g.moveTo(4.4, 15.4); g.lineTo(4.1, 12); g.lineTo(7.4, 12.4)
            break
        case "fork":
            g.arc(6, 4.5, 2, 0, Math.PI * 2); g.moveTo(16, 4.5); g.arc(14, 4.5, 2, 0, Math.PI * 2)
            g.moveTo(12, 15.5); g.arc(10, 15.5, 2, 0, Math.PI * 2); g.moveTo(6, 6.5); g.quadraticCurveTo(6, 10, 10, 10)
            g.quadraticCurveTo(14, 10, 14, 6.5); g.moveTo(10, 10); g.lineTo(10, 13.5)
            break
        case "pull-request":
            g.arc(5.5, 4.5, 2, 0, Math.PI * 2); g.moveTo(7.5, 15.5); g.arc(5.5, 15.5, 2, 0, Math.PI * 2)
            g.moveTo(16.5, 15.5); g.arc(14.5, 15.5, 2, 0, Math.PI * 2); g.moveTo(5.5, 6.5); g.lineTo(5.5, 13.5)
            g.moveTo(14.5, 13.5); g.lineTo(14.5, 7); g.quadraticCurveTo(14.5, 4.5, 11.5, 4.5); g.lineTo(9, 4.5)
            g.moveTo(11, 2.5); g.lineTo(9, 4.5); g.lineTo(11, 6.5)
            break
        case "cloud":
            g.moveTo(6, 15.5); g.quadraticCurveTo(2.5, 15.5, 2.5, 12.2); g.quadraticCurveTo(2.5, 9, 6, 9)
            g.quadraticCurveTo(7, 4.5, 11, 4.5); g.quadraticCurveTo(15, 4.5, 15.5, 9); g.quadraticCurveTo(18, 9.5, 18, 12.3)
            g.quadraticCurveTo(18, 15.5, 14.5, 15.5); g.closePath()
            break
        case "spark":                 // Friday's four-point star (filled)
            g.moveTo(10, 2); g.quadraticCurveTo(10.8, 9.2, 18, 10); g.quadraticCurveTo(10.8, 10.8, 10, 18)
            g.quadraticCurveTo(9.2, 10.8, 2, 10); g.quadraticCurveTo(9.2, 9.2, 10, 2); g.closePath(); g.fill()
            break
        case "code":
            g.moveTo(6.5, 5.5); g.lineTo(2.5, 10); g.lineTo(6.5, 14.5)
            g.moveTo(13.5, 5.5); g.lineTo(17.5, 10); g.lineTo(13.5, 14.5)
            g.moveTo(11.3, 3.5); g.lineTo(8.7, 16.5)
            break
        case "output":
            g.moveTo(3.5, 5); g.lineTo(16.5, 5); g.moveTo(3.5, 10); g.lineTo(13, 10)
            g.moveTo(3.5, 15); g.lineTo(9.5, 15)
            break
        case "more":
            g.arc(5, 10, 1.2, 0, Math.PI * 2); g.fill(); g.beginPath(); g.arc(10, 10, 1.2, 0, Math.PI * 2); g.fill()
            g.beginPath(); g.arc(15, 10, 1.2, 0, Math.PI * 2); g.fill()
            break
        case "play-solid":
            g.moveTo(6.2, 4.0); g.lineTo(16.2, 10.0); g.lineTo(6.2, 16.0); g.closePath()
            g.fill()
            g.restore()
            return
        case "thumb-up":
            g.rect(3.0, 9.0, 3.2, 7.5)
            g.moveTo(6.2, 9.5); g.lineTo(9.6, 3.6); g.quadraticCurveTo(11.6, 3.4, 11.6, 5.6)
            g.lineTo(11.2, 8.2); g.lineTo(15.6, 8.2); g.quadraticCurveTo(17.2, 8.4, 16.8, 10.4)
            g.lineTo(15.6, 15.4); g.quadraticCurveTo(15.2, 16.5, 13.8, 16.5); g.lineTo(6.2, 16.5)
            break
        case "thumb-down":
            g.rect(3.0, 3.5, 3.2, 7.5)
            g.moveTo(6.2, 10.5); g.lineTo(9.6, 16.4); g.quadraticCurveTo(11.6, 16.6, 11.6, 14.4)
            g.lineTo(11.2, 11.8); g.lineTo(15.6, 11.8); g.quadraticCurveTo(17.2, 11.6, 16.8, 9.6)
            g.lineTo(15.6, 4.6); g.quadraticCurveTo(15.2, 3.5, 13.8, 3.5); g.lineTo(6.2, 3.5)
            break
        }
        g.stroke()
        g.restore()
    }
}
