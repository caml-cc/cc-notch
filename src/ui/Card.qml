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
    property string font: ""
    property string missing: "The notch isn't running"
    signal act(string what, string arg)
    signal grabbed
    signal dragged
    signal dropped
    readonly property bool list: ["todo", "messages", "mail", "calendar"].includes(kind)
    readonly property color faint: "#a8ffffff"
    readonly property color raised: "#26ffffff"
    readonly property color glow: kind === "music" && now && now.tint ? now.tint : kind === "call" && now && now.inCall ? "#30d158" : accent
    readonly property color ink: accent.r * .3 + accent.g * .59 + accent.b * .11 > .6 ? "#1c1c1e" : "white" // on the accent colour
    readonly property string words: !now ? missing : kind === "music" && !now.title ? "Nothing is playing" : kind === "call" && !now.inCall ? ({ setup: "Discord isn't set up. In a terminal, run: cc-notch discord-setup", offline: "Discord isn't running", connect: "Connect Discord in the notch" })[now.status] || "Not in a call"
        : kind === "todo" && !now.items.length ? "Nothing to do" : kind === "messages" && !now.items.length ? "No new messages" : kind === "mail" && now.off ? "Mail is turned off in the notch" : kind === "mail" && !now.items.length ? ({ setup: "Mail isn't set up. In a terminal, run: cc-notch mail-setup", refused: "The server refused the sign-in", offline: "Couldn't reach the mail server", checking: "Checking…" })[now.status] || "No unread mail"
        : kind === "calendar" && now.off ? "The calendar is turned off in the notch" : kind === "calendar" && !now.items.length ? ({ setup: "No calendar yet. In a terminal, run: cc-notch calendar-setup", refused: "The server refused the sign-in", offline: "Couldn't reach the calendar server", checking: "Checking…" })[now.status] || "Nothing coming up" : ""
    implicitWidth: 320; implicitHeight: list ? 300 : 150

    property real clock: Date.now()
    Timer { interval: 1000; repeat: true; triggeredOnStart: true; running: card.visible && !!card.now && (card.kind === "music" && !!card.now.playing || card.kind === "focus" && !!card.now.running); onTriggered: card.clock = Date.now() }
    property var held: ({}) // the last there was, so that nothing trips while the notch goes away
    onNowChanged: { clock = Date.now(); if (now) held = now }
    function minutes(s) { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, two = n => String(n).padStart(2, "0"); return (h ? h + ":" + two(m) : m) + ":" + two(s % 60) }

    component T: Text { color: "white"; font.family: card.font || Qt.application.font.family; font.pixelSize: 13; textFormat: Text.PlainText; elide: Text.ElideRight }
    component Btn: Rectangle {
        id: btn
        property string icon
        property string label
        property bool on: false
        property bool plain: false
        property color tint: card.accent
        property int size: 32
        signal hit
        implicitWidth: label ? name.implicitWidth + 24 : size; implicitHeight: size; radius: size / 2
        color: on ? tint : hov.hovered ? "#3dffffff" : plain ? "transparent" : card.raised; scale: tap.pressed ? .94 : 1
        Behavior on scale { NumberAnimation { duration: 90 } }
        Behavior on color { ColorAnimation { duration: 130 } }
        Glyph { visible: !btn.label; anchors.centerIn: parent; width: btn.size * .52; height: width; source: btn.icon; tint: btn.on && Qt.colorEqual(btn.tint, card.accent) ? card.ink : "white" }
        T { id: name; anchors.centerIn: parent; text: btn.label; font.pixelSize: 12; font.weight: Font.DemiBold; color: btn.on ? card.ink : "white" }
        HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
        TapHandler { id: tap; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: btn.hit() }
        Accessible.role: Accessible.Button; Accessible.name: label || icon
    }
    component Round: Item { // a picture with its corners taken off
        id: round
        property url source
        property real corner: width / 2
        readonly property bool ready: pic.status === Image.Ready
        Image { id: pic; anchors.fill: parent; source: round.source; asynchronous: true; visible: false; fillMode: Image.PreserveAspectCrop; sourceSize.width: 240 }
        Rectangle { id: shape; anchors.fill: parent; radius: round.corner; visible: false; layer.enabled: true }
        MultiEffect { anchors.fill: parent; source: pic; visible: round.ready; maskEnabled: true; maskThresholdMin: .5; maskSpreadAtMin: 1; maskSource: shape }
    }

    Rectangle { anchors.fill: parent; radius: 22; color: "#0c0c0e" }
    Vector.Shape { anchors.fill: parent; opacity: .42
        Vector.ShapePath { strokeColor: "transparent"
            fillGradient: Vector.RadialGradient { centerX: card.width; centerY: card.height; centerRadius: Math.max(1, card.width * .8); focalX: centerX; focalY: centerY
                GradientStop { position: 0; color: card.glow } GradientStop { position: .45; color: Qt.alpha(card.glow, .3) } GradientStop { position: 1; color: Qt.alpha(card.glow, 0) } }
            PathRectangle { width: card.width; height: card.height; radius: 22 } } }
    Rectangle { anchors.fill: parent; radius: 22; color: "transparent"; border.width: 1; border.color: "#1fffffff" }
    MouseArea { anchors.fill: parent; enabled: card.movable; onPressed: card.grabbed(); onPositionChanged: card.dragged(); onReleased: card.dropped(); onCanceled: card.dropped() }
    property bool movable: false

    Loader { anchors.fill: parent; anchors.margins: 16; active: !!card.now && !!card.held.v && (!card.words || card.kind === "todo"); sourceComponent: ({ music: music, call: call, focus: focus, todo: todo, messages: inbox, mail: inbox, calendar: agenda })[card.kind] || null }
    Column { visible: !!card.words; anchors.centerIn: parent; width: parent.width - 48; spacing: 10
        Glyph { anchors.horizontalCenter: parent.horizontalCenter; width: 26; height: 26; tint: card.faint; source: ({ music: "view-media-track", call: "call-start", focus: "chronometer", todo: "view-task", messages: "dialog-messages", mail: "mail-message", calendar: "view-calendar" })[card.kind] || "" }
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
                    RowLayout { Layout.topMargin: 4; spacing: 6
                        Btn { size: 30; plain: true; icon: "media-skip-backward-symbolic"; onHit: card.act("previous", "") }
                        Btn { size: 30; icon: card.held.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") }
                        Btn { size: 30; plain: true; icon: "media-skip-forward-symbolic"; onHit: card.act("next", "") } } } }
            Item { Layout.fillHeight: true }
            RowLayout { visible: card.held.length > 0; spacing: 10
                T { text: card.minutes(song.at); font.pixelSize: 11; color: card.faint }
                Item { Layout.fillWidth: true; implicitHeight: 14
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 4; radius: 2; color: card.raised
                        Rectangle { width: parent.width * Math.min(1, song.at / (card.held.length || 1)); height: 4; radius: 2; color: "white" } }
                    TapHandler { onTapped: p => card.act("seek", String(Math.round(p.position.x / parent.width * card.held.length))) }
                    HoverHandler { cursorShape: Qt.PointingHandCursor } }
                T { text: card.minutes(card.held.length); font.pixelSize: 11; color: card.faint } } } }

    Component { id: call
        ColumnLayout { spacing: 8
            T { Layout.fillWidth: true; text: card.held.channel || "In a call"; font.pixelSize: 15; font.weight: Font.DemiBold }
            Row { spacing: 8
                readonly property int room: Math.max(1, Math.floor((card.width - 32) / 48))
                Repeater { model: card.held.people.slice(0, card.held.people.length > parent.room ? parent.room - 1 : parent.room)
                    Rectangle { id: who; required property var modelData; width: 40; height: 40; radius: 20; color: card.raised; opacity: modelData.mute || modelData.deaf ? .55 : 1
                        T { anchors.centerIn: parent; text: who.modelData.name.charAt(0).toUpperCase(); font.pixelSize: 15; font.weight: Font.DemiBold }
                        Round { anchors.fill: parent; source: who.modelData.avatar }
                        Rectangle { visible: who.modelData.speaking; anchors.fill: parent; anchors.margins: -2; radius: width / 2; color: "transparent"; border.width: 2; border.color: "#30d158" }
                        Accessible.role: Accessible.StaticText; Accessible.name: modelData.name } }
                Rectangle { visible: card.held.people.length > parent.room; width: 40; height: 40; radius: 20; color: card.raised; T { anchors.centerIn: parent; text: "+" + (card.held.people.length - parent.parent.room + 1); font.pixelSize: 12 } } }
            Item { Layout.fillHeight: true }
            RowLayout { spacing: 8
                Btn { implicitWidth: 52; on: card.held.mute; tint: "#ff453a"; icon: card.held.mute ? "microphone-sensitivity-muted-symbolic" : "audio-input-microphone-symbolic"; onHit: card.act("mute", "") }
                Btn { implicitWidth: 52; on: card.held.deaf; tint: "#ff453a"; icon: card.held.deaf ? "audio-volume-muted-symbolic" : "audio-headphones-symbolic"; onHit: card.act("deafen", "") }
                Item { Layout.fillWidth: true }
                Btn { implicitWidth: 52; on: true; tint: "#ff453a"; icon: "call-stop-symbolic"; onHit: card.act("leave", "") } } } }

    Component { id: focus
        ColumnLayout { spacing: 10
            readonly property real remaining: card.held.running ? (card.held.until - card.clock) / 1000 : card.held.left
            Item { Layout.fillHeight: true }
            DotClock { Layout.alignment: Qt.AlignHCenter; time: card.minutes(parent.remaining); dot: 5 }
            Rectangle { Layout.fillWidth: true; implicitHeight: 4; radius: 2; color: card.raised; Rectangle { width: parent.width * Math.max(0, Math.min(1, 1 - parent.parent.remaining / card.held.length)); height: 4; radius: 2; color: card.accent } }
            Item { Layout.fillHeight: true }
            RowLayout { spacing: 8
                Repeater { model: card.held.started ? [] : [15, 25, 50]; Btn { required property int modelData; size: 28; label: modelData + " min"; on: card.held.length === modelData * 60; onHit: card.act("pick", String(modelData)) } }
                Item { Layout.fillWidth: true }
                Btn { visible: card.held.started; size: 28; label: "Reset"; onHit: card.act("reset", "") }
                Btn { size: 28; implicitWidth: 44; icon: card.held.running ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"; onHit: card.act("toggle", "") } } } }

    component Head: RowLayout { property string title; property int count: 0; default property alias more: extra.data
        spacing: 8
        T { text: parent.title; font.pixelSize: 15; font.weight: Font.DemiBold }
        T { visible: parent.count > 0; text: parent.count; color: card.faint }
        Item { Layout.fillWidth: true }
        Row { id: extra; spacing: 6 } }

    Component { id: todo
        ColumnLayout { spacing: 8
            Head { title: "To-do"; count: card.held.items.length - card.held.done; Btn { visible: card.held.done > 0; size: 24; label: "Clear done"; onHit: card.act("clear", "") } }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 2; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                delegate: Item { id: task; required property var modelData; width: ListView.view.width; height: Math.max(32, what.implicitHeight + 12)
                    Rectangle { id: tick; y: 7; width: 18; height: 18; radius: 9; color: task.modelData.done ? card.accent : "transparent"; border.width: task.modelData.done ? 0 : 1.5; border.color: card.faint
                        Glyph { visible: task.modelData.done; anchors.centerIn: parent; width: 13; height: 13; source: "dialog-ok"; tint: card.ink } }
                    T { id: what; x: 28; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 58; wrapMode: Text.Wrap; maximumLineCount: 3; text: task.modelData.text; font.strikeout: task.modelData.done; color: task.modelData.done ? card.faint : "white" }
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: card.act("toggle", task.modelData.id) }
                    Btn { visible: over.hovered; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; size: 24; plain: true; icon: "window-close-symbolic"; onHit: card.act("remove", task.modelData.id) } } }
            Rectangle { Layout.fillWidth: true; implicitHeight: 32; radius: 16; color: card.raised
                TextInput { id: field; anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; verticalAlignment: TextInput.AlignVCenter; clip: true; color: "white"; selectionColor: card.accent; selectByMouse: true; maximumLength: 300; font.family: card.font || Qt.application.font.family; font.pixelSize: 13
                    onAccepted: if (text.trim()) { card.act("add", text); clear() }
                    Keys.onEscapePressed: { clear(); focus = false }
                    HoverHandler { cursorShape: Qt.IBeamCursor }
                    Accessible.name: "Add a to-do"
                    T { visible: !field.text; anchors.fill: parent; verticalAlignment: Text.AlignVCenter; text: "Add a to-do"; color: card.faint } } } } }

    Component { id: agenda
        ColumnLayout { spacing: 8
            Head { title: "Calendar"; Btn { size: 24; plain: true; icon: "view-refresh"; onHit: card.act("check", "") } }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 4; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                delegate: Column { id: event; required property var modelData; width: ListView.view.width; spacing: 4
                    T { visible: !!event.modelData.day; text: event.modelData.day; font.pixelSize: 11; font.weight: Font.DemiBold; color: card.faint; topPadding: 4 }
                    Item { width: parent.width; height: 36
                        Rectangle { y: 2; width: 4; height: 32; radius: 2; color: event.modelData.colour }
                        T { x: 14; y: 1; width: parent.width - 14; text: event.modelData.title; font.weight: Font.DemiBold }
                        T { x: 14; y: 19; width: parent.width - 14; text: event.modelData.when + (event.modelData.place ? " · " + event.modelData.place : ""); font.pixelSize: 11; color: event.modelData.now ? "white" : card.faint } } } } } }

    Component { id: inbox
        ColumnLayout { spacing: 8
            readonly property bool mail: card.kind === "mail"
            Head { title: parent.mail ? "Mail" : "Messages"; count: parent.mail ? card.held.unread : card.held.items.filter(i => i.new).length
                Btn { visible: card.kind === "messages"; size: 24; label: "Clear"; onHit: card.act("clear", "") }
                Btn { visible: card.kind === "mail"; size: 24; plain: true; icon: "view-refresh"; onHit: card.act("check", "") } }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 2; boundsBehavior: Flickable.StopAtBounds; model: card.held.items
                delegate: Rectangle { id: note; required property var modelData; width: ListView.view.width; height: 50; radius: 12; color: up.hovered ? card.raised : "transparent"
                    Rectangle { visible: card.kind === "mail" || !!note.modelData.new; x: 2; y: 15; width: 6; height: 6; radius: 3; color: card.accent }
                    T { id: from; x: 16; y: 7; width: parent.width - 24 - when.implicitWidth - x; text: note.modelData.title; font.weight: Font.DemiBold }
                    T { id: when; anchors.right: parent.right; anchors.rightMargin: 8; y: 9; text: note.modelData.time; font.pixelSize: 11; color: card.faint }
                    T { x: 16; y: 26; width: parent.width - 24; text: note.modelData.text.replace(/\s+/g, " "); font.pixelSize: 12; color: card.faint }
                    HoverHandler { id: up; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: card.act("open", card.kind === "mail" ? note.modelData.id : note.modelData.entry) }
                    Accessible.role: Accessible.Button; Accessible.name: modelData.title } } } }
}
