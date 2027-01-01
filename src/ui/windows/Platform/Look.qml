pragma Singleton
import QtQuick

QtObject {
    readonly property SystemPalette palette: SystemPalette {}
    readonly property color accent: "#0a84ff"
    readonly property color system: palette.accent // offered in Settings as the one chosen in Windows
    readonly property string font: ["Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI"].find(f => Qt.fontFamilies().includes(f)) || Application.font.family
    readonly property bool titled: true // the closed notch names the song
    readonly property string panels: "the taskbar" // what the notch can cover
}
