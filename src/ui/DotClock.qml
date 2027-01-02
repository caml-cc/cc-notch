import QtQuick

// Digits made of dots, five by seven
Row {
    id: dots
    property string time
    property real dot: 3
    property real unlit: .12 // the dots that aren't part of a digit
    readonly property var shapes: ({ "0": [14, 17, 17, 17, 17, 17, 14], "1": [4, 12, 4, 4, 4, 4, 14], "2": [14, 17, 1, 2, 4, 8, 31], "3": [14, 17, 1, 6, 1, 17, 14], "4": [2, 6, 10, 18, 31, 2, 2],
        "5": [31, 16, 30, 1, 1, 17, 14], "6": [14, 16, 16, 30, 17, 17, 14], "7": [31, 1, 2, 4, 4, 4, 4], "8": [14, 17, 17, 14, 17, 17, 14], "9": [14, 17, 17, 15, 1, 1, 14], ":": [0, 0, 1, 0, 1, 0, 0],
        "A": [14, 17, 17, 31, 17, 17, 17], "P": [30, 17, 17, 30, 16, 16, 16], "M": [17, 27, 21, 21, 17, 17, 17], "-": [0, 0, 0, 7, 0, 0, 0], "°": [7, 5, 7, 0, 0, 0, 0] })
    spacing: dot * 1.6
    Repeater { model: dots.time.length
        Grid { id: digit; required property int index; readonly property string sign: dots.time.charAt(index); readonly property int across: sign === ":" ? 1 : sign === "-" || sign === "°" ? 3 : 5; columns: across; spacing: dots.dot * .3
            Repeater { model: digit.across * 7
                Rectangle { required property int index; readonly property bool lit: (dots.shapes[digit.sign] || [])[Math.floor(index / digit.across)] >> (digit.across - 1 - index % digit.across) & 1; width: dots.dot; height: width; radius: width / 2; color: "white"; opacity: lit ? 1 : digit.sign === ":" || digit.sign === "°" ? 0 : dots.unlit } } } }
    Accessible.role: Accessible.StaticText; Accessible.name: time
}
