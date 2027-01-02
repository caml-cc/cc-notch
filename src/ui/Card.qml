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
    readonly property bool list: ["todo", "messages", "mail", "calendar", "habits"].includes(kind)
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
    readonly property string words: !now ? missing : ["music", "cover", "song"].includes(kind) && !now.title ? "Nothing is playing" : kind === "call" && !now.inCall ? ({ setup: "Discord isn't set up. In a terminal, run: cc-notch discord-setup", offline: "Discord isn't running", connect: "Connect Discord in the notch" })[now.status] || "Not in a call"
        : kind === "todo" && !now.items.length ? "Nothing to do" : kind === "messages" && !now.items.length ? "No new messages" : kind === "mail" && now.off ? "Mail is turned off in the notch" : kind === "mail" && !now.items.length ? ({ setup: "Mail isn't set up. In a terminal, run: cc-notch mail-setup", refused: "The server refused the sign-in", offline: "Couldn't reach the mail server", checking: "Checking…" })[now.status] || "No unread mail"
        : kind === "calendar" && now.off ? "The calendar is turned off in the notch" : kind === "calendar" && !now.items.length ? ({ setup: "No calendar yet. In a terminal, run: cc-notch calendar-setup", refused: "The server refused the sign-in", offline: "Couldn't reach the calendar server", checking: "Checking…" })[now.status] || "Nothing coming up"
        : kind === "habits" && !now.items.length ? "Add habits in the notch, under Settings > More Settings > Widgets" : kind === "countdown" && !now.items.length ? "Add a countdown in the notch, under Settings > More Settings > Widgets" : kind === "photos" && !now.items.length ? "Put pictures in " + now.folder : ""
    // macOS's own sizes, on every system: small, medium and large. `FAMILY` in widgets.py says the same
    readonly property string family: ["cover", "countdown"].includes(kind) ? "small" : ["song", "photos", "todo", "messages", "mail", "habits"].includes(kind) ? "large" : "medium"
    implicitWidth: family === "small" ? 170 : 364; implicitHeight: family === "large" ? 382 : 170

    property real clock: Date.now()
    Timer { interval: 1000; repeat: true; triggeredOnStart: true; running: card.visible && !!card.now && (["music", "song"].includes(card.kind) && !!card.now.playing || card.kind === "focus" && !!card.now.running || card.kind === "clock"); onTriggered: card.clock = Date.now() }
    property var held: ({}) // the last there was, so that nothing trips while the notch goes away
    onNowChanged: { clock = Date.now(); if (now) held = now }
    function minutes(s) { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, two = n => String(n).padStart(2, "0"); return (h ? h + ":" + two(m) : m) + ":" + two(s % 60) }
    function counted(s) { s = Math.max(0, Math.round(s)); return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0") } // minutes and seconds, however many minutes
    // A to-do list kept in step with the notch's, so that rows move to their new places rather than all being made anew
    function sync(m, items) {
        const rows = items.map(i => ({ key: String(i.id), text: String(i.text), done: !!i.done, at: i.at || 0, told: !!i.told }))
        for (let i = 0; i < rows.length; i++) {
            let j = -1; for (let k = i; k < m.count; k++) if (m.get(k).key === rows[i].key) { j = k; break }
            if (j < 0) m.insert(i, rows[i]); else { if (j !== i) m.move(j, i, 1); m.set(i, rows[i]) } }
        while (m.count > rows.length) m.remove(m.count - 1) }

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
    // A line that rises and fades into the next, as the lyrics do in the notch
    component Fade: Item { id: fade
        property string text; property string was; property string is; property real turn: 1
        property int size: 13; property int weight: Font.Normal; property color tint: card.faint; property int lines: 1
        implicitHeight: shown.implicitHeight
        onTextChanged: { was = is; is = text; if (visible && was) swap.restart(); else { swap.stop(); turn = 1 } }
        Component.onCompleted: is = text
        NumberAnimation { id: swap; target: fade; property: "turn"; from: 0; to: 1; duration: 560; easing.type: Easing.BezierSpline; easing.bezierCurve: [.4, 0, .15, 1, 1, 1] }
        T { text: fade.was; visible: fade.turn < 1; y: -8 * fade.turn; opacity: 1 - 2 * fade.turn; width: fade.width; color: fade.tint; font.pixelSize: fade.size; font.weight: fade.weight; wrapMode: fade.lines > 1 ? Text.Wrap : Text.NoWrap; maximumLineCount: fade.lines }
        T { id: shown; text: fade.is; y: 8 * (1 - fade.turn); opacity: fade.turn; width: fade.width; color: fade.tint; font.pixelSize: fade.size; font.weight: fade.weight; wrapMode: fade.lines > 1 ? Text.Wrap : Text.NoWrap; maximumLineCount: fade.lines } }
    component Round: Item { // a picture with its corners taken off
        id: round
        property url source
        property real corner: width / 2
        property int sharp: 240
        readonly property bool ready: pic.status === Image.Ready
        Image { id: pic; anchors.fill: parent; source: round.source; asynchronous: true; visible: false; fillMode: Image.PreserveAspectCrop; sourceSize.width: round.sharp }
        Rectangle { id: shape; anchors.fill: parent; radius: round.corner; visible: false; layer.enabled: true }
        MultiEffect { anchors.fill: parent; source: pic; visible: round.ready; maskEnabled: true; maskThresholdMin: .5; maskSpreadAtMin: 1; maskSource: shape }
    }

    // Black at the top with a light in the far corner, as on the open notch
    readonly property bool bare: kind === "photos" && !!now && !!now.items && now.items.length > 0
    Vector.Shape { anchors.fill: parent; visible: !card.bare; opacity: (card.held.solid ?? 100) / 100; preferredRendererType: Vector.Shape.CurveRenderer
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
    Rectangle { visible: !card.bare; anchors.fill: parent; radius: card.corner; color: "transparent"; border.width: 1; border.color: "#1fffffff" }
    MouseArea { anchors.fill: parent; enabled: card.movable; onPressed: card.grabbed(); onPositionChanged: card.dragged(); onReleased: card.dropped(); onCanceled: card.dropped() }
    property bool movable: false

    Loader { anchors.fill: parent; anchors.margins: 16; active: !!card.now && !!card.held.v && (!card.words || ["todo", "photos"].includes(card.kind)); sourceComponent: ({ music: music, cover: square, song: big, call: call, focus: focus, todo: todo, messages: inbox, mail: inbox, calendar: agenda, clock: clockFace, habits: habits, photos: photos, countdown: countdown, water: water, moon: moon })[card.kind] || null }
    Column { visible: !!card.words; anchors.centerIn: parent; anchors.verticalCenterOffset: card.kind === "photos" && !!card.now ? -18 : 0; width: parent.width - 48; spacing: 10
        Glyph { anchors.horizontalCenter: parent.horizontalCenter; width: 26; height: 26; tint: card.faint; source: ({ music: "view-media-track", cover: "view-media-track", song: "view-media-track", call: "call-start", focus: "chronometer", todo: "view-task", messages: "dialog-messages", mail: "mail-message", calendar: "view-calendar", habits: "emblem-favorite", photos: "image-x-generic", countdown: "hourglass" })[card.kind] || "" }
        T { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: card.faint; text: card.words } }

    Component { id: music
        RowLayout { id: song; spacing: 14
            readonly property real at: Math.min(card.held.length || 1e9, Math.max(0, card.held.playing ? (card.clock - card.held.zero) / 1000 : card.held.at || 0))
            Rectangle { Layout.fillHeight: true; Layout.preferredWidth: height; radius: 14; color: card.raised // from the top to the bottom
                Glyph { visible: !cover.ready; anchors.centerIn: parent; width: 34; height: 34; source: "view-media-track"; tint: card.faint }
                Round { id: cover; anchors.fill: parent; corner: 14; source: card.held.art } }
            ColumnLayout { Layout.fillWidth: true; Layout.fillHeight: true; spacing: 2
                T { Layout.fillWidth: true; text: card.held.title; font.pixelSize: 15; font.weight: Font.DemiBold }
                Fade { Layout.fillWidth: true; text: card.held.line || card.held.artist }
                Item { Layout.fillHeight: true }
                RowLayout { Layout.leftMargin: -7; spacing: 4
                    Btn { size: 32; bare: true; icon: "media-skip-backward-symbolic"; onHit: card.act("previous", "") }
                    Btn { size: 32; bare: true; glyph: .62; icon: card.held.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") }
                    Btn { size: 32; bare: true; icon: "media-skip-forward-symbolic"; onHit: card.act("next", "") } }
                Item { visible: card.held.length > 0; Layout.fillWidth: true; implicitHeight: 14
                    Line { anchors.verticalCenter: parent.verticalCenter; width: parent.width; part: song.at / (card.held.length || 1) }
                    TapHandler { onTapped: p => card.act("seek", String(Math.round(p.position.x / parent.width * card.held.length))) }
                    HoverHandler { cursorShape: Qt.PointingHandCursor } }
                RowLayout { visible: card.held.length > 0; Layout.fillWidth: true
                    T { text: card.minutes(song.at); font.pixelSize: 11; color: card.faint }
                    Item { Layout.fillWidth: true }
                    T { text: card.minutes(card.held.length); font.pixelSize: 11; color: card.faint } } } } }

    // The same as music, square: the cover from edge to edge, the song and the buttons over it
    Component { id: square
        Item {
            Item { anchors.fill: parent; anchors.margins: -16
                Round { id: art; anchors.fill: parent; corner: card.corner; sharp: 400; source: card.held.art }
                Glyph { visible: !art.ready; anchors.centerIn: parent; anchors.verticalCenterOffset: -24; width: 40; height: 40; source: "view-media-track"; tint: card.faint }
                Rectangle { anchors.fill: parent; radius: card.corner
                    gradient: Gradient { GradientStop { position: .3; color: "transparent" } GradientStop { position: 1; color: art.ready ? "#d8000000" : "transparent" } } } }
            ColumnLayout { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.bottomMargin: -8; spacing: 0
                T { Layout.fillWidth: true; text: card.held.title; font.pixelSize: 13; font.weight: Font.DemiBold }
                Fade { Layout.fillWidth: true; text: card.held.line || card.held.artist }
                RowLayout { Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 2; spacing: 6
                    Btn { size: 30; bare: true; icon: "media-skip-backward-symbolic"; onHit: card.act("previous", "") }
                    Btn { size: 30; bare: true; glyph: .62; icon: card.held.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") }
                    Btn { size: 30; bare: true; icon: "media-skip-forward-symbolic"; onHit: card.act("next", "") } } } } }

    // The same as music, big: the cover and the song at the top, the lyric large under them
    Component { id: big
        ColumnLayout { id: tall; spacing: 0
            readonly property real at: Math.min(card.held.length || 1e9, Math.max(0, card.held.playing ? (card.clock - card.held.zero) / 1000 : card.held.at || 0))
            RowLayout { spacing: 12
                Rectangle { implicitWidth: 84; implicitHeight: 84; radius: 14; color: card.raised
                    Glyph { visible: !face.ready; anchors.centerIn: parent; width: 30; height: 30; source: "view-media-track"; tint: card.faint }
                    Round { id: face; anchors.fill: parent; corner: 14; source: card.held.art } }
                ColumnLayout { Layout.fillWidth: true; spacing: 2
                    T { Layout.fillWidth: true; text: card.held.title; font.pixelSize: 17; font.weight: Font.DemiBold }
                    T { Layout.fillWidth: true; text: card.held.artist; font.pixelSize: 13; color: card.faint } } }
            Item { Layout.fillWidth: true; Layout.fillHeight: true; Layout.topMargin: 20; clip: true
                Fade { width: parent.width; size: 26; weight: Font.DemiBold; lines: 5; tint: card.held.line ? "white" : card.faint; text: card.held.line || (card.held.sung ? "…" : "") } }
            Item { visible: card.held.length > 0; Layout.fillWidth: true; implicitHeight: 14
                Line { anchors.verticalCenter: parent.verticalCenter; width: parent.width; part: tall.at / (card.held.length || 1) }
                TapHandler { onTapped: p => card.act("seek", String(Math.round(p.position.x / parent.width * card.held.length))) }
                HoverHandler { cursorShape: Qt.PointingHandCursor } }
            RowLayout { Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 4; spacing: 16
                Btn { size: 34; bare: true; icon: "media-skip-backward-symbolic"; onHit: card.act("previous", "") }
                Btn { size: 34; bare: true; glyph: .62; icon: card.held.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") }
                Btn { size: 34; bare: true; icon: "media-skip-forward-symbolic"; onHit: card.act("next", "") } } } }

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
        Item { id: timer
            readonly property real remaining: card.held.running ? (card.held.until - card.clock) / 1000 : card.held.left
            readonly property string shown: card.counted(timer.remaining)
            // the buttons stay where they are; only a third digit of minutes makes the dots a little smaller
            Column { x: timer.shown.length > 5 ? -4 : 0; y: 4; spacing: 8
                DotClock { time: timer.shown; dot: timer.shown.length > 5 ? 3.9 : 4.6 }
                T { font.pixelSize: 12; color: card.faint; text: card.held.running ? "Until " + Qt.formatTime(new Date(card.held.until), Qt.locale().timeFormat(Locale.ShortFormat).replace(/[:.]ss/, "")) : card.held.started ? "Paused" : "Minutes to focus for" } }
            Row { anchors.right: parent.right; y: 4; spacing: 8
                Btn { visible: card.held.started; anchors.verticalCenter: parent.verticalCenter; size: 34; icon: "view-refresh"; Accessible.name: "Start over"; onHit: card.act("reset", "") }
                Btn { size: 48; glyph: .42; on: true; icon: card.held.running ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") } }
            Line { visible: card.held.started; anchors.bottom: parent.bottom; anchors.bottomMargin: 6; width: parent.width; part: 1 - timer.remaining / card.held.length }
            RowLayout { visible: !card.held.started; anchors.bottom: parent.bottom; width: parent.width; spacing: 6; uniformCellSizes: true
                Repeater { model: card.held.choices || [15, 25, 50]; Btn { required property int modelData; Layout.fillWidth: true; size: 30; label: modelData + (card.held.choices && card.held.choices.length > 4 ? "" : " min"); on: card.held.length === modelData * 60; onHit: card.act("pick", String(modelData)) } } } } }

    component Head: RowLayout { property string title; property int count: 0; default property alias more: extra.data
        spacing: 8
        T { text: parent.title; font.pixelSize: 15; font.weight: Font.DemiBold }
        T { visible: parent.count > 0; text: parent.count; color: card.faint }
        Item { Layout.fillWidth: true }
        Row { id: extra; spacing: 6 } }

    Component { id: todo
        ColumnLayout { spacing: 8
            // Clear done always has its place, so nothing moves when it shows up
            Head { title: "To-do"; count: card.held.items.length - card.held.done; Btn { size: 24; label: "Clear done"; opacity: card.held.done > 0 ? 1 : 0; enabled: card.held.done > 0; Behavior on opacity { NumberAnimation { duration: 160 } } onHit: card.act("clear", "") } }
            ListModel { id: rows }
            Connections { target: card; function onHeldChanged() { if (card.held.items) card.sync(rows, card.held.items) } }
            Component.onCompleted: if (card.held.items) card.sync(rows, card.held.items)
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 5; boundsBehavior: Flickable.StopAtBounds; model: rows
                move: Transition { NumberAnimation { properties: "y"; duration: 380; easing.type: Easing.InOutCubic } }
                displaced: Transition { NumberAnimation { properties: "y"; duration: 380; easing.type: Easing.InOutCubic } }
                add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200 } }
                remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 200 } }
                delegate: Rectangle { id: task; required property string key; required property string text; required property bool done
                    width: ListView.view.width; height: Math.max(36, what.implicitHeight + 16); radius: 18; color: over.hovered ? card.raised : card.row
                    Rectangle { id: tick; x: 10; y: 9; width: 18; height: 18; radius: 9; color: task.done ? "white" : "transparent"; border.width: 1.5; border.color: task.done ? "white" : card.faint
                        Behavior on color { ColorAnimation { duration: 180 } }
                        Glyph { anchors.centerIn: parent; width: 13; height: 13; source: "dialog-ok"; tint: card.dark; scale: task.done ? 1 : 0; Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 2.2 } } } }
                    T { id: what; x: 38; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 74; font.weight: Font.Medium; wrapMode: Text.Wrap; maximumLineCount: 3; text: task.text; color: task.done ? card.faint : "white"
                        Behavior on color { ColorAnimation { duration: 220 } }
                        Rectangle { y: Math.min(parent.height, parent.font.pixelSize * 1.3) / 2; height: 1.5; color: card.faint; width: task.done ? Math.min(parent.width, parent.implicitWidth) : 0; Behavior on width { NumberAnimation { duration: 280; easing.type: Easing.OutCubic } } } }
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: card.act("toggle", task.key) }
                    Btn { visible: over.hovered; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; size: 24; plain: true; icon: "window-close-symbolic"; onHit: card.act("remove", task.key) } } } } }

    // The month beside what's coming up, a dot under each day that has something
    component Month: Grid {
        id: month
        readonly property date today: new Date((card.held.today || Qt.formatDate(new Date(), "yyyy-MM-dd")) + "T12:00")
        readonly property int first: (new Date(today.getFullYear(), today.getMonth(), 1).getDay() + 6) % 7 // Monday first
        readonly property int days: new Date(today.getFullYear(), today.getMonth() + 1, 0).getDate()
        readonly property real cell: Math.floor(width / 7)
        property real room: 0 // the height it has, when it's squeezed
        readonly property int weeks: Math.ceil((first + days) / 7)
        readonly property real head: room ? 12 : 16
        readonly property real row: room ? Math.min(22, Math.floor((room - head) / weeks)) : 22
        columns: 7; rowSpacing: 0; columnSpacing: 0
        Repeater { model: 7; T { required property int index; width: month.cell; height: month.head; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 9; font.weight: Font.DemiBold; color: card.faint; text: ["M", "T", "W", "T", "F", "S", "S"][index] } }
        Repeater { model: month.weeks * 7
            Item { id: day; required property int index; readonly property int n: index - month.first + 1; readonly property bool real: n >= 1 && n <= month.days
                readonly property string iso: Qt.formatDate(new Date(month.today.getFullYear(), month.today.getMonth(), n, 12), "yyyy-MM-dd"); readonly property bool now: real && n === month.today.getDate()
                width: month.cell; height: month.row
                Rectangle { visible: day.now; anchors.centerIn: label; width: Math.min(18, month.row - 1); height: width; radius: width / 2; color: card.light === "#555560" ? card.accent : Qt.lighter(card.light, 1.5) }
                T { id: label; visible: day.real; anchors.horizontalCenter: parent.horizontalCenter; y: month.row < 20 ? 0 : 1; text: day.n; font.pixelSize: month.row < 20 ? 9 : 10; font.weight: day.now ? Font.Bold : Font.Normal; color: day.now ? "white" : day.n < month.today.getDate() ? card.faint : "white" }
                Rectangle { visible: day.real && (card.held.dots || []).includes(day.iso); anchors.horizontalCenter: parent.horizontalCenter; y: Math.min(label.y + 17, month.row - 3); width: month.row < 20 ? 3 : 4; height: width; radius: width / 2; color: day.now ? "white" : card.faint } } } }

    Component { id: agenda
        GridLayout { id: cal; readonly property bool side: width >= 280 && height < 200; columns: side ? 2 : 1; columnSpacing: 14; rowSpacing: 10
            ColumnLayout { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; spacing: 4; Layout.row: cal.side ? 0 : 1; Layout.column: 0
                RowLayout { spacing: 8; Layout.topMargin: cal.side ? -4 : 0
                    T { visible: cal.side; text: month.today.getDate(); font.pixelSize: 26; font.weight: Font.DemiBold; color: card.light === "#555560" ? card.accent : Qt.lighter(card.light, 1.6) }
                    ColumnLayout { spacing: 0
                        T { text: cal.side ? Qt.formatDate(month.today, "dddd") : "Coming up"; font.pixelSize: cal.side ? 12 : 15; font.weight: Font.DemiBold }
                        T { visible: cal.side; text: Qt.formatDate(month.today, "MMMM"); font.pixelSize: 10; color: card.faint } }
                    Item { Layout.fillWidth: true }
                    Btn { size: 22; plain: true; icon: "view-refresh"; onHit: card.act("check", "") } }
                T { visible: !card.held.items.length; Layout.fillWidth: true; wrapMode: Text.Wrap; color: card.faint; font.pixelSize: 11; text: "Nothing coming up" }
                ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 3; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                    delegate: Column { id: event; required property var modelData; required property int index; width: ListView.view.width; spacing: 2
                        T { visible: !!event.modelData.day && !(cal.side && event.index === 0 && event.modelData.day === "Today"); text: event.modelData.day; font.pixelSize: 9; font.weight: Font.DemiBold; color: card.faint; topPadding: 2; leftPadding: 2 }
                        Rectangle { width: parent.width; height: cal.side ? 32 : 38; radius: 9; color: event.modelData.now ? card.raised : card.row
                            Rectangle { x: 7; anchors.verticalCenter: parent.verticalCenter; width: 3; height: parent.height - 12; radius: 1.5; color: event.modelData.colour }
                            T { x: 16; y: cal.side ? 3 : 4; width: parent.width - 22; text: event.modelData.title; font.pixelSize: cal.side ? 11 : 12; font.weight: Font.DemiBold }
                            T { x: 16; y: cal.side ? 17 : 20; width: parent.width - 22; text: event.modelData.when + (event.modelData.place ? " · " + event.modelData.place : ""); font.pixelSize: 9; color: event.modelData.now ? "white" : card.faint } } } } }
            ColumnLayout { Layout.fillWidth: true; Layout.fillHeight: cal.side; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop; spacing: 4; Layout.row: 0; Layout.column: cal.side ? 1 : 0
                T { visible: !cal.side; text: Qt.formatDate(month.today, "MMMM"); font.pixelSize: 13; font.weight: Font.DemiBold; color: card.light === "#555560" ? card.accent : Qt.lighter(card.light, 1.6) }
                Item { Layout.fillWidth: true; Layout.fillHeight: cal.side; implicitHeight: month.implicitHeight
                    Month { id: month; width: parent.width; room: cal.side ? parent.height : 0 } } } } }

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
                    TapHandler { onTapped: card.act("open", note.modelData.id) }
                    Accessible.role: Accessible.Button; Accessible.name: modelData.title } } } }

    readonly property bool twelve: (held.hours || "auto") === "12" || (held.hours || "auto") === "auto" && /a/i.test(Qt.locale().timeFormat(Locale.ShortFormat))
    function timeOf(ms) { return Qt.formatTime(new Date(ms), twelve ? "h:mm" : "HH:mm") }
    function halfOf(ms) { return twelve ? (new Date(ms).getHours() < 12 ? "AM" : "PM") : "" }

    Component { id: clockFace
        RowLayout { spacing: 12
            ColumnLayout { spacing: 8; Layout.alignment: Qt.AlignVCenter
                Row { spacing: 6
                    DotClock { time: card.timeOf(card.clock); dot: 4.4 }
                    DotClock { visible: card.twelve; anchors.bottom: parent.bottom; time: card.halfOf(card.clock); dot: 2 } }
                T { text: Qt.formatDate(new Date(card.clock), "dddd, d MMMM"); color: card.faint; font.pixelSize: 13 } }
            Item { Layout.fillWidth: true }
            ColumnLayout { visible: !!card.held.weather; spacing: 2; Layout.alignment: Qt.AlignVCenter
                RowLayout { spacing: 6; Layout.alignment: Qt.AlignRight
                    Glyph { implicitWidth: 28; implicitHeight: 28; source: card.held.weather ? card.held.weather.icon : "" }
                    T { text: card.held.weather ? card.held.weather.temp + "°" : ""; font.pixelSize: 26; font.weight: Font.DemiBold } }
                T { Layout.alignment: Qt.AlignRight; text: card.held.weather ? card.held.weather.words : ""; font.pixelSize: 12 }
                T { Layout.alignment: Qt.AlignRight; text: card.held.weather ? "H " + card.held.weather.high + "°  L " + card.held.weather.low + "°" : ""; font.pixelSize: 12; color: card.faint }
                T { Layout.alignment: Qt.AlignRight; Layout.maximumWidth: 110; text: card.held.place || ""; font.pixelSize: 11; color: card.faint } }
            T { visible: !card.held.weather && !card.held.place; Layout.maximumWidth: 100; Layout.alignment: Qt.AlignVCenter; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignRight; font.pixelSize: 11; color: card.faint; text: "For the weather, set a place under Settings > More Settings > Widgets" } } }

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
 } }

    // Pictures lying on the desktop, with nothing around them
    component Prints: Item {
        id: prints
        property var items: []
        property real size: 112
        property bool framed: false // as polaroids: a white border, wider at the bottom
        readonly property real edge: framed ? Math.round(size * .06) : 0
        Repeater { model: prints.items
            Item { id: photo; required property string modelData; required property int index
                readonly property int n: prints.items.length
                width: prints.size; height: prints.framed ? prints.size + prints.edge * 2.6 : prints.size * 1.1; rotation: [-6, 3, 7, -3, 5][index % 5]; z: index
                x: (prints.width - width) / 2 + (n > 1 ? (index - (n - 1) / 2) * Math.min(prints.size * .72, Math.max(0, prints.width - width - 36) / Math.max(1, n - 1)) : 0); y: (prints.height - height) / 2 + [4, -6, 2, -3, 6][index % 5]
                Rectangle { anchors.fill: parent; anchors.margins: -1; radius: prints.framed ? 4 : 9; color: "#50000000"; anchors.topMargin: 3; anchors.leftMargin: 2 } // a soft shadow
                Rectangle { visible: prints.framed; anchors.fill: parent; radius: 3; color: "#f4f2ee" }
                Round { anchors.fill: parent; anchors.margins: prints.edge; anchors.bottomMargin: prints.framed ? prints.edge * 3.6 : 0; corner: prints.framed ? 2 : 8; source: photo.modelData } } } }

    Component { id: photos
        Item {
            Prints { anchors.fill: parent; items: card.held.items; framed: true; size: Math.min(220, height * .62, width * (card.held.items.length > 1 ? .52 : .66)) }
            TapHandler { onTapped: card.act("next", "") }
            HoverHandler { id: ph; cursorShape: card.held.items.length ? Qt.PointingHandCursor : Qt.ArrowCursor }
            Btn { visible: ph.hovered || !card.held.items.length; anchors.right: parent.right; anchors.bottom: parent.bottom; size: 26; label: card.held.items.length ? "" : "Open the folder"; icon: "folder"; Accessible.name: "Open the folder"; onHit: card.act("open", "") } } }

    Component { id: countdown
        Item { id: cd
            property int at: 0
            readonly property var first: card.held.items[at % Math.max(1, card.held.items.length)]
            Column { anchors.centerIn: parent; width: parent.width; spacing: 4
                DotClock { anchors.horizontalCenter: parent.horizontalCenter; unlit: 0; time: cd.first ? String(cd.first.days) : ""; dot: time.length > 2 ? 5 : 6.4 }
                T { anchors.horizontalCenter: parent.horizontalCenter; topPadding: 6; color: card.faint; font.pixelSize: 13; text: !cd.first ? "" : cd.first.days === 0 ? "today" : cd.first.days === 1 ? "day" : "days" }
                T { width: parent.width; topPadding: 6; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; font.pixelSize: 15; font.weight: Font.DemiBold; text: cd.first ? cd.first.name : "" } }
            Row { visible: card.held.items.length > 1; anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: -6; spacing: 5
                Repeater { model: Math.min(card.held.items.length, 8); Rectangle { required property int index; width: 5; height: 5; radius: 2.5; color: "white"; opacity: index === cd.at % card.held.items.length ? .9 : .3 } } }
            TapHandler { enabled: card.held.items.length > 1; onTapped: cd.at = (cd.at + 1) % card.held.items.length }
            Btn { visible: ch.hovered && !!cd.first; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: -6; size: 22; plain: true; icon: "window-close-symbolic"; Accessible.name: "Remove"; onHit: card.act("remove", cd.first.id) }
            HoverHandler { id: ch } } }

    Component { id: water
        ColumnLayout { spacing: 8
            Head { title: "Water"; T { text: card.held.glasses + " of " + card.held.goal; color: card.faint } }
            Flow { Layout.fillWidth: true; Layout.fillHeight: true; spacing: 2
                Repeater { model: Math.max(card.held.goal, card.held.glasses)
                    Glyph { required property int index; width: Math.max(card.held.goal, card.held.glasses) > 12 ? 18 : Math.max(card.held.goal, card.held.glasses) > 8 ? 22 : 26; height: width; source: index < card.held.glasses ? "drop-filled" : "drop"; tint: index < card.held.glasses ? "#5ac8fa" : card.faint; opacity: index < card.held.glasses ? 1 : .5 } } }
            RowLayout { spacing: 8
                T { Layout.fillWidth: true; font.pixelSize: 12; color: card.faint; text: card.held.glasses >= card.held.goal ? "That's all of them today" : (card.held.goal - card.held.glasses) + " more to go" }
                Btn { size: 30; icon: "list-remove"; enabled: card.held.glasses > 0; opacity: enabled ? 1 : .4; Accessible.name: "One less"; onHit: card.act("less", "") }
                Btn { size: 30; on: true; icon: "list-add"; Accessible.name: "A glass"; onHit: card.act("add", "") } } } }

    // One moon drawn: the lit part in the notch's light, the rest in its rows' grey
    component Disc: Canvas {
        property real part: 0
        property color lit: "#f2eee3"
        property color dark: card.raised
        onPartChanged: requestPaint(); onLitChanged: requestPaint(); onDarkChanged: requestPaint()
        onPaint: {
            const c = getContext("2d"), r = width / 2 - 1, x = width / 2, y = height / 2, k = Math.cos(2 * Math.PI * part), waxing = part < .5, a = (waxing ? 1 : -1) * r * k, m = .5523
            c.reset(); c.fillStyle = Qt.rgba(dark.r, dark.g, dark.b, dark.a); c.beginPath(); c.arc(x, y, r, 0, 2 * Math.PI); c.fill()
            c.fillStyle = Qt.rgba(lit.r, lit.g, lit.b, 1); c.beginPath(); c.moveTo(x, y - r)
            c.arc(x, y, r, -Math.PI / 2, Math.PI / 2, !waxing) // the lit edge
            c.bezierCurveTo(x + a * m, y + r, x + a, y + r * m, x + a, y); c.bezierCurveTo(x + a, y - r * m, x + a * m, y - r, x, y - r) // where light meets dark
            c.fill() } }

    Component { id: moon
        ColumnLayout { spacing: 8
            readonly property color shine: Qt.tint("#f4f1e8", Qt.rgba(card.light.r, card.light.g, card.light.b, .22))
            RowLayout { spacing: 16
                Disc { implicitWidth: 74; implicitHeight: 74; part: card.held.part || 0; lit: parent.parent.shine }
                ColumnLayout { spacing: 3; Layout.fillWidth: true
                    T { Layout.fillWidth: true; text: card.held.name || ""; font.pixelSize: 16; font.weight: Font.DemiBold }
                    T { text: (card.held.lit ?? 0) + "% lit"; color: card.faint }
                    T { Layout.fillWidth: true; color: card.faint; font.pixelSize: 12; text: card.held.full === 0 ? "" : card.held.full === 1 ? "Full moon tomorrow" : "Full moon in " + card.held.full + " days" } } }
            Item { Layout.fillHeight: true }
            Row { id: week; Layout.fillWidth: true // the week ahead
                readonly property color shine: parent.shine
                Repeater { model: card.held.week || []
                    Column { id: night; required property var modelData; required property int index; width: week.width / 7; spacing: 3
                        Disc { anchors.horizontalCenter: parent.horizontalCenter; width: 18; height: 18; part: night.modelData.part; lit: week.shine }
                        T { anchors.horizontalCenter: parent.horizontalCenter; text: night.modelData.day; font.pixelSize: 9; color: night.index === 0 ? "white" : card.faint } } } } } }
}
