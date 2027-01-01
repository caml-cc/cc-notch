import QtQuick
import org.kde.kirigami as Kirigami

// Icon by freedesktop name, from the user's icon theme. `plain` keeps its own colours.
Item {
    id: glyph
    property string source
    property color tint
    property bool plain: false
    Loader { anchors.fill: parent; sourceComponent: glyph.plain ? full : mask }
    Component { id: mask; Kirigami.Icon { source: glyph.source; isMask: true; color: glyph.tint } }
    Component { id: full; Kirigami.Icon { source: glyph.source } }
}
