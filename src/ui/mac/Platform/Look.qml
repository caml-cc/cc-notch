pragma Singleton
import QtQuick

QtObject {
    readonly property SystemPalette palette: SystemPalette {}
    readonly property color accent: palette.accent
    readonly property color system: accent
    readonly property string font: Application.font.family
    readonly property bool titled: false // the closed notch names the song
}
