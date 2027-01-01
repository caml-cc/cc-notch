pragma Singleton
import QtQuick

QtObject {
    readonly property SystemPalette system: SystemPalette {}
    readonly property color accent: system.accent
    readonly property color accentInk: (accent.r * .299 + accent.g * .587 + accent.b * .114) > .55 ? "#171512" : "white"
    readonly property string font: Application.font.family
}
