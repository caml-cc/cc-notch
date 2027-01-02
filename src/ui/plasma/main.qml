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
    // The card comes from v<build>/, the folder of the version the notch names: Plasma keeps a file it has loaded until it starts again,
    // so a new version has to be a new file. Without a name, or if that folder isn't there (yet), it's the Card.qml beside this one.
    fullRepresentation: Item {
        readonly property var card: shown.item
        // Its own size and no other, on the desktop as in a panel: the same as macOS's (`family` in Card.qml)
        readonly property real w: card ? card.implicitWidth : 170
        readonly property real h: card ? card.implicitHeight : 170
        Layout.preferredWidth: w; Layout.minimumWidth: w; Layout.maximumWidth: w
        Layout.preferredHeight: h; Layout.minimumHeight: h; Layout.maximumHeight: h
        Loader { id: shown; anchors.fill: parent
            readonly property string build: root.now && /^[0-9a-f]{12}$/.test(String(root.now.build || "")) ? String(root.now.build) : ""
            property string missing: ""
            source: build && build !== missing ? Qt.resolvedUrl("v" + build + "/Card.qml") : Qt.resolvedUrl("Card.qml")
            onStatusChanged: if (status === Loader.Error && build) { const b = build; Qt.callLater(() => missing = b); retry.restart() }
            onLoaded: { item.kind = Qt.binding(() => root.kind); item.now = Qt.binding(() => root.now); item.accent = Qt.binding(() => root.accent); item.system = Qt.binding(() => Kirigami.Theme.highlightColor); item.font = Qt.binding(() => root.now && root.now.font || root.usual) }
            Timer { id: retry; interval: 20000; onTriggered: shown.missing = "" } } // the widgets may be installed after the notch has started
        Connections { target: shown.item; function onAct(what, arg) { root.call("Do", [root.kind, what, arg]) } } }
}
