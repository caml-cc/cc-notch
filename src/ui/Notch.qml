import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import QtQuick.Shapes as Vector // named, or its Shape would hide ours
import Platform // Look, from ui/<system>/Platform

// The whole notch. Main.qml for each system puts this in a window.
Item {
    id: win
    // A camera housing to wrap around (macOS). Zero means a plain pill.
    property int cutWidth: 0
    property int cutHeight: 0
    property bool pointer: hover.hovered // macOS replaces this, see ui/mac/Main.qml
    readonly property color ink: "#f5f5f7"
    readonly property color faint: "#98989d"
    readonly property color card: "#1c1c1e"
    readonly property color raised: "#2c2c2e"
    readonly property color hover: "#3a3a3c"
    readonly property color accent: colourOf(Config.values.accent)
    readonly property color live: "#30d158"
    readonly property color stop: "#ff453a"
    property bool open: false
    property bool peek: false
    property int tab: 0
    property var note: ({ app: "", title: "", text: "" }) // what a peek shows
    property int noteTab: 1
    property bool settling: false // it has just been moved from Settings, so give the pointer time to follow
    readonly property bool low: Config.values.edge === "bottom"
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
    function colourOf(v) { return v === "system" ? Look.system : v || Look.accent }
    function inkOn(c) { return c.r * .299 + c.g * .587 + c.b * .114 > .7 ? "#1c1c1e" : "white" }
    function clockOf(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0") }
    // Where the notch is heading. Shape hears about that once, not about every frame on the way.
    readonly property int goalWidth: Math.ceil(open ? 640 : peek ? 400 : cutWidth ? cutWidth + 2 * wing : Math.max(Config.values.show_clock ? 150 : 90, pill.implicitWidth + 32))
    readonly property int goalHeight: open ? cutHeight + (Discord.inCall ? 392 : 302) : peek ? cutHeight + 68 : cutHeight || 32
    readonly property rect goal: Qt.rect(Math.round((width - goalWidth) * Config.values.position / 100), low ? height - goalHeight : 0, goalWidth, goalHeight)
    onGoalChanged: Qt.callLater(reshape)
    function reshape() { Shape.set(goal.x, goal.y, goal.width, goal.height) }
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

    // Core Animation's default curve. One that starts at full speed covers 100 pixels in its first frame, which looks like stutter however steady the frames are.
    component Glide: NumberAnimation { duration: 380; easing.type: Easing.BezierSpline; easing.bezierCurve: [.25, .1, .25, 1, 1, 1] }
    component T: Text { color: win.ink; font.family: Look.font; font.pixelSize: 13; textFormat: Text.PlainText; elide: Text.ElideRight }
    component Btn: Rectangle {
        id: btn
        property string icon
        property string label: ""
        property bool on: false
        property bool plain: false // just the icon, until the pointer is over it
        property color tint: win.accent
        property int size: 34
        property real glyph: .5
        readonly property color fg: on && !plain ? win.inkOn(tint) : win.ink
        signal hit
        implicitWidth: label ? txt.implicitWidth + size * .8 : size; implicitHeight: size; radius: size / 2
        opacity: enabled ? 1 : .35
        color: on && !plain ? tint : hov.hovered ? win.hover : plain ? "transparent" : win.raised
        scale: tap.pressed ? .94 : 1
        Behavior on scale { NumberAnimation { duration: 90 } }
        Behavior on color { ColorAnimation { duration: 130 } }
        Glyph { visible: !btn.label; anchors.centerIn: parent; width: btn.size * btn.glyph; height: width; source: btn.icon; tint: btn.fg }
        T { id: txt; visible: !!btn.label; anchors.centerIn: parent; text: btn.label; color: btn.fg; font.pixelSize: btn.size < 30 ? 12 : 13; font.weight: Font.Medium }
        HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
        TapHandler { id: tap; onTapped: btn.hit() }
        Accessible.role: Accessible.Button; Accessible.name: label || icon
    }
    component Toggle: Rectangle {
        id: toggle
        property string label
        property bool on: false
        signal hit
        implicitWidth: 38; implicitHeight: 22; radius: 11; color: on ? win.accent : win.hover
        Behavior on color { ColorAnimation { duration: 160 } }
        Rectangle { x: toggle.on ? 18 : 2; y: 2; width: 18; height: 18; radius: 9; color: "white"; Behavior on x { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } } }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: toggle.hit() }
        Accessible.role: Accessible.CheckBox; Accessible.name: label; Accessible.checked: on
    }
    component Segments: Rectangle {
        id: seg
        property var options: [] // [words, value] each
        property var chosen
        readonly property Item spotlit: { const n = cells.count; return n ? cells.itemAt(options.findIndex(o => o[1] === chosen)) : null }
        signal pick(var v)
        implicitWidth: strip.implicitWidth + 4; implicitHeight: 26; radius: 8; color: win.raised
        Rectangle { visible: !!seg.spotlit; x: seg.spotlit ? seg.spotlit.x + 2 : 0; y: 2; width: seg.spotlit ? seg.spotlit.width : 0; height: 22; radius: 6; color: "#6c6c70"; Behavior on x { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
        Row { id: strip; x: 2; y: 2
            Repeater { id: cells; model: seg.options
                Item { id: cell; required property var modelData; property string label: modelData[0]; signal hit; implicitWidth: words.implicitWidth + 22; implicitHeight: 22; onHit: seg.pick(modelData[1])
                    T { id: words; anchors.centerIn: parent; text: cell.label; font.pixelSize: 12; font.weight: Font.Medium; color: seg.spotlit === cell ? "white" : win.ink }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: cell.hit() }
                    Accessible.role: Accessible.RadioButton; Accessible.name: label; Accessible.checked: seg.spotlit === cell } } }
    }
    component Face: Item {
        id: face
        required property var who
        property int size: 40
        implicitWidth: size; implicitHeight: size
        Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 2; border.color: face.who.speaking ? win.live : "transparent"; Behavior on border.color { ColorAnimation { duration: 90 } } }
        Rectangle { id: base; anchors.fill: parent; anchors.margins: face.size > 30 ? 4 : 3; radius: width / 2; opacity: face.who.deaf || face.who.mute ? .6 : 1 // like the initials in Contacts
            gradient: Gradient { GradientStop { position: 0; color: "#a5abb8" } GradientStop { position: 1; color: "#858994" } }
            T { anchors.centerIn: parent; text: face.who.name.charAt(0).toUpperCase(); color: "white"; font.pixelSize: face.size * .38; font.weight: Font.DemiBold }
            Image { id: pic; anchors.fill: parent; source: face.who.avatar; asynchronous: true; visible: false; sourceSize.width: 64 }
            Rectangle { id: round; anchors.fill: parent; radius: width / 2; visible: false; layer.enabled: true }
            MultiEffect { anchors.fill: parent; source: pic; visible: pic.status === Image.Ready; maskEnabled: true; maskSource: round }
        }
        Rectangle { visible: face.who.mute || face.who.deaf; width: face.size * .42; height: width; radius: width / 2; anchors.right: parent.right; anchors.bottom: parent.bottom; color: win.stop
            Glyph { anchors.centerIn: parent; width: parent.width * .7; height: width; source: face.who.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: "white" } }
    }
    // A thin line for scrubbing, or with an icon the fat bar from Control Centre
    component Track: Item {
        id: track
        property real value: 0
        property string icon: ""
        readonly property real part: Math.max(0, Math.min(1, value))
        readonly property bool pressed: drag.pressed
        signal moved(real v)
        implicitHeight: icon ? 30 : 20
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: track.icon ? 30 : drag.containsMouse || drag.pressed ? 7 : 5; radius: height / 2; color: win.raised
            Behavior on height { NumberAnimation { duration: 120 } }
            Rectangle { width: track.icon ? 30 + (parent.width - 30) * track.part : Math.max(parent.height, parent.width * track.part); height: parent.height; radius: height / 2; color: "#f5f5f7" }
            Glyph { visible: !!track.icon; x: 7; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; source: track.icon; tint: "#3a3a3c" } }
        MouseArea { id: drag; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            function go(x) { const pad = track.icon ? 15 : 0; track.moved(Math.max(0, Math.min(1, (x - pad) / (width - 2 * pad)))) }
            onPressed: m => go(m.x); onPositionChanged: m => { if (pressed) go(m.x) } }
    }
    // ---- grouped rows, as in System Settings
    component Card: Rectangle {
        default property alias rows: stack.data
        Layout.fillWidth: true; implicitHeight: stack.implicitHeight; radius: 12; color: win.card
        ColumnLayout { id: stack; x: 14; width: parent.width - 28; spacing: 0 }
    }
    component Line: Item {
        id: line
        property string label
        property string note: ""
        default property alias controls: held.data
        Layout.fillWidth: true; implicitHeight: 38
        Rectangle { visible: line.y > 0; width: parent.width; height: 1; color: "#14ffffff" }
        T { id: name; anchors.verticalCenter: parent.verticalCenter; text: line.label }
        T { anchors.left: name.right; anchors.leftMargin: 8; anchors.right: held.left; anchors.baseline: name.baseline; text: line.note; color: win.faint; font.pixelSize: 11 }
        RowLayout { id: held; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 6 }
    }
    component Pick: Line {
        id: pick
        property string key
        property var options: []
        Segments { options: pick.options; chosen: Config.values[pick.key]; onPick: v => Config.set(pick.key, v) }
    }
    component Flip: Line {
        id: flip
        property string key
        Toggle { label: flip.label; on: Config.values[flip.key]; onHit: Config.set(flip.key, !on) }
    }
    component Empty: T { horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; color: win.faint; lineHeight: 1.15 }

    // Black, and flaring out to meet the edge of the screen. Outside `notch`, which clips. Made of pieces that only move and stretch:
    // a path that follows the animation would have to be worked out again for every frame.
    component Flare: Vector.Shape {
        id: ear
        property bool mirrored: false
        width: 14; height: 14; x: mirrored ? notch.x + notch.width : notch.x - 14; y: win.low ? win.height - 14 : 0
        preferredRendererType: Vector.Shape.CurveRenderer
        transform: Scale { origin.x: ear.mirrored ? 0 : 14; origin.y: win.low ? 14 : 0; xScale: body.flare / 14; yScale: body.flare / 14 }
        Vector.ShapePath { strokeColor: "transparent"; fillColor: "black"
            PathSvg { path: ear.mirrored ? (win.low ? "M14 14Q0 14 0 0V14Z" : "M14 0Q0 0 0 14V0Z") : (win.low ? "M0 14Q14 14 14 0V14Z" : "M0 0Q14 0 14 14V0Z") } }
    }
    Flare {}
    Flare { mirrored: true }
    Rectangle { // its far corners are past the edge of the window
        id: body
        property real flare: win.open ? 14 : win.peek ? 10 : 6
        x: notch.x; y: win.low ? notch.y : -32; width: notch.width; height: notch.height + 32; color: "black"
        radius: win.open ? 28 : win.peek ? 22 : 11
        Behavior on radius { Glide {} }
        Behavior on flare { Glide {} }
    }
    Item {
        id: notch
        x: Math.round((parent.width - width) * Config.values.position / 100); y: win.low ? parent.height - height : 0
        width: win.goalWidth; height: win.goalHeight
        clip: true
        Behavior on width { Glide {} }
        Behavior on height { Glide {} }
        HoverHandler { id: hover }
        DropArea {
            id: files; anchors.fill: parent; keys: ["text/uri-list"]
            onEntered: d => { if (d.hasUrls) { closer.stop(); win.peek = false; win.open = true; win.tab = 3 } else d.accepted = false }
            onExited: closer.start()
            onDropped: d => { Tools.addFiles(d.urls); d.accept(Qt.CopyAction); closer.start() }
        }

        // ---- closed
        RowLayout {
            id: pill
            anchors.centerIn: parent; height: 32; spacing: 9; opacity: win.open || win.peek || win.cutWidth ? 0 : 1; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
            Rectangle { visible: win.messagesNew > 0; implicitWidth: 7; implicitHeight: 7; radius: 4; color: win.accent }
            Glyph { visible: win.mailNew > 0; implicitWidth: 15; implicitHeight: 15; source: "mail-message"; tint: win.accent }
            T { id: clock; visible: Config.values.show_clock; font.weight: Font.Medium; font.features: { "tnum": 1 }
                Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.text = Qt.formatTime(new Date(), Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, "")) } }
            T { visible: win.song; Layout.maximumWidth: 190; text: Music.title; color: win.faint }
            Row { visible: Discord.inCall; spacing: -5; Repeater { model: Discord.people.slice(0, 5); Face { required property var modelData; who: modelData; size: 26 } } }
            Glyph { visible: Discord.inCall && (Discord.mute || Discord.deaf); implicitWidth: 15; implicitHeight: 15; source: Discord.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: win.stop }
        }
        // ---- closed, around a camera housing
        RowLayout {
            id: leftWing
            visible: win.cutWidth > 0 && win.busy && !win.open && !win.peek; x: 12; height: win.cutHeight; spacing: 7
            Rectangle { visible: win.messagesNew > 0; implicitWidth: 7; implicitHeight: 7; radius: 4; color: win.accent }
            Glyph { visible: win.mailNew > 0; implicitWidth: 15; implicitHeight: 15; source: "mail-message"; tint: win.accent }
            Glyph { visible: win.song; implicitWidth: 14; implicitHeight: 14; source: "view-media-track"; tint: win.accent }
            T { visible: win.song && !Discord.inCall; Layout.maximumWidth: 110; text: Music.title; font.pixelSize: 12 }
            T { visible: Discord.inCall; Layout.maximumWidth: 90; text: Discord.channel; font.pixelSize: 12 }
        }
        RowLayout {
            id: rightWing
            visible: leftWing.visible; anchors.right: parent.right; anchors.rightMargin: 12; height: win.cutHeight; spacing: 6
            Row { visible: Discord.inCall; spacing: -6; Repeater { model: Discord.people.slice(0, 4); Face { required property var modelData; who: modelData; size: 24 } } }
            Glyph { visible: Discord.inCall && (Discord.mute || Discord.deaf); implicitWidth: 14; implicitHeight: 14; source: Discord.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: win.stop }
        }
        // ---- a message or mail lands
        RowLayout {
            x: 16; y: win.cutHeight; width: 400 - 34; height: 66; spacing: 12; visible: win.peek && !win.open
            Rectangle { implicitWidth: 38; implicitHeight: 38; radius: 10
                gradient: Gradient { GradientStop { position: 0; color: win.noteTab === 5 ? "#1e9bff" : "#5bf675" } GradientStop { position: 1; color: win.noteTab === 5 ? "#0a6cf0" : "#0cbd2a" } }
                Glyph { anchors.centerIn: parent; width: 22; height: 22; source: win.noteTab === 5 ? "mail-message" : "dialog-messages"; tint: "white" } }
            ColumnLayout { Layout.fillWidth: true; spacing: 1
                RowLayout { T { Layout.fillWidth: true; text: win.note.title; font.weight: Font.DemiBold } T { text: win.note.app || "Mail"; color: win.faint; font.pixelSize: 11 } }
                T { Layout.fillWidth: true; text: win.note.text.replace(/\n/g, " ") } }
        }
        // ---- open
        ColumnLayout {
            width: 640 - 36; height: (Discord.inCall ? 392 : 302) - 28; x: (notch.width - width) / 2; y: win.cutHeight + (win.cutHeight ? 4 : 14); spacing: 12
            opacity: win.open ? 1 : 0; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: win.open ? 260 : 140 } }

            Rectangle { // the call stays put whichever tab you are on
                visible: Discord.inCall; Layout.fillWidth: true; Layout.preferredHeight: 78; radius: 18; color: win.card
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16; spacing: 10
                    ColumnLayout { spacing: 1; Layout.preferredWidth: 104; Layout.maximumWidth: 104
                        T { Layout.fillWidth: true; text: Discord.channel; font.weight: Font.DemiBold }
                        T { Layout.fillWidth: true; font.pixelSize: 11; color: Discord.error ? win.stop : win.faint; text: Discord.error || (Discord.people.length === 1 ? "Just you" : Discord.people.length + " people") } }
                    ListView {
                        Layout.fillWidth: true; Layout.preferredHeight: 62; orientation: ListView.Horizontal; spacing: 6; clip: true; model: Discord.people
                        delegate: Column { required property var modelData; width: 52; spacing: 2
                            Face { who: modelData; size: 44; anchors.horizontalCenter: parent.horizontalCenter }
                            T { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: modelData.name; font.pixelSize: 11; color: modelData.speaking ? win.ink : win.faint } } }
                    // as in FaceTime, white means it's switched away from normal
                    Btn { size: 40; icon: Discord.mute ? "microphone-sensitivity-muted-symbolic" : "audio-input-microphone-symbolic"; on: Discord.mute; tint: "#f5f5f7"; onHit: Discord.toggleMute() }
                    Btn { size: 40; icon: Discord.deaf ? "audio-volume-muted-symbolic" : "audio-headphones-symbolic"; on: Discord.deaf; tint: "#f5f5f7"; onHit: Discord.toggleDeaf() }
                    Btn { size: 40; icon: "call-stop-symbolic"; glyph: .6; on: true; tint: win.stop; onHit: Discord.leave() }
                }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 18
                ColumnLayout { spacing: 6
                    Repeater {
                        model: win.shown
                        Rectangle { id: side; required property var modelData; readonly property bool on: win.tab === modelData.page; implicitWidth: 34; implicitHeight: 34; radius: 9; color: on ? win.raised : sh.hovered ? win.card : "transparent"
                            Behavior on color { ColorAnimation { duration: 130 } }
                            Glyph { anchors.centerIn: parent; width: 19; height: 19; source: side.modelData.icon; tint: side.on ? win.accent : win.faint }
                            HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: win.show(side.modelData.page) }
                            Accessible.role: Accessible.PageTab; Accessible.name: modelData.name
                            Rectangle { visible: (side.modelData.key === "messages" && win.messagesNew > 0) || (side.modelData.key === "mail" && win.mailNew > 0); width: 8; height: 8; radius: 4; color: win.stop; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 3 } }
                    }
                    Item { Layout.fillHeight: true }
                }
                StackLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; currentIndex: win.tab

                    ColumnLayout { spacing: 12
                        RowLayout { spacing: 18; Layout.fillWidth: true
                            Rectangle { Layout.preferredWidth: 124; Layout.preferredHeight: 124; radius: 14; color: win.card
                                Glyph { anchors.centerIn: parent; width: 44; height: 44; source: "view-media-track"; tint: "#636366" }
                                Image { id: cover; anchors.fill: parent; source: Music.art; asynchronous: true; visible: false; fillMode: Image.PreserveAspectCrop; sourceSize.width: 248 }
                                Rectangle { id: coverShape; anchors.fill: parent; radius: 14; visible: false; layer.enabled: true }
                                MultiEffect { anchors.fill: parent; source: cover; visible: cover.status === Image.Ready; maskEnabled: true; maskSource: coverShape } }
                            ColumnLayout { Layout.fillWidth: true; spacing: 2
                                T { Layout.fillWidth: true; text: Music.title || "Not Playing"; font.pixelSize: 17; font.weight: Font.DemiBold; color: Music.title ? win.ink : win.faint }
                                T { Layout.fillWidth: true; visible: !!Music.artist; text: Music.artist; color: win.faint; font.pixelSize: 14 }
                                RowLayout { visible: Music.length > 0; Layout.fillWidth: true; Layout.topMargin: 6; spacing: 10
                                    T { Layout.preferredWidth: 32; text: win.clockOf(Music.position); color: win.faint; font.pixelSize: 11; font.features: { "tnum": 1 } }
                                    Track { Layout.fillWidth: true; value: Music.length > 0 ? Music.position / Music.length : 0; onMoved: v => Music.seek(v * Music.length) }
                                    T { Layout.preferredWidth: 36; horizontalAlignment: Text.AlignRight; text: "-" + win.clockOf(Music.length - Music.position); color: win.faint; font.pixelSize: 11; font.features: { "tnum": 1 } } }
                                RowLayout { visible: !!Music.title; Layout.alignment: Qt.AlignHCenter; spacing: 16
                                    Btn { plain: true; size: 38; glyph: .6; icon: "media-skip-backward-symbolic"; onHit: Music.previous() }
                                    Btn { plain: true; size: 44; glyph: .7; icon: Music.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: Music.toggle() }
                                    Btn { plain: true; size: 38; glyph: .6; icon: "media-skip-forward-symbolic"; onHit: Music.next() } } } }
                        ColumnLayout { visible: !!(Music.line || Music.after); spacing: 3; Layout.fillWidth: true
                            T { Layout.fillWidth: true; text: Music.line || "…"; font.pixelSize: 18; font.weight: Font.Bold }
                            T { Layout.fillWidth: true; text: Music.after; font.pixelSize: 15; font.weight: Font.DemiBold; color: "#636366" } }
                        Item { Layout.fillHeight: true }
                        RowLayout { visible: !Discord.inCall; Layout.fillWidth: true; spacing: 8
                            Rectangle { implicitWidth: 7; implicitHeight: 7; radius: 4; color: Discord.status === "ready" ? win.live : "#636366" }
                            T { Layout.fillWidth: true; font.pixelSize: 12; wrapMode: Text.Wrap; maximumLineCount: 2; color: Discord.error ? win.stop : win.faint
                                text: Discord.error || ({ setup: "Discord isn't set up. In a terminal, run: cc-notch discord-setup", offline: "Discord isn't running", connect: "Discord is running", waiting: "Approve the request in Discord", ready: "Discord connected. Calls show up here." })[Discord.status] }
                            Btn { visible: Discord.status === "connect"; size: 26; label: "Connect"; on: true; onHit: Discord.connectNow() } }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Messages.items.length; text: "No Messages\nNew ones show up here as they arrive" }
                        ListView { anchors.fill: parent; clip: true; spacing: 6; model: Messages.items; visible: count > 0
                            delegate: Rectangle { required property var modelData; width: ListView.view.width; height: mc.implicitHeight + 18; radius: 12; color: mh.hovered ? win.raised : win.card
                                HoverHandler { id: mh; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Messages.open(modelData.entry) }
                                ColumnLayout { id: mc; x: 14; y: 9; width: parent.width - 28; spacing: 2
                                    RowLayout { T { Layout.fillWidth: true; text: modelData.title; font.weight: Font.DemiBold } T { text: modelData.app + "  " + modelData.time; color: win.faint; font.pixelSize: 11 } }
                                    T { Layout.fillWidth: true; text: modelData.text; wrapMode: Text.Wrap; maximumLineCount: 3 } } } }
                        Btn { visible: Messages.items.length > 1; anchors.right: parent.right; anchors.bottom: parent.bottom; size: 26; label: "Clear"; onHit: Messages.clear() }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Tools.clips.length; text: "Clipboard Is Empty\nThings you copy show up here" }
                        ListView { anchors.fill: parent; clip: true; spacing: 5; model: Tools.clips
                            delegate: Rectangle { required property string modelData; required property int index; width: ListView.view.width; height: 36; radius: 10; color: ch.hovered ? win.raised : win.card
                                HoverHandler { id: ch; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Tools.copy(modelData) }
                                T { anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; verticalAlignment: Text.AlignVCenter; text: modelData.slice(0, 300).replace(/\s+/g, " "); color: index === 0 ? win.ink : "#c7c7cc"; font.weight: index === 0 ? Font.Medium : Font.Normal } } }
                    }

                    Item {
                        Rectangle { anchors.fill: parent; radius: 16; color: files.containsDrag ? Qt.alpha(win.accent, .18) : win.card; border.width: files.containsDrag ? 2 : 0; border.color: win.accent }
                        Empty { anchors.fill: parent; visible: !Tools.shelf.length; text: files.containsDrag ? "Let go to keep it here" : "Drop Files Here\nThen drag them out wherever you need" }
                        GridView { anchors.fill: parent; anchors.margins: 8; clip: true; cellWidth: 104; cellHeight: 92; model: Tools.shelf
                            delegate: Item { id: cell; required property var modelData; width: 100; height: 88; opacity: modelData.gone ? .4 : 1
                                Rectangle { anchors.fill: parent; radius: 10; color: fh.hovered ? win.raised : "transparent" }
                                HoverHandler { id: fh }
                                Item { id: ghost; Drag.active: dh.active; Drag.dragType: Drag.Automatic; Drag.supportedActions: Qt.CopyAction; Drag.mimeData: ({ "text/uri-list": cell.modelData.url + "\r\n" }) }
                                DragHandler { id: dh; target: null; enabled: !cell.modelData.gone }
                                TapHandler { onTapped: Tools.openFile(cell.modelData.url) }
                                Glyph { anchors.horizontalCenter: parent.horizontalCenter; y: 10; width: 42; height: 42; tint: "#64b5ff"; source: /\.(png|jpe?g|webp|gif|svg)$/i.test(cell.modelData.name) ? "image-x-generic" : /\.(mp4|mkv|webm|mov)$/i.test(cell.modelData.name) ? "video-x-generic" : /\.(zip|gz|xz|7z|zst)$/i.test(cell.modelData.name) ? "package-x-generic" : "text-x-generic" }
                                T { x: 6; y: 60; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle; text: cell.modelData.name; font.pixelSize: 11 }
                                Btn { visible: fh.hovered; anchors.right: parent.right; size: 20; icon: "window-close-symbolic"; onHit: Tools.dropFile(cell.modelData.url) } } }
                    }

                    ColumnLayout { Layout.fillWidth: true; spacing: 10
                        Rectangle { visible: !!Tools.wifi; Layout.fillWidth: true; implicitHeight: 58; radius: 16; color: win.card
                            RowLayout { anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; spacing: 12
                                Btn { icon: Tools.wifi === "enabled" ? "network-wireless-symbolic" : "network-wireless-disconnected-symbolic"; glyph: .56; on: Tools.wifi === "enabled"; onHit: Tools.toggleWifi() }
                                ColumnLayout { Layout.fillWidth: true; spacing: 0
                                    T { text: "Wi-Fi"; font.weight: Font.DemiBold }
                                    T { Layout.fillWidth: true; text: Tools.wifi !== "enabled" ? "Off" : Tools.ssid || "Not Connected"; color: win.faint; font.pixelSize: 12 } }
                                Btn { size: 26; label: "Networks…"; onHit: Tools.wifiSettings() } } }
                        Rectangle { visible: Tools.volume >= 0; Layout.fillWidth: true; implicitHeight: 76; radius: 16; color: win.card
                            T { x: 14; y: 10; text: "Sound"; font.weight: Font.DemiBold }
                            T { anchors.right: parent.right; anchors.rightMargin: 14; y: 11; text: Tools.volumeMuted ? "Muted" : Math.round(Tools.volume * 100) + "%"; color: win.faint; font.pixelSize: 12 }
                            Track { id: vol; x: 14; y: 35; width: parent.width - 28 - 40; icon: "audio-volume-high-symbolic"; opacity: Tools.volumeMuted ? .45 : 1; value: Tools.volume; onMoved: v => Tools.setVolume(v) }
                            Btn { anchors.right: parent.right; anchors.rightMargin: 14; y: 35; size: 30; icon: "audio-volume-muted-symbolic"; on: Tools.volumeMuted; tint: "#f5f5f7"; onHit: Tools.toggleVolume() } }
                        Rectangle { visible: Tools.brightness >= 0; Layout.fillWidth: true; implicitHeight: 76; radius: 16; color: win.card
                            T { x: 14; y: 10; text: "Display"; font.weight: Font.DemiBold }
                            T { anchors.right: parent.right; anchors.rightMargin: 14; y: 11; text: Math.round(Tools.brightness * 100) + "%"; color: win.faint; font.pixelSize: 12 }
                            Track { id: sun; x: 14; y: 35; width: parent.width - 28; icon: "brightness-high-symbolic"; value: Tools.brightness; onMoved: v => Tools.setBrightness(v) } }
                        T { Layout.fillWidth: true; visible: Tools.brightness < 0 && !!Tools.brightnessNote; wrapMode: Text.Wrap; font.pixelSize: 11; color: win.faint; text: Tools.brightnessNote }
                        Item { Layout.fillWidth: true; Layout.fillHeight: true }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Mail.items.length; text: Mail.status === "ready" ? "No Mail" : setup.mailWords[Mail.status] }
                        ListView { anchors.fill: parent; clip: true; spacing: 5; model: Mail.items; visible: count > 0
                            delegate: Rectangle { required property var modelData; width: ListView.view.width; height: 52; radius: 12; color: eh.hovered ? win.raised : win.card
                                HoverHandler { id: eh; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Mail.open(modelData.id) }
                                Rectangle { visible: modelData.new; x: 10; y: 14; width: 8; height: 8; radius: 4; color: win.accent }
                                ColumnLayout { x: 26; y: 8; width: parent.width - 40; spacing: 2
                                    RowLayout { T { Layout.fillWidth: true; text: modelData.title; font.weight: modelData.new ? Font.DemiBold : Font.Normal } T { text: modelData.time; color: win.faint; font.pixelSize: 11 } }
                                    T { Layout.fillWidth: true; text: modelData.text; font.pixelSize: 12; color: modelData.new ? win.ink : win.faint } } } }
                    }

                    // ---- settings
                    ColumnLayout { id: setup; spacing: 12
                        property int page: 0
                        readonly property var mailWords: ({ setup: "Not set up. In a terminal, run: cc-notch mail-setup", checking: "Signing in…", ready: Mail.unread + " unread in the inbox",
                            refused: "The server refused the sign-in. Run cc-notch mail-setup again.", offline: "Couldn't reach the mail server. Trying again soon." })
                        Segments { Layout.alignment: Qt.AlignHCenter; options: ["Place", "Look", "Content", "Alerts", "Mail"].map((n, i) => [n, i]); chosen: setup.page; onPick: v => setup.page = v }
                        StackLayout { Layout.fillWidth: true; Layout.fillHeight: true; currentIndex: setup.page
                            ColumnLayout {
                                Card {
                                    Line { label: "Screen"
                                        Flickable { implicitWidth: Math.min(screens.implicitWidth, 420); implicitHeight: 26; contentWidth: screens.implicitWidth; clip: true
                                            Segments { id: screens; options: [["Main", ""], ...Shape.screens.map(s => [s, s])]; chosen: Config.values.screen; onPick: v => Config.set("screen", v) } } }
                                    Pick { label: "Edge"; key: "edge"; options: [["Top", "top"], ["Bottom", "bottom"]] }
                                    Pick { label: "Position"; key: "position"; options: [["Left", 0], ["Centre", 50], ["Right", 100]] }
                                    Line { label: "Fine position" // applied on letting go, or it would slide out from under the pointer
                                        Track { id: spot; property real held: -1; Layout.preferredWidth: 200; value: held >= 0 ? held : Config.values.position / 100; onMoved: v => held = v
                                            onPressedChanged: if (!pressed && held >= 0) { const v = Math.round(held * 100); held = -1; Config.set("position", v) } }
                                        T { Layout.preferredWidth: 36; horizontalAlignment: Text.AlignRight; color: win.faint; font.pixelSize: 12; text: Math.round(spot.value * 100) + "%" } }
                                    Flip { label: "Stay above fullscreen apps"; key: "over_fullscreen" }
                                }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout {
                                Card {
                                    Line { label: "Accent colour"
                                        Repeater { model: ["", ...(Qt.colorEqual(Look.system, Look.accent) ? [] : ["system"]), "#bf5af2", "#ff375f", "#ff453a", "#ff9f0a", "#ffd60a", "#30d158", "#8e8e93"]
                                            Rectangle { id: dot; required property string modelData; readonly property color shade: win.colourOf(modelData); implicitWidth: 20; implicitHeight: 20; radius: 10; color: shade
                                                Rectangle { visible: Config.values.accent === dot.modelData; anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: win.inkOn(dot.shade) }
                                                HoverHandler { cursorShape: Qt.PointingHandCursor }
                                                TapHandler { onTapped: Config.set("accent", dot.modelData) }
                                                Accessible.role: Accessible.Button; Accessible.name: modelData || "Default colour" } } }
                                    Flip { label: "Clock when closed"; key: "show_clock"; visible: !win.cutWidth }
                                    Flip { label: "Song title when closed"; key: "show_song" }
                                    Pick { label: "Opens after hovering"; key: "open_delay"; options: [["At once", 0], ["Briefly", 110], ["A moment", 350], ["Longer", 700]] }
                                    Pick { label: "Closes after leaving"; key: "close_delay"; options: [["At once", 100], ["Briefly", 380], ["A moment", 900], ["Longer", 2000]] }
                                }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout {
                                Card {
                                    Line { label: "Tabs"
                                        Repeater { model: win.tabs.filter(t => t.key && (t.key !== "messages" || Messages.available))
                                            Btn { required property var modelData; size: 24; label: modelData.name; on: win.has(modelData.key); onHit: Config.toggleIn("hidden_tabs", modelData.key) } } }
                                    Line { label: "Messages"; visible: Messages.available
                                        Repeater { model: [["WhatsApp", ["whatsapp", "zapzap"]], ["Telegram", ["telegram"]], ["Discord", ["discord"]], ["Signal", ["signal"]], ["Slack", ["slack"]], ["Element", ["element"]]]
                                            Btn { required property var modelData; readonly property var apps: Config.values.message_apps; size: 24; label: modelData[0]; on: modelData[1].some(a => apps.includes(a))
                                                onHit: Config.set("message_apps", on ? apps.filter(a => !modelData[1].includes(a)) : apps.concat(modelData[1])) } } }
                                    Flip { label: "Lyrics"; note: "Sends song titles to lrclib.net"; key: "lyrics" }
                                }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout {
                                Card {
                                    Flip { label: "Drop down for messages"; key: "message_peek"; visible: Messages.available }
                                    Flip { label: "Drop down for mail"; key: "mail_peek" }
                                    Pick { label: "Stay down for"; key: "peek_seconds"; options: [["3 s", 3], ["5 s", 5], ["8 s", 8], ["15 s", 15]] }
                                }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                Card {
                                    Line { label: Mail.address || "No account"
                                        Btn { visible: !!Mail.address; enabled: !Mail.busy && win.has("mail"); size: 24; label: Mail.busy ? "Checking…" : "Check Now"; onHit: Mail.checkNow() } }
                                    Pick { label: "Look for new mail every"; key: "mail_minutes"; options: [["1 min", 1], ["2 min", 2], ["5 min", 5], ["15 min", 15]] }
                                }
                                T { Layout.fillWidth: true; Layout.leftMargin: 14; wrapMode: Text.Wrap; font.pixelSize: 11; color: Mail.status === "refused" ? win.stop : win.faint; text: win.has("mail") ? setup.mailWords[Mail.status] : "Mail is off. Turn its tab on under Content." }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }
            }
        }
    }
}
