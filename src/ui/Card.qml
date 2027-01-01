import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import QtQuick.Shapes as Vector

// One widget for the desktop. Plasma gets a copy of this file, so it can only use what's next to it: no Platform, and none of the notch's objects. Everything comes in through `now` (widgets.py, look()) and goes out through act().
Item {
    id: card
    property string kind
    property var now: null // null while the notch isn't running
    property color accent: "#0a84ff"
    property color system: accent // what an accent or a light called "system" stands for
    property string font: ""
    property string missing: "The notch isn't running"
    signal act(string what, string arg)
    signal grabbed
    signal dragged
    signal dropped
    readonly property bool list: ["todo", "messages", "mail", "calendar", "habits", "notes"].includes(kind)
    readonly property color faint: "#a8ffffff"
    // The notch's own look and its settings (theme() in widgets.py), the last there were while it's away
    readonly property real contrast: (held.contrast ?? 100) / 100
    readonly property color row: Qt.rgba(1, 1, 1, .09 * contrast)
    readonly property color raised: Qt.rgba(1, 1, 1, .15 * contrast)
    readonly property color hover: Qt.rgba(1, 1, 1, Math.min(.5, .24 * contrast))
    readonly property color light: held.light === undefined ? "#555560" : held.light === "system" ? system : held.light || accent
    readonly property real glow: (held.glow ?? 100) / 100
    readonly property real corner: Math.min(held.corner ?? 30, height / 2)
    readonly property color leaving: "#e0484d"
    readonly property color dark: "#1c1c1e" // on white
    function dim(c, k) { return Qt.rgba(Math.min(1, c.r * k), Math.min(1, c.g * k), Math.min(1, c.b * k), 1) }
    function hueOf(name) { let n = 0; for (const c of String(name)) n = (n * 31 + c.charCodeAt(0)) % 360; return n / 360 }
    readonly property string words: !now ? missing : kind === "music" && !now.title ? "Nothing is playing" : kind === "call" && !now.inCall ? ({ setup: "Discord isn't set up. In a terminal, run: cc-notch discord-setup", offline: "Discord isn't running", connect: "Connect Discord in the notch" })[now.status] || "Not in a call"
        : kind === "todo" && !now.items.length ? "Nothing to do" : kind === "messages" && !now.items.length ? "No new messages" : kind === "mail" && now.off ? "Mail is turned off in the notch" : kind === "mail" && !now.items.length ? ({ setup: "Mail isn't set up. In a terminal, run: cc-notch mail-setup", refused: "The server refused the sign-in", offline: "Couldn't reach the mail server", checking: "Checking…" })[now.status] || "No unread mail"
        : kind === "calendar" && now.off ? "The calendar is turned off in the notch" : kind === "calendar" && !now.items.length ? ({ setup: "No calendar yet. In a terminal, run: cc-notch calendar-setup", refused: "The server refused the sign-in", offline: "Couldn't reach the calendar server", checking: "Checking…" })[now.status] || "Nothing coming up"
        : kind === "habits" && !now.items.length ? "Add something you want to do every day" : kind === "countdown" && !now.items.length ? "Nothing to count down to yet" : kind === "reading" && !now.items.length ? "What are you reading?" : kind === "photos" && !now.items.length ? "Put pictures in " + now.folder : ""
    implicitWidth: 320; implicitHeight: list ? 300 : 150

    property real clock: Date.now()
    Timer { interval: 1000; repeat: true; triggeredOnStart: true; running: card.visible && !!card.now && (card.kind === "music" && !!card.now.playing || card.kind === "focus" && !!card.now.running || card.kind === "clock"); onTriggered: card.clock = Date.now() }
    property var held: ({}) // the last there was, so that nothing trips while the notch goes away
    onNowChanged: { clock = Date.now(); if (now) held = now }
    function minutes(s) { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, two = n => String(n).padStart(2, "0"); return (h ? h + ":" + two(m) : m) + ":" + two(s % 60) }

    component T: Text { color: "white"; font.family: card.font || Qt.application.font.family; font.pixelSize: 13; textFormat: Text.PlainText; elide: Text.ElideRight }
    component Btn: Rectangle { // as in Notch.qml: see-through, and white while what it stands for is on
        id: btn
        property string icon
        property string label
        property bool on: false
        property bool plain: false
        property bool bare: false
        property color tint: "white"
        property int size: 32
        property real glyph: .52
        readonly property color fg: on && Qt.colorEqual(tint, "white") ? card.dark : "white"
        signal hit
        implicitWidth: label ? name.implicitWidth + 24 : size; implicitHeight: size; radius: size / 2
        color: bare ? "transparent" : on ? (hov.hovered ? Qt.darker(tint, 1.1) : tint) : hov.hovered ? card.hover : plain ? "transparent" : card.raised; scale: tap.pressed ? .95 : 1
        Behavior on scale { NumberAnimation { duration: 90 } }
        Behavior on color { ColorAnimation { duration: 130 } }
        Glyph { visible: !btn.label; anchors.centerIn: parent; width: btn.size * btn.glyph; height: width; source: btn.icon; tint: btn.fg; opacity: !btn.bare ? 1 : tap.pressed ? .5 : hov.hovered ? .72 : 1; Behavior on opacity { NumberAnimation { duration: 110 } } }
        T { id: name; anchors.centerIn: parent; text: btn.label; font.pixelSize: 12; font.weight: Font.DemiBold; color: btn.fg }
        HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
        TapHandler { id: tap; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: btn.hit() }
        Accessible.role: Accessible.Button; Accessible.name: label || icon
    }
    component Line: Rectangle { property real part: 0; implicitHeight: 5; radius: 2.5; color: card.raised
        Rectangle { width: Math.max(parent.height, parent.width * Math.max(0, Math.min(1, parent.part))); height: parent.height; radius: 2.5; color: "white" } }
    component Round: Item { // a picture with its corners taken off
        id: round
        property url source
        property real corner: width / 2
        readonly property bool ready: pic.status === Image.Ready
        Image { id: pic; anchors.fill: parent; source: round.source; asynchronous: true; visible: false; fillMode: Image.PreserveAspectCrop; sourceSize.width: 240 }
        Rectangle { id: shape; anchors.fill: parent; radius: round.corner; visible: false; layer.enabled: true }
        MultiEffect { anchors.fill: parent; source: pic; visible: round.ready; maskEnabled: true; maskThresholdMin: .5; maskSpreadAtMin: 1; maskSource: shape }
    }

    // Black at the top with a light in the far corner, as on the open notch
    Vector.Shape { anchors.fill: parent; opacity: (card.held.solid ?? 100) / 100; preferredRendererType: Vector.Shape.CurveRenderer
        component Plate: PathRectangle { width: card.width; height: card.height; radius: card.corner }
        Vector.ShapePath { strokeColor: "transparent"; Plate {}
            fillGradient: Vector.RadialGradient { centerX: card.width * .06; centerY: card.height; centerRadius: Math.max(1, Math.max(card.width, card.height) * .95); focalX: centerX; focalY: centerY
                GradientStop { position: 0; color: card.dim(card.light, card.glow) } GradientStop { position: .45; color: card.dim(card.light, card.glow * .5) } GradientStop { position: 1; color: card.dim(card.light, card.glow * .1) } } }
        Vector.ShapePath { strokeColor: "transparent"; Plate {} // calls have two colours
            fillGradient: Vector.RadialGradient { centerX: card.width; centerY: card.height; centerRadius: Math.max(1, card.width * .7); focalX: centerX; focalY: centerY
                GradientStop { position: 0; color: Qt.rgba(.2, .68, .42, card.kind === "call" && card.now && card.now.inCall ? .8 * Math.min(1, card.glow) : 0) } GradientStop { position: 1; color: Qt.rgba(.1, .4, .25, 0) } } }
        Vector.ShapePath { strokeColor: "transparent"; Plate {}
            fillGradient: Vector.LinearGradient { x1: 0; y1: 0; x2: 0; y2: card.height
                GradientStop { position: 0; color: "black" } GradientStop { position: .8; color: "transparent" } } } }
    Rectangle { anchors.fill: parent; radius: card.corner; color: "transparent"; border.width: 1; border.color: "#1fffffff" }
    MouseArea { anchors.fill: parent; enabled: card.movable; onPressed: card.grabbed(); onPositionChanged: card.dragged(); onReleased: card.dropped(); onCanceled: card.dropped() }
    property bool movable: false

    Loader { anchors.fill: parent; anchors.margins: 16; active: !!card.now && !!card.held.v && (!card.words || ["todo", "habits", "countdown", "reading", "photos"].includes(card.kind)); sourceComponent: ({ music: music, call: call, focus: focus, todo: todo, messages: inbox, mail: inbox, calendar: agenda, clock: clockFace, habits: habits, photos: photos, countdown: countdown, water: water, moon: moon, notes: notes, reading: reading })[card.kind] || null }
    Column { visible: !!card.words; anchors.centerIn: parent; anchors.verticalCenterOffset: ["countdown", "reading", "photos"].includes(card.kind) && !!card.now ? -18 : 0; width: parent.width - 48; spacing: 10
        Glyph { anchors.horizontalCenter: parent.horizontalCenter; width: 26; height: 26; tint: card.faint; source: ({ music: "view-media-track", call: "call-start", focus: "chronometer", todo: "view-task", messages: "dialog-messages", mail: "mail-message", calendar: "view-calendar", habits: "emblem-favorite", photos: "image-x-generic", countdown: "hourglass", reading: "book" })[card.kind] || "" }
        T { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: card.faint; text: card.words } }

    Component { id: music
        ColumnLayout { id: song; spacing: 10
            readonly property real at: Math.min(card.held.length || 1e9, Math.max(0, card.held.playing ? (card.clock - card.held.zero) / 1000 : card.held.at || 0))
            RowLayout { spacing: 14
                Rectangle { implicitWidth: 72; implicitHeight: 72; radius: 14; color: card.raised
                    Glyph { visible: !cover.ready; anchors.centerIn: parent; width: 30; height: 30; source: "view-media-track"; tint: card.faint }
                    Round { id: cover; anchors.fill: parent; corner: 14; source: card.held.art } }
                ColumnLayout { spacing: 2
                    T { Layout.fillWidth: true; text: card.held.title; font.pixelSize: 15; font.weight: Font.DemiBold }
                    T { Layout.fillWidth: true; text: card.held.line || card.held.artist; color: card.faint }
                    RowLayout { Layout.topMargin: 4; Layout.leftMargin: -7; spacing: 8
                        Btn { size: 32; bare: true; icon: "media-skip-backward-symbolic"; onHit: card.act("previous", "") }
                        Btn { size: 32; bare: true; glyph: .62; icon: card.held.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") }
                        Btn { size: 32; bare: true; icon: "media-skip-forward-symbolic"; onHit: card.act("next", "") } } } }
            Item { Layout.fillHeight: true }
            RowLayout { visible: card.held.length > 0; spacing: 10
                T { text: card.minutes(song.at); font.pixelSize: 11; color: card.faint }
                Item { Layout.fillWidth: true; implicitHeight: 14
                    Line { anchors.verticalCenter: parent.verticalCenter; width: parent.width; part: song.at / (card.held.length || 1) }
                    TapHandler { onTapped: p => card.act("seek", String(Math.round(p.position.x / parent.width * card.held.length))) }
                    HoverHandler { cursorShape: Qt.PointingHandCursor } }
                T { text: card.minutes(card.held.length); font.pixelSize: 11; color: card.faint } } } }

    Component { id: call
        ColumnLayout { spacing: 8
            T { Layout.fillWidth: true; text: card.held.channel || "In a call"; font.pixelSize: 15; font.weight: Font.DemiBold }
            Row { spacing: 8
                readonly property int room: Math.max(1, Math.floor((card.width - 32) / 48))
                Repeater { model: card.held.people.slice(0, card.held.people.length > parent.room ? parent.room - 1 : parent.room)
                    Item { id: who; required property var modelData; readonly property bool quiet: !!(modelData.mute || modelData.deaf); width: 40; height: 40
                        Rectangle { anchors.fill: parent; radius: 20; opacity: who.quiet ? .6 : 1
                            gradient: Gradient { GradientStop { position: 0; color: Qt.hsla(card.hueOf(who.modelData.name), .55, .62, 1) } GradientStop { position: 1; color: Qt.hsla(card.hueOf(who.modelData.name), .55, .38, 1) } }
                            T { visible: !face.ready; anchors.centerIn: parent; text: who.modelData.name.charAt(0).toUpperCase(); font.pixelSize: 15; font.weight: Font.DemiBold }
                            Round { id: face; anchors.fill: parent; source: who.modelData.avatar } }
                        Rectangle { visible: who.quiet; width: 16; height: 16; radius: 8; anchors.right: parent.right; anchors.bottom: parent.bottom; color: "#ff453a"
                            Glyph { anchors.centerIn: parent; width: 11; height: 11; source: who.modelData.deaf ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic" } }
                        Rectangle { visible: !!who.modelData.speaking; anchors.fill: parent; anchors.margins: -3; radius: width / 2; color: "transparent"; border.width: 2; border.color: "#30d158" }
                        Accessible.role: Accessible.StaticText; Accessible.name: modelData.name } }
                Rectangle { visible: card.held.people.length > parent.room; width: 40; height: 40; radius: 20; color: card.raised; T { anchors.centerIn: parent; text: "+" + (card.held.people.length - parent.parent.room + 1); font.pixelSize: 12 } } }
            Item { Layout.fillHeight: true }
            RowLayout { spacing: 8
                Btn { Layout.fillWidth: true; on: card.held.mute; icon: card.held.mute ? "microphone-sensitivity-muted-symbolic" : "audio-input-microphone-symbolic"; onHit: card.act("mute", "") }
                Btn { Layout.fillWidth: true; on: card.held.deaf; icon: card.held.deaf ? "audio-volume-muted-symbolic" : "audio-headphones-symbolic"; onHit: card.act("deafen", "") }
                Btn { Layout.fillWidth: true; on: true; tint: card.leaving; icon: "call-stop-symbolic"; onHit: card.act("leave", "") } } } }

    Component { id: focus
        ColumnLayout { id: timer; spacing: 8
            readonly property real remaining: card.held.running ? (card.held.until - card.clock) / 1000 : card.held.left
            RowLayout { spacing: 8
                ColumnLayout { spacing: 8
                    DotClock { time: card.minutes(timer.remaining); dot: card.minutes(timer.remaining).length > 5 ? 3.6 : 4.6 }
                    T { font.pixelSize: 12; color: card.faint; text: card.held.running ? "Until " + Qt.formatTime(new Date(card.held.until), Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, "")) : card.held.started ? "Paused" : "Minutes to focus for" } }
                Item { Layout.fillWidth: true }
                Btn { visible: card.held.started; size: 34; icon: "view-refresh"; Accessible.name: "Start over"; onHit: card.act("reset", "") }
                Btn { size: 48; glyph: .42; on: true; icon: card.held.running ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") } }
            Item { Layout.fillHeight: true }
            Line { visible: card.held.started; Layout.fillWidth: true; Layout.bottomMargin: 6; part: 1 - timer.remaining / card.held.length }
            RowLayout { visible: !card.held.started; spacing: 6; uniformCellSizes: true
                Repeater { model: card.held.choices || [15, 25, 50]; Btn { required property int modelData; Layout.fillWidth: true; size: 30; label: modelData + (card.held.choices && card.held.choices.length > 4 ? "" : " min"); on: card.held.length === modelData * 60; onHit: card.act("pick", String(modelData)) } } } } }

    component Head: RowLayout { property string title; property int count: 0; default property alias more: extra.data
        spacing: 8
        T { text: parent.title; font.pixelSize: 15; font.weight: Font.DemiBold }
        T { visible: parent.count > 0; text: parent.count; color: card.faint }
        Item { Layout.fillWidth: true }
        Row { id: extra; spacing: 6 } }

    Component { id: todo
        ColumnLayout { spacing: 8
            Head { title: "To-do"; count: card.held.items.length - card.held.done; Btn { visible: card.held.done > 0; size: 24; label: "Clear done"; onHit: card.act("clear", "") } }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 5; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                delegate: Rectangle { id: task; required property var modelData; width: ListView.view.width; height: Math.max(36, what.implicitHeight + 16); radius: 18; color: over.hovered ? card.raised : card.row
                    Rectangle { id: tick; x: 10; y: 9; width: 18; height: 18; radius: 9; color: task.modelData.done ? "white" : "transparent"; border.width: task.modelData.done ? 0 : 1.5; border.color: card.faint
                        Glyph { visible: task.modelData.done; anchors.centerIn: parent; width: 13; height: 13; source: "dialog-ok"; tint: card.dark } }
                    T { id: what; x: 38; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 74; font.weight: Font.Medium; wrapMode: Text.Wrap; maximumLineCount: 3; text: task.modelData.text; font.strikeout: task.modelData.done; color: task.modelData.done ? card.faint : "white" }
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: card.act("toggle", task.modelData.id) }
                    Btn { visible: over.hovered; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; size: 24; plain: true; icon: "window-close-symbolic"; onHit: card.act("remove", task.modelData.id) } } }
            Rectangle { Layout.fillWidth: true; implicitHeight: 34; radius: 17; color: card.raised
                TextInput { id: field; anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; verticalAlignment: TextInput.AlignVCenter; clip: true; color: "white"; selectionColor: card.accent; selectByMouse: true; maximumLength: 300; font.family: card.font || Qt.application.font.family; font.pixelSize: 13
                    onAccepted: if (text.trim()) { card.act("add", text); clear() }
                    Keys.onEscapePressed: { clear(); focus = false }
                    HoverHandler { cursorShape: Qt.IBeamCursor }
                    Accessible.name: "Add a to-do"
                    T { visible: !field.text; anchors.fill: parent; verticalAlignment: Text.AlignVCenter; text: "Add a to-do"; color: card.faint } } } } }

    Component { id: agenda
        ColumnLayout { spacing: 8
            Head { title: "Calendar"; Btn { size: 24; plain: true; icon: "view-refresh"; onHit: card.act("check", "") } }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 5; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                delegate: Column { id: event; required property var modelData; width: ListView.view.width; spacing: 4
                    T { visible: !!event.modelData.day; text: event.modelData.day; font.pixelSize: 11; font.weight: Font.DemiBold; color: card.faint; topPadding: 4; leftPadding: 4 }
                    Rectangle { width: parent.width; height: 44; radius: 12; color: event.modelData.now ? card.raised : card.row
                        Rectangle { x: 10; y: 8; width: 4; height: 28; radius: 2; color: event.modelData.colour }
                        T { x: 24; y: 5; width: parent.width - 34; text: event.modelData.title; font.weight: Font.DemiBold }
                        T { x: 24; y: 23; width: parent.width - 34; text: event.modelData.when + (event.modelData.place ? " · " + event.modelData.place : ""); font.pixelSize: 11; color: event.modelData.now ? "white" : card.faint } } } } } }

    Component { id: inbox
        ColumnLayout { spacing: 8
            readonly property bool mail: card.kind === "mail"
            Head { title: parent.mail ? "Mail" : "Messages"; count: parent.mail ? card.held.unread : card.held.items.filter(i => i.new).length
                Btn { visible: card.kind === "messages"; size: 24; label: "Clear"; onHit: card.act("clear", "") }
                Btn { visible: card.kind === "mail"; size: 24; plain: true; icon: "view-refresh"; onHit: card.act("check", "") } }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 5; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                delegate: Rectangle { id: note; required property var modelData; width: ListView.view.width; height: 50; radius: 12; color: up.hovered ? card.raised : card.row
                    Rectangle { visible: card.kind === "mail" || !!note.modelData.new; x: 9; y: 13; width: 7; height: 7; radius: 3.5; color: card.accent }
                    T { id: from; x: 24; y: 7; width: parent.width - 24 - when.implicitWidth - x; text: note.modelData.title; font.weight: Font.DemiBold }
                    T { id: when; anchors.right: parent.right; anchors.rightMargin: 12; y: 9; text: note.modelData.time; font.pixelSize: 11; color: card.faint }
                    T { x: 24; y: 26; width: parent.width - 36; text: note.modelData.text.replace(/\s+/g, " "); font.pixelSize: 12; color: card.faint }
                    HoverHandler { id: up; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: card.act("open", card.kind === "mail" ? note.modelData.id : note.modelData.entry) }
                    Accessible.role: Accessible.Button; Accessible.name: modelData.title } } } }

    // A line to type into, for adding something
    component Field: Rectangle {
        id: fieldBox
        property string hint
        signal entered(string text)
        implicitHeight: 32; radius: 16; color: card.raised
        TextInput { id: input; anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; verticalAlignment: TextInput.AlignVCenter; clip: true; color: "white"; selectionColor: card.accent; selectByMouse: true; maximumLength: 120; font.family: card.font || Qt.application.font.family; font.pixelSize: 13
            onAccepted: if (text.trim()) { fieldBox.entered(text); clear() }
            Keys.onEscapePressed: { clear(); focus = false }
            HoverHandler { cursorShape: Qt.IBeamCursor }
            Accessible.name: fieldBox.hint
            T { visible: !input.text; anchors.fill: parent; verticalAlignment: Text.AlignVCenter; text: fieldBox.hint; color: card.faint } } }

    function timeOf(ms) {
        const d = new Date(ms), h = card.held.hours || "auto"
        if (h === "24") return Qt.formatTime(d, "HH:mm")
        if (h === "12") return Qt.formatTime(d, "h:mm")
        return Qt.formatTime(d, Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, "").replace(/\s*(AP|ap|A|a)\s*/, ""))
    }

    Component { id: clockFace
        RowLayout { spacing: 12
            ColumnLayout { spacing: 2; Layout.alignment: Qt.AlignVCenter
                T { text: card.timeOf(card.clock); font.pixelSize: 50; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
                T { text: Qt.formatDate(new Date(card.clock), "dddd, d MMMM"); color: card.faint; font.pixelSize: 13 } }
            Item { Layout.fillWidth: true }
            ColumnLayout { visible: !!card.held.weather; spacing: 2; Layout.alignment: Qt.AlignVCenter
                RowLayout { spacing: 6; Layout.alignment: Qt.AlignRight
                    Glyph { implicitWidth: 30; implicitHeight: 30; source: card.held.weather ? card.held.weather.icon : "" }
                    T { text: card.held.weather ? card.held.weather.temp + "°" : ""; font.pixelSize: 28; font.weight: Font.DemiBold } }
                T { Layout.alignment: Qt.AlignRight; text: card.held.weather ? card.held.weather.words : ""; font.pixelSize: 12 }
                T { Layout.alignment: Qt.AlignRight; text: card.held.weather ? "H " + card.held.weather.high + "°  L " + card.held.weather.low + "°" : ""; font.pixelSize: 12; color: card.faint }
                T { Layout.alignment: Qt.AlignRight; Layout.maximumWidth: 120; text: card.held.place || ""; font.pixelSize: 11; color: card.faint } }
            T { visible: !card.held.weather && !card.held.place; Layout.maximumWidth: 110; Layout.alignment: Qt.AlignVCenter; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignRight; font.pixelSize: 11; color: card.faint; text: "For the weather, run: cc-notch weather <town>" } } }

    Component { id: habits
        ColumnLayout { spacing: 8
            Head { title: "Habits"; count: card.held.items.filter(h => h.hearts[6]).length }
            Row { visible: card.held.items.length > 0; Layout.alignment: Qt.AlignRight; Layout.rightMargin: 6; spacing: 2
                Repeater { model: card.held.days; T { required property string modelData; width: 18; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 10; color: card.faint; text: Qt.formatDate(new Date(modelData + "T12:00"), "ddd").slice(0, 2) } } }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 5; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                delegate: Rectangle { id: habit; required property var modelData; width: ListView.view.width; height: 40; radius: 12; color: hh.hovered ? card.raised : card.row
                    HoverHandler { id: hh }
                    Column { x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - hearts.width - 24
                        T { width: parent.width; text: habit.modelData.name; font.weight: Font.DemiBold }
                        T { width: parent.width; visible: habit.modelData.streak > 1; text: habit.modelData.streak + " days in a row"; font.pixelSize: 10; color: card.faint } }
                    Btn { visible: hh.hovered; x: hearts.x - 26; anchors.verticalCenter: parent.verticalCenter; size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Remove"; onHit: card.act("remove", habit.modelData.id) }
                    Row { id: hearts; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                        Repeater { model: habit.modelData.hearts
                            Item { required property bool modelData; required property int index; width: 18; height: 22
                                Glyph { anchors.centerIn: parent; width: parent.index === 6 ? 18 : 14; height: width; source: parent.modelData ? "emblem-favorite-filled" : "emblem-favorite"; tint: parent.modelData ? "#ff5a7a" : card.faint; opacity: parent.modelData || parent.index === 6 ? 1 : .45 }
                                HoverHandler { enabled: parent.index === 6; cursorShape: Qt.PointingHandCursor }
                                TapHandler { enabled: parent.index === 6; onTapped: card.act("toggle", habit.modelData.id) }
                                Accessible.role: Accessible.CheckBox; Accessible.checked: modelData; Accessible.name: index === 6 ? "Done today" : "" } } } } }
            Field { Layout.fillWidth: true; hint: "Add a habit"; onEntered: t => card.act("add", t) } } }

    Component { id: photos
        Item {
            Row { anchors.centerIn: parent; spacing: -10; visible: card.held.items.length > 0
                Repeater { model: card.held.items
                    Rectangle { required property string modelData; required property int index; width: 96; height: 112; color: "#f4f1ea"; radius: 3; rotation: [-5, 2, 6][index % 3]; antialiasing: true
                        Image { x: 6; y: 6; width: 84; height: 84; source: parent.modelData; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 200; clip: true } } } }
            TapHandler { onTapped: card.act("next", "") }
            HoverHandler { id: ph; cursorShape: card.held.items.length ? Qt.PointingHandCursor : Qt.ArrowCursor }
            Btn { visible: ph.hovered || !card.held.items.length; anchors.right: parent.right; anchors.bottom: parent.bottom; size: 26; label: card.held.items.length ? "" : "Open the folder"; icon: "folder"; Accessible.name: "Open the folder"; onHit: card.act("open", "") } } }

    Component { id: countdown
        ColumnLayout { spacing: 6
            readonly property var first: card.held.items[0]
            RowLayout { visible: !!parent.first; spacing: 12
                T { text: parent.parent.first ? parent.parent.first.days : ""; font.pixelSize: 44; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
                ColumnLayout { spacing: 0; Layout.fillWidth: true
                    T { text: !parent.parent.parent.first ? "" : parent.parent.parent.first.days === 0 ? "Today" : parent.parent.parent.first.days === 1 ? "day until" : "days until"; color: card.faint; font.pixelSize: 12 }
                    T { Layout.fillWidth: true; text: parent.parent.parent.first ? parent.parent.parent.first.name : ""; font.pixelSize: 16; font.weight: Font.DemiBold } }
                Btn { visible: ch.hovered; size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Remove"; onHit: card.act("remove", parent.parent.first.id) } }
            T { visible: card.held.items.length > 1; Layout.fillWidth: true; font.pixelSize: 12; color: card.faint; text: card.held.items.slice(1, 3).map(c => c.name + " in " + c.days + (c.days === 1 ? " day" : " days")).join("  ·  ") }
            Item { Layout.fillHeight: true }
            Field { Layout.fillWidth: true; hint: "Add one, like: Trip 1 March"; onEntered: t => card.act("add", t) }
            HoverHandler { id: ch } } }

    Component { id: water
        ColumnLayout { spacing: 8
            Head { title: "Water"; T { text: card.held.glasses + " of " + card.held.goal; color: card.faint } }
            Flow { Layout.fillWidth: true; Layout.fillHeight: true; spacing: 2
                Repeater { model: Math.max(card.held.goal, card.held.glasses)
                    Glyph { required property int index; width: card.held.goal > 10 ? 20 : 26; height: width; source: index < card.held.glasses ? "drop-filled" : "drop"; tint: index < card.held.glasses ? "#5ac8fa" : card.faint; opacity: index < card.held.glasses ? 1 : .5 } } }
            RowLayout { spacing: 8
                T { Layout.fillWidth: true; font.pixelSize: 12; color: card.faint; text: card.held.glasses >= card.held.goal ? "That's all of them today" : (card.held.goal - card.held.glasses) + " more to go" }
                Btn { size: 30; icon: "list-remove"; enabled: card.held.glasses > 0; opacity: enabled ? 1 : .4; Accessible.name: "One less"; onHit: card.act("less", "") }
                Btn { size: 30; on: true; icon: "list-add"; Accessible.name: "A glass"; onHit: card.act("add", "") } } } }

    Component { id: moon
        RowLayout { spacing: 18
            Canvas { id: disc; implicitWidth: 100; implicitHeight: 100; Layout.alignment: Qt.AlignVCenter
                readonly property real part: card.held.part || 0
                onPartChanged: requestPaint()
                onPaint: {
                    const c = getContext("2d"), r = width / 2 - 2, x = width / 2, y = height / 2, k = Math.cos(2 * Math.PI * part), waxing = part < .5, a = (waxing ? 1 : -1) * r * k, m = .5523
                    c.reset(); c.fillStyle = "rgba(255,255,255,0.10)"; c.beginPath(); c.arc(x, y, r, 0, 2 * Math.PI); c.fill()
                    c.fillStyle = "#f2eee3"; c.beginPath(); c.moveTo(x, y - r)
                    c.arc(x, y, r, -Math.PI / 2, Math.PI / 2, !waxing) // the lit edge
                    c.bezierCurveTo(x + a * m, y + r, x + a, y + r * m, x + a, y); c.bezierCurveTo(x + a, y - r * m, x + a * m, y - r, x, y - r) // where light meets dark
                    c.fill() } }
            ColumnLayout { spacing: 3; Layout.fillWidth: true
                T { Layout.fillWidth: true; text: card.held.name || ""; font.pixelSize: 16; font.weight: Font.DemiBold }
                T { text: (card.held.lit ?? 0) + "% lit"; color: card.faint }
                T { Layout.fillWidth: true; color: card.faint; font.pixelSize: 12; text: card.held.full === 0 ? "" : card.held.full === 1 ? "Full moon tomorrow" : "Full moon in " + card.held.full + " days" } } } }

    Component { id: notes
        ColumnLayout { spacing: 8
            Head { title: "Notes" }
            Flickable { id: page; Layout.fillWidth: true; Layout.fillHeight: true; clip: true; contentHeight: edit.implicitHeight; boundsBehavior: Flickable.StopAtBounds
                TextEdit { id: edit; width: page.width; wrapMode: TextEdit.Wrap; color: "white"; selectionColor: card.accent; selectByMouse: true; font.family: card.font || Qt.application.font.family; font.pixelSize: 14
                    text: card.held.text || ""
                    Connections { target: card; function onHeldChanged() { if (!edit.activeFocus && edit.text !== (card.held.text || "")) edit.text = card.held.text || "" } }
                    onTextChanged: if (activeFocus) keep.restart()
                    onActiveFocusChanged: if (!activeFocus && text !== (card.held.text || "")) card.act("set", text)
                    Timer { id: keep; interval: 1500; onTriggered: card.act("set", edit.text) }
                    HoverHandler { cursorShape: Qt.IBeamCursor }
                    T { visible: !edit.text; text: "Write something"; color: card.faint; font.pixelSize: 14 } } } } }

    Component { id: reading
        RowLayout { spacing: 14
            readonly property var book: card.held.items[0]
            Rectangle { visible: !!parent.book; implicitWidth: 76; implicitHeight: 114; radius: 6; color: card.raised; Layout.alignment: Qt.AlignTop
                Glyph { visible: !cover.ready; anchors.centerIn: parent; width: 28; height: 28; source: "book"; tint: card.faint }
                Round { id: cover; anchors.fill: parent; corner: 6; source: parent.parent.book ? parent.parent.book.cover || "" : "" } }
            ColumnLayout { spacing: 3; Layout.fillWidth: true; Layout.fillHeight: true
                T { visible: !!parent.parent.book; Layout.fillWidth: true; text: parent.parent.book ? parent.parent.book.title : ""; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2 }
                T { visible: !!parent.parent.book && !!parent.parent.book.author; Layout.fillWidth: true; text: parent.parent.book ? parent.parent.book.author || "" : ""; color: card.faint }
                T { visible: card.held.items.length > 1; Layout.fillWidth: true; font.pixelSize: 11; color: card.faint; text: "Next: " + card.held.items.slice(1).map(b => b.title).join(", ") }
                Item { Layout.fillHeight: true }
                RowLayout { spacing: 6
                    Field { Layout.fillWidth: true; hint: parent.parent.parent.book ? "Add a book" : "Add the book you're reading"; onEntered: t => card.act("add", t) }
                    Btn { visible: !!parent.parent.parent.book; size: 32; label: "Done"; Accessible.name: "Finished it"; onHit: card.act("remove", parent.parent.parent.book.id) } } } } }
}
