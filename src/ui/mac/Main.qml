import QtQuick
import ".."

// Shape (plat_mac.py) puts this over the camera housing, above the menu bar.
Window {
    width: 680; height: 460 + Shape.cutHeight; visible: true; color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
    function reshape() { view.reshape() }
    Notch {
        id: view; objectName: "view"; anchors.fill: parent
        cutWidth: Shape.cutWidth; cutHeight: Shape.cutHeight
        pointer: Shape.hovered // macOS sends no hover events to apps that aren't in front
    }
}
