import QtQuick
import QtQuick.Shapes

// Every icon, drawn here on a 24x24 grid so both systems look the same. The names are the freedesktop ones.
// Each entry is [stroked path, filled path].
Item {
    id: glyph
    property string source
    property color tint: "white"
    readonly property var art: ({
        "view-media-track": ["M9 17.5V5.5L19 3.5V15.5", "M9 17.5a2.8 2.8 0 1 1-5.6 0a2.8 2.8 0 1 1 5.6 0ZM19 15.5a2.8 2.8 0 1 1-5.6 0a2.8 2.8 0 1 1 5.6 0Z"],
        "dialog-messages": ["M5 5H19Q21 5 21 7V15Q21 17 19 17H11L6 21V17H5Q3 17 3 15V7Q3 5 5 5Z", ""],
        "mail-message": ["M5 5H19Q21 5 21 7V17Q21 19 19 19H5Q3 19 3 17V7Q3 5 5 5ZM3.5 7L12 13.5L20.5 7", ""],
        "edit-paste": ["M8 5H6Q4 5 4 7V19Q4 21 6 21H18Q20 21 20 19V7Q20 5 18 5H16M9 3H15V7H9ZM8 12H16M8 16H13", ""],
        "view-calendar": ["M6 5H18Q20.5 5 20.5 7.5V17.5Q20.5 20 18 20H6Q3.5 20 3.5 17.5V7.5Q3.5 5 6 5ZM3.5 10H20.5M8 3V6.5M16 3V6.5", "M9 14.5a1.4 1.4 0 1 1-2.8 0a1.4 1.4 0 1 1 2.8 0ZM13.4 14.5a1.4 1.4 0 1 1-2.8 0a1.4 1.4 0 1 1 2.8 0Z"],
        "insert-link": ["M10 14a4 4 0 0 0 6 .4L19.2 11.2a4 4 0 0 0 -5.7 -5.7L12 7M14 10a4 4 0 0 0 -6 -.4L4.8 12.8a4 4 0 0 0 5.7 5.7L12 17", ""],
        "folder": ["M3 7Q3 5 5 5H9L11.5 8H19Q21 8 21 10V17Q21 19 19 19H5Q3 19 3 17Z", ""],
        "configure": ["M10.3 5.2L10.5 2.3L13.5 2.3L13.7 5.2L15.6 6.0L17.8 4.1L19.9 6.2L18.0 8.4L18.8 10.3L21.7 10.5L21.7 13.5L18.8 13.7L18.0 15.6L19.9 17.8L17.8 19.9L15.6 18.0L13.7 18.8L13.5 21.7L10.5 21.7L10.3 18.8L8.4 18.0L6.2 19.9L4.1 17.8L6.0 15.6L5.2 13.7L2.3 13.5L2.3 10.5L5.2 10.3L6.0 8.4L4.1 6.2L6.2 4.1L8.4 6.0ZM15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0Z", ""],
        "adjustlevels": ["M3 8H11M17 8H21M3 16H7M13 16H21", "M17 8a3 3 0 1 1-6 0a3 3 0 1 1 6 0ZM13 16a3 3 0 1 1-6 0a3 3 0 1 1 6 0Z"],
        "media-playback-start-symbolic": ["", "M7 4.5L19.5 12L7 19.5Z"],
        "media-playback-pause-symbolic": ["", "M6 5H10V19H6ZM14 5H18V19H14Z"],
        "media-skip-backward-symbolic": ["", "M21.5 6V18L12 12ZM12 6V18L2.5 12Z"],
        "media-skip-forward-symbolic": ["", "M2.5 6V18L12 12ZM12 6V18L21.5 12Z"],
        "audio-volume-high-symbolic": ["M15 9Q17 12 15 15M18 6Q22 12 18 18", "M3 9H7L12 5V19L7 15H3Z"],
        "audio-volume-muted-symbolic": ["M15.5 9.5L20.5 14.5M20.5 9.5L15.5 14.5", "M3 9H7L12 5V19L7 15H3Z"],
        "audio-input-microphone-symbolic": ["M5.5 11Q5.5 17 12 17Q18.5 17 18.5 11M12 17V21M8.5 21H15.5", "M9 6Q9 3 12 3Q15 3 15 6V11Q15 14 12 14Q9 14 9 11Z"],
        "microphone-sensitivity-muted-symbolic": ["M5.5 11Q5.5 17 12 17Q18.5 17 18.5 11M12 17V21M8.5 21H15.5M4 3L20 21", "M9 6Q9 3 12 3Q15 3 15 6V11Q15 14 12 14Q9 14 9 11Z"],
        "audio-headphones-symbolic": ["M4 15V12Q4 4 12 4Q20 4 20 12V15", "M3 14H8V21H5Q3 21 3 19ZM21 14H16V21H19Q21 21 21 19Z"],
        "chronometer": ["M19.5 13.5a7.5 7.5 0 1 1-15 0a7.5 7.5 0 1 1 15 0ZM12 9.5V13.5M9.5 2.8H14.5M18.5 5.5L20 7", ""],
        "view-task": ["M3.5 6L5 7.5L8 4.5M3.5 12.5L5 14L8 11M3.5 19L5 20.5L8 17.5M11.5 6H20.5M11.5 12.5H20.5M11.5 19H20.5", ""],
        "list-add": ["M12 5V19M5 12H19", ""],
        "dialog-ok": ["M5.5 12.5L10 17L18.5 7.5", ""],
        "view-refresh": ["M5 12a7 7 0 1 0 2.5-5.4M7 2.8V7H11.2", ""],
        "call-start": ["M6.5 3.5L9.5 4L10.5 8.5L8.3 10.3Q10 14 13.7 15.7L15.5 13.5L20 14.5L20.5 17.5Q20 20.5 17 20.5Q11 20 7.5 16.5Q4 13 3.5 7Q3.5 4 6.5 3.5Z", ""],
        "call-stop-symbolic": ["", "M2.5 14.5Q2 9 12 8.5Q22 9 21.5 14.5L21 16.5L16 15.2V12.4Q12 11.4 8 12.4V15.2L3 16.5Z"],
        "network-wireless-symbolic": ["M3 9.5Q12 1.5 21 9.5M6.5 13.5Q12 8.5 17.5 13.5", "M14 18a2 2 0 1 1-4 0a2 2 0 1 1 4 0Z"],
        "network-wireless-disconnected-symbolic": ["M3 9.5Q12 1.5 21 9.5M6.5 13.5Q12 8.5 17.5 13.5M4 3L20 21", "M14 18a2 2 0 1 1-4 0a2 2 0 1 1 4 0Z"],
        "brightness-high-symbolic": ["M12 2V4M12 20V22M2 12H4M20 12H22M5 5L6.4 6.4M17.6 17.6L19 19M19 5L17.6 6.4M6.4 17.6L5 19", "M16.5 12a4.5 4.5 0 1 1-9 0a4.5 4.5 0 1 1 9 0Z"],
        "window-close-symbolic": ["M6 6L18 18M18 6L6 18", ""],
        "image-x-generic": ["M4 4H20V20H4ZM4 17L9 11L13 16L16 13L20 17", "M17.5 8.5a1.7 1.7 0 1 1-3.4 0a1.7 1.7 0 1 1 3.4 0Z"],
        "video-x-generic": ["M3 6H15V18H3ZM15 10.5L21 7V17L15 13.5", ""],
        "package-x-generic": ["M4 8L12 4L20 8V17L12 21L4 17ZM4 8L12 12L20 8M12 12V21", ""],
        "text-x-generic": ["M6 3H14L19 8V21H6ZM14 3V8H19M9 12.5H16M9 16.5H14", ""],
        "list-remove": ["M5 12H19", ""],
        "applications-utilities": ["M15.5 3.5a5 5 0 0 0-4.6 6.9L3.8 17.5a1.9 1.9 0 0 0 2.7 2.7L13.6 13.1A5 5 0 0 0 20.5 8.5L17.6 10L14 6.4Z", ""],
        "weather-clear": ["M16 12a4 4 0 1 1-8 0a4 4 0 1 1 8 0ZM12 2.5V4.5M12 19.5V21.5M2.5 12H4.5M19.5 12H21.5M5.3 5.3L6.7 6.7M17.3 17.3L18.7 18.7M5.3 18.7L6.7 17.3M17.3 6.7L18.7 5.3", ""],
        "weather-clear-night": ["M19.5 14.5A8 8 0 1 1 9.5 4.5A6.2 6.2 0 0 0 19.5 14.5Z", ""],
        "weather-few-clouds": ["M10.8 8A3.2 3.2 0 0 0 5 9.6M8 2.5V3.7M2.5 9H3.7M4.1 5.1L4.9 5.9M11.9 5.1L11.1 5.9M8.5 20H17.5a3.3 3.3 0 0 0 .3-6.6A5 5 0 0 0 8.7 12.6A3.7 3.7 0 0 0 8.5 20Z", ""],
        "weather-overcast": ["M6.5 19H17.5a4 4 0 0 0 .4-8A6 6 0 0 0 6.4 9.6A4.7 4.7 0 0 0 6.5 19Z", ""],
        "weather-fog": ["M5 7H19M3 11H21M5 15H19M8 19H16", ""],
        "weather-showers": ["M7 14H17.5a3.5 3.5 0 0 0 .3-7A5.5 5.5 0 0 0 7.2 6.2A4 4 0 0 0 7 14ZM8.5 17L7.5 20M12.5 17L11.5 20M16.5 17L15.5 20", ""],
        "weather-snow": ["M7 14H17.5a3.5 3.5 0 0 0 .3-7A5.5 5.5 0 0 0 7.2 6.2A4 4 0 0 0 7 14Z", "M9 18.5a1 1 0 1 1-2 0a1 1 0 1 1 2 0ZM13 20a1 1 0 1 1-2 0a1 1 0 1 1 2 0ZM17 18.5a1 1 0 1 1-2 0a1 1 0 1 1 2 0Z"],
        "weather-storm": ["M7 14H17.5a3.5 3.5 0 0 0 .3-7A5.5 5.5 0 0 0 7.2 6.2A4 4 0 0 0 7 14Z", "M12.6 14.5L10 18.6H12.3L11.3 22L15 17.2H12.7L13.7 14.5Z"],
        "emblem-favorite": ["M12 20C6.5 16.3 3.5 13.1 3.5 9.4A4.4 4.4 0 0 1 12 7.2A4.4 4.4 0 0 1 20.5 9.4C20.5 13.1 17.5 16.3 12 20Z", ""],
        "emblem-favorite-filled": ["", "M12 20.6C6.2 16.7 3 13.3 3 9.3A4.8 4.8 0 0 1 12 6.6A4.8 4.8 0 0 1 21 9.3C21 13.3 17.8 16.7 12 20.6Z"],
        "hourglass": ["M6 3H18M6 21H18M7.5 3Q7.5 9 12 12Q16.5 9 16.5 3M7.5 21Q7.5 15 12 12Q16.5 15 16.5 21", "M9.3 20Q9.5 17.3 12 15.8Q14.5 17.3 14.7 20Z"],
        "drop": ["M12 3C8 8.3 5.5 11.6 5.5 15A6.5 6.5 0 0 0 18.5 15C18.5 11.6 16 8.3 12 3Z", ""],
        "drop-filled": ["", "M12 2.2C7.6 8 4.8 11.4 4.8 15A7.2 7.2 0 0 0 19.2 15C19.2 11.4 16.4 8 12 2.2Z"],
        "moon": ["M19.5 14.5A8 8 0 1 1 9.5 4.5A6.2 6.2 0 0 0 19.5 14.5Z", ""],
        "note": ["M6 3H14L19 8V19Q19 21 17 21H7Q5 21 5 19V5Q5 3 7 3ZM14 3V8H19M8.5 12.5H15.5M8.5 16.5H13", ""],
        "book": ["M3.5 5Q3.5 4 4.5 4H9.5Q12 4 12 6.5V20Q12 18.5 10 18.5H3.5ZM20.5 5Q20.5 4 19.5 4H14.5Q12 4 12 6.5V20Q12 18.5 14 18.5H20.5Z", ""]
    })[source] || ["M4 4H20V20H4Z", ""]
    // Drawn at twice the size and shrunk, which smooths it better than Shape does by itself. In whole pixels, or it comes out lopsided.
    Item {
        anchors.centerIn: parent; width: Math.round(Math.min(glyph.width, glyph.height)); height: width
        layer.enabled: GraphicsInfo.api !== GraphicsInfo.Software; layer.smooth: true; layer.mipmap: true // without a graphics card there are no layers
        layer.textureSize: Qt.size(Math.ceil(width * Screen.devicePixelRatio) * 2, Math.ceil(height * Screen.devicePixelRatio) * 2)
        Shape {
            width: 24; height: 24; anchors.centerIn: parent; anchors.alignWhenCentered: false; scale: parent.width / 24
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: glyph.art[0] ? glyph.tint : "transparent"; strokeWidth: 1.7; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathSvg { path: glyph.art[0] || "M0 0" } }
            ShapePath { strokeColor: "transparent"; fillColor: glyph.art[1] ? glyph.tint : "transparent"; PathSvg { path: glyph.art[1] || "M0 0" } }
        }
    }
}
