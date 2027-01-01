import QtQuick
import Platform

// The widgets where the system has no place for them (macOS and Windows): one window each, on the desktop behind everything else. Desk (widgets.py) keeps where they are.
Instantiator {
    model: Desk.kinds
    delegate: Loader { // a window costs memory even while it's hidden, so there's only one for each widget that's on
        id: holder
        required property var modelData
        active: Desk.shown.includes(modelData.key)
        sourceComponent: Window {
            id: win
            readonly property string kind: holder.modelData.key
            property point from
            property bool moving: false
            transientParent: null; color: "transparent"; title: "cc-notch " + holder.modelData.name
            flags: Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint | (kind === "todo" ? 0 : Qt.WindowDoesNotAcceptFocus) // only to-dos are typed
            function sync() { if (!moving) { const p = Desk.spot(kind); width = p.w; height = p.h; x = p.x; y = p.y } }
            Component.onCompleted: { sync(); card.now = JSON.parse(Desk.text(kind)); visible = true; Desk.settle(win) }
            Connections { target: Desk; function onChanged() { win.sync() } function onTold(kind) { if (kind === win.kind) card.now = JSON.parse(Desk.text(kind)) } }
            Card { id: card; anchors.fill: parent; kind: win.kind; movable: true
                accent: !now || !now.accent ? Look.accent : now.accent === "system" ? Look.system : now.accent; system: Look.system; font: now && now.font || Look.font
                onAct: (what, arg) => Desk.do(win.kind, what, arg)
                onGrabbed: { win.from = Desk.pointer(); win.from.x -= win.x; win.from.y -= win.y; win.moving = true }
                onDragged: if (win.moving) { const p = Desk.pointer(); win.x = p.x - win.from.x; win.y = p.y - win.from.y }
                onDropped: if (win.moving) { win.moving = false; Desk.place(win.kind, win.x, win.y) } }
        }
    }
}
