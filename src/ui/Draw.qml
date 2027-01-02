import QtQuick
import QtQuick.Layouts
import Platform

// An endless page to draw on, on blueprint, dark or white paper. Drag to draw; drag with the right button (or Space held) to move around; the wheel zooms.
// Strokes are kept in page units, so moving and zooming never change them. Rooms (rooms.py) saves them a moment after the last change.
Window {
    id: room
    width: 1100; height: 720; minimumWidth: 640; minimumHeight: 420; visible: true; title: "Draw"; color: paper.back
    property var strokes: []          // {c: colour, w: width, p: [x, y, x, y, …]}
    // However much is drawn, it stays light: one stroke has at most `longest` points (then a new one starts), the page at most `most`
    // points in all, the stroke being drawn is painted on its own, and only what's in view is painted
    readonly property int longest: 3000
    readonly property int most: 300000
    property int points: 0
    readonly property bool full: points >= most
    function count() { let n = 0; for (const s of strokes) n += s.p.length / 2; points = n }
    onStrokesChanged: count()
    property var undone: []
    property string paperKind: "blueprint"
    property color pen: "white"
    property real size: 3
    property bool rubber: false
    property real ox: 0; property real oy: 0; property real zoom: 1
    property bool panning: false
    readonly property var papers: ({ blueprint: { back: "#123c6b", line: "#2a5a8f", ink: "white" }, dark: { back: "#141417", line: "#26262b", ink: "white" }, white: { back: "#fbfaf7", line: "#e4e2dc", ink: "#1b1b1f" } })
    readonly property var paper: papers[paperKind]
    readonly property var inks: paperKind === "white" ? ["#1b1b1f", "#d64545", "#2f7bf6", "#1f9d55", "#e8a33d", "#8a4fd8"] : ["white", "#ff7a7a", "#7ab8ff", "#6fe0a0", "#ffd166", "#c9a7ff"]
    function save() { keep.restart() }
    Timer { id: keep; interval: 1000; onTriggered: Rooms.keepDrawing(JSON.stringify({ paper: room.paperKind, strokes: room.strokes, ox: room.ox, oy: room.oy, zoom: room.zoom })) }
    onClosing: { keep.stop(); Rooms.keepDrawing(JSON.stringify({ paper: paperKind, strokes: strokes, ox: ox, oy: oy, zoom: zoom })) }
    Component.onCompleted: { let d = {}; try { d = JSON.parse(Rooms.drawing()) } catch (e) {}
        if (Array.isArray(d.strokes)) strokes = d.strokes.filter(s => s && Array.isArray(s.p) && s.p.length >= 2 && s.p.length % 2 === 0 && s.p.length <= 2 * longest && typeof s.c === "string" && s.w > 0 && s.w <= 60); if (d.paper && papers[d.paper]) paperKind = d.paper; ox = d.ox || 0; oy = d.oy || 0; zoom = d.zoom || 1; pen = paper.ink; requestActivate() }
    onPaperKindChanged: { if (!inks.includes(String(pen))) pen = paper.ink; ink.requestPaint(); save() }

    // the lines of the paper, moving with it
    Canvas { id: grid; anchors.fill: parent
        onPaint: { const g = getContext("2d"); g.reset(); const step = 32 * room.zoom; if (step < 6) return
            g.strokeStyle = room.paper.line; g.lineWidth = 1; g.beginPath()
            for (let x = ((room.ox * room.zoom) % step + step) % step; x < width; x += step) { g.moveTo(Math.round(x) + .5, 0); g.lineTo(Math.round(x) + .5, height) }
            for (let y = ((room.oy * room.zoom) % step + step) % step; y < height; y += step) { g.moveTo(0, Math.round(y) + .5); g.lineTo(width, Math.round(y) + .5) }
            g.stroke() } }
    function box(s) { // where a stroke is, worked out once
        if (s.b) return s.b; let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity
        for (let i = 0; i < s.p.length; i += 2) { a = Math.min(a, s.p[i]); c = Math.max(c, s.p[i]); b = Math.min(b, s.p[i + 1]); d = Math.max(d, s.p[i + 1]) }
        return Object.defineProperty(s, "b", { value: [a - s.w, b - s.w, c + s.w, d + s.w], enumerable: false }).b }
    function inView(s) { const b = box(s), l = -ox, t = -oy, r = l + width / zoom, u = t + height / zoom; return b[2] >= l && b[0] <= r && b[3] >= t && b[1] <= u }
    Canvas { id: ink; anchors.fill: parent; antialiasing: true; renderStrategy: Canvas.Cooperative
        function line(g, s) { if (s.p.length < 2) return
            g.strokeStyle = s.c; g.lineWidth = s.w * room.zoom; g.lineCap = "round"; g.lineJoin = "round"; g.beginPath()
            g.moveTo((s.p[0] + room.ox) * room.zoom, (s.p[1] + room.oy) * room.zoom)
            if (s.p.length === 2) g.lineTo((s.p[0] + room.ox) * room.zoom + .1, (s.p[1] + room.oy) * room.zoom)
            for (let i = 2; i < s.p.length; i += 2) g.lineTo((s.p[i] + room.ox) * room.zoom, (s.p[i + 1] + room.oy) * room.zoom)
            g.stroke() }
        onPaint: { const g = getContext("2d"); g.reset(); for (const s of room.strokes) if (room.inView(s)) line(g, s) } }
    Canvas { id: wet; anchors.fill: parent; antialiasing: true // only the stroke being drawn, so drawing doesn't paint everything again
        onPaint: { const g = getContext("2d"); g.reset(); if (hand.now) ink.line(g, hand.now) } }
    Timer { id: later; interval: 16; onTriggered: ink.requestPaint() } // moving around paints at most once a frame
    function repaint() { if (!later.running) later.start() }
    onOxChanged: { grid.requestPaint(); repaint() }
    onOyChanged: { grid.requestPaint(); repaint() }
    onZoomChanged: { grid.requestPaint(); repaint() }
    onWidthChanged: grid.requestPaint()
    onHeightChanged: grid.requestPaint()

    MouseArea { id: hand; anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton; hoverEnabled: true
        property var now: null; property point last
        cursorShape: room.panning || pressedButtons & (Qt.RightButton | Qt.MiddleButton) ? Qt.ClosedHandCursor : Qt.CrossCursor
        function page(m) { return [m.x / room.zoom - room.ox, m.y / room.zoom - room.oy] }
        function erase(m) { const [x, y] = page(m), r = 10 / room.zoom; const kept = room.strokes.filter(s => { for (let i = 0; i < s.p.length; i += 2) if (Math.abs(s.p[i] - x) < r + s.w / 2 && Math.abs(s.p[i + 1] - y) < r + s.w / 2) return false; return true })
            if (kept.length !== room.strokes.length) { room.undone = []; room.strokes = kept; ink.requestPaint(); room.save() } }
        onPressed: m => { last = Qt.point(m.x, m.y); if (m.button !== Qt.LeftButton || room.panning) return
            if (room.rubber) return erase(m)
            if (room.full) return; now = { c: String(room.pen), w: room.size, p: page(m) }; wet.requestPaint() }
        onPositionChanged: m => { if (!pressed) return
            if (pressedButtons & (Qt.RightButton | Qt.MiddleButton) || room.panning) { room.ox += (m.x - last.x) / room.zoom; room.oy += (m.y - last.y) / room.zoom; last = Qt.point(m.x, m.y); return }
            if (room.rubber) return erase(m)
            if (now && Math.hypot(m.x - last.x, m.y - last.y) > 1.5) { const at = page(m); now.p.push(Math.round(at[0] * 10) / 10, Math.round(at[1] * 10) / 10); last = Qt.point(m.x, m.y)
                if (now.p.length >= 2 * room.longest || room.points + now.p.length / 2 >= room.most) { const end = now.p.slice(-2); finish(); if (!room.full) now = { c: String(room.pen), w: room.size, p: end } }
                wet.requestPaint() } }
        function finish() { if (!now) return; room.strokes = room.strokes.concat([now]); room.undone = []; now = null; ink.requestPaint(); wet.requestPaint(); room.save() }
        onReleased: m => { if (now) finish(); else if (m.button !== Qt.LeftButton || room.panning) room.save() }
        onWheel: w => { const before = page(w), f = Math.pow(1.0015, w.angleDelta.y); room.zoom = Math.max(.15, Math.min(6, room.zoom * f))
            room.ox = w.x / room.zoom - before[0]; room.oy = w.y / room.zoom - before[1]; room.save() } }

    Item { focus: true; anchors.fill: parent
        Keys.onPressed: e => { if (e.key === Qt.Key_Space && !e.isAutoRepeat) room.panning = true
            else if (e.matches(StandardKey.Undo)) undo(); else if (e.matches(StandardKey.Redo)) redo() }
        Keys.onReleased: e => { if (e.key === Qt.Key_Space && !e.isAutoRepeat) room.panning = false } }
    function undo() { if (!strokes.length) return; undone = undone.concat([strokes[strokes.length - 1]]); strokes = strokes.slice(0, -1); ink.requestPaint(); save() }
    function redo() { if (!undone.length) return; strokes = strokes.concat([undone[undone.length - 1]]); undone = undone.slice(0, -1); ink.requestPaint(); save() }

    // the bar along the top
    Rectangle { id: bar; anchors.horizontalCenter: parent.horizontalCenter; y: 14; height: 48; width: tools.implicitWidth + 20; radius: 24; color: "#e6101012"; border.color: "#2a2a30"
        RowLayout { id: tools; anchors.centerIn: parent; spacing: 6
            Repeater { model: [["Blueprint", "blueprint"], ["Dark", "dark"], ["White", "white"]]
                Chip { required property var modelData; text: modelData[0]; lit: room.paperKind === modelData[1]; onHit: room.paperKind = modelData[1] } }
            Rectangle { width: 1; height: 24; color: "#333" }
            Repeater { model: room.inks
                Rectangle { required property var modelData; width: 24; height: 24; radius: 12; color: modelData; border.width: !room.rubber && String(room.pen) === String(modelData) ? 3 : 1; border.color: !room.rubber && String(room.pen) === String(modelData) ? Look.accent : "#55555c"
                    TapHandler { onTapped: { room.pen = parent.modelData; room.rubber = false } } HoverHandler { cursorShape: Qt.PointingHandCursor } } }
            Rectangle { width: 1; height: 24; color: "#333" }
            Repeater { model: [2, 4, 9]
                Rectangle { required property var modelData; width: 28; height: 28; radius: 14; color: room.size === modelData ? "#3a3a42" : "transparent"
                    Rectangle { anchors.centerIn: parent; width: parent.modelData + 3; height: width; radius: width / 2; color: "white" }
                    TapHandler { onTapped: room.size = parent.modelData } HoverHandler { cursorShape: Qt.PointingHandCursor } } }
            Chip { text: "Rubber"; lit: room.rubber; onHit: room.rubber = !room.rubber }
            Rectangle { width: 1; height: 24; color: "#333" }
            Chip { text: "Undo"; dim: !room.strokes.length; onHit: room.undo() }
            Chip { text: "Middle"; onHit: { room.ox = 0; room.oy = 0; room.zoom = 1; room.save() } }
            Chip { text: "Save picture"; onHit: ink.grabToImage(r => Rooms.saveImage(r)) }
            Chip { text: sure ? "Really clear?" : "Clear"; property bool sure: false; warn: sure; dim: !room.strokes.length
                onHit: { if (!room.strokes.length) return; if (!sure) { sure = true; forget.restart(); return } sure = false; room.undone = room.strokes.slice().reverse(); room.strokes = []; ink.requestPaint(); room.save() }
                Timer { id: forget; interval: 3000; onTriggered: parent.sure = false } } } }
    Rectangle { visible: room.full; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; margins: 14 } width: fullText.implicitWidth + 28; height: 30; radius: 15; color: "#e6d64545"
        Text { id: fullText; anchors.centerIn: parent; text: "This page is full. Rub some out, or save it as a picture and clear it"; color: "white"; font.pixelSize: 12; font.family: Look.font } }
    Text { anchors { left: parent.left; bottom: parent.bottom; margins: 14 } text: "Right-drag or hold Space to move  ·  wheel to zoom  ·  " + Math.round(room.zoom * 100) + "%"; color: room.paperKind === "white" ? "#8a8a90" : "#9ab"; font.family: Look.font; font.pixelSize: 12 }

}
