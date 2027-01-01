import QtQuick
import ".."

// Shape (plat_mac.py) puts this along the top or bottom of the screen, above the menu bar. At the top centre it wraps the camera housing.
Window {
    // Just big enough, because every frame redraws all of it. Shape moves it along the edge.
    width: 680; height: 460 + Shape.cutHeight; color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
    function reshape() { view.reshape() }
    Notch {
        id: view; objectName: "view"; anchors.fill: parent
        cutWidth: Shape.cutWidth; cutHeight: Shape.cutHeight
        pointer: Shape.hovered // macOS sends no hover events to apps that aren't in front
    }
}
