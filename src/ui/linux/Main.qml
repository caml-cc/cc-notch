import QtQuick
import org.kde.layershell as LayerShell
import ".."

Window {
    width: 680; height: 460; visible: true; color: "transparent"
    LayerShell.Window.scope: "lintel"
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop
    LayerShell.Window.layer: Config.over_fullscreen ? LayerShell.Window.LayerOverlay : LayerShell.Window.LayerTop
    LayerShell.Window.exclusionZone: 0
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    function reshape() { view.reshape() }
    Notch { id: view; objectName: "view"; anchors.fill: parent }
}
