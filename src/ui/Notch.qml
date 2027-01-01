import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import Platform // Glyph and Look, from ui/<system>/Platform

// The whole notch. Main.qml for each system puts this in a window.
Item {
    id: win
    // A camera housing to wrap around (macOS). Zero means a plain pill.
    property int cutWidth: 0
    property int cutHeight: 0
    property bool pointer: hover.hovered // macOS replaces this, see ui/mac/Main.qml
    readonly property color ink: "#f3eee6"
    readonly property color faint: "#a9a29a"
    readonly property color raised: "#2a2723"
    readonly property color accent: Config.values.accent || Look.accent
    readonly property color accentInk: Config.values.accent ? "#171512" : Look.accentInk // the colours on offer are all light
    readonly property color live: "#5fd08f"
    readonly property color stop: "#e5484d"
    property bool open: false
    property bool peek: false
    property int tab: 0
    property var note: ({ app: "", title: "", text: "" }) // what a peek shows
    property int noteTab: 1
    property bool settling: false // it has just been moved from Settings, so give the pointer time to follow
    readonly property bool low: Config.values.edge === "bottom"
    readonly property var yesNo: [["On", true], ["Off", false]]
    // In the order shown. `page` is the place in the StackLayout below; the settings have no key because they can't be hidden.
    readonly property var tabs: [{ page: 0, key: "music", name: "Music", icon: "view-media-track" }, { page: 1, key: "messages", name: "Messages", icon: "dialog-messages" }, { page: 5, key: "mail", name: "Mail", icon: "mail-message" },
        { page: 2, key: "clipboard", name: "Clipboard", icon: "edit-paste" }, { page: 3, key: "shelf", name: "Shelf", icon: "folder" }, { page: 4, key: "controls", name: "Controls", icon: "adjustlevels" }, { page: 6, key: "", name: "Settings", icon: "configure" }]
    readonly property var shown: tabs.filter(t => has(t.key))
    readonly property int messagesNew: has("messages") ? Messages.unread : 0
    readonly property int mailNew: has("mail") ? Mail.fresh : 0
    readonly property bool song: Config.values.show_song && Music.playing && !!Music.title
    // macOS: content sits in equal wings either side of the housing, and disappears when there's nothing to show
    readonly property bool busy: Discord.inCall || song || messagesNew + mailNew > 0
    readonly property int wing: busy ? Math.max(leftWing.implicitWidth, rightWing.implicitWidth) + 22 : 0
    onPointerChanged: if (pointer) { closer.stop(); opener.start() } else { opener.stop(); if (!files.containsDrag) closer.start() }
    function reshape() { Shape.set(Math.floor(notch.x), Math.floor(notch.y), Math.ceil(notch.width), Math.ceil(notch.height)) }
    function has(key) { return !Config.values.hidden_tabs.includes(key) && (key !== "messages" || Messages.available) }
    function peekAt(items, page) { if (!items.length) return; note = items[0]; noteTab = page; peek = true; peekEnd.restart() }
    function show(i) { if (!shown.some(t => t.page === i)) i = shown[0].page; tab = i; if (i === 1) Messages.read(); if (i === 5) Mail.read(); if (i === 2) Tools.loadClips(); if (i === 4) Tools.loadControls() }

    Connections { target: Messages; function onArrived() { if (win.open && win.tab === 1) Messages.read(); else if (!win.open && win.has("messages") && Config.values.message_peek) win.peekAt(Messages.items, 1) } }
    Connections { target: Mail; function onArrived() { if (win.open && win.tab === 5) Mail.read(); else if (!win.open && win.has("mail") && Config.values.mail_peek) win.peekAt(Mail.items.filter(m => m.new), 5) } }
    Connections { target: Config; function onEdited(key) { if (["screen", "edge", "position"].includes(key)) { win.settling = true; settled.restart(); if (!win.pointer) closer.restart() } } }
    Timer { id: settled; interval: 2500; onTriggered: win.settling = false }
    Timer { id: peekEnd; interval: Config.values.peek_seconds * 1000; onTriggered: win.peek = false }
    Timer { id: opener; interval: Config.values.open_delay; onTriggered: { const m = win.peek; win.peek = false; win.open = true; win.show(m ? win.noteTab : win.tab) } }
    Timer { id: closer; interval: win.settling ? 2500 : Config.values.close_delay; onTriggered: win.open = false }
    Timer { interval: 2500; running: win.open && win.tab === 4; repeat: true; onTriggered: if (!vol.pressed && !sun.pressed) Tools.loadControls() }

    component T: Text { color: win.ink; font.family: Look.font; font.pixelSize: 13; textFormat: Text.PlainText; elide: Text.ElideRight }
    component Btn: Rectangle {
        id: btn
        property string icon
        property string label: ""
        property bool on: false
        property color tint: win.accent
        property int size: 34
        readonly property color fg: on && tint === win.accent ? win.accentInk : win.ink
        signal hit
        implicitWidth: label ? txt.implicitWidth + 26 : size; implicitHeight: size; radius: 11
        opacity: enabled ? 1 : .35
        color: on ? tint : hov.hovered ? Qt.lighter(win.raised, 1.35) : win.raised
        scale: tap.pressed ? .93 : 1
        Behavior on scale { NumberAnimation { duration: 80 } }
        Behavior on color { ColorAnimation { duration: 110 } }
        Glyph { visible: !btn.label; anchors.centerIn: parent; width: 18; height: 18; source: btn.icon; tint: btn.fg }
        T { id: txt; visible: !!btn.label; anchors.centerIn: parent; text: btn.label; color: btn.fg; font.weight: Font.DemiBold }
        HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
        TapHandler { id: tap; onTapped: btn.hit() }
        Accessible.role: Accessible.Button; Accessible.name: label || icon
    }
    component Face: Item {
        id: face
        required property var who
        property int size: 40
        implicitWidth: size; implicitHeight: size
        Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 2.5; border.color: face.who.speaking ? win.live : "transparent"; Behavior on border.color { ColorAnimation { duration: 90 } } }
        Rectangle { id: base; anchors.fill: parent; anchors.margins: 4; radius: width / 2; color: Qt.hsla((Number(String(face.who.id).slice(-3)) % 360) / 360, .32, .36, 1); opacity: face.who.deaf || face.who.mute ? .6 : 1
            T { anchors.centerIn: parent; text: face.who.name.charAt(0).toUpperCase(); font.pixelSize: face.size * .36; font.weight: Font.DemiBold }
            Image { id: pic; anchors.fill: parent; source: face.who.avatar; asynchronous: true; visible: false; sourceSize.width: 64 }
            Rectangle { id: round; anchors.fill: parent; radius: width / 2; visible: false; layer.enabled: true }
            MultiEffect { anchors.fill: parent; source: pic; visible: pic.status === Image.Ready; maskEnabled: true; maskSource: round }
        }
        Rectangle { visible: face.who.mute || face.who.deaf; width: face.size * .42; height: width; radius: width / 2; anchors.right: parent.right; anchors.bottom: parent.bottom; color: win.stop
            Glyph { anchors.centerIn: parent; width: parent.width * .74; height: width; source: face.who.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: "white" } }
    }
    component Track: Item {
        id: track
        property real value: 0
        readonly property bool pressed: drag.pressed
        signal moved(real v)
        implicitHeight: 20
        Rectangle { id: groove; anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 6; radius: 3; color: win.raised
            Rectangle { width: Math.max(6, parent.width * Math.max(0, Math.min(1, track.value))); height: 6; radius: 3; color: win.accent } }
        MouseArea { id: drag; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; function go(x) { track.moved(Math.max(0, Math.min(1, x / width))) } onPressed: m => go(m.x); onPositionChanged: m => go(m.x) }
    }
    // ---- rows in the settings
    component Line: RowLayout {
        property string label
        property string note: ""
        Layout.fillWidth: true; spacing: 6
        T { text: parent.label; Layout.preferredHeight: 28; verticalAlignment: Text.AlignVCenter }
        T { Layout.fillWidth: true; text: parent.note; color: win.faint; font.pixelSize: 12 }
    }
    component Pick: Line {
        id: pick
        property string key
        property var options: [] // [words, value] each
        Repeater { model: pick.options; Btn { required property var modelData; size: 28; label: modelData[0]; on: Config.values[pick.key] === modelData[1]; onHit: Config.set(pick.key, modelData[1]) } }
    }
    component Empty: T { horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; color: win.faint }

    Item {
        id: notch
        x: Math.round((parent.width - width) * Config.values.position / 100); y: win.low ? parent.height - height : 0
        width: win.open ? 640 : win.peek ? 430 : win.cutWidth ? win.cutWidth + 2 * win.wing : Math.max(Config.values.show_clock ? 150 : 90, pill.implicitWidth + 32)
        height: win.open ? win.cutHeight + (Discord.inCall ? 392 : 302) : win.peek ? win.cutHeight + 74 : win.cutHeight || 32
        clip: true
        onXChanged: win.reshape()
        onYChanged: win.reshape()
        onWidthChanged: win.reshape()
        onHeightChanged: win.reshape()
        Behavior on width { NumberAnimation { duration: 230; easing.type: Easing.OutCubic } }
        Behavior on height { NumberAnimation { duration: 230; easing.type: Easing.OutCubic } }
        HoverHandler { id: hover }
        DropArea {
            id: files; anchors.fill: parent; keys: ["text/uri-list"]
            onEntered: d => { if (d.hasUrls) { closer.stop(); win.peek = false; win.open = true; win.tab = 3 } else d.accepted = false }
            onExited: closer.start()
            onDropped: d => { Tools.addFiles(d.urls); d.accept(Qt.CopyAction); closer.start() }
        }
        Rectangle { anchors.fill: parent; anchors.topMargin: win.low ? 0 : -30; anchors.bottomMargin: win.low ? -30 : 0; radius: win.open ? 26 : 16; color: win.cutWidth && !win.open && !win.peek ? "black" : "#171512"; border.width: win.cutWidth ? 0 : 1; border.color: "#38332d" }

        // ---- closed
        RowLayout {
            id: pill
            anchors.centerIn: parent; height: 32; spacing: 10; opacity: win.open || win.peek || win.cutWidth ? 0 : 1; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
            Rectangle { visible: win.messagesNew > 0; implicitWidth: 7; implicitHeight: 7; radius: 4; color: win.accent }
            Glyph { visible: win.mailNew > 0; implicitWidth: 14; implicitHeight: 14; source: "mail-message"; tint: win.accent }
            T { id: clock; visible: Config.values.show_clock; font.weight: Font.DemiBold; font.features: { "tnum": 1 }
                Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.text = Qt.formatTime(new Date(), Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, "")) } }
            T { visible: win.song; Layout.maximumWidth: 190; text: Music.title; color: win.faint }
            Row { visible: Discord.inCall; spacing: -5; Repeater { model: Discord.people.slice(0, 5); Face { required property var modelData; who: modelData; size: 27 } } }
            Glyph { visible: Discord.inCall && (Discord.mute || Discord.deaf); implicitWidth: 15; implicitHeight: 15; source: Discord.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: win.stop }
        }
        // ---- closed, around a camera housing
        RowLayout {
            id: leftWing
            visible: win.cutWidth > 0 && win.busy && !win.open && !win.peek; x: 12; height: win.cutHeight; spacing: 7
            Rectangle { visible: win.messagesNew > 0; implicitWidth: 7; implicitHeight: 7; radius: 4; color: win.accent }
            Glyph { visible: win.mailNew > 0; implicitWidth: 14; implicitHeight: 14; source: "mail-message"; tint: win.accent }
            Glyph { visible: win.song; implicitWidth: 14; implicitHeight: 14; source: "view-media-track"; tint: win.accent }
            T { visible: win.song && !Discord.inCall; Layout.maximumWidth: 110; text: Music.title; font.pixelSize: 12 }
            T { visible: Discord.inCall; Layout.maximumWidth: 90; text: Discord.channel; font.pixelSize: 12 }
        }
        RowLayout {
            id: rightWing
            visible: leftWing.visible; anchors.right: parent.right; anchors.rightMargin: 12; height: win.cutHeight; spacing: 6
            Row { visible: Discord.inCall; spacing: -6; Repeater { model: Discord.people.slice(0, 4); Face { required property var modelData; who: modelData; size: 25 } } }
            Glyph { visible: Discord.inCall && (Discord.mute || Discord.deaf); implicitWidth: 14; implicitHeight: 14; source: Discord.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: win.stop }
        }
        // ---- a message lands
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 14; anchors.topMargin: win.cutHeight + 11; spacing: 2; visible: win.peek && !win.open
            readonly property var m: win.note
            RowLayout { T { Layout.fillWidth: true; text: parent.parent.m.title; font.weight: Font.DemiBold } T { text: parent.parent.m.app || "Mail"; color: win.faint; font.pixelSize: 12 } }
            T { Layout.fillWidth: true; Layout.fillHeight: true; text: parent.m.text.replace(/\n/g, " "); color: win.faint }
        }
        // ---- open
        ColumnLayout {
            width: 640 - 32; height: (Discord.inCall ? 392 : 302) - 28; x: (notch.width - width) / 2; y: win.cutHeight + (win.cutHeight ? 4 : 12); spacing: 12
            opacity: win.open ? 1 : 0; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 160 } }

            Rectangle { // the call stays put whichever tab you are on
                visible: Discord.inCall; Layout.fillWidth: true; Layout.preferredHeight: 78; radius: 16; color: "#211e1a"
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 12; spacing: 12
                    ColumnLayout { spacing: 1; Layout.preferredWidth: 104; Layout.maximumWidth: 104
                        T { Layout.fillWidth: true; text: Discord.channel; font.weight: Font.DemiBold }
                        T { Layout.fillWidth: true; font.pixelSize: 12; color: Discord.error ? win.stop : win.faint; text: Discord.error || (Discord.people.length === 1 ? "Just you" : Discord.people.length + " in call") } }
                    ListView {
                        Layout.fillWidth: true; Layout.preferredHeight: 62; orientation: ListView.Horizontal; spacing: 6; clip: true; model: Discord.people
                        delegate: Column { required property var modelData; width: 52; spacing: 2
                            Face { who: modelData; size: 42; anchors.horizontalCenter: parent.horizontalCenter }
                            T { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: modelData.name; font.pixelSize: 11; color: modelData.speaking ? win.live : win.faint } } }
                    Btn { size: 42; icon: Discord.mute ? "microphone-sensitivity-muted-symbolic" : "audio-input-microphone-symbolic"; on: Discord.mute; tint: win.stop; onHit: Discord.toggleMute() }
                    Btn { size: 42; icon: Discord.deaf ? "audio-volume-muted-symbolic" : "audio-headphones-symbolic"; on: Discord.deaf; tint: win.stop; onHit: Discord.toggleDeaf() }
                    Btn { size: 42; icon: "call-stop-symbolic"; on: true; tint: win.stop; onHit: Discord.leave() }
                }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 16
                ColumnLayout { spacing: 6
                    Repeater {
                        model: win.shown
                        Btn { required property var modelData; icon: modelData.icon; on: win.tab === modelData.page; onHit: win.show(modelData.page); Accessible.name: modelData.name
                            Rectangle { visible: (parent.modelData.key === "messages" && win.messagesNew > 0) || (parent.modelData.key === "mail" && win.mailNew > 0); width: 9; height: 9; radius: 5; color: win.live; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: -1 } }
                    }
                    Item { Layout.fillHeight: true }
                }
                StackLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; currentIndex: win.tab

                    ColumnLayout { spacing: 10
                        RowLayout { spacing: 14; Layout.fillWidth: true
                            Rectangle { Layout.preferredWidth: 92; Layout.preferredHeight: 92; radius: 14; color: win.raised; clip: true
                                Glyph { anchors.centerIn: parent; width: 32; height: 32; source: "view-media-track"; tint: win.faint }
                                Image { anchors.fill: parent; source: Music.art; asynchronous: true; fillMode: Image.PreserveAspectCrop; sourceSize.width: 184 } }
                            ColumnLayout { Layout.fillWidth: true; spacing: 2
                                T { Layout.fillWidth: true; text: Music.title || "Nothing playing"; font.pixelSize: 16; font.weight: Font.DemiBold }
                                T { Layout.fillWidth: true; text: Music.artist; color: win.faint }
                                Track { Layout.fillWidth: true; visible: Music.length > 0; value: Music.length > 0 ? Music.position / Music.length : 0; onMoved: v => Music.seek(v * Music.length) }
                                RowLayout { visible: !!Music.title; spacing: 6
                                    Btn { size: 30; icon: "media-skip-backward-symbolic"; onHit: Music.previous() }
                                    Btn { size: 30; icon: Music.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: Music.toggle() }
                                    Btn { size: 30; icon: "media-skip-forward-symbolic"; onHit: Music.next() } } } }
                        ColumnLayout { visible: !!(Music.line || Music.after); spacing: 1; Layout.fillWidth: true
                            T { Layout.fillWidth: true; text: Music.line || "…"; font.pixelSize: 16; font.weight: Font.Medium }
                            T { Layout.fillWidth: true; text: Music.after; color: win.faint } }
                        Item { Layout.fillHeight: true }
                        RowLayout { visible: !Discord.inCall; Layout.fillWidth: true; spacing: 10
                            Rectangle { implicitWidth: 8; implicitHeight: 8; radius: 4; color: Discord.status === "ready" ? win.live : win.faint }
                            T { Layout.fillWidth: true; font.pixelSize: 12; wrapMode: Text.Wrap; maximumLineCount: 2; color: Discord.error ? win.stop : win.faint
                                text: Discord.error || ({ setup: "Discord isn't set up. In a terminal, run: cc-notch discord-setup", offline: "Discord isn't running", connect: "Discord is running", waiting: "Approve the request in Discord", ready: "Discord connected. Calls show up here." })[Discord.status] }
                            Btn { visible: Discord.status === "connect"; size: 30; label: "Connect"; on: true; onHit: Discord.connectNow() } }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Messages.items.length; text: "WhatsApp and Telegram messages\nshow up here as they arrive" }
                        ListView { anchors.fill: parent; clip: true; spacing: 6; model: Messages.items; visible: count > 0
                            delegate: Rectangle { required property var modelData; width: ListView.view.width; height: mc.implicitHeight + 16; radius: 12; color: mh.hovered ? Qt.lighter(win.raised, 1.2) : win.raised
                                HoverHandler { id: mh; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Messages.open(modelData.entry) }
                                ColumnLayout { id: mc; x: 12; y: 8; width: parent.width - 24; spacing: 1
                                    RowLayout { T { Layout.fillWidth: true; text: modelData.title; font.weight: Font.DemiBold } T { text: modelData.app + "  " + modelData.time; color: win.faint; font.pixelSize: 12 } }
                                    T { Layout.fillWidth: true; text: modelData.text; wrapMode: Text.Wrap; maximumLineCount: 3 } } } }
                        Btn { visible: Messages.items.length > 1; anchors.right: parent.right; anchors.bottom: parent.bottom; size: 28; label: "Clear"; onHit: Messages.clear() }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Tools.clips.length; text: "Things you copy show up here" }
                        ListView { anchors.fill: parent; clip: true; spacing: 4; model: Tools.clips
                            delegate: Rectangle { required property string modelData; required property int index; width: ListView.view.width; height: 32; radius: 9; color: ch.hovered ? Qt.lighter(win.raised, 1.2) : win.raised
                                HoverHandler { id: ch; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Tools.copy(modelData) }
                                T { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; verticalAlignment: Text.AlignVCenter; text: modelData.slice(0, 300).replace(/\s+/g, " "); font.weight: index === 0 ? Font.DemiBold : Font.Normal } } }
                    }

                    Item {
                        Rectangle { anchors.fill: parent; radius: 16; color: files.containsDrag ? Qt.alpha(win.accent, .18) : "transparent"; border.width: files.containsDrag || !Tools.shelf.length ? 1.5 : 0; border.color: files.containsDrag ? win.accent : win.raised }
                        Empty { anchors.fill: parent; visible: !Tools.shelf.length; text: files.containsDrag ? "Let go to keep it here" : "Drag files onto the notch to park them,\nthen drag them out wherever you need" }
                        GridView { anchors.fill: parent; anchors.margins: 6; clip: true; cellWidth: 104; cellHeight: 92; model: Tools.shelf
                            delegate: Item { id: cell; required property var modelData; width: 100; height: 88; opacity: modelData.gone ? .4 : 1
                                Rectangle { anchors.fill: parent; radius: 12; color: fh.hovered ? win.raised : "transparent" }
                                HoverHandler { id: fh }
                                Item { id: ghost; Drag.active: dh.active; Drag.dragType: Drag.Automatic; Drag.supportedActions: Qt.CopyAction; Drag.mimeData: ({ "text/uri-list": cell.modelData.url + "\r\n" }) }
                                DragHandler { id: dh; target: null; enabled: !cell.modelData.gone }
                                TapHandler { onTapped: Tools.openFile(cell.modelData.url) }
                                Glyph { anchors.horizontalCenter: parent.horizontalCenter; y: 10; width: 40; height: 40; tint: win.faint; plain: true; source: /\.(png|jpe?g|webp|gif|svg)$/i.test(cell.modelData.name) ? "image-x-generic" : /\.(mp4|mkv|webm|mov)$/i.test(cell.modelData.name) ? "video-x-generic" : /\.(zip|gz|xz|7z|zst)$/i.test(cell.modelData.name) ? "package-x-generic" : "text-x-generic" }
                                T { x: 6; y: 58; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle; text: cell.modelData.name; font.pixelSize: 11 }
                                Btn { visible: fh.hovered; anchors.right: parent.right; size: 22; icon: "window-close-symbolic"; onHit: Tools.dropFile(cell.modelData.url) } } }
                    }

                    ColumnLayout { Layout.fillWidth: true; spacing: 12
                        RowLayout { visible: Tools.volume >= 0; Layout.fillWidth: true; spacing: 12
                            Btn { icon: Tools.volumeMuted ? "audio-volume-muted-symbolic" : "audio-volume-high-symbolic"; on: Tools.volumeMuted; tint: win.stop; onHit: Tools.toggleVolume() }
                            Track { id: vol; Layout.fillWidth: true; value: Tools.volume; onMoved: v => Tools.setVolume(v) }
                            T { Layout.preferredWidth: 40; horizontalAlignment: Text.AlignRight; text: Math.round(Tools.volume * 100) + "%"; color: win.faint } }
                        RowLayout { visible: Tools.brightness >= 0; Layout.fillWidth: true; spacing: 12
                            Btn { icon: "brightness-high-symbolic"; enabled: false; opacity: 1 }
                            Track { id: sun; Layout.fillWidth: true; value: Tools.brightness; onMoved: v => Tools.setBrightness(v) }
                            T { Layout.preferredWidth: 40; horizontalAlignment: Text.AlignRight; text: Math.round(Tools.brightness * 100) + "%"; color: win.faint } }
                        RowLayout { visible: !!Tools.wifi; Layout.fillWidth: true; spacing: 12
                            Btn { icon: Tools.wifi === "enabled" ? "network-wireless-symbolic" : "network-wireless-disconnected-symbolic"; on: Tools.wifi === "enabled"; onHit: Tools.toggleWifi() }
                            T { Layout.fillWidth: true; text: Tools.wifi !== "enabled" ? "Wi-Fi is off" : Tools.ssid || "Not connected to Wi-Fi" }
                            Btn { size: 30; label: "Networks"; onHit: Tools.wifiSettings() } }
                        T { Layout.fillWidth: true; visible: Tools.brightness < 0 && !!Tools.brightnessNote; wrapMode: Text.Wrap; font.pixelSize: 12; color: win.faint; text: Tools.brightnessNote }
                        Item { Layout.fillWidth: true; Layout.fillHeight: true }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Mail.items.length; text: Mail.status === "ready" ? "The inbox is empty" : setup.mailWords[Mail.status] }
                        ListView { anchors.fill: parent; clip: true; spacing: 6; model: Mail.items; visible: count > 0
                            delegate: Rectangle { required property var modelData; width: ListView.view.width; height: 50; radius: 12; color: eh.hovered ? Qt.lighter(win.raised, 1.2) : win.raised
                                HoverHandler { id: eh; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Mail.open(modelData.id) }
                                Rectangle { visible: modelData.new; x: 9; anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 4; color: win.accent }
                                ColumnLayout { x: 24; y: 7; width: parent.width - 36; spacing: 1
                                    RowLayout { T { Layout.fillWidth: true; text: modelData.title; font.weight: modelData.new ? Font.DemiBold : Font.Normal } T { text: modelData.time; color: win.faint; font.pixelSize: 12 } }
                                    T { Layout.fillWidth: true; text: modelData.text; color: modelData.new ? win.ink : win.faint } } } }
                    }

                    // ---- settings
                    ColumnLayout { id: setup; spacing: 12
                        property int page: 0
                        readonly property var mailWords: ({ setup: "Not set up. In a terminal, run: cc-notch mail-setup", checking: "Signing in…", ready: Mail.unread + " unread in the inbox",
                            refused: "The server refused the sign-in. Run cc-notch mail-setup again.", offline: "Couldn't reach the mail server. Trying again soon." })
                        RowLayout { spacing: 6
                            Repeater { model: ["Place", "Look", "Content", "Alerts", "Mail"]
                                Btn { required property int index; required property string modelData; size: 28; label: modelData; on: setup.page === index; onHit: setup.page = index } } }
                        StackLayout { Layout.fillWidth: true; Layout.fillHeight: true; currentIndex: setup.page
                            ColumnLayout { spacing: 8
                                Line { label: "Screen"
                                    ListView { Layout.preferredWidth: Math.min(contentWidth, 400); Layout.preferredHeight: 28; orientation: ListView.Horizontal; spacing: 6; clip: true
                                        model: [["Main one", ""], ...Shape.screens.map(s => [s, s])]
                                        delegate: Btn { required property var modelData; size: 28; label: modelData[0]; on: Config.values.screen === modelData[1]; onHit: Config.set("screen", modelData[1]) } } }
                                Pick { label: "Edge"; key: "edge"; options: [["Top", "top"], ["Bottom", "bottom"]] }
                                Pick { label: "Along the edge"; key: "position"; options: [["Left", 0], ["Centre", 50], ["Right", 100]] }
                                Line { label: "Fine position" // applied on letting go, or it would slide out from under the pointer
                                    Track { id: spot; property real held: -1; Layout.preferredWidth: 220; value: held >= 0 ? held : Config.values.position / 100; onMoved: v => held = v
                                        onPressedChanged: if (!pressed && held >= 0) { const v = Math.round(held * 100); held = -1; Config.set("position", v) } }
                                    T { Layout.preferredWidth: 36; horizontalAlignment: Text.AlignRight; color: win.faint; text: Math.round(spot.value * 100) + "%" } }
                                Pick { label: "Stay above fullscreen apps"; key: "over_fullscreen"; options: win.yesNo }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                Line { label: "Colour"
                                    Repeater { model: ["", "#5fb3d9", "#7c8cf8", "#c57ee0", "#ef7d95", "#f0a04b", "#8fc15a"]
                                        Rectangle { required property string modelData; implicitWidth: 28; implicitHeight: 28; radius: 14; color: modelData || Look.accent; border.width: Config.values.accent === modelData ? 3 : 0; border.color: win.ink
                                            T { visible: !parent.modelData; anchors.centerIn: parent; text: "A"; font.weight: Font.DemiBold; color: Look.accentInk }
                                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                                            TapHandler { onTapped: Config.set("accent", parent.modelData) }
                                            Accessible.role: Accessible.Button; Accessible.name: modelData || "System colour" } } }
                                Pick { label: "Clock when closed"; key: "show_clock"; options: win.yesNo; visible: !win.cutWidth }
                                Pick { label: "Song title when closed"; key: "show_song"; options: win.yesNo }
                                Pick { label: "Opens after hovering"; key: "open_delay"; options: [["At once", 0], ["Briefly", 110], ["A moment", 350], ["Longer", 700]] }
                                Pick { label: "Closes after leaving"; key: "close_delay"; options: [["At once", 100], ["Briefly", 380], ["A moment", 900], ["Longer", 2000]] }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                T { text: "Tabs to show" }
                                RowLayout { spacing: 6
                                    Repeater { model: win.tabs.filter(t => t.key && (t.key !== "messages" || Messages.available))
                                        Btn { required property var modelData; size: 28; label: modelData.name; on: win.has(modelData.key); onHit: Config.toggleIn("hidden_tabs", modelData.key) } } }
                                T { Layout.topMargin: 4; text: "Apps to show messages from"; visible: Messages.available }
                                RowLayout { visible: Messages.available; spacing: 6
                                    Repeater { model: [["WhatsApp", ["whatsapp", "zapzap"]], ["Telegram", ["telegram"]], ["Discord", ["discord"]], ["Signal", ["signal"]], ["Slack", ["slack"]], ["Element", ["element"]]]
                                        Btn { required property var modelData; readonly property var apps: Config.values.message_apps; size: 28; label: modelData[0]; on: modelData[1].some(a => apps.includes(a))
                                            onHit: Config.set("message_apps", on ? apps.filter(a => !modelData[1].includes(a)) : apps.concat(modelData[1])) } } }
                                Pick { Layout.topMargin: 4; label: "Lyrics"; note: "Sends song titles to lrclib.net"; key: "lyrics"; options: win.yesNo }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                Pick { label: "Drop down for messages"; key: "message_peek"; options: win.yesNo; visible: Messages.available }
                                Pick { label: "Drop down for mail"; key: "mail_peek"; options: win.yesNo }
                                Pick { label: "Stay down for"; key: "peek_seconds"; options: [["3 s", 3], ["5 s", 5], ["8 s", 8], ["15 s", 15]] }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                T { Layout.fillWidth: true; text: Mail.address || "No account"; font.weight: Font.DemiBold }
                                T { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Mail.status === "refused" ? win.stop : win.faint; text: win.has("mail") ? setup.mailWords[Mail.status] : "Mail is off. Turn its tab on under Content." }
                                Pick { label: "Look for new mail every"; key: "mail_minutes"; options: [["1 min", 1], ["2 min", 2], ["5 min", 5], ["15 min", 15]] }
                                Btn { visible: !!Mail.address; enabled: !Mail.busy && win.has("mail"); size: 28; label: Mail.busy ? "Checking…" : "Check now"; onHit: Mail.checkNow() }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }
            }
        }
    }
}
