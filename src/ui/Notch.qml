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
    readonly property color ink: "white"
    readonly property color faint: "#a8ffffff" // see-through, so these sit on any glow
    readonly property var opt: Config.values // options.py has the ones under Advanced
    readonly property color card: Qt.rgba(1, 1, 1, .09 * opt.contrast / 100)
    readonly property color raised: Qt.rgba(1, 1, 1, .15 * opt.contrast / 100)
    readonly property color hover: Qt.rgba(1, 1, 1, Math.min(.5, .24 * opt.contrast / 100))
    readonly property real pace: opt.motion / 100
    readonly property string font: opt.font || Look.font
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
    readonly property var tabs: [{ page: 7, key: "call", name: "Call", icon: "call-start" }, { page: 0, key: "music", name: "Music", icon: "view-media-track" },
        { page: 8, key: "focus", name: "Focus", icon: "chronometer" }, { page: 9, key: "todo", name: "To-do", icon: "view-task" }, { page: 1, key: "messages", name: "Messages", icon: "dialog-messages" },
        { page: 5, key: "mail", name: "Mail", icon: "mail-message" }, { page: 10, key: "calendar", name: "Calendar", icon: "view-calendar" }, { page: 2, key: "clipboard", name: "Clipboard", icon: "edit-paste" }, { page: 3, key: "shelf", name: "Shelf", icon: "folder" },
        { page: 4, key: "controls", name: "Controls", icon: "audio-volume-high-symbolic" }, { page: 11, key: "tools", name: "Tools", icon: "applications-utilities" }, { page: 6, key: "", name: "Settings", icon: "configure" }]
    readonly property var ordered: { const at = t => { const i = opt.tab_order.indexOf(t.key); return !t.key ? 99 : i < 0 ? 50 : i }; return tabs.map((t, i) => [at(t), i, t]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]) }
    readonly property var shown: ordered.filter(t => has(t.key))
    readonly property int messagesNew: has("messages") ? Messages.unread : 0
    readonly property int mailNew: has("mail") ? Mail.fresh : 0
    readonly property bool messagesIcon: messagesNew > 0 && opt.message_icon
    readonly property bool mailIcon: mailNew > 0 && opt.mail_icon
    readonly property bool song: Config.values.show_song && Music.playing && !!Music.title
    // macOS: content sits in equal wings either side of the housing, and disappears when there's nothing to show
    readonly property bool focusing: Focus.started && has("focus")
    property bool typing: false // a to-do; the only time the notch has the keyboard
    onTypingChanged: { Shape.type(typing); if (!typing && !pointer) closer.restart() }
    readonly property bool active: Window.active
    onActiveChanged: if (!active) typing = false
    readonly property bool fetching: Grab.state === "working" || justSaved
    readonly property bool busy: calling || song || focusing || messagesIcon || mailIcon || fetching
    readonly property bool tucked: (opt.hide_idle && !busy || opt.tuck_apps && !Shape.desk && !calling) && !cutWidth && !open && !peek // nothing left but a line to hover over
    readonly property int wing: busy ? Math.max(leftWing.implicitWidth, rightWing.implicitWidth) + 22 : 0
    onPointerChanged: if (pointer) { closer.stop(); if (opt.open_on === "hover") opener.start() } else { opener.stop(); if (!files.containsDrag) closer.start() }
    readonly property bool listening: Config.values.bars_follow_sound && (pillBars.live || wingBars.live)
    onListeningChanged: Sound.listen(listening)
    readonly property bool calling: Discord.inCall && has("call")
    onCallingChanged: if (calling) { if (!open && opt.call_first) tab = 7 } else if (tab === 7) tab = 0
    // What the closed notch says about the music: the line being sung, or else the title
    readonly property string said: opt.show_lyric && Music.line ? Music.line : opt.song_text === "none" || opt.song_text === "auto" && !Look.titled ? "" : opt.song_text === "both" && Music.artist ? Music.title + " – " + Music.artist : Music.title
    readonly property bool sung: !!(Music.line || Music.after)
    // The light in the corner: the cover's colour for music, one for each of the other tabs
    readonly property color shade: opt.glow_from === "accent" && !(open && tab === 0 && opt.glow_cover && Music.tint) ? accent : peek && !open ? noteShade : ({ 0: opt.glow_cover && Music.tint || "#5b5b66", 1: "#1f8f5a", 2: "#a35f26", 3: "#236ea8", 4: "#5f4bb0", 5: "#2563cc", 6: "#555560", 7: calling ? "#5754d4" : "#555560", 8: "#b3472b", 9: "#2c8a57", 10: "#a83a5b", 11: "#3f6f86" })[tab]
    readonly property color noteShade: noteTab === 10 ? "#a83a5b" : noteTab === 9 ? "#2c8a57" : noteTab === 11 ? "#3f6f86" : noteTab === 5 ? "#2f7bf6" : noteTab === 3 ? "#236ea8" : ({ focus: "#d2603c", telegram: "#2aabee", whatsapp: "#25b85a", discord: "#5865f2", signal: "#3a76f0", slack: "#8b3fa0" })[(note.app || "").toLowerCase()] || "#c8742c"
    function minutesOf(s) { return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0") }
    function dim(c, k) { return Qt.rgba(Math.min(1, c.r * k), Math.min(1, c.g * k), Math.min(1, c.b * k), 1) }
    function hueOf(name) { let n = 0; for (const c of String(name)) n = (n * 31 + c.charCodeAt(0)) % 360; return n / 360 }
    function colourOf(v) { return v === "system" ? Look.system : v || Look.accent }
    function inkOn(c) { return c.r * .299 + c.g * .587 + c.b * .114 > .7 ? "#1c1c1e" : "white" }
    function clockOf(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0") }
    // Where the notch is heading. Shape hears about that once, not about every frame on the way.
    readonly property int goalWidth: Math.ceil(open ? opt.open_width : peek ? opt.peek_width : cutWidth ? cutWidth + 2 * wing : Math.max(song && !said ? Math.min(90, opt.closed_width) : opt.closed_width, tucked ? 0 : pill.implicitWidth + 26))
    readonly property int head: cutHeight ? cutHeight + 4 : 11 // above the tabs
    readonly property int goalHeight: open ? head + 30 + 14 + bodyHeight + 18 : peek ? cutHeight + 84 : cutHeight || (tucked ? 4 : opt.closed_height)
    // Just as tall as what's on the tab
    readonly property int bodyHeight: { const list = (l, n) => n ? Math.max(50, Math.min(opt.list_height, l.contentHeight)) : 110
        switch (tab) { case 0: return sung && Config.values.lyrics ? 168 : 108; case 1: return list(messageList, Messages.items.length); case 2: return list(clipList, Tools.clips.length); case 3: return (Tools.shelf.length > 5 ? 206 : 110) + (Store.note ? 26 : 0)
        case 4: return Math.min(370, controls.implicitHeight); case 5: return list(mailList, Mail.items.length) + (mailNote.visible ? 24 : 0); case 10: return list(agendaList, Calendar.items.length) + (agendaNote.visible ? 24 : 0); case 7: return calling ? people.tall + 56 : 84; case 8: return 76; case 11: return Math.min(460, toolsPage.implicitHeight); case 9: return Math.min(opt.list_height, (typing ? 47 : 0) + (Tasks.items.length ? Tasks.items.length * 47 - 5 : typing ? 0 : 110)); default: return 38 + setup.pageHeight } }
    readonly property rect goal: Qt.rect(Math.round((width - goalWidth) * Config.values.position / 100), low ? height - goalHeight : 0, goalWidth, goalHeight)
    onGoalChanged: Qt.callLater(reshape)
    function enter() {
        const noted = peek, first = tabs.find(t => t.key && t.key === opt.start_tab); peek = false; open = true
        show(noted ? noteTab : calling && opt.call_first ? tab : first ? first.page : tab)
    }
    readonly property var curves: ({ smooth: [.25, .1, .25, 1, 1, 1], soft: [.45, 0, .15, 1, 1, 1], springy: [.3, .1, .25, 1.25, 1, 1] })
    function timeNow() {
        const now = new Date(), plain = Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, ""), s = opt.clock_seconds
        const shape = opt.clock_hours === "24" ? "HH:mm" : opt.clock_hours === "12" ? "h:mm AP" : plain
        return (opt.clock_date ? Qt.formatDate(now, "ddd d MMM") + "  " : "") + Qt.formatTime(now, s ? shape.replace("mm", "mm:ss") : shape)
    }
    function reshape() { Shape.set(goal.x, goal.y, goal.width, goal.height) }
    function has(key) { return !Config.values.hidden_tabs.includes(key) && (key !== "messages" || Messages.available) }
    function peekAt(items, page) { if (!items.length || Config.values.quiet_fullscreen && Shape.inFull) return; note = opt.peek_private && (page === 1 || page === 5) ? Object.assign({}, items[0], { text: page === 5 ? "New mail" : "New message" }) : items[0]; noteTab = page; peek = true; peekEnd.restart() }
    function show(i) { typing = false; if (i === 9) Tasks.load(); if (!shown.some(t => t.page === i)) i = shown[0].page; tab = i; if (i === 1) Messages.read(); if (i === 5) Mail.read(); if (i === 2) Tools.loadClips(); if (i === 3) Store.check(); if (i === 4) { controls.choosing = ""; panel.contentY = 0; Tools.loadControls() } }

    Connections { target: Messages; function onArrived() { if (win.open && win.tab === 1) Messages.read(); else if (!win.open && win.has("messages") && Config.values.message_peek) win.peekAt(Messages.items, 1) } }
    Connections { target: Mail; function onArrived() { if (win.open && win.tab === 5) Mail.read(); else if (!win.open && win.has("mail") && Config.values.mail_peek) win.peekAt(Mail.news, 5) } }
    Connections { target: Calendar; function onArrived() { if (!win.open && win.has("calendar")) win.peekAt(Calendar.news, 10) } }
    Connections { target: Focus; function onFinished() { if (!win.open && win.opt.focus_peek) win.peekAt([{ app: "Focus", title: "Time's up", text: Config.values.focus_minutes + " minutes done. Take a break." }], 8) } }
    property bool justSaved: false // a tick on the closed notch for a moment, once a download is done
    Connections { target: Grab; function onFinished(title, text) { win.justSaved = true; saved.restart() } }
    Timer { id: saved; interval: 3200; onTriggered: win.justSaved = false }
    Connections { target: Tasks; function onDue(what, when) { if (!win.open) win.peekAt([{ app: "Reminder", title: what, text: when }], 9) } }
    Connections { target: Store; function onFinished(title, text) { if (!win.open && win.opt.link_peek) win.peekAt([{ app: "cc-store", title: title, text: text }], 3) } }
    Connections { target: Shots; function onArrived(name, url) { if (!win.open && Config.values.screenshot_peek) win.peekAt([{ app: "Shelf", title: "Screenshot", text: name, picture: url }], 3) } }
    Connections { target: Config; function onEdited(key) { if (["screen", "edge", "position"].includes(key)) { win.settling = true; settled.restart(); if (!win.pointer) closer.restart() } } }
    Timer { id: settled; interval: 2500; onTriggered: win.settling = false }
    Timer { id: peekEnd; interval: Config.values.peek_seconds * 1000; onTriggered: win.peek = false }
    Timer { id: opener; interval: Config.values.open_delay; onTriggered: win.enter() }
    Timer { id: closer; interval: win.settling ? 2500 : Config.values.close_delay; onTriggered: if (!(win.typing && win.active)) { win.open = false; win.typing = false } }
    Timer { interval: 2500; running: win.open && win.tab === 4; repeat: true; onTriggered: if (!vol.pressed && !sun.pressed && !controls.sliding) Tools.loadControls() }

    // Core Animation's default curve. One that starts at full speed covers 100 pixels in its first frame, which looks like stutter however steady the frames are.
    component Glide: NumberAnimation { duration: 380 * win.pace; easing.type: Easing.BezierSpline; easing.bezierCurve: win.curves[win.opt.curve] }
    component Step: NumberAnimation { duration: 560 * win.pace; easing.type: Easing.BezierSpline; easing.bezierCurve: [.4, 0, .15, 1, 1, 1] } // one lyric to the next
    component T: Text { color: win.ink; font.family: win.font; font.pixelSize: 13; textFormat: Text.PlainText; elide: Text.ElideRight }
    component Btn: Rectangle {
        id: btn
        property string icon
        property string label: ""
        property bool on: false
        property bool plain: false // no background until the pointer is over it
        property bool bare: false // never a background: the icon itself gets darker
        property color tint: "white"
        property int size: 34
        property real glyph: .5
        readonly property color fg: on && !plain ? win.inkOn(tint) : win.ink
        signal hit
        implicitWidth: label ? inside.implicitWidth + size * .9 : size; implicitHeight: size; radius: size / 2
        opacity: enabled ? 1 : .35
        color: bare ? "transparent" : on && !plain ? (hov.hovered ? Qt.darker(tint, 1.1) : tint) : hov.hovered ? win.hover : plain ? "transparent" : win.raised
        scale: tap.pressed ? .95 : 1
        Behavior on scale { NumberAnimation { duration: 90 } }
        Behavior on color { ColorAnimation { duration: 130 } }
        Row { id: inside; anchors.centerIn: parent; spacing: 8
            Glyph { visible: !!btn.icon; anchors.verticalCenter: parent.verticalCenter; width: btn.label ? 17 : btn.size * btn.glyph; height: width; source: btn.icon; tint: btn.fg; opacity: !btn.bare ? 1 : tap.pressed ? .5 : hov.hovered ? .72 : 1; Behavior on opacity { NumberAnimation { duration: 110 } } }
            T { visible: !!btn.label; anchors.verticalCenter: parent.verticalCenter; text: btn.label; color: btn.fg; font.pixelSize: btn.size < 30 ? 12 : 13; font.weight: Font.DemiBold } }
        HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
        TapHandler { id: tap; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: btn.hit() } // keeps the click to itself, or what the button lies on gets it too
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
        property int pad: 22
        property var options: [] // [words, value] each
        property var chosen
        readonly property Item spotlit: { const n = cells.count; return n ? cells.itemAt(options.findIndex(o => o[1] === chosen)) : null }
        signal pick(var v)
        implicitWidth: strip.implicitWidth + 4; implicitHeight: 26; radius: 13; color: win.card
        Rectangle { visible: !!seg.spotlit; x: seg.spotlit ? seg.spotlit.x + 2 : 0; y: 2; width: seg.spotlit ? seg.spotlit.width : 0; height: 22; radius: 11; color: "white"; z: 1; clip: true; Behavior on x { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            // The same names again in black, seen only through the pill, so they stay readable while it slides
            Row { x: 2 - parent.x; Repeater { model: seg.options; Item { required property var modelData; implicitWidth: dark.implicitWidth + seg.pad; implicitHeight: 22; T { id: dark; anchors.centerIn: parent; text: parent.modelData[0]; font.pixelSize: 12; font.weight: Font.Medium; color: "#1c1c1e" } } } } }
        Row { id: strip; x: 2; y: 2
            Repeater { id: cells; model: seg.options
                Item { id: cell; required property var modelData; property string label: modelData[0]; signal hit; implicitWidth: words.implicitWidth + seg.pad; implicitHeight: 22; onHit: seg.pick(modelData[1])
                    T { id: words; anchors.centerIn: parent; text: cell.label; font.pixelSize: 12; font.weight: Font.Medium }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: cell.hit() }
                    Accessible.role: Accessible.RadioButton; Accessible.name: label; Accessible.checked: seg.spotlit === cell } } }
    }
    component Face: Item {
        id: face
        required property var who
        property int size: 50
        property color ring: who.speaking ? win.live : "transparent"
        property int inset: 4 // between the ring and the picture
        property bool plain: false // small ones have no halo and no badge, whoever is muted is only faded
        readonly property bool quiet: !!(who.mute || who.deaf)
        implicitWidth: size; implicitHeight: size
        Rectangle { visible: !face.plain; anchors.fill: parent; anchors.margins: -3; radius: width / 2; color: "transparent"; border.width: 3; border.color: Qt.alpha(face.ring, face.ring.a * .35); Behavior on border.color { ColorAnimation { duration: 90 } } }
        Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 2; border.color: face.ring; Behavior on border.color { ColorAnimation { duration: 90 } } }
        Rectangle { anchors.fill: parent; anchors.margins: face.inset; radius: width / 2; opacity: face.quiet ? .6 : 1
            gradient: Gradient { GradientStop { position: 0; color: Qt.hsla(win.hueOf(face.who.name), .55, .62, 1) } GradientStop { position: 1; color: Qt.hsla(win.hueOf(face.who.name), .55, .38, 1) } }
            T { visible: pic.status !== Image.Ready; anchors.centerIn: parent; text: face.who.name.charAt(0).toUpperCase(); font.pixelSize: face.size * .36; font.weight: Font.DemiBold }
            Image { id: pic; anchors.fill: parent; source: face.who.avatar; asynchronous: true; visible: false; sourceSize.width: 64 }
            Rectangle { id: round; anchors.fill: parent; radius: width / 2; visible: false; layer.enabled: true }
            MultiEffect { anchors.fill: parent; source: pic; visible: pic.status === Image.Ready; maskEnabled: true; maskThresholdMin: .5; maskSpreadAtMin: 1; maskSource: round }
        }
        Rectangle { visible: face.quiet && !face.plain; width: face.size * .38; height: width; radius: width / 2; anchors.right: parent.right; anchors.bottom: parent.bottom; color: win.stop
            Glyph { anchors.centerIn: parent; width: parent.width * .7; height: width; source: face.who.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: "white" } }
    }
    component Art: Image { asynchronous: true; visible: false; fillMode: Image.PreserveAspectCrop; sourceSize.width: 192 }
    // A small look at a picture file, whole rather than cropped
    component Thumb: Image { asynchronous: true; cache: false; fillMode: Image.PreserveAspectFit; sourceSize: Qt.size(220, 220) }
    component Cover: Rectangle {
        id: cover
        property int size: 78
        implicitWidth: size; implicitHeight: size; radius: size * .2; color: win.raised
        Glyph { anchors.centerIn: parent; width: cover.size * .45; height: width; source: "view-media-track"; tint: win.faint; visible: art.status !== Image.Ready }
        // The old picture stays until the new one has loaded
        Art { source: Music.art; onStatusChanged: if (status !== Image.Loading) art.source = status === Image.Ready ? source : "" }
        Art { id: art; anchors.fill: parent }
        Rectangle { id: artShape; anchors.fill: parent; radius: cover.radius; visible: false; layer.enabled: true }
        MultiEffect { anchors.fill: parent; source: art; visible: art.status === Image.Ready; maskEnabled: true; maskThresholdMin: .5; maskSpreadAtMin: 1; maskSource: artShape }
    }
    component Lyric: T { font.pixelSize: win.opt.lyric_size; font.weight: Font.DemiBold; property bool rtl: parent.rtl; horizontalAlignment: rtl ? Text.AlignRight : Text.AlignLeft; transformOrigin: rtl ? Item.TopRight : Item.TopLeft }
    // The line being sung and the one after it. The next line rises into place and grows, so it's one size of text, scaled.
    component Verse: Item {
        id: verse
        property string old
        property string line
        property string next
        property bool risen // the new line was already showing as the next one
        property bool stays // the next one is still the next one, in a break
        property real slide: 1
        readonly property bool rtl: /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]/.test(line + next) // Arabic, Hebrew and so on read from the right
        readonly property int low: Math.round(win.opt.lyric_size * 1.47)
        readonly property real small: .82
        implicitHeight: low + 18
        function turn() {
            const l = Music.line || "…", n = Music.after
            if (l === line && n === next) return
            risen = l === next; stays = n === next; old = line; line = l; next = n
            if (visible) climb.restart(); else { climb.stop(); slide = 1 }
        }
        Component.onCompleted: turn()
        Connections { target: Music; function onLyricChanged() { verse.turn() } }
        Step { id: climb; target: verse; property: "slide"; from: 0; to: 1 }
        Lyric { width: verse.width; text: verse.old; visible: verse.slide < 1; y: -14 * verse.slide; opacity: 1 - 2.4 * verse.slide }
        Lyric { width: verse.width; text: verse.line; y: verse.low * (1 - verse.slide); scale: verse.small + (1 - verse.small) * verse.slide; opacity: verse.risen ? .5 + .5 * verse.slide : verse.slide }
        Lyric { visible: win.opt.lyric_next || verse.slide < 1 && verse.risen; width: verse.width; text: verse.next; y: verse.low + (verse.stays ? 0 : 12 * (1 - verse.slide)); scale: verse.small; opacity: verse.stays ? .5 : verse.slide - .5 }
    }
    // Follow the sound while music plays. When it can't be heard each bar sways in its own time instead. Nothing runs when paused or out of sight.
    // A fixed size, not a Row: that would be as tall as its tallest bar, and the whole thing would bob as it's centred again.
    component Bars: Item {
        id: bars
        readonly property bool live: visible && Music.playing
        readonly property bool follow: live && Config.values.bars_follow_sound && Sound.hearing
        implicitWidth: 18; implicitHeight: 16
        Repeater { model: [.6, 1, .9, .7]
            Rectangle {
                id: bar
                required property int index
                required property real modelData
                property real level: .1
                function go(to, ms) { ease.to = to; ease.duration = ms; ease.restart() }
                function sway() { if (!bars.live) go(.1, 300); else if (!bars.follow) go(modelData * (level > modelData * .55 ? .1 + .35 * Math.random() : .6 + .4 * Math.random()), 260 + 200 * Math.random()) }
                x: 5 * index; y: (16 - height) / 2; width: 3; height: 3 + 12 * level; radius: 1.5; color: win.opt.bars_colour === "cover" && Music.tint ? Qt.lighter(Music.tint, 1.5) : win.opt.bars_colour === "accent" ? win.accent : win.ink; antialiasing: true
                NumberAnimation { id: ease; target: bar; property: "level"; easing.type: bars.follow ? Easing.OutSine : Easing.InOutSine; onFinished: if (bars.live) bar.sway() }
                Connections { target: bars; function onLiveChanged() { bar.sway() } function onFollowChanged() { bar.sway() } }
                Connections { target: Sound; enabled: bars.follow; function onLevels(l) { bar.go(l[bar.index], 120) } }
                Component.onCompleted: if (bars.live) sway()
            } }
    }
    component BarName: Row { property string icon; property string label; property color shade; x: 14; height: 42; spacing: 12; visible: !!label
        Glyph { anchors.verticalCenter: parent.verticalCenter; width: 19; height: 19; source: parent.icon; tint: parent.shade }
        T { anchors.verticalCenter: parent.verticalCenter; text: parent.label; color: parent.shade; font.weight: Font.Medium }
    }
    // A thin line for scrubbing, or with a label a fat bar with its name inside
    component Track: Item {
        id: track
        property real value: 0
        property string icon: ""
        property string label: ""
        property bool late: false // tells where it was let go, not every step on the way
        property real grabbed: 0
        readonly property real part: Math.max(0, Math.min(1, late && pressed ? grabbed : value))
        readonly property bool pressed: drag.pressed
        signal moved(real v)
        implicitHeight: label ? 42 : 20
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: track.label ? 42 : drag.containsMouse || drag.pressed ? 7 : 5; radius: height / 2; color: win.raised
            Behavior on height { NumberAnimation { duration: 120 } }
            BarName { icon: track.icon; label: track.label; shade: win.ink }
            Rectangle { width: track.label ? 42 + (parent.width - 42) * track.part : Math.max(parent.height, parent.width * track.part); height: parent.height; radius: height / 2; color: "white"; clip: !!track.label
                BarName { icon: track.icon; label: track.label; shade: "#1c1c1e" } } }
        MouseArea { id: drag; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            function go(x) { const pad = track.label ? 21 : 0; const v = Math.max(0, Math.min(1, (x - pad) / (width - 2 * pad))); if (track.late) track.grabbed = v; else track.moved(v) }
            onPressed: m => go(m.x); onPositionChanged: m => { if (pressed) go(m.x) }; onReleased: if (track.late) track.moved(track.grabbed) }
    }
    // ---- grouped rows, as in System Settings
    component Card: Rectangle {
        default property alias rows: stack.data
        Layout.fillWidth: true; implicitHeight: stack.implicitHeight; radius: 16; color: win.card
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
        T { anchors.left: name.right; anchors.leftMargin: 8; anchors.right: held.left; anchors.baseline: name.baseline; text: line.note; color: win.faint; font.pixelSize: 11; elide: Text.ElideMiddle }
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
    // ---- Advanced: one row for a setting described in options.py
    component Option: Item {
        id: one
        required property var modelData
        readonly property var value: Config.values[modelData.key]
        readonly property bool changed: JSON.stringify(value) !== JSON.stringify(Config.defaults[modelData.key])
        property real held: NaN // while its slider is being dragged; saved on letting go
        readonly property real number: !isNaN(held) ? held : modelData.kind === "slide" ? value : modelData.kind === "hue" ? Math.max(0, win.accent.hsvHue) * 360 : 0
        readonly property var choices: modelData.options || []
        readonly property int chosen: choices.findIndex(c => c[1] === value)
        property string moving: "" // the tab picked up, for the order
        function save(v) { Config.set(modelData.key, v) }
        function round(v) { const m = modelData; return Math.max(m.low, Math.min(m.high, Math.round(v / m.by) * m.by)) }
        function turn(by) { const n = choices.length; save(choices[((chosen < 0 ? 0 : chosen + by) + n) % n][1]) }
        function shift(by) { const keys = win.ordered.filter(t => t.key).map(t => t.key), seen = win.shown.filter(t => t.key).map(t => t.key), to = seen[seen.indexOf(moving) + by]
            if (!to || !moving) return; const a = keys.indexOf(moving), b = keys.indexOf(to); keys.splice(a, 1); keys.splice(b, 0, moving); save(keys) }
        visible: !(modelData.pill && win.cutWidth) && !(modelData.wrap && !win.cutWidth)
        Layout.fillWidth: true; implicitHeight: modelData.note ? 52 : 38
        Rectangle { visible: one.y > 0; width: parent.width; height: 1; color: "#14ffffff" }
        T { y: 10; width: parent.width - tools.width - 8; text: one.modelData.label }
        T { visible: !!one.modelData.note; y: 31; width: parent.width; text: one.modelData.note; color: win.faint; font.pixelSize: 11 }
        RowLayout { id: tools; anchors.right: parent.right; height: 38; spacing: 6
            Toggle { visible: one.modelData.kind === "flip"; label: one.modelData.label; on: one.value === true; onHit: one.save(!on) }
            Segments { visible: one.modelData.kind === "pick"; options: one.modelData.kind === "pick" ? one.choices : []; chosen: one.value; onPick: v => one.save(v) }
            RowLayout { visible: one.modelData.kind === "slide"; spacing: 4
                Btn { size: 20; label: "−"; implicitWidth: 20; Accessible.name: "Less"; onHit: one.save(one.round(one.value - one.modelData.by)) }
                Track { Layout.preferredWidth: 84; value: one.modelData.kind === "slide" ? (one.number - one.modelData.low) / (one.modelData.high - one.modelData.low) : 0
                    onMoved: v => one.held = one.round(one.modelData.low + v * (one.modelData.high - one.modelData.low)); onPressedChanged: if (!pressed && !isNaN(one.held)) { const v = one.held; one.held = NaN; one.save(v) } }
                Btn { size: 20; label: "+"; implicitWidth: 20; Accessible.name: "More"; onHit: one.save(one.round(one.value + one.modelData.by)) }
                T { Layout.preferredWidth: 54; horizontalAlignment: Text.AlignRight; text: one.number + (one.modelData.unit === "%" ? "%" : one.modelData.unit ? " " + one.modelData.unit : ""); font.pixelSize: 12; font.features: { "tnum": 1 } } }
            RowLayout { visible: one.modelData.kind === "step"; spacing: 4
                Btn { size: 20; label: "‹"; implicitWidth: 20; Accessible.name: "The one before"; onHit: one.turn(-1) }
                T { Layout.preferredWidth: 128; horizontalAlignment: Text.AlignHCenter; text: one.chosen < 0 ? String(one.value) : one.choices[one.chosen][0]; font.weight: Font.Medium; font.pixelSize: 12 }
                Btn { size: 20; label: "›"; implicitWidth: 20; Accessible.name: "The next one"; onHit: one.turn(1) } }
            Item { visible: one.modelData.kind === "hue"; implicitWidth: 180; implicitHeight: 20
                function at(x) { one.held = Math.max(0, Math.min(359, x / width * 360)) }
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 8; radius: 4; gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#ff4040" } GradientStop { position: .17; color: "#ffff40" } GradientStop { position: .33; color: "#40ff40" } GradientStop { position: .5; color: "#40ffff" } GradientStop { position: .67; color: "#4040ff" } GradientStop { position: .83; color: "#ff40ff" } GradientStop { position: 1; color: "#ff4040" } } }
                Rectangle { x: (parent.width - 16) * one.number / 360; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; radius: 8; color: isNaN(one.held) ? win.accent : Qt.hsva(one.held / 360, .75, 1, 1); border.width: 2; border.color: "white" }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onPressed: m => parent.at(m.x); onPositionChanged: m => parent.at(m.x); onReleased: { const h = one.held; one.held = NaN; one.save(String(Qt.hsva(h / 360, .75, 1, 1))) } } }
            RowLayout { visible: one.modelData.kind === "order"; spacing: 2
                Repeater { model: one.modelData.kind === "order" ? win.shown.filter(t => t.key) : []
                    Btn { required property var modelData; size: 22; glyph: .64; plain: one.moving !== modelData.key; icon: modelData.icon; on: one.moving === modelData.key; Accessible.name: modelData.name; onHit: one.moving = on ? "" : modelData.key } }
                Btn { enabled: !!one.moving; size: 20; label: "‹"; implicitWidth: 20; Accessible.name: "Move left"; onHit: one.shift(-1) }
                Btn { enabled: !!one.moving; size: 20; label: "›"; implicitWidth: 20; Accessible.name: "Move right"; onHit: one.shift(1) } }
            Btn { opacity: one.changed ? 1 : 0; enabled: one.changed; plain: true; size: 20; glyph: .7; icon: "view-refresh"; Accessible.name: "Put back " + one.modelData.label; onHit: Config.reset([one.modelData.key]) } }
    }
    // ---- Advanced: every setting, in a window of its own, made only while it's open. An ordinary window, so it may have the keyboard
    Loader {
        id: advanced
        active: false
        property string group: ""
        function show(name) { group = name; if (item) { item.pick(name); item.raise(); item.requestActivate() } else active = true }
        sourceComponent: Window {
            id: deep
            width: 860; height: 620; minimumWidth: 720; minimumHeight: 440; visible: true; title: "cc-notch settings"; color: "#0c0c0f"; transientParent: null
            readonly property var groups: [...Config.advanced.map(g => g.name), "Folder", "All settings"]
            property int group: 0
            property bool sure: false
            function pick(name) { const i = groups.indexOf(name); group = i < 0 ? 0 : i; sure = false; rows.contentY = 0 }
            Component.onCompleted: { pick(advanced.group); requestActivate() }
            onClosing: Qt.callLater(() => advanced.active = false)
            RowLayout { anchors.fill: parent; anchors.margins: 18; spacing: 16
                ColumnLayout { Layout.preferredWidth: 150; Layout.maximumWidth: 150; Layout.fillHeight: true; spacing: 2
                    T { text: "Settings"; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.bottomMargin: 10; Layout.leftMargin: 10 }
                    Repeater { model: deep.groups
                        Rectangle { id: part; required property string modelData; required property int index; readonly property bool on: deep.group === index
                            Layout.fillWidth: true; Layout.topMargin: index === Config.advanced.length ? 10 : 0; implicitHeight: 32; radius: 16; color: on ? "white" : ph.hovered ? win.card : "transparent"
                            T { x: 14; width: parent.width - 18; height: parent.height; verticalAlignment: Text.AlignVCenter; text: part.modelData; font.pixelSize: 13; font.weight: Font.Medium; color: part.on ? "#1c1c1e" : win.ink }
                            HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: deep.pick(part.modelData) }
                            Accessible.role: Accessible.PageTab; Accessible.name: modelData } }
                    Item { Layout.fillHeight: true } }
                Rectangle { Layout.fillWidth: true; Layout.fillHeight: true; radius: 18; color: win.card
                    Flickable { id: rows; anchors.fill: parent; anchors.margins: 6; anchors.leftMargin: 18; anchors.rightMargin: 14; contentHeight: list.implicitHeight + 12; clip: true; boundsBehavior: Flickable.StopAtBounds
                        ColumnLayout { id: list; y: 6; width: parent.width; spacing: 0
                            readonly property var here: Config.advanced[deep.group]
                            Repeater { model: list.here ? list.here.rows : []; Option {} }
                            WidgetSetup { visible: !!list.here && list.here.name === "Widgets" }
                            Item { visible: !!list.here; Layout.fillWidth: true; implicitHeight: 44
                                Rectangle { width: parent.width; height: 1; color: "#14ffffff" }
                                Btn { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; size: 26; label: Config.canUndo ? "Undo" : "Reset These"; onHit: Config.canUndo ? Config.undo() : Config.reset(list.here.rows.map(r => r.key)) } }
                            // the notch's own folder
                            ColumnLayout { visible: deep.groups[deep.group] === "Folder"; Layout.fillWidth: true; spacing: 0
                                Line { label: "The notch's folder"; note: Config.where; Btn { size: 24; label: "Open"; onHit: Config.openFolder() } }
                                Item { Layout.fillWidth: true; implicitHeight: 48
                                    Rectangle { width: parent.width; height: 1; color: "#14ffffff" }
                                    RowLayout { anchors.fill: parent; spacing: 8
                                        Box { id: folderBox; Layout.fillWidth: true; text: Config.values.folder; hint: "~/cc-notch"; onEntered: t => Config.set("folder", t.trim() || "~/cc-notch") }
                                        Btn { size: 28; label: "Use"; enabled: folderBox.text.trim() !== Config.values.folder; opacity: enabled ? 1 : .45; onHit: Config.set("folder", folderBox.text.trim() || "~/cc-notch") }
                                        Btn { size: 28; label: "Default"; visible: Config.values.folder !== "~/cc-notch"; onHit: { Config.set("folder", "~/cc-notch"); folderBox.text = "~/cc-notch" } } } }
                                T { Layout.fillWidth: true; Layout.topMargin: 6; Layout.bottomMargin: 10; wrapMode: Text.Wrap; font.pixelSize: 12; color: win.faint; text: "Downloads, the photos for the Photos widget, the mood board's pictures and saved drawings go in folders in here. The settings stay where they are. Files already in the old folder aren't moved." } }
                            // everything at once
                            ColumnLayout { visible: deep.groups[deep.group] === "All settings"; Layout.fillWidth: true; spacing: 0
                                Line { label: "Settings file"; note: "Changes you save there apply at once"; Btn { size: 24; label: "Open"; onHit: Config.openFile() } }
                                Line { label: "Changed from default"; note: String(Object.keys(Config.defaults).filter(k => JSON.stringify(Config.values[k]) !== JSON.stringify(Config.defaults[k])).length) + " of " + Object.keys(Config.defaults).length }
                                Line { label: "Reset everything"; note: deep.sure ? "Sign-ins, to-dos and the shelf stay" : ""
                                    Btn { visible: Config.canUndo; size: 24; label: "Undo"; onHit: { Config.undo(); deep.sure = false } }
                                    Btn { visible: !Config.canUndo; size: 24; label: deep.sure ? "Yes, Reset" : "Reset…"; on: deep.sure; tint: win.stop; onHit: if (deep.sure) { Config.reset([]); deep.sure = false } else deep.sure = true } } } } }
                    Rectangle { visible: rows.contentHeight > rows.height; x: parent.width - 7; y: 10 + (parent.height - 20 - height) * rows.contentY / Math.max(1, rows.contentHeight - rows.height); width: 3; height: (parent.height - 20) * rows.height / rows.contentHeight; radius: 1.5; color: win.hover } } }
        }
    }
    // A box to type into, in the Advanced window
    component Box: Rectangle {
        id: box
        property alias text: input.text
        property string hint
        property int most: 120
        signal entered(string text)
        implicitHeight: 32; radius: 16; color: win.raised; border.width: input.activeFocus ? 1.5 : 0; border.color: win.accent
        TextInput { id: input; anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; verticalAlignment: TextInput.AlignVCenter; clip: true; color: win.ink; selectionColor: win.accent; selectByMouse: true; font.family: win.font; font.pixelSize: 13; maximumLength: box.most
            onAccepted: box.entered(text)
            T { visible: !input.text; anchors.verticalCenter: parent.verticalCenter; text: box.hint; color: win.faint; font.pixelSize: 13 } }
        HoverHandler { cursorShape: Qt.IBeamCursor }
        Accessible.role: Accessible.EditableText; Accessible.name: hint
    }
    component Heading: T { Layout.topMargin: 18; Layout.bottomMargin: 4; font.pixelSize: 14; font.weight: Font.DemiBold }
    // What the widgets keep, set up here rather than typed into on the desktop
    component WidgetSetup: ColumnLayout {
        id: kit
        property var habits: Things.shown("habits").items
        property var countdowns: Things.shown("countdown").items
        Connections { target: Things; function onChanged(kind) { if (kind === "habits") kit.habits = Things.shown("habits").items; if (kind === "countdown") kit.countdowns = Things.shown("countdown").items } }
        Layout.fillWidth: true; spacing: 0
        Heading { text: "Weather" }
        Line { label: "Place"; note: Things.placeNote || Things.place || "None yet, so nothing is asked"
            Btn { visible: !!Things.place; size: 24; label: "Forget"; onHit: Things.forgetPlace() } }
        RowLayout { Layout.fillWidth: true; Layout.bottomMargin: 6; spacing: 8
            Box { id: town; Layout.fillWidth: true; hint: "A town, in English"; onEntered: t => { Things.findPlace(t); text = "" } }
            Btn { size: 28; label: "Find"; enabled: !!town.text.trim(); opacity: enabled ? 1 : .45; onHit: { Things.findPlace(town.text); town.text = "" } } }
        Heading { text: "Habits" }
        Repeater { model: kit.habits
            Line { required property var modelData; label: modelData.name; note: modelData.streak > 1 ? modelData.streak + " days in a row" : ""
                Btn { size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Remove " + parent.parent.modelData.name; onHit: Things.do("habits", "remove", parent.parent.modelData.id) } } }
        RowLayout { Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 6; spacing: 8
            Box { id: habit; Layout.fillWidth: true; hint: kit.habits.length >= 12 ? "That's the most there's room for" : "Something to do every day"; most: 60; onEntered: t => { if (t.trim()) Things.do("habits", "add", t); text = "" } }
            Btn { size: 28; label: "Add"; enabled: !!habit.text.trim() && kit.habits.length < 12; opacity: enabled ? 1 : .45; onHit: { Things.do("habits", "add", habit.text); habit.text = "" } } }
        Heading { text: "Countdowns" }
        Repeater { model: kit.countdowns
            Line { required property var modelData; label: modelData.name; note: modelData.days === 0 ? "Today" : modelData.days === 1 ? "Tomorrow" : "In " + modelData.days + " days"
                Btn { size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Remove " + parent.parent.modelData.name; onHit: Things.do("countdown", "remove", parent.parent.modelData.id) } } }
        RowLayout { Layout.fillWidth: true; Layout.topMargin: 4; spacing: 8
            Box { id: what; Layout.fillWidth: true; Layout.preferredWidth: 3; hint: "What, like: Trip to the coast"; most: 80 }
            Box { id: when; Layout.fillWidth: true; Layout.preferredWidth: 2; hint: "When, like: 1 March"; most: 30; onEntered: add() }
            Btn { size: 28; label: "Add"; enabled: !!what.text.trim() && !!when.text.trim(); opacity: enabled ? 1 : .45; onHit: parent.add() }
            property bool wrong: false
            function add() { if (Things.addCountdown(what.text, when.text)) { what.text = ""; when.text = ""; wrong = false } else wrong = true } }
        T { Layout.fillWidth: true; Layout.topMargin: 4; font.pixelSize: 11; color: parent.children[parent.children.length - 2].wrong ? win.stop : win.faint; text: "The date can be 2027-03-01, 1/3, 1 March, March 1 or in 30 days" }
        Heading { text: "Photos" }
        Line { label: "Pictures from"; note: Config.where + "/Photos"; Btn { size: 24; label: "Open"; onHit: Things.do("photos", "open", "") } }
        Item { implicitHeight: 8 }
    }
    component Empty: T { horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; color: win.faint; lineHeight: 1.15 }

    // Black, flaring out to meet the edge of the screen, with a light in the far corner when there's something to see.
    // Outside `notch`, which clips. One path for all of it, so the light can't spill past the corners.
    Vector.Shape {
        id: body
        x: notch.x; y: notch.y; width: notch.width; height: notch.height
        property real glow: (win.open ? 1 : win.peek ? .85 : 0) * win.opt.glow / 100
        opacity: win.cutWidth ? 1 : win.opt.solid / 100
        property real second: win.open && win.tab === 7 && win.calling ? .8 * Math.min(1, win.opt.glow / 100) : 0 // calls have two colours
        property color shade: win.shade
        property real flare: win.opt.flare * (win.open ? 1 : win.peek ? .86 : win.tucked ? 0 : .5)
        property real corner: win.open ? win.opt.corner_open : win.peek ? Math.min(26, win.opt.corner_open) : win.opt.corner_closed
        readonly property real r: Math.min(corner, height / 2)
        readonly property string outline: `M${-flare} 0Q0 0 0 ${flare}V${height - r}C0 ${height - r * .4} ${r * .4} ${height} ${r} ${height}H${width - r}C${width - r * .4} ${height} ${width} ${height - r * .4} ${width} ${height - r}V${flare}Q${width} 0 ${width + flare} 0Z`
        Behavior on glow { Glide {} }
        Behavior on second { Glide {} }
        Behavior on flare { Glide {} }
        Behavior on corner { Glide {} }
        Behavior on shade { ColorAnimation { duration: 450 } }
        preferredRendererType: Vector.Shape.CurveRenderer
        transform: Scale { yScale: win.low ? -1 : 1; origin.y: notch.height / 2 }
        Vector.ShapePath { strokeColor: "transparent"; PathSvg { path: body.outline }
            fillGradient: Vector.RadialGradient { centerX: body.width * .06; centerY: body.height; centerRadius: body.width * .95; focalX: centerX; focalY: centerY
                GradientStop { position: 0; color: win.dim(body.shade, body.glow) } GradientStop { position: .45; color: win.dim(body.shade, body.glow * .5) } GradientStop { position: 1; color: win.dim(body.shade, body.glow * .1) } } }
        Vector.ShapePath { strokeColor: "transparent"; PathSvg { path: body.outline }
            fillGradient: Vector.RadialGradient { centerX: body.width; centerY: body.height; centerRadius: body.width * .7; focalX: centerX; focalY: centerY
                GradientStop { position: 0; color: Qt.rgba(.2, .68, .42, body.second) } GradientStop { position: 1; color: Qt.rgba(.1, .4, .25, 0) } } }
        Vector.ShapePath { strokeColor: "transparent"; PathSvg { path: body.outline } // black again at the edge of the screen
            fillGradient: Vector.LinearGradient { x1: 0; y1: 0; x2: 0; y2: body.height
                GradientStop { position: 0; color: "black" } GradientStop { position: win.cutHeight / body.height * .8; color: "black" } GradientStop { position: .8; color: "transparent" } } }
    }
    Item {
        id: notch
        x: Math.round((parent.width - width) * Config.values.position / 100); y: win.low ? parent.height - height : 0
        width: win.goalWidth; height: win.goalHeight
        clip: true
        Behavior on width { Glide {} }
        Behavior on height { Glide {} }
        HoverHandler { id: hover }
        TapHandler { enabled: !win.open; onTapped: win.enter() }
        DropArea {
            id: files; anchors.fill: parent; keys: ["text/uri-list"]
            onEntered: d => { if (d.hasUrls) { closer.stop(); win.peek = false; win.open = true; win.tab = 3; Store.check() } else d.accepted = false }
            onExited: closer.start()
            readonly property bool link: containsDrag && drag.x > width / 2 // the right half uploads, the left only keeps
            onDropped: d => { const up = d.x > width / 2; Tools.addFiles(d.urls); if (up) Store.send(d.urls); d.accept(Qt.CopyAction); closer.start() }
        }

        // ---- closed
        // What's on the closed notch waits for the rest to leave, and goes at once when it opens
        component Closed: RowLayout {
            id: shut
            property bool shown
            opacity: 0; visible: opacity > 0
            states: State { name: "shown"; when: shut.shown; PropertyChanges { shut.opacity: 1 } }
            transitions: [Transition { to: "shown"; SequentialAnimation { PauseAnimation { duration: 190 * win.pace } NumberAnimation { property: "opacity"; duration: 180 * win.pace } } },
                Transition { from: "shown"; NumberAnimation { property: "opacity"; duration: 90 * win.pace } }]
        }
        component Words: T { property Item box: parent; width: Math.min(box.limit, implicitWidth); x: box.centred ? (box.width - width) / 2 : 0; font.weight: Font.Medium; font.pixelSize: box.size }
        // The old words leave upwards while the new ones come up from below
        component Said: Item {
            id: words
            property string text: win.said
            readonly property bool due: win.song && !win.calling
            visible: due && (!!text || slide < 1)
            property string old
            property string shown
            property real slide: 1
            property int size: 13
            property real limit: 340
            property bool centred: true
            Layout.preferredWidth: implicitWidth // said outright, because a layout takes an implicit width of nothing for "don't know"
            implicitWidth: Math.min(limit, fresh.implicitWidth); implicitHeight: fresh.implicitHeight + 8; clip: true
            onTextChanged: { old = shown; shown = text; if (due && !win.open) rise.restart(); else { rise.stop(); slide = 1 } }
            Step { id: rise; target: words; property: "slide"; from: 0; to: 1; duration: 420 * win.pace }
            Words { text: words.old; visible: words.slide < 1; y: 4 - 11 * words.slide; opacity: 1 - words.slide * 1.7 }
            Words { id: fresh; text: words.shown; y: 4 + 11 * (1 - words.slide); opacity: words.slide * 3 - 2 } // once the notch is wide enough
            Accessible.role: Accessible.StaticText; Accessible.name: text
        }
        component News: Row { spacing: 7; visible: win.messagesIcon || win.mailIcon
            Glyph { visible: win.messagesIcon; width: 15; height: 15; source: "dialog-messages"; tint: win.accent }
            Glyph { visible: win.mailIcon; width: 15; height: 15; source: "mail-message"; tint: win.accent } }
        component Ring: Vector.Shape { implicitWidth: 16; implicitHeight: 16; preferredRendererType: Vector.Shape.CurveRenderer; opacity: Focus.running ? 1 : .5
            Vector.ShapePath { strokeColor: "#40ffffff"; strokeWidth: 2.5; fillColor: "transparent"; PathAngleArc { centerX: 8; centerY: 8; radiusX: 6.5; radiusY: 6.5; startAngle: 0; sweepAngle: 360 } }
            Vector.ShapePath { strokeColor: "#ff8a5c"; strokeWidth: 2.5; fillColor: "transparent"; capStyle: Vector.ShapePath.RoundCap; PathAngleArc { centerX: 8; centerY: 8; radiusX: 6.5; radiusY: 6.5; startAngle: -90; sweepAngle: 360 * Focus.left / Math.max(1, Focus.length) } } }
        component Remaining: T { text: win.minutesOf(Focus.left); font.weight: Font.DemiBold; font.features: { "tnum": 1 }; opacity: Focus.running ? 1 : .5 }
        component Live: Item { implicitWidth: 18; implicitHeight: 18; Rectangle { anchors.fill: parent; radius: 9; color: win.live; opacity: .25 } Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 5; color: win.live } }
        component Faces: Row {
            id: crowd
            property int size: 22
            readonly property int shown: Math.min(Discord.people.length, win.opt.call_faces_most)
            visible: win.calling && win.opt.call_faces && shown > 0; spacing: 3
            // By number, not by person: a list would make every picture anew each time somebody speaks
            Repeater { model: crowd.shown; Face { required property int index; who: Discord.people[index] || ({ name: "", avatar: "" }); size: crowd.size; inset: 2; plain: true } }
            T { visible: Discord.people.length > crowd.shown; anchors.verticalCenter: parent.verticalCenter; leftPadding: 2; text: "+" + (Discord.people.length - crowd.shown); color: win.faint; font.pixelSize: 12; font.weight: Font.DemiBold }
        }
        // A download: a ring that fills, which turns into a tick when it's done
        component Fetch: Item { implicitWidth: 18; implicitHeight: 18; visible: win.fetching
            Vector.Shape { id: arc; anchors.fill: parent; preferredRendererType: Vector.Shape.CurveRenderer; opacity: Grab.state === "working" ? 1 : 0; scale: opacity ? 1 : .6
                Behavior on opacity { NumberAnimation { duration: 180 } } Behavior on scale { NumberAnimation { duration: 180 } }
                property real sweep: 360 * Grab.progress; Behavior on sweep { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                Vector.ShapePath { strokeColor: "#40ffffff"; strokeWidth: 2.5; fillColor: "transparent"; PathAngleArc { centerX: 9; centerY: 9; radiusX: 7; radiusY: 7; startAngle: 0; sweepAngle: 360 } }
                Vector.ShapePath { strokeColor: win.accent; strokeWidth: 2.5; fillColor: "transparent"; capStyle: Vector.ShapePath.RoundCap; PathAngleArc { centerX: 9; centerY: 9; radiusX: 7; radiusY: 7; startAngle: -90; sweepAngle: Math.max(4, arc.sweep) } } }
            Rectangle { anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: win.live; scale: win.justSaved ? 1 : 0; opacity: scale
                Behavior on scale { NumberAnimation { duration: 320; easing.type: Easing.OutBack; easing.overshoot: 2 } }
                Glyph { anchors.centerIn: parent; width: 12; height: 12; source: "dialog-ok"; tint: "white" } }
            Accessible.role: Accessible.ProgressBar; Accessible.name: win.justSaved ? "Saved" : "Saving, " + Math.round(Grab.progress * 100) + "%" }
        component Hushed: Glyph { visible: Discord.mute || Discord.deaf; implicitWidth: 15; implicitHeight: 15; source: Discord.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic"; tint: win.stop }
        Closed {
            id: pill; shown: !win.open && !win.peek && !win.cutWidth && !win.tucked
            x: 13; width: parent.width - 26; height: win.opt.closed_height; spacing: 10;
            News {}
            Live { visible: win.calling }
            T { visible: win.calling && win.opt.call_name; Layout.fillWidth: true; Layout.preferredWidth: Math.min(implicitWidth, 150); text: Discord.channel; font.weight: Font.Medium }
            Item { visible: win.calling && !win.opt.call_name; Layout.fillWidth: true }
            Faces { size: win.opt.closed_height - 10 }
            Hushed { visible: win.calling && (Discord.mute || Discord.deaf) }
            Cover { visible: win.song && !win.calling && win.opt.show_cover; size: win.opt.closed_height - 12 }
            Said { id: pillSaid; limit: win.opt.text_limit; Layout.fillWidth: true }
            Item { visible: win.song && !win.calling && !pillSaid.visible; Layout.fillWidth: true }
            Bars { id: pillBars; visible: win.song && !win.calling && win.opt.show_bars }
            Ring { visible: win.focusing && !win.calling }
            Fetch {}
            Remaining { visible: win.focusing && !win.calling && win.opt.focus_time; Layout.fillWidth: !win.song; horizontalAlignment: Text.AlignRight }
            T { id: clock; visible: Config.values.show_clock && !win.song && !win.calling && !win.focusing; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; font.weight: Font.Medium; font.features: { "tnum": 1 }
                Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.text = win.timeNow() } }
        }
        // ---- closed, around a camera housing
        Closed {
            id: leftWing; shown: win.cutWidth > 0 && win.busy && !win.open && !win.peek
            x: 12; height: win.cutHeight; spacing: 8
            News {}
            Live { visible: win.calling }
            Cover { visible: win.song && !win.calling && win.opt.show_cover; size: 20 }
            Said { limit: win.opt.wing_text; centred: false; size: 12 }
            Ring { visible: win.focusing && !win.song && !win.calling }
            T { visible: win.calling && win.opt.call_name; Layout.maximumWidth: 90; text: Discord.channel; font.pixelSize: 12 }
        }
        RowLayout {
            id: rightWing
            opacity: leftWing.opacity; visible: leftWing.visible; anchors.right: parent.right; anchors.rightMargin: 13; height: win.cutHeight; spacing: 8
            Faces { size: 22 }
            Hushed { visible: win.calling && (Discord.mute || Discord.deaf) }
            Bars { id: wingBars; visible: win.song && !win.calling && win.opt.show_bars }
            Remaining { visible: win.focusing && !win.calling && win.opt.focus_time; font.pixelSize: 12 }
            Fetch {}
        }
        // ---- a message or mail lands
        RowLayout {
            x: 20; y: win.cutHeight; width: win.opt.peek_width - 42; height: 82; spacing: 16; visible: win.peek && !win.open
            TapHandler { enabled: win.noteTab === 1; onTapped: { Messages.go(win.note); win.peek = false } } // a message: to its app
            Thumb { id: noteThumb; visible: status === Image.Ready; source: win.note.picture || ""; Layout.preferredWidth: 88; Layout.preferredHeight: 56 }
            Rectangle { implicitWidth: 54; implicitHeight: 54; radius: 27; color: win.raised; visible: (win.noteTab === 8 || win.noteTab === 3) && noteThumb.status !== Image.Ready; Glyph { anchors.centerIn: parent; width: 28; height: 28; source: win.note.picture ? "image-x-generic" : win.noteTab === 3 ? "insert-link" : "chronometer"; tint: win.ink } }
            Face { visible: win.noteTab !== 8 && win.noteTab !== 3; who: ({ name: win.note.title || "?", avatar: "" }); size: 54; ring: Qt.lighter(win.noteShade, 1.15)
                Rectangle { anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: -3; width: 24; height: 24; radius: 12; color: "black"
                    Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 10; color: win.noteShade; Glyph { anchors.centerIn: parent; width: 12; height: 12; source: win.noteTab === 10 ? "view-calendar" : win.noteTab === 5 ? "mail-message" : "dialog-messages"; tint: "white" } } } }
            ColumnLayout { Layout.fillWidth: true; spacing: 3
                RowLayout { T { Layout.fillWidth: true; text: win.note.title; font.pixelSize: 16; font.weight: Font.DemiBold } T { Layout.maximumWidth: 190; text: win.note.app || "Mail"; color: win.faint; font.pixelSize: 12; font.weight: Font.Medium } }
                T { Layout.fillWidth: true; text: win.note.text.replace(/\n/g, " "); font.pixelSize: 14; color: "#e6ffffff" } }
        }
        // ---- open
        Item { // nine in from the sides is just inside the round corners, so nothing pokes out of them while the size changes
        x: 9; y: win.low ? 9 : 0; width: notch.width - 18; height: notch.height - 9; clip: true
        Item {
            id: opened
            width: win.opt.open_width - 40; height: notch.height; x: (notch.width - width) / 2 - 9; y: -parent.y
            opacity: win.open ? 1 : 0; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: (win.open ? 260 : 140) * win.pace } }

            RowLayout { // the tabs stay next to the edge of the screen, whichever one it is
                width: parent.width; height: 30; y: win.low ? notch.height - 41 : win.head; spacing: 2
                Repeater {
                    model: win.shown
                    Rectangle { id: side; required property var modelData; readonly property bool on: win.tab === modelData.page; implicitWidth: 36; implicitHeight: 30; radius: 15; color: on ? win.raised : sh.hovered ? win.card : "transparent"
                        Behavior on color { ColorAnimation { duration: 130 } }
                        Glyph { anchors.centerIn: parent; width: 18; height: 18; source: side.modelData.icon; tint: side.on ? win.ink : sh.hovered ? "#d0ffffff" : "#8cffffff" }
                        HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: win.show(side.modelData.page) }
                        Accessible.role: Accessible.PageTab; Accessible.name: modelData.name
                        Rectangle { visible: (side.modelData.key === "messages" && win.messagesNew > 0) || (side.modelData.key === "mail" && win.mailNew > 0) || (side.modelData.key === "call" && win.calling); width: 7; height: 7; radius: 4; color: side.modelData.key === "call" ? win.live : win.stop; anchors.right: parent.right; anchors.top: parent.top; anchors.rightMargin: 7; anchors.topMargin: 4 } }
                }
                Item { Layout.fillWidth: true }
                Btn { visible: win.tab === 0; size: 28; label: "Lyrics"; on: Config.values.lyrics; onHit: Config.set("lyrics", !on) }
                Btn { visible: win.tab === 1 && Messages.items.length > 0; size: 28; label: "Clear"; onHit: Messages.clear() }
                Btn { visible: win.tab === 10 && Calendar.accounts.length > 0; enabled: !Calendar.busy; size: 28; plain: true; icon: "view-refresh"; Accessible.name: "Check now"; onHit: Calendar.checkNow() }
                Btn { visible: win.tab === 9 && Tasks.done > 0; size: 28; label: "Clear done"; onHit: Tasks.clearDone() }
                Btn { visible: win.tab === 9; size: 28; glyph: .6; icon: "list-add"; on: win.typing; Accessible.name: "Add a to-do"; onHit: win.typing = !win.typing }
                Btn { visible: win.tab === 3 && !!Store.note && Store.status === "missing"; size: 28; label: "Get cc-store"; on: true; onHit: Store.get() }
                Btn { visible: win.tab === 3 && !!Store.note && Store.status === "setup"; size: 28; label: "Open its settings"; on: true; onHit: Store.setUp() }
                Btn { visible: win.tab === 3 && Store.busy; size: 28; label: "Stop"; onHit: Store.stop() }
                Btn { visible: win.tab === 5 && Mail.accounts.length > 0; enabled: !Mail.busy; size: 28; label: Mail.busy ? "Checking…" : "Check now"; onHit: Mail.checkNow() }
            }
            StackLayout {
                    id: pages
                    width: parent.width; height: win.bodyHeight; y: win.low ? 18 : win.head + 44; currentIndex: win.tab
                    onCurrentIndexChanged: { appear.restart(); if (currentIndex === 11 && Grab.junkSize.caches === undefined) Grab.measureJunk(); if (currentIndex === 4) PC.refresh() }
                    NumberAnimation { id: appear; target: pages; property: "opacity"; from: 0; to: 1; duration: 240 * win.pace }

                    ColumnLayout { spacing: 12
                        RowLayout { spacing: 16; Layout.fillWidth: true
                            Cover {}
                            ColumnLayout { Layout.fillWidth: true; spacing: 3
                                T { Layout.fillWidth: true; text: Music.title || "Nothing playing"; horizontalAlignment: Text.AlignLeft; font.pixelSize: 17; font.weight: Font.DemiBold; color: Music.title ? win.ink : win.faint }
                                T { Layout.fillWidth: true; visible: !!Music.artist; text: Music.artist; horizontalAlignment: Text.AlignLeft; color: win.faint; font.pixelSize: 14 } }
                            RowLayout { visible: !!Music.title; spacing: 6
                                Btn { bare: true; size: 44; glyph: .5; icon: "media-skip-backward-symbolic"; onHit: Music.previous() }
                                Btn { bare: true; size: 44; glyph: .58; icon: Music.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: Music.toggle() }
                                Btn { bare: true; size: 44; glyph: .5; icon: "media-skip-forward-symbolic"; onHit: Music.next() } } }
                        RowLayout { visible: Music.length > 0; Layout.fillWidth: true; Layout.preferredHeight: 18; spacing: 12
                            T { Layout.preferredWidth: 34; horizontalAlignment: Text.AlignRight; text: win.clockOf(scrub.pressed ? scrub.grabbed * Music.length : Music.position); color: "#c8ffffff"; font.pixelSize: 12; font.weight: Font.Medium; font.features: { "tnum": 1 } }
                            Track { id: scrub; late: true; Layout.fillWidth: true; value: Music.length > 0 ? Music.position / Music.length : 0; onMoved: v => Music.seek(v * Music.length) }
                            T { Layout.preferredWidth: 34; text: win.clockOf(Music.length); color: "#c8ffffff"; font.pixelSize: 12; font.weight: Font.Medium; font.features: { "tnum": 1 } } }
                        Verse { visible: win.sung && Config.values.lyrics; Layout.fillWidth: true; Layout.leftMargin: 3 }
                        Item { Layout.fillHeight: true }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Messages.items.length; text: "No messages\nNew ones show up here as they arrive" }
                        ListView { id: messageList; anchors.fill: parent; clip: true; spacing: 6; model: Messages.items; visible: count > 0
                            delegate: Rectangle { required property var modelData; width: ListView.view.width; height: mc.implicitHeight + 18; radius: 12; color: mh.hovered ? win.raised : win.card
                                HoverHandler { id: mh; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Messages.go(modelData) }
                                ColumnLayout { id: mc; x: 14; y: 9; width: parent.width - 28; spacing: 2
                                    RowLayout { T { Layout.fillWidth: true; text: modelData.title; font.weight: Font.DemiBold } T { text: modelData.app + "  " + modelData.time; color: win.faint; font.pixelSize: 11 } }
                                    T { Layout.fillWidth: true; text: modelData.text; wrapMode: Text.Wrap; maximumLineCount: win.opt.message_lines } } } }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Tools.clips.length; text: "Nothing copied yet\nThings you copy show up here" }
                        ListView { id: clipList; anchors.fill: parent; clip: true; spacing: 5; model: Tools.clips
                            delegate: Rectangle { required property string modelData; required property int index; width: ListView.view.width; height: 36; radius: 10; color: ch.hovered ? win.raised : win.card
                                HoverHandler { id: ch; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Tools.copy(modelData) }
                                T { anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: Tools.canForget ? 40 : 14; verticalAlignment: Text.AlignVCenter; text: modelData.slice(0, 300).replace(/\s+/g, " "); color: index === 0 ? win.ink : "#c0ffffff"; font.weight: index === 0 ? Font.Medium : Font.Normal; elide: Text.ElideRight }
                                Btn { visible: Tools.canForget && (ch.hovered || activeFocus); anchors.right: parent.right; anchors.rightMargin: 7; anchors.verticalCenter: parent.verticalCenter; size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Remove from the list"; onHit: Tools.forget(parent.modelData) } } }
                    }

                    Item {
                        component Half: Rectangle { property string icon; property string label; property bool on; width: (parent.width - 8) / 2; height: parent.height; radius: 16; color: on ? Qt.alpha(win.accent, .18) : win.card; border.width: on ? 2 : 0; border.color: win.accent
                            Column { anchors.centerIn: parent; spacing: 6
                                Glyph { anchors.horizontalCenter: parent.horizontalCenter; width: 26; height: 26; source: icon; tint: win.ink }
                                T { text: label; font.weight: Font.DemiBold } } }
                        T { anchors.bottom: parent.bottom; width: parent.width; horizontalAlignment: Text.AlignHCenter; visible: !!Store.note; text: Store.note; color: win.faint; font.pixelSize: 12 }
                        Item { visible: files.containsDrag; width: parent.width; height: shelf.height
                            Half { icon: "folder"; label: "Keep here"; on: !files.link }
                            Half { x: width + 8; icon: "insert-link"; label: "Get a link"; on: files.link } }
                        Rectangle { id: shelf; visible: !files.containsDrag; width: parent.width; height: parent.height - (Store.note ? 26 : 0); radius: 16; color: win.card
                        Empty { anchors.fill: parent; visible: !Tools.shelf.length; text: "Drop files here\nTo drag out later, or to get a link" + (Config.values.screenshots ? ". Screenshots come by themselves." : "") }
                        GridView { anchors.fill: parent; anchors.margins: 8; clip: true; cellWidth: 104; cellHeight: 92; model: Tools.shelf
                            delegate: Item { id: cell; required property var modelData; readonly property string job: Store.jobs[modelData.url] || ""; width: 100; height: 88; opacity: modelData.gone ? .4 : 1
                                readonly property bool linked: !!Store.linked[modelData.url]; readonly property bool working: ["waiting", "sending", "deleting"].includes(job)
                                Rectangle { anchors.fill: parent; radius: 10; color: fh.hovered ? win.raised : "transparent" }
                                HoverHandler { id: fh }
                                Item { id: ghost; Drag.active: dh.active; Drag.dragType: Drag.Automatic; Drag.supportedActions: Qt.CopyAction; Drag.mimeData: ({ "text/uri-list": cell.modelData.strict + "\r\n" }) }
                                DragHandler { id: dh; target: null; enabled: !cell.modelData.gone }
                                TapHandler { onTapped: Tools.openFile(cell.modelData.url) }
                                readonly property bool picture: /\.(png|jpe?g|webp|gif|svg|heic|avif)$/i.test(modelData.name)
                                Thumb { id: thumb; x: 8; y: 7; width: 84; height: 48; source: cell.picture && !cell.modelData.gone && win.opt.shelf_pictures ? cell.modelData.url : "" }
                                Glyph { visible: thumb.status !== Image.Ready; anchors.horizontalCenter: parent.horizontalCenter; y: 10; width: 42; height: 42; tint: win.ink; source: cell.picture ? "image-x-generic" : /\.(mp4|mkv|webm|mov)$/i.test(cell.modelData.name) ? "video-x-generic" : /\.(zip|gz|xz|7z|zst)$/i.test(cell.modelData.name) ? "package-x-generic" : "text-x-generic" }
                                T { x: 6; y: 60; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle; text: ({ waiting: "Waiting", sending: "Uploading…", deleting: "Deleting…", done: "Link copied", failed: "Didn't upload" })[cell.job] || cell.modelData.name; color: cell.job === "done" ? win.live : cell.job === "failed" ? win.stop : win.ink; font.pixelSize: 11 }
                                Btn { visible: fh.hovered && !cell.working && /\.(mp4|mkv|webm|mov|avi|m4v)$/i.test(cell.modelData.name) && !cell.modelData.gone; size: 20; glyph: .6; icon: "video-x-generic"; Accessible.name: "Make it ready for editing"; onHit: Grab.forEditing(cell.modelData.url) }
                                Btn { visible: fh.hovered && !cell.working; anchors.right: parent.right; size: 20; icon: "window-close-symbolic"; Accessible.name: cell.linked ? "Delete its link" : "Take off the shelf"; onHit: Store.remove(cell.modelData.url) }
                                Btn { visible: (cell.linked || fh.hovered) && !cell.working; enabled: !cell.modelData.gone; on: cell.linked; tint: win.live; size: 20; glyph: .65; icon: "insert-link"; Accessible.name: "Get a link"; onHit: Store.send([cell.modelData.url]) } } } }
                    }

                    Item {
                        Flickable { id: panel; anchors.fill: parent; contentHeight: controls.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds; interactive: contentHeight > height
                        ColumnLayout { id: controls; objectName: "controls"; property string choosing: ""; property bool sliding: false; width: parent.width; spacing: 10
                            RowLayout { visible: Tools.volume >= 0; Layout.fillWidth: true; spacing: 10
                                Track { id: vol; Layout.fillWidth: true; icon: "audio-volume-high-symbolic"; label: Tools.volumeMuted ? "Muted" : "Sound"; opacity: Tools.volumeMuted ? .5 : 1; value: Tools.volume; onMoved: v => Tools.setVolume(v) }
                                Btn { size: 42; glyph: .45; icon: "audio-volume-muted-symbolic"; on: Tools.volumeMuted; onHit: Tools.toggleVolume() } }
                            Card { visible: Tools.outputs.length + Tools.inputs.length > 0
                                Repeater { model: [[true, "Output", Tools.outputs], [false, "Input", Tools.inputs]]
                                    ColumnLayout { id: end; required property var modelData; readonly property string name: modelData[1]; readonly property var all: modelData[2]; readonly property bool wide: controls.choosing === name; visible: all.length > 0; Layout.fillWidth: true; spacing: 0
                                        Line { label: end.name
                                            Btn { size: 24; on: end.wide; readonly property string used: (end.all.find(d => d.on) || { name: "Choose" }).name; label: used.length > 44 ? used.slice(0, 43) + "…" : used; onHit: controls.choosing = end.wide ? "" : end.name } }
                                        Repeater { model: end.wide ? end.all : []
                                            Item { id: device; required property var modelData; Layout.fillWidth: true; implicitHeight: 30
                                                Rectangle { anchors.fill: parent; anchors.leftMargin: -6; anchors.rightMargin: -6; radius: 10; color: dh.hovered ? win.raised : "transparent" }
                                                Glyph { x: 2; anchors.verticalCenter: parent.verticalCenter; width: 15; height: 15; visible: device.modelData.on; source: "dialog-ok"; tint: win.accent }
                                                T { x: 26; width: parent.width - 30; height: parent.height; verticalAlignment: Text.AlignVCenter; text: device.modelData.name; font.pixelSize: 12 }
                                                HoverHandler { id: dh; cursorShape: Qt.PointingHandCursor }
                                                TapHandler { onTapped: { if (!device.modelData.on) Tools.choose(end.modelData[0], device.modelData.id); controls.choosing = "" } }
                                                Accessible.role: Accessible.RadioButton; Accessible.name: device.modelData.name; Accessible.checked: device.modelData.on } }
                                        Item { visible: end.wide; implicitHeight: 6 } } } }
                            Card { visible: Tools.hearsPlayers
                                Line { visible: !Tools.players.length; label: "Apps"; note: "None is playing sound" }
                                Repeater { model: Tools.players
                                    Item { id: player; required property var modelData; property real level: modelData.volume; readonly property bool fixed: modelData.volume < 0; Layout.fillWidth: true; implicitHeight: 38
                                        Rectangle { visible: player.y > 0; width: parent.width; height: 1; color: "#14ffffff" }
                                        RowLayout { anchors.fill: parent; spacing: 12
                                            T { Layout.preferredWidth: player.fixed ? -1 : 150; Layout.fillWidth: player.fixed; text: player.modelData.name; opacity: player.modelData.muted ? .5 : 1 }
                                            T { visible: player.fixed; text: "Playing"; color: win.faint; font.pixelSize: 11 }
                                            Track { visible: !player.fixed; Layout.fillWidth: true; opacity: player.modelData.muted ? .5 : 1; value: player.level; onPressedChanged: controls.sliding = pressed; onMoved: v => { player.level = v; Tools.setPlayer(player.modelData.id, v) }; Component.onDestruction: controls.sliding = false; Accessible.name: player.modelData.name }
                                            Btn { visible: !player.fixed; size: 26; glyph: .55; icon: player.modelData.muted ? "audio-volume-muted-symbolic" : "audio-volume-high-symbolic"; on: player.modelData.muted; Accessible.name: "Mute " + player.modelData.name; onHit: Tools.togglePlayer(player.modelData.id) } } } } }
                            Track { id: sun; visible: Tools.brightness >= 0; Layout.fillWidth: true; icon: "brightness-high-symbolic"; label: "Brightness"; value: Tools.brightness; onMoved: v => Tools.setBrightness(v) }
                            T { Layout.fillWidth: true; visible: Tools.brightness < 0 && !!Tools.brightnessNote; wrapMode: Text.Wrap; font.pixelSize: 11; color: win.faint; text: Tools.brightnessNote }
                            Btn { visible: PC.hasNight; Layout.fillWidth: true; size: 34; label: "Night light"; on: PC.nightLight; Accessible.description: "Plasma's own Night Light"; onHit: PC.toggleNight() } }
                        }
                    }

                    Item {
                        Empty { anchors.fill: parent; visible: !Mail.items.length; text: Mail.status === "ready" ? "No unread mail" : (Mail.trouble && Mail.accounts.length > 1 ? Mail.trouble + "\n" : "") + setup.mailWords[Mail.status] }
                        T { id: mailNote; visible: !!Mail.trouble && Mail.items.length > 0; anchors.bottom: parent.bottom; width: parent.width; horizontalAlignment: Text.AlignHCenter; color: win.faint; font.pixelSize: 12; text: Mail.trouble + (Mail.status === "refused" ? ": the sign-in was refused" : ": couldn't reach the server") }
                        ListView { id: mailList; width: parent.width; height: parent.height - (mailNote.visible ? 24 : 0); clip: true; spacing: 5; model: Mail.items; visible: count > 0
                            delegate: Rectangle { required property var modelData; width: ListView.view.width; height: 52; radius: 12; color: eh.hovered ? win.raised : win.card
                                HoverHandler { id: eh; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Mail.open(modelData.account, modelData.id) }
                                Rectangle { x: 10; y: 14; width: 8; height: 8; radius: 4; color: win.accent }
                                ColumnLayout { x: 26; y: 8; width: parent.width - 40; spacing: 2
                                    RowLayout { T { Layout.fillWidth: true; text: modelData.title; font.weight: Font.DemiBold } T { visible: !!modelData.app; Layout.maximumWidth: 200; text: modelData.app; color: win.faint; font.pixelSize: 11 } T { text: modelData.time; color: win.faint; font.pixelSize: 11 } }
                                    T { Layout.fillWidth: true; text: modelData.text; font.pixelSize: 12 } } } }
                    }

                    // ---- settings
                    ColumnLayout { id: setup; spacing: 12
                        readonly property real pageHeight: { const p = pagesOf.children[page]; return p ? p.implicitHeight : 200 }
                        property int page: 0
                        readonly property var calendarWords: ({ setup: "Not set up. In a terminal, run: cc-notch calendar-setup", checking: "Signing in…", ready: "Only read, never changed. To add or remove one, in a terminal run: cc-notch calendar-setup or calendar-remove",
                            refused: "The server refused the sign-in. Run cc-notch calendar-setup again.", offline: "Couldn't reach the calendar server. Trying again later." })
                        readonly property var mailWords: ({ setup: "Not set up. In a terminal, run: cc-notch mail-setup", checking: "Signing in…", ready: "To add or remove one, in a terminal run: cc-notch mail-setup or mail-remove",
                            refused: "The server refused the sign-in. Run cc-notch mail-setup again.", offline: "Couldn't reach the mail server. Trying again soon." })
                        RowLayout { Layout.alignment: Qt.AlignHCenter; spacing: 8
                            Segments { pad: 13; options: ["Place", "Look", "Tabs", "Alerts", "Mail", "Calendars", "Widgets", "Update"].map((n, i) => [n, i]); chosen: setup.page; onPick: v => setup.page = v }
                            Btn { size: 26; label: "Advanced…"; Accessible.description: "Every setting, in a window of its own"; onHit: { win.open = false; advanced.show("") } } }
                        StackLayout { id: pagesOf; Layout.fillWidth: true; Layout.fillHeight: true; currentIndex: setup.page
                            ColumnLayout {
                                Card {
                                    Line { label: "Screen"
                                        Flickable { implicitWidth: Math.min(screens.implicitWidth, 420); implicitHeight: 26; contentWidth: screens.implicitWidth; clip: true
                                            Segments { id: screens; options: [["Main", ""], ...(Shape.screens.length > 1 ? [["Every screen", "*"]] : []), ...Shape.screens.map(s => [s, s])]; chosen: Config.values.screen; onPick: v => Config.set("screen", v) } } }
                                    Pick { label: "Edge"; key: "edge"; options: [["Top", "top"], ["Bottom", "bottom"]] }
                                    Pick { label: "Position"; key: "position"; options: [["Left", 0], ["Centre", 50], ["Right", 100]] }
                                    Line { label: "Fine position" // applied on letting go, or it would slide out from under the pointer
                                        Track { id: spot; property real held: -1; Layout.preferredWidth: 200; value: held >= 0 ? held : Config.values.position / 100; onMoved: v => held = v
                                            onPressedChanged: if (!pressed && held >= 0) { const v = Math.round(held * 100); held = -1; Config.set("position", v) } }
                                        T { Layout.preferredWidth: 36; horizontalAlignment: Text.AlignRight; color: win.faint; font.pixelSize: 12; text: Math.round(spot.value * 100) + "%" } }
                                    Flip { visible: !!Look.panels; label: "Sit over " + Look.panels; key: "over_panels" }
                                    Flip { label: "Stay above fullscreen apps"; key: "over_fullscreen" }
                                    Flip { visible: !Config.values.over_fullscreen; label: "In a call, stay above them"; key: "call_over_fullscreen" }
                                    Flip { label: "No drop-downs over them"; key: "quiet_fullscreen" }
                                    Pick { label: "Opens after hovering"; key: "open_delay"; options: [["At once", 0], ["Briefly", 110], ["A moment", 350], ["Longer", 700]] }
                                    Pick { label: "Closes after leaving"; key: "close_delay"; options: [["At once", 100], ["Briefly", 380], ["A moment", 900], ["Longer", 2000]] }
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
                                    Flip { label: "Clock when nothing is on"; key: "show_clock"; visible: !win.cutWidth }
                                    Flip { label: "Music when closed"; key: "show_song" }
                                    Flip { visible: Sound.available; label: "Bars follow the sound"; key: "bars_follow_sound" }
                                    Flip { label: "Sing along when closed"; note: Look.titled ? "The lyric in place of the title" : "The lyric beside the cover"; key: "show_lyric" }
                                }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout {
                                Card {
                                    Line { label: "Tabs"
                                        Repeater { model: win.tabs.filter(t => t.key && (t.key !== "messages" || Messages.available))
                                            Btn { required property var modelData; size: 24; icon: modelData.icon; glyph: .6; implicitWidth: 40; Accessible.name: modelData.name; on: win.has(modelData.key); onHit: Config.toggleIn("hidden_tabs", modelData.key) } } }
                                    Line { label: "Messages"; visible: Messages.available
                                        Repeater { model: [["WhatsApp", ["whatsapp", "zapzap"]], ["Telegram", ["telegram"]], ["Discord", ["discord"]], ["Signal", ["signal"]], ["Slack", ["slack"]], ["Element", ["element"]]]
                                            Btn { required property var modelData; readonly property var apps: Config.values.message_apps; size: 24; label: modelData[0]; on: modelData[1].some(a => apps.includes(a))
                                                onHit: Config.set("message_apps", on ? apps.filter(a => !modelData[1].includes(a)) : apps.concat(modelData[1])) } } }
                                    Flip { visible: win.has("shelf"); label: "Screenshots go on the shelf"; note: Shots.note || win.opt.shots_keep === 1 ? "Only the newest one" : "The newest " + win.opt.shots_keep + ", until you take them off"; key: "screenshots" }
                                    Flip { label: "Lyrics"; note: "Sends song titles to lrclib.net"; key: "lyrics" }
                                }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout {
                                Card {
                                    Flip { label: "Drop down for messages"; key: "message_peek"; visible: Messages.available }
                                    Flip { label: "Drop down for mail"; key: "mail_peek" }
                                    Pick { visible: Calendar.accounts.length > 0; label: "Before an event"; key: "calendar_remind"; options: [["Off", 0], ["5 min", 5], ["10 min", 10], ["30 min", 30], ["1 h", 60]] }
                                    Flip { visible: win.has("shelf") && Config.values.screenshots; label: "Drop down for screenshots"; key: "screenshot_peek" }
                                    Flip { label: "Sound when focus ends"; key: "focus_sound" }
                                    Pick { label: "Stay down for"; key: "peek_seconds"; options: [["3 s", 3], ["5 s", 5], ["8 s", 8], ["15 s", 15]] }
                                }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                Card {
                                    Line { visible: !Mail.accounts.length; label: "No account" }
                                    Flickable { visible: Mail.accounts.length > 0; Layout.fillWidth: true; implicitHeight: Math.min(4, Mail.accounts.length) * 38; contentHeight: inboxes.implicitHeight; clip: true
                                        ColumnLayout { id: inboxes; width: parent.width; spacing: 0
                                            Repeater { model: Mail.accounts
                                                Line { required property var modelData; label: modelData.address; note: ({ checking: "Signing in…", ready: modelData.unread + " unread", refused: "Sign-in refused", offline: "Can't be reached" })[modelData.status]
                                                    Btn { visible: parent.parent.modelData.status === "refused"; enabled: !parent.parent.modelData.busy && win.has("mail"); size: 24; label: "Try Again"; onHit: Mail.retry(parent.parent.modelData.address) } } } } }
                                    Line { visible: Mail.accounts.length > 0; label: "All inboxes"; note: Mail.unread + " unread"
                                        Btn { enabled: !Mail.busy && win.has("mail"); size: 24; label: Mail.busy ? "Checking…" : "Check Now"; onHit: Mail.checkNow() } }
                                    Pick { label: "Look for new mail every"; key: "mail_minutes"; options: [["1 min", 1], ["2 min", 2], ["5 min", 5], ["15 min", 15]] }
                                }
                                T { Layout.fillWidth: true; Layout.leftMargin: 14; wrapMode: Text.Wrap; font.pixelSize: 11; color: Mail.status === "refused" ? win.stop : win.faint; text: win.has("mail") ? setup.mailWords[Mail.status] : "Mail is off. Turn its tab on under Tabs." }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                Card {
                                    Line { visible: !Calendar.accounts.length; label: "No calendar" }
                                    Repeater { model: Calendar.accounts.slice(0, 3)
                                        Line { id: source; required property var modelData; label: modelData.name; note: ({ checking: "Signing in…", ready: modelData.count + (modelData.count === 1 ? " calendar" : " calendars"), refused: "Sign-in refused", offline: "Can't be reached" })[modelData.status]
                                            Btn { visible: source.modelData.status === "refused"; enabled: !source.modelData.busy; size: 24; label: "Try Again"; onHit: Calendar.retry(source.modelData.name) } } }
                                    Flickable { id: calList; visible: Calendar.calendars.length > 0; Layout.fillWidth: true; implicitHeight: Math.min(5, Calendar.calendars.length) * 38; contentHeight: which.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                                        ColumnLayout { id: which; width: parent.width - (calList.contentHeight > calList.height ? 8 : 0); spacing: 0
                                            Repeater { model: Calendar.calendars
                                                Line { id: one; required property var modelData; label: modelData.name; note: (Calendar.accounts.length > 1 ? modelData.account + (modelData.on ? "" : "  ·  ") : "") + (modelData.on ? "" : "Hidden, still there")
                                                    Rectangle { implicitWidth: 10; implicitHeight: 10; radius: 5; color: one.modelData.colour; opacity: one.modelData.on ? 1 : .35 }
                                                    Toggle { label: "Show " + one.label; on: one.modelData.on; onHit: Config.toggleIn("hidden_calendars", one.modelData.id) } } } } }
                                    Rectangle { visible: calList.visible && calList.contentHeight > calList.height; parent: calList; x: calList.width - 4; y: (calList.height - height) * calList.contentY / Math.max(1, calList.contentHeight - calList.height); width: 3; height: calList.height * calList.height / calList.contentHeight; radius: 1.5; color: win.hover }
                                }
                                T { Layout.fillWidth: true; Layout.leftMargin: 14; wrapMode: Text.Wrap; font.pixelSize: 11; color: Calendar.status === "refused" ? win.stop : win.faint; text: win.has("calendar") ? (Calendar.calendars.length ? "Switch one off to stop showing it. It stays in your account. " : "") + setup.calendarWords[Calendar.status] : "The calendar is off. Turn its tab on under Tabs." }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                Card {
                                    Line { visible: !Desk.drawn; label: "On the desktop"; note: Desk.gallery ? "In macOS's own widget list" : ""; Btn { visible: !Desk.gallery; size: 24; label: "Add Widgets…"; onHit: { win.open = false; Desk.add() } } }
                                    Line { label: "Habits, countdowns, the weather"; Btn { size: 24; label: "Set Up…"; onHit: { win.open = false; advanced.show("Widgets") } } }
                                    GridLayout { visible: Desk.drawn; Layout.fillWidth: true; columns: 2; columnSpacing: 28; rowSpacing: 0 // two columns, or they wouldn't fit
                                        Repeater { model: Desk.drawn ? Desk.kinds : []; Line { id: widget; required property var modelData; Layout.preferredWidth: 1; label: modelData.name; Toggle { label: widget.label; on: Desk.shown.includes(widget.modelData.key); onHit: Desk.toggle(widget.modelData.key) } } } }
                                }
                                T { Layout.fillWidth: true; Layout.leftMargin: 14; wrapMode: Text.Wrap; font.pixelSize: 11; color: win.faint; text: Desk.drawn ? "They sit on the desktop, behind your windows. Drag one to move it." : Desk.gallery ? "Right-click the desktop, choose Edit Widgets, and search for cc-notch. macOS decides how often they're drawn again, so a song or a call can take a while to change." : "Opens Plasma's list of widgets. Search for cc-notch, then drag one to the desktop or a panel." }
                                Item { Layout.fillHeight: true }
                            }
                            ColumnLayout { spacing: 8
                                id: fresh; readonly property bool busy: Updates.status === "checking" || Updates.status === "updating"
                                Card {
                                    Line { label: "cc-notch"; note: Updates.version
                                        Btn { visible: Updates.status !== "none"; enabled: !fresh.busy; size: 24; on: Updates.status === "new" || !!Updates.wanted
                                            label: ({ checking: "Checking…", updating: "Updating…" })[Updates.status] || (Updates.wanted ? "Switch Now" : Updates.status === "new" ? "Update Now" : "Check for Updates")
                                            onHit: Updates.status === "new" || Updates.wanted ? Updates.install() : Updates.check() }
                                        Btn { visible: Updates.status === "none"; size: 24; label: "Open GitHub"; onHit: Updates.openPage() } }
                                    Repeater { model: Updates.news.slice(0, 4); Line { id: title; required property string modelData; T { Layout.fillWidth: true; Layout.preferredWidth: title.width; text: title.modelData } } }
                                    Line { visible: Updates.news.length > 4; label: "and " + (Updates.news.length - 4) + (Updates.news.length >= 50 ? " or more" : "") + " more" }
                                    Line { visible: Updates.status !== "none" && Updates.branches.length > 1; label: "Branch"; note: Updates.branch === "main" ? "" : "Not the stable one"
                                        Segments { pad: 12; enabled: !fresh.busy; options: Updates.branches; chosen: Updates.wanted || Updates.branch; onPick: v => Updates.pick(v) } }
                                }
                                T { Layout.fillWidth: true; Layout.leftMargin: 14; wrapMode: Text.Wrap; font.pixelSize: 11; color: win.faint; text: Updates.note || "Looks on GitHub only when you press the button." }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }

                    // ---- call
                    Item {
                        ColumnLayout { anchors.fill: parent; visible: win.calling; spacing: 14
                            RowLayout { Layout.fillWidth: true; spacing: 12
                                ListView { id: people; Layout.fillWidth: true; Layout.preferredHeight: tall; orientation: ListView.Horizontal; spacing: 14; clip: true; model: Discord.people; leftMargin: 4
                                    // Arabic and some other scripts need taller lines than Latin does, so this has all the names in it to see how tall
                                    readonly property int tall: Math.max(74, 60 + Math.ceil(line.implicitHeight))
                                    T { id: line; visible: false; text: Discord.people.map(p => p.name).join(" "); font.pixelSize: 12; font.weight: Font.Medium }
                                    delegate: Column { required property var modelData; width: Math.max(60, Math.min(110, name.implicitWidth)); topPadding: 4; spacing: 6
                                        Face { who: modelData; anchors.horizontalCenter: parent.horizontalCenter }
                                        T { id: name; width: parent.width; height: people.tall - 60; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter; text: modelData.name; font.pixelSize: 12; font.weight: Font.Medium; color: modelData.speaking ? win.ink : win.faint } } }
                                T { Layout.alignment: Qt.AlignTop; Layout.topMargin: 4; Layout.maximumWidth: 150; text: Discord.error || Discord.channel; color: Discord.error ? "#ffb3ae" : win.faint } }
                            RowLayout { Layout.fillWidth: true; spacing: 10; uniformCellSizes: true
                                Btn { Layout.fillWidth: true; size: 42; icon: Discord.mute ? "microphone-sensitivity-muted-symbolic" : "audio-input-microphone-symbolic"; label: Discord.mute ? "Unmute" : "Mute"; on: Discord.mute; onHit: Discord.toggleMute() }
                                Btn { Layout.fillWidth: true; size: 42; icon: Discord.deaf ? "audio-volume-muted-symbolic" : "audio-headphones-symbolic"; label: Discord.deaf ? "Undeafen" : "Deafen"; on: Discord.deaf; onHit: Discord.toggleDeaf() }
                                Btn { Layout.fillWidth: true; size: 42; icon: "call-stop-symbolic"; label: "Leave"; on: true; tint: "#e0484d"; onHit: Discord.leave() } }
                        }
                        RowLayout { visible: !win.calling; anchors.fill: parent; spacing: 16
                            Rectangle { implicitWidth: 54; implicitHeight: 54; radius: 27; color: win.raised; Glyph { anchors.centerIn: parent; width: 24; height: 24; source: "call-start"; tint: win.ink } }
                            ColumnLayout { Layout.fillWidth: true; spacing: 3
                                T { Layout.fillWidth: true; font.pixelSize: 16; font.weight: Font.DemiBold; text: ({ setup: "Discord isn't set up", offline: "Discord isn't running", connect: "Discord is running", waiting: "Approve it in Discord", ready: "No call right now" })[Discord.status] }
                                T { Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 2; color: Discord.error ? "#ffb3ae" : win.faint
                                    text: Discord.error || ({ setup: "In a terminal, run: cc-notch discord-setup", offline: "Calls show up here once it is", connect: "Connect to see your calls here", waiting: "A window has opened there", ready: "Join one and it shows up here" })[Discord.status] } }
                            Btn { visible: Discord.status === "connect"; size: 34; label: "Connect"; on: true; onHit: Discord.connectNow() } }
                    }

                    // ---- focus
                    RowLayout { spacing: 8
                        ColumnLayout { spacing: 8
                            DotClock { time: win.minutesOf(Focus.left); dot: 5.4 }
                            T { font.pixelSize: 12; color: win.faint; text: Focus.running ? "Until " + Qt.formatTime(new Date(Focus.until), Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, "")) : Focus.started ? "Paused" : "Minutes to focus for" } }
                        Item { Layout.fillWidth: true }
                        Repeater { model: win.opt.focus_choices.split(" ").map(Number)
                            Btn { required property int modelData; visible: !Focus.started; size: 38; implicitWidth: 46; label: modelData; on: Config.values.focus_minutes === modelData; onHit: Focus.pick(modelData) } }
                        Btn { visible: Focus.started; size: 38; glyph: .48; icon: "view-refresh"; Accessible.name: "Start over"; onHit: Focus.reset() }
                        Btn { Layout.leftMargin: 8; size: 56; glyph: .42; on: true; icon: Focus.running ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: Focus.toggle() }
                    }

                    // ---- to-do
                    ColumnLayout { spacing: 5
                        Rectangle { visible: win.typing && win.tab === 9; Layout.fillWidth: true; implicitHeight: 42; radius: 21; color: win.raised
                            Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; radius: 10; color: "transparent"; border.width: 1.5; border.color: win.faint }
                            TextInput { id: field; x: 44; width: parent.width - 60; height: parent.height; verticalAlignment: TextInput.AlignVCenter; clip: true; color: win.ink; selectionColor: win.accent; font.family: win.font; font.pixelSize: 14; maximumLength: 300
                                focus: win.typing && win.tab === 9; onVisibleChanged: { text = ""; if (visible) forceActiveFocus() }
                                onAccepted: if (text.trim()) { Tasks.add(text); text = "" } else win.typing = false
                                Keys.onEscapePressed: win.typing = false
                                T { visible: !field.text; anchors.verticalCenter: parent.verticalCenter; text: "What needs doing? Enter adds it, Esc stops"; color: win.faint; font.pixelSize: 14 } } }
                        Item { id: todoBox; Layout.fillWidth: true; Layout.fillHeight: true
                            Empty { anchors.fill: parent; visible: !Tasks.items.length && !win.typing; text: "Nothing to do\nPress + to add something" }
                            // kept in step with Tasks, so a row ticked off slides to its new place instead of the list being made anew
                            ListModel { id: taskRows }
                            function sync() { const m = taskRows, rows = Tasks.items.map(i => ({ key: String(i.id), text: String(i.text), done: !!i.done, at: i.at || 0, told: !!i.told }))
                                for (let i = 0; i < rows.length; i++) { let j = -1; for (let k = i; k < m.count; k++) if (m.get(k).key === rows[i].key) { j = k; break }
                                    if (j < 0) m.insert(i, rows[i]); else { if (j !== i) m.move(j, i, 1); m.set(i, rows[i]) } }
                                while (m.count > rows.length) m.remove(m.count - 1) }
                            Connections { target: Tasks; function onChanged() { todoBox.sync() } }
                            Component.onCompleted: sync()
                            ListView { anchors.fill: parent; clip: true; spacing: 5; model: taskRows
                                move: Transition { NumberAnimation { properties: "y"; duration: 380 * win.pace; easing.type: Easing.InOutCubic } }
                                displaced: Transition { NumberAnimation { properties: "y"; duration: 380 * win.pace; easing.type: Easing.InOutCubic } }
                                add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200 * win.pace } }
                                remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 200 * win.pace } }
                                delegate: Rectangle { id: task; required property string key; required property string text; required property bool done; required property real at; required property bool told
                                    width: ListView.view.width; height: 42; radius: 21; color: th.hovered ? win.raised : win.card
                                    HoverHandler { id: th; cursorShape: Qt.PointingHandCursor }
                                    TapHandler { onTapped: Tasks.toggle(task.key) }
                                    Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; radius: 10; color: task.done ? win.ink : "transparent"; border.width: 1.5; border.color: task.done ? win.ink : win.faint
                                        Behavior on color { ColorAnimation { duration: 180 * win.pace } }
                                        Glyph { anchors.centerIn: parent; width: 14; height: 14; source: "dialog-ok"; tint: "#1c1c1e"; scale: task.done ? 1 : 0; Behavior on scale { NumberAnimation { duration: 260 * win.pace; easing.type: Easing.OutBack; easing.overshoot: 2.2 } } } }
                                    T { id: words; x: 44; width: parent.width - 90 - (when.visible ? when.implicitWidth + 10 : 0); height: parent.height; verticalAlignment: Text.AlignVCenter; text: task.text; font.pixelSize: 14; font.weight: Font.Medium; color: task.done ? win.faint : win.ink
                                        Behavior on color { ColorAnimation { duration: 220 * win.pace } }
                                        Rectangle { anchors.verticalCenter: parent.verticalCenter; height: 1.5; color: win.faint; width: task.done ? Math.min(parent.width, parent.implicitWidth) : 0; Behavior on width { NumberAnimation { duration: 280 * win.pace; easing.type: Easing.OutCubic } } } }
                                    T { id: when; visible: !!task.at && !th.hovered; anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; text: task.at ? Qt.formatTime(new Date(task.at * 1000), Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, "")) : ""; font.pixelSize: 12; color: task.told ? win.faint : win.accent }
                                    Btn { visible: th.hovered; anchors.right: parent.right; anchors.rightMargin: 9; anchors.verticalCenter: parent.verticalCenter; plain: true; size: 24; icon: "window-close-symbolic"; Accessible.name: "Remove"; onHit: Tasks.remove(task.key) }
                                    Accessible.role: Accessible.CheckBox; Accessible.name: text; Accessible.checked: done } } }
                    }

                    // ---- calendar
                    Item {
                        Empty { anchors.fill: parent; visible: !Calendar.items.length; text: Calendar.status === "ready" ? "Nothing coming up" : (Calendar.trouble && Calendar.accounts.length > 1 ? Calendar.trouble + "\n" : "") + setup.calendarWords[Calendar.status] }
                        T { id: agendaNote; visible: !!Calendar.trouble && Calendar.items.length > 0; anchors.bottom: parent.bottom; width: parent.width; horizontalAlignment: Text.AlignHCenter; color: win.faint; font.pixelSize: 12; text: Calendar.trouble + (Calendar.status === "refused" ? ": the sign-in was refused" : ": couldn't reach the server") }
                        ListView { id: agendaList; width: parent.width; height: parent.height - (agendaNote.visible ? 24 : 0); clip: true; spacing: 5; model: Calendar.items; visible: count > 0
                            delegate: Column { id: event; required property var modelData; width: ListView.view.width; spacing: 5
                                T { visible: !!event.modelData.day; text: event.modelData.day; leftPadding: 4; topPadding: 3; font.pixelSize: 12; font.weight: Font.DemiBold; color: win.faint }
                                Rectangle { width: parent.width; height: 42; radius: 12; color: event.modelData.now ? win.raised : win.card
                                    Rectangle { x: 10; y: 9; width: 4; height: 24; radius: 2; color: event.modelData.colour }
                                    RowLayout { x: 26; width: parent.width - 40; height: parent.height; spacing: 10
                                        T { Layout.fillWidth: true; text: event.modelData.title; font.weight: Font.DemiBold }
                                        T { visible: !!event.modelData.place; Layout.maximumWidth: 170; text: event.modelData.place; color: win.faint; font.pixelSize: 11 }
                                        T { text: event.modelData.when; font.pixelSize: 12; color: event.modelData.now ? win.ink : win.faint } } } } }
                    }

                    // ---- tools
                    ColumnLayout { id: toolsPage; spacing: 8
                        function size(n) { return n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : Math.round(n / 1e6) + " MB" }
                        readonly property bool fits: /^https?:\/\/\S{3,}$/.test(linkField.text.trim())
                        property bool more: false // the details of what went wrong
                        Card {
                            RowLayout { Layout.fillWidth: true; Layout.topMargin: 10; Layout.bottomMargin: Grab.state || !Grab.hasTool ? 4 : 10; spacing: 8
                                Rectangle { Layout.fillWidth: true; implicitHeight: 32; radius: 16; color: win.raised; border.width: linkField.activeFocus ? 1.5 : 0; border.color: win.accent
                                    TextInput { id: linkField; anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; verticalAlignment: TextInput.AlignVCenter; clip: true; color: win.ink; selectionColor: win.accent; selectByMouse: true; font.family: win.font; font.pixelSize: 13; maximumLength: 2000
                                        focus: win.typing && win.tab === 11
                                        onAccepted: { if (toolsPage.fits && Grab.hasTool && Grab.state !== "working") Grab.save(text, "video"); win.typing = false }
                                        Keys.onEscapePressed: win.typing = false
                                        T { visible: !linkField.text; anchors.verticalCenter: parent.verticalCenter; text: win.typing ? "Paste with Ctrl+V" : "Paste a link to a video"; color: win.faint; font.pixelSize: 13 } }
                                    TapHandler { onTapped: { win.typing = true; linkField.forceActiveFocus() } }
                                    HoverHandler { cursorShape: Qt.IBeamCursor } }
                                Btn { size: 32; label: "Video"; enabled: toolsPage.fits && Grab.hasTool && Grab.state !== "working"; opacity: enabled ? 1 : .45; Accessible.description: "The best quality there is"; onHit: { win.typing = false; Grab.save(linkField.text, "video") } }
                                Btn { size: 32; label: "Sound"; enabled: toolsPage.fits && Grab.hasTool && Grab.state !== "working"; opacity: enabled ? 1 : .45; Accessible.description: "Only the sound, at the best quality there is"; onHit: { win.typing = false; Grab.save(linkField.text, "sound") } } }
                            Line { visible: !Grab.hasTool && Grab.state !== "failed"; label: "yt-dlp"; note: "Saving videos needs it"
                                Btn { size: 24; label: Grab.busy === "Getting yt-dlp…" ? "Getting it…" : "Get yt-dlp"; enabled: !Grab.busy; Accessible.description: "Installs yt-dlp for you"; onHit: Grab.getTool() } }
                            // how the download goes
                            RowLayout { visible: Grab.state === "working"; Layout.fillWidth: true; Layout.preferredHeight: 34; spacing: 10
                                T { text: Grab.what === "sound" ? "Sound" : "Video"; font.pixelSize: 12; color: win.faint }
                                Rectangle { Layout.fillWidth: true; implicitHeight: 6; radius: 3; color: win.raised
                                    Rectangle { width: Math.max(6, parent.width * Grab.progress); height: 6; radius: 3; color: win.accent; Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } } } }
                                T { Layout.preferredWidth: 34; horizontalAlignment: Text.AlignRight; text: Math.round(Grab.progress * 100) + "%"; font.pixelSize: 12; font.features: { "tnum": 1 } }
                                Btn { size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Stop"; onHit: Grab.stop() } }
                            RowLayout { visible: Grab.state === "done"; Layout.fillWidth: true; Layout.preferredHeight: 34; spacing: 10
                                Rectangle { implicitWidth: 20; implicitHeight: 20; radius: 10; color: win.live; Glyph { anchors.centerIn: parent; width: 13; height: 13; source: "dialog-ok"; tint: "white" } }
                                T { Layout.fillWidth: true; text: "Saved  " ; font.pixelSize: 13; font.weight: Font.DemiBold
                                    T { x: parent.implicitWidth; width: parent.width - x; text: Grab.file; color: win.faint; font.pixelSize: 12; anchors.baseline: parent.baseline; elide: Text.ElideMiddle } }
                                Btn { size: 24; label: "Show"; onHit: Grab.showFile() }
                                Btn { size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Done"; onHit: Grab.dismiss() } }
                            RowLayout { visible: Grab.state === "failed"; Layout.fillWidth: true; Layout.preferredHeight: 34; spacing: 10
                                Rectangle { id: why; implicitWidth: 20; implicitHeight: 20; radius: 10; color: whyHover.hovered ? win.stop : Qt.alpha(win.stop, .8)
                                    T { anchors.centerIn: parent; text: "i"; font.pixelSize: 13; font.weight: Font.Bold; font.italic: true }
                                    HoverHandler { id: whyHover; cursorShape: Qt.WhatsThisCursor }
                                    Accessible.role: Accessible.StaticText; Accessible.name: Grab.error }
                                T { Layout.fillWidth: true; text: whyHover.hovered ? Grab.error : "Didn't save"; color: whyHover.hovered ? win.ink : win.faint; font.pixelSize: 12 }
                                Btn { visible: !!Grab.details; size: 24; label: toolsPage.more ? "Less" : "Details"; on: toolsPage.more; onHit: toolsPage.more = !toolsPage.more }
                                Btn { size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Close"; onHit: { toolsPage.more = false; Grab.dismiss() } } }
                            Rectangle { visible: Grab.state === "failed" && toolsPage.more; Layout.fillWidth: true; Layout.bottomMargin: 10; implicitHeight: 96; radius: 10; color: "#60000000"
                                Flickable { anchors.fill: parent; anchors.margins: 8; clip: true; contentHeight: log.implicitHeight; contentY: Math.max(0, contentHeight - height); boundsBehavior: Flickable.StopAtBounds
                                    TextEdit { id: log; width: parent.width; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; text: Grab.details; color: win.faint; font.family: "monospace"; font.pixelSize: 10 } } }
                            Item { visible: !!Grab.state && !(Grab.state === "failed" && toolsPage.more); implicitHeight: 4 } }
                        RowLayout { Layout.fillWidth: true; spacing: 8; uniformCellSizes: true
                            Btn { Layout.fillWidth: true; size: 32; label: "Draw"; onHit: { win.open = false; Rooms.open("Draw") } }
                            Btn { Layout.fillWidth: true; size: 32; label: "Mood board"; onHit: { win.open = false; Rooms.open("Board") } } }
                        Card {
                            Line { label: "Free up space"; note: Grab.junkSize.caches === undefined ? "" : "Caches " + toolsPage.size(Grab.junkSize.caches) + (Grab.junkSize.bin ? "  ·  Bin " + toolsPage.size(Grab.junkSize.bin) : "")
                                Btn { visible: Grab.confirming; size: 24; label: "Keep them"; onHit: Grab.notSure() }
                                Btn { size: 24; label: Grab.confirming ? "Delete them" : "Clean up"; on: Grab.confirming; tint: win.stop; enabled: !Grab.busy; onHit: Grab.clean() } } }
                        T { Layout.fillWidth: true; visible: !!(Grab.busy || Grab.note); horizontalAlignment: Text.AlignHCenter; text: Grab.busy || Grab.note; color: win.faint; font.pixelSize: 12 }
                        Item { Layout.fillHeight: true }
                    }
            }
        }
        }
    }
}
