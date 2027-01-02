import QtQuick
import Platform

// A button in the windows the Tools tab opens (Draw, Board, Week, Find).
Rectangle {
    id: chip; property alias text: label.text; property bool lit: false; property bool dim: false; property bool warn: false; signal hit()
    implicitWidth: label.implicitWidth + 22; implicitHeight: 30; radius: 15; opacity: dim ? .45 : 1
    color: warn ? "#e5484d" : lit ? "white" : ch.hovered ? "#2c2c33" : "#1f1f24"
    Text { id: label; anchors.centerIn: parent; color: chip.lit && !chip.warn ? "black" : "white"; font.family: Look.font; font.pixelSize: 13; font.weight: Font.DemiBold }
    HoverHandler { id: ch; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: chip.hit() }
}
