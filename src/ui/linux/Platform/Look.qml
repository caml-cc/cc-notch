pragma Singleton
import QtQuick
import org.kde.kirigami as Kirigami

QtObject {
    readonly property color accent: Kirigami.Theme.highlightColor
    readonly property color accentInk: (accent.r * .299 + accent.g * .587 + accent.b * .114) > .55 ? "#171512" : "white"
    readonly property string font: Kirigami.Theme.defaultFont.family
}
