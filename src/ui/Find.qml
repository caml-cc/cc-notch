import QtQuick
import QtQuick.Layouts
import Platform

// Finding a file by its name in the home folder. Type; Enter or a click opens the first one, the folder button shows where it is.
Window {
    id: room
    width: 640; height: 460; minimumWidth: 420; minimumHeight: 240; visible: true; title: "Find a file"; color: "#111114"
    Component.onCompleted: { requestActivate(); field.forceActiveFocus() }
    Timer { id: wait; interval: 250; onTriggered: Rooms.find(field.text) }
    ColumnLayout { anchors.fill: parent; anchors.margins: 16; spacing: 10
        Rectangle { Layout.fillWidth: true; implicitHeight: 46; radius: 23; color: "#1c1c21"; border.color: field.activeFocus ? Look.accent : "#2a2a30"
            TextInput { id: field; anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 20; verticalAlignment: TextInput.AlignVCenter; clip: true; color: "white"; font.family: Look.font; font.pixelSize: 16; selectByMouse: true; maximumLength: 120
                onTextChanged: wait.restart(); onAccepted: if (Rooms.found.length) Rooms.openFound(Rooms.found[0].path)
                Keys.onEscapePressed: room.close()
                Text { visible: !field.text; anchors.verticalCenter: parent.verticalCenter; text: "A file's name, or part of it"; color: "#5d5d66"; font: field.font } } }
        ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 4; model: Rooms.found; boundsBehavior: Flickable.StopAtBounds
            delegate: Rectangle { id: row; required property var modelData; required property int index; width: ListView.view.width; height: 46; radius: 12; color: rh.hovered ? "#24242a" : index === 0 && field.text ? "#1c1c21" : "transparent"
                HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: Rooms.openFound(row.modelData.path) }
                Column { x: 14; width: parent.width - 80; anchors.verticalCenter: parent.verticalCenter
                    Text { width: parent.width; elide: Text.ElideMiddle; text: row.modelData.name + (row.modelData.folder ? "/" : ""); color: "white"; font.family: Look.font; font.pixelSize: 14 }
                    Text { width: parent.width; elide: Text.ElideMiddle; text: row.modelData.where ? "~/" + row.modelData.where : "~"; color: "#7a7a82"; font.family: Look.font; font.pixelSize: 11 } }
                Chip { visible: rh.hovered; anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; text: "Folder"; onHit: Rooms.showFound(row.modelData.path) } }
            Text { visible: !!field.text && !Rooms.found.length && !wait.running; anchors.centerIn: parent; text: "Nothing by that name"; color: "#7a7a82"; font.family: Look.font; font.pixelSize: 13 } } }
}
