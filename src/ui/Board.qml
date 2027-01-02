import QtQuick
import QtQuick.Layouts
import Platform

// A mood board: pictures anywhere on a big dark page. Paste one copied from a browser (Pinterest included), or drop files or picture links on it.
// Drag a picture to move it, its corner to size it. Rooms (rooms.py) keeps them.
Window {
    id: room
    width: 1100; height: 720; minimumWidth: 640; minimumHeight: 420; visible: true; title: "Mood board"; color: "#111114"
    Component.onCompleted: requestActivate()
    Shortcut { sequences: [StandardKey.Paste]; onActivated: Rooms.pasteToBoard() }

    Flickable { id: page; anchors.fill: parent; contentWidth: Math.max(width, 4200); contentHeight: Math.max(height, 3000); clip: true; boundsBehavior: Flickable.StopAtBounds
        Repeater { model: Rooms.board
            Item { id: pic; required property var modelData
                x: modelData.x; y: modelData.y; width: modelData.w; height: img.status === Image.Ready ? width * img.implicitHeight / Math.max(1, img.implicitWidth) : width
                Rectangle { anchors.fill: parent; anchors.margins: -1; radius: 11; color: "transparent"; border.color: ph.hovered ? Look.accent : "transparent"; border.width: 2 }
                Image { id: img; anchors.fill: parent; source: pic.modelData.url; asynchronous: true; smooth: true; mipmap: true; fillMode: Image.PreserveAspectFit; sourceSize.width: 900 }
                HoverHandler { id: ph; cursorShape: Qt.OpenHandCursor }
                DragHandler { id: move; target: pic; onActiveChanged: if (!active) Rooms.placeOnBoard(pic.modelData.id, pic.x, pic.y, pic.width) }
                Rectangle { visible: ph.hovered; anchors { right: parent.right; top: parent.top; margins: 8 } width: 24; height: 24; radius: 12; color: "#d0000000"
                    Text { anchors.centerIn: parent; text: "×"; color: "white"; font.pixelSize: 17 }
                    TapHandler { onTapped: Rooms.takeOffBoard(pic.modelData.id) } HoverHandler { cursorShape: Qt.PointingHandCursor } }
                Rectangle { visible: ph.hovered || size.active; anchors { right: parent.right; bottom: parent.bottom } width: 18; height: 18; radius: 4; color: Look.accent
                    HoverHandler { cursorShape: Qt.SizeFDiagCursor }
                    DragHandler { id: size; target: null; property real from
                        onActiveChanged: if (active) from = pic.width; else Rooms.placeOnBoard(pic.modelData.id, pic.x, pic.y, pic.width)
                        onTranslationChanged: if (active) pic.width = Math.max(60, from + translation.x) } }
            } }
        Column { visible: !Rooms.board.length; x: (page.width - width) / 2; y: (page.height - height) / 2; spacing: 10
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Your mood board"; color: "white"; font.family: Look.font; font.pixelSize: 22; font.weight: Font.DemiBold }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Copy a picture in your browser and press Paste, or drop pictures here"; color: "#8a8a92"; font.family: Look.font; font.pixelSize: 14 } }
    }
    DropArea { anchors.fill: parent; keys: ["text/uri-list", "text/plain"]
        onDropped: d => { Rooms.dropOnBoard(d.hasUrls ? d.urls.map(String) : [d.text]); d.accept() } }

    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 14; height: 48; width: bar.implicitWidth + 20; radius: 24; color: "#e6101012"; border.color: "#2a2a30"
        RowLayout { id: bar; anchors.centerIn: parent; spacing: 6
            Chip { text: "Paste"; lit: true; onHit: Rooms.pasteToBoard() }
            Text { visible: !!Rooms.note; text: Rooms.note; color: "#c9c9d0"; font.family: Look.font; font.pixelSize: 12; Layout.leftMargin: 6; Layout.rightMargin: 6 }
            Text { visible: !Rooms.note; text: Rooms.board.length + (Rooms.board.length === 1 ? " picture" : " pictures"); color: "#8a8a92"; font.family: Look.font; font.pixelSize: 12; Layout.leftMargin: 6; Layout.rightMargin: 8 } } }
}
