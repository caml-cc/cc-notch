pragma Singleton
import QtQuick
import org.kde.kirigami as Kirigami

QtObject {
    readonly property color accent: "#0a84ff"
    readonly property color system: Kirigami.Theme.highlightColor // offered in Settings as Plasma's own colour
    readonly property string font: ["SF Pro Text", "SF Pro", "Inter", "Inter Variable"].find(f => Qt.fontFamilies().includes(f)) || Kirigami.Theme.defaultFont.family
    readonly property bool titled: true // the closed notch names the song
    readonly property bool panels: true // the desktop has panels the notch can cover
}
