import QtQuick
import org.kde.layershell as LayerShell
import ".."

Window {
    // As wide as the screen, so the notch can sit anywhere along it. Shape lets clicks through everywhere else.
    width: Screen.width; height: 460; color: "transparent"
    LayerShell.Window.scope: "dock" // what KWin calls a panel: anything else disappears with Super+D
    LayerShell.Window.anchors: (Config.values.edge === "bottom" ? LayerShell.Window.AnchorBottom : LayerShell.Window.AnchorTop) | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.layer: Config.values.over_fullscreen || Config.values.call_over_fullscreen && Discord.inCall || Config.values.over_panels && Shape.clear ? LayerShell.Window.LayerOverlay : LayerShell.Window.LayerTop
    LayerShell.Window.exclusionZone: Config.values.over_panels ? -1 : 0 // -1 is the very edge of the screen, whatever a panel has reserved
    LayerShell.Window.keyboardInteractivity: view.typing ? LayerShell.Window.KeyboardInteractivityOnDemand : LayerShell.Window.KeyboardInteractivityNone
    function reshape() { view.reshape() }
    Notch { id: view; objectName: "view"; anchors.fill: parent }
}
