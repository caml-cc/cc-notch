import QtQuick
import QtQuick.Layouts
import Platform

// A week of plans, a column for each day. Type in a day's box and press Enter; a time at the start ("18:00 gym") puts it in order.
// Drag a plan to another day; drop a picture on a plan to give it one. Rooms (rooms.py) keeps them.
Window {
    id: room
    width: 1180; height: 640; minimumWidth: 800; minimumHeight: 400; visible: true; title: "Week"; color: "#111114"
    property int shift: 0   // weeks from this one
    readonly property date monday: { const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() - (d.getDay() + 6) % 7 + 7 * shift); return d }
    function day(i) { const d = new Date(monday); d.setDate(d.getDate() + i); return d }
    function key(d) { return Qt.formatDate(d, "yyyy-MM-dd") }
    Component.onCompleted: requestActivate()

    RowLayout { id: top; x: 24; y: 18; width: parent.width - 48; spacing: 8
        Text { text: Qt.formatDate(room.monday, "d MMMM") + " – " + Qt.formatDate(room.day(6), "d MMMM yyyy"); color: "white"; font.family: Look.font; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.fillWidth: true }
        Chip { text: "‹"; onHit: room.shift-- }
        Chip { text: "This week"; lit: room.shift === 0; onHit: room.shift = 0 }
        Chip { text: "›"; onHit: room.shift++ } }

    RowLayout { anchors { left: parent.left; right: parent.right; top: top.bottom; bottom: parent.bottom; margins: 16; topMargin: 14 } spacing: 10
        Repeater { model: 7
            Rectangle { id: col; required property int index; readonly property date when: room.day(index); readonly property string dayKey: room.key(when); readonly property bool today: dayKey === room.key(new Date())
                Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; radius: 16; color: drop.containsDrag ? "#22222a" : "#18181c"; border.color: today ? Look.accent : "#24242a"; border.width: today ? 2 : 1
                DropArea { id: drop; anchors.fill: parent; keys: ["plan"]; onDropped: d => Rooms.movePlan(d.source.plan, col.dayKey) }
                ColumnLayout { anchors.fill: parent; anchors.margins: 10; spacing: 8
                    Text { text: Qt.formatDate(col.when, "dddd"); color: col.today ? Look.accent : "white"; font.family: Look.font; font.pixelSize: 14; font.weight: Font.DemiBold }
                    Text { text: Qt.formatDate(col.when, "d MMM"); color: "#7a7a82"; font.family: Look.font; font.pixelSize: 12; Layout.topMargin: -6 }
                    Flickable { Layout.fillWidth: true; Layout.fillHeight: true; contentHeight: plans.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                        ColumnLayout { id: plans; width: parent.width; spacing: 6
                            Repeater { model: Rooms.week.filter(p => p.day === col.dayKey)
                                Rectangle { id: card; required property var modelData; property string plan: modelData.id
                                    Layout.fillWidth: true; implicitHeight: inner.implicitHeight + 16; radius: 11; color: ch.hovered || shot.containsDrag ? "#2a2a32" : "#222228"
                                    Drag.active: move.active; Drag.keys: ["plan"]; Drag.source: card; Drag.hotSpot.x: width / 2; Drag.hotSpot.y: 10
                                    DragHandler { id: move; onActiveChanged: if (!active) { card.Drag.drop(); card.x = 0; card.y = 0 } }
                                    DropArea { id: shot; anchors.fill: parent; keys: ["text/uri-list"]; onDropped: d => { Rooms.pictureForPlan(card.plan, d.urls.map(String)); d.accept() } }
                                    HoverHandler { id: ch; cursorShape: move.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor }
                                    ColumnLayout { id: inner; x: 8; y: 8; width: parent.width - 16; spacing: 6
                                        Image { visible: !!card.modelData.url; Layout.fillWidth: true; Layout.preferredHeight: visible ? width * .6 : 0; source: card.modelData.url; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 400; clip: true }
                                        RowLayout { Layout.fillWidth: true; spacing: 6
                                            Text { visible: !!card.modelData.time; text: card.modelData.time; color: Look.accent; font.family: Look.font; font.pixelSize: 12; font.weight: Font.DemiBold }
                                            Text { Layout.fillWidth: true; text: card.modelData.text; wrapMode: Text.Wrap; color: "white"; font.family: Look.font; font.pixelSize: 13 }
                                            Text { visible: ch.hovered; text: "×"; color: "#9a9aa2"; font.pixelSize: 16
                                                TapHandler { onTapped: Rooms.dropPlan(card.plan) } HoverHandler { cursorShape: Qt.PointingHandCursor } } } } } } } }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 32; radius: 9; color: "#101013"; border.color: field.activeFocus ? Look.accent : "#2a2a30"
                        TextInput { id: field; anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; verticalAlignment: TextInput.AlignVCenter; clip: true; color: "white"; font.family: Look.font; font.pixelSize: 13; selectByMouse: true; maximumLength: 200
                            onAccepted: { Rooms.plan(col.dayKey, text); text = "" }
                            Text { visible: !field.text && !field.activeFocus; anchors.verticalCenter: parent.verticalCenter; text: "Add a plan"; color: "#5d5d66"; font: field.font } } }
                } } } }
}
