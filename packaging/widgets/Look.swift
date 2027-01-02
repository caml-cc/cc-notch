import AppKit
import CoreText
import SwiftUI

// The notch's own look: its colours, its icons (Art.swift) and its clock made of dots

extension Color {
    init?(hex: String?) {
        guard let l = Light(hex: hex) else { return nil }
        self.init(red: l.r, green: l.g, blue: l.b)
    }
    init(_ n: UInt32) { self.init(red: Double(n >> 16 & 255) / 255, green: Double(n >> 8 & 255) / 255, blue: Double(n & 255) / 255) }
    // The colour behind somebody's letter, the same one the notch gives them
    init(person: String, light l: Double) {
        let hue = person.utf16.reduce(0) { ($0 * 31 + Int($1)) % 360 }, v = l + 0.55 * min(l, 1 - l)
        self.init(hue: Double(hue) / 360, saturation: 2 * (1 - l / v), brightness: v)
    }
}
let live = Color(0x30d158), stop = Color(0xff453a), leave = Color(0xe0484d), dark = Color(0x1c1c1e)
let faint = Color.white.opacity(0.66)
// A colour whose parts are known, so that it can be made stronger or weaker as `dim` does in Notch.qml
struct Light {
    var r, g, b: Double
    init(_ n: UInt32) { r = Double(n >> 16 & 255) / 255; g = Double(n >> 8 & 255) / 255; b = Double(n & 255) / 255 }
    init?(hex: String?) {
        guard let hex, hex.hasPrefix("#"), hex.count == 7, let n = UInt32(hex.dropFirst(), radix: 16) else { return nil }
        self.init(n)
    }
    static var system: Light {  // the accent chosen in macOS
        var l = Light(0x0a84ff)
        if let c = NSColor.controlAccentColor.usingColorSpace(.sRGB) { l.r = Double(c.redComponent); l.g = Double(c.greenComponent); l.b = Double(c.blueComponent) }
        return l
    }
    func dim(_ k: Double) -> Color { Color(red: min(1, r * k), green: min(1, g * k), blue: min(1, b * k)) }
}
let lights: [String: UInt32] = ["music": 0x5b5b66, "cover": 0x5b5b66, "call": 0x5754d4, "focus": 0xb3472b, "todo": 0x2c8a57, "calendar": 0xa83a5b, "clock": 0x2f6690, "time": 0x2f6690, "forecast": 0x2f6690, "countdown": 0x6b45b0, "moon": 0x3b3f73]  // `shade` in Notch.qml, for while the notch isn't running

// Draws the SVG paths the icons are written in: M L H V Q A Z, and the same in small letters
struct Drawing: Shape {
    let source: String
    func path(in rect: CGRect) -> Path {
        var p = Path(), here = CGPoint.zero, first = CGPoint.zero, command: Character = "M"
        let text = Array(source); var i = 0
        func number() -> CGFloat {
            while i < text.count, text[i] == " " || text[i] == "," { i += 1 }
            var s = "", point = false
            while i < text.count, text[i].isNumber || (text[i] == "-" && s.isEmpty) || (text[i] == "." && !point) { if text[i] == "." { point = true }; s.append(text[i]); i += 1 }
            if s.isEmpty { i = text.count }  // not something it knows
            return CGFloat(Double(s) ?? 0)
        }
        func place(_ small: Bool) -> CGPoint { let x = number(), y = number(); return small ? CGPoint(x: here.x + x, y: here.y + y) : CGPoint(x: x, y: y) }
        while i < text.count {
            if text[i] == " " || text[i] == "," { i += 1; continue }
            if text[i].isLetter { command = text[i]; i += 1 }
            let small = command.isLowercase
            switch command.uppercased() {
            case "M": here = place(small); first = here; p.move(to: here); command = small ? "l" : "L"
            case "L": here = place(small); p.addLine(to: here)
            case "H": let x = number(); here.x = small ? here.x + x : x; p.addLine(to: here)
            case "V": let y = number(); here.y = small ? here.y + y : y; p.addLine(to: here)
            case "Q": let c = place(small); let to = place(small); p.addQuadCurve(to: to, control: c); here = to
            case "C": let c1 = place(small), c2 = place(small), to = place(small); p.addCurve(to: to, control1: c1, control2: c2); here = to
            case "A":
                let r = number(); _ = number(); _ = number()  // all of them are round
                let big = number() != 0, sweep = number() != 0, to = place(small); arc(&p, here, to, r, big, sweep); here = to
            case "Z": p.closeSubpath(); here = first
            default: i = text.count
            }
        }
        return p.applying(CGAffineTransform(a: rect.width / 24, b: 0, c: 0, d: rect.height / 24, tx: rect.minX, ty: rect.minY))
    }
    func arc(_ p: inout Path, _ a: CGPoint, _ b: CGPoint, _ radius: CGFloat, _ big: Bool, _ sweep: Bool) {
        let dx = b.x - a.x, dy = b.y - a.y, d = (dx * dx + dy * dy).squareRoot()
        guard d > 0 else { return }
        let r = max(radius, d / 2), h = max(0, r * r - d * d / 4).squareRoot() * (big == sweep ? -1 : 1)
        let c = CGPoint(x: (a.x + b.x) / 2 - dy / d * h, y: (a.y + b.y) / 2 + dx / d * h)
        let from = atan2(a.y - c.y, a.x - c.x); var turn = atan2(b.y - c.y, b.x - c.x) - from
        if sweep, turn <= 0 { turn += 2 * .pi } else if !sweep, turn >= 0 { turn -= 2 * .pi }
        let parts = max(1, Int((abs(turn) / (.pi / 2)).rounded(.up))), step = turn / CGFloat(parts), k = 4 / 3 * tan(step / 4) * r
        for n in 0..<parts {
            let s = from + step * CGFloat(n), e = s + step
            let to = CGPoint(x: c.x + r * cos(e), y: c.y + r * sin(e))
            p.addCurve(to: to, control1: CGPoint(x: c.x + r * cos(s) - k * sin(s), y: c.y + r * sin(s) + k * cos(s)), control2: CGPoint(x: to.x + k * sin(e), y: to.y - k * cos(e)))
        }
    }
}
struct Glyph: View {
    let source: String, size: CGFloat
    var tint = Color.white
    var body: some View {
        ZStack {
            Drawing(source: art[source]?[0] ?? "").stroke(tint, style: StrokeStyle(lineWidth: 1.7 * size / 24, lineCap: .round, lineJoin: .round))
            Drawing(source: art[source]?[1] ?? "").fill(tint)
        }.frame(width: size, height: size)
    }
}

// Digits made of dots, five by seven. One that counts is text in Dots.ttf, because macOS moves only text by itself; the unlit dots behind it are drawn.
struct Dots: Shape {
    let text: String, dot: CGFloat
    var all = false  // every dot, lit or not
    static let shapes: [Character: [Int]] = ["0": [14, 17, 17, 17, 17, 17, 14], "1": [4, 12, 4, 4, 4, 4, 14], "2": [14, 17, 1, 2, 4, 8, 31], "3": [14, 17, 1, 6, 1, 17, 14], "4": [2, 6, 10, 18, 31, 2, 2],
        "5": [31, 16, 30, 1, 1, 17, 14], "6": [14, 16, 16, 30, 17, 17, 14], "7": [31, 1, 2, 4, 4, 4, 4], "8": [14, 17, 17, 14, 17, 17, 14], "9": [14, 17, 17, 15, 1, 1, 14], ":": [0, 0, 1, 0, 1, 0, 0],
        "A": [14, 17, 17, 31, 17, 17, 17], "P": [30, 17, 17, 30, 16, 16, 16], "M": [17, 27, 21, 21, 17, 17, 17], "-": [0, 0, 0, 7, 0, 0, 0], "°": [7, 5, 7, 0, 0, 0, 0]]  // as DotClock.qml
    static func across(_ c: Character) -> Int { c == ":" ? 1 : c == "-" || c == "°" ? 3 : 5 }
    static func units(_ text: String) -> CGFloat { text.reduce(-1.6) { $0 + CGFloat(across($1)) * 1.3 + 1.3 } }  // how many dots wide
    func path(in rect: CGRect) -> Path {
        var p = Path(), x = rect.minX
        for c in text {
            let across = Self.across(c)
            for (row, bits) in (Self.shapes[c] ?? []).enumerated() { for n in 0..<across where (all && c != ":" && c != "°") || bits >> (across - 1 - n) & 1 == 1 { p.addEllipse(in: CGRect(x: x + CGFloat(n) * dot * 1.3, y: rect.minY + CGFloat(row) * dot * 1.3, width: dot, height: dot)) } }
            x += dot * (CGFloat(across) * 1.3 + 1.3)
        }
        return p
    }
}
struct DotClock: View {
    let seconds: Double, dot: CGFloat
    var counts: ClosedRange<Date>? = nil
    static let font: Bool = {
        if let url = Bundle.main.url(forResource: "Dots", withExtension: "ttf") { CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil) }
        return NSFont(name: "CCNotchDots", size: 12) != nil
    }()
    static func text(_ seconds: Double) -> String {
        let s = Int(max(0, seconds).rounded()), two = { (n: Int) in n < 10 ? "0\(n)" : "\(n)" }
        return s >= 3600 ? "\(s / 3600):\(two(s / 60 % 60)):\(two(s % 60))" : "\(s / 60):\(two(s % 60))"
    }
    var body: some View {
        let text = Self.text(seconds), wide = Dots.units(text) * dot, high = dot * 8.8
        ZStack(alignment: .topLeading) {
            if let counts, !Self.font { Text(timerInterval: counts, countsDown: true).font(.system(size: high, weight: .semibold, design: .rounded)).lineLimit(1).minimumScaleFactor(0.5) }
            else {
                Dots(text: text, dot: dot, all: true).fill(Color.white.opacity(0.12))
                if let counts { Text(timerInterval: counts, countsDown: true).font(.custom("CCNotchDots", fixedSize: dot * 10)).multilineTextAlignment(.leading).lineLimit(1).frame(width: wide + dot * 6, height: high, alignment: .topLeading) }
                else { Dots(text: text, dot: dot).fill(Color.white) }
            }
        }.frame(width: wide, height: high, alignment: .topLeading)
    }
}

// Dots that don't count by themselves: the time of day (drawn again each minute), the temperature, the days of a countdown
struct Still: View {
    let text: String, dot: CGFloat
    var unlit = true
    var body: some View {
        ZStack(alignment: .topLeading) {
            if unlit { Dots(text: text, dot: dot, all: true).fill(Color.white.opacity(0.12)) }
            Dots(text: text, dot: dot).fill(Color.white)
        }.frame(width: Dots.units(text) * dot, height: dot * 8.8, alignment: .topLeading)
    }
}

struct Face: View {
    let who: Said.Person, size: CGFloat
    var picture: Data? = nil
    var body: some View {
        let quiet = who.mute == true || who.deaf == true, name = who.name ?? ""
        ZStack {
            Circle().fill(LinearGradient(colors: [Color(person: name, light: 0.62), Color(person: name, light: 0.38)], startPoint: .top, endPoint: .bottom))
            Text(name.prefix(1).uppercased()).font(.system(size: size * 0.4, weight: .semibold)).foregroundStyle(.white)
            if let picture, let image = NSImage(data: picture) { Image(nsImage: image).resizable().aspectRatio(contentMode: .fill).frame(width: size, height: size).clipShape(Circle()) }
        }
        .frame(width: size, height: size).opacity(quiet ? 0.6 : 1)
        .overlay(alignment: .bottomTrailing) {
            if quiet { Glyph(source: who.deaf == true ? "audio-volume-muted-symbolic" : "microphone-sensitivity-muted-symbolic", size: size * 0.28).frame(width: size * 0.4, height: size * 0.4).background(Circle().fill(stop)) }
        }
    }
}
