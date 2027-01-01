import QtQuick
import ".."

// Shape (plat_win.py) puts this along the top or bottom of the screen, above the taskbar.
Window {
    // Just big enough, because every frame redraws all of it. Shape moves it along the edge.
    width: 680; height: 460; color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
    function reshape() { view.reshape() }
    Notch {
        id: view; objectName: "view"; anchors.fill: parent
        pointer: Shape.hovered // clicks pass through the window until the pointer is over the notch, so it can't tell by itself
    }
}
