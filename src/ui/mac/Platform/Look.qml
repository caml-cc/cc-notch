pragma Singleton
import QtQuick

QtObject {
    readonly property SystemPalette palette: SystemPalette {}
    readonly property color accent: palette.accent
    readonly property color system: accent
    readonly property string font: Application.font.family
}
