import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.workspace.dbus as DBus

// A Plasma widget. plasmoids.py puts the kind in and copies Card.qml, DotClock.qml and Glyph.qml beside it. It asks the notch what to show, and the notch answers when there's something new (Widgets in plat_linux.py).
PlasmoidItem {
    id: root
    readonly property string kind: "@KIND@"
    property var now: null
    property var asked: null
    readonly property color accent: !now || !now.accent ? "#0a84ff" : now.accent === "system" ? Kirigami.Theme.highlightColor : now.accent
    readonly property string usual: ["SF Pro Text", "SF Pro", "Inter", "Inter Variable"].find(f => Qt.fontFamilies().includes(f)) || Kirigami.Theme.defaultFont.family // as in linux/Platform/Look.qml
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: Plasmoid.formFactor === PlasmaCore.Types.Planar ? fullRepresentation : compactRepresentation
    toolTipSubText: !now ? "" : kind === "music" && now.title ? now.title + " – " + now.artist : ""

    function call(member, args) { return DBus.SessionBus.asyncCall({ service: "com.circuitcamel.ccnotch", path: "/Widgets", iface: "com.circuitcamel.ccnotch.Widgets", member: member, arguments: args.map(a => new DBus.string(a)), signature: "(" + "s".repeat(args.length) + ")" }) }
    function ask() {
        if (asked) return
        const reply = call("Read", [kind, now ? now.v : ""]); asked = reply
        reply.finished.connect(() => {
            if (reply !== asked) return
            asked = null
            if (reply.isError) { now = null; again.start() } else { const said = JSON.parse(reply.value); if (!now || said.v !== now.v) now = said; Qt.callLater(ask) }
        })
    }
    Component.onCompleted: ask()
    Timer { id: again; interval: 30000; onTriggered: root.ask() }
    DBus.DBusServiceWatcher { busType: DBus.BusType.Session; watchedService: "com.circuitcamel.ccnotch"; onRegisteredChanged: if (registered) { again.stop(); root.ask() } }

    compactRepresentation: MouseArea { onClicked: root.expanded = !root.expanded
        Glyph { anchors.centerIn: parent; width: Math.min(parent.width, parent.height) * .8; height: width; tint: Kirigami.Theme.textColor; source: Plasmoid.icon } }
    fullRepresentation: Card { kind: root.kind; now: root.now; accent: root.accent; system: Kirigami.Theme.highlightColor; font: root.now && root.now.font || root.usual
        Layout.preferredWidth: implicitWidth; Layout.preferredHeight: implicitHeight; Layout.minimumWidth: list ? 240 : implicitWidth; Layout.minimumHeight: implicitHeight - (list ? 120 : 0)
        onAct: (what, arg) => root.call("Do", [root.kind, what, arg]) }
}
