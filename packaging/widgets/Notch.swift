import Foundation

// Asks the notch, over this Mac's own loopback. The notch leaves the port and a password for it in a file only this user can read (Native in plat_mac.py).
// Plain sockets rather than Apple's Network, so that tests/test_mac.py can be tried elsewhere too.
enum Notch {
    struct Door: Codable { let port: UInt16; let key: String }

    static var file: URL {
        // In the sandbox the usual ways give the widget's own folder instead of the user's
        let home = getpwuid(getuid()).flatMap { String(validatingUTF8: $0.pointee.pw_dir) } ?? NSHomeDirectory()
        return URL(fileURLWithPath: home).appendingPathComponent(".local/state/cc-notch/widgets.json")
    }
    static func read(_ kind: String) -> Said? { ask(["read": kind]).flatMap { try? JSONDecoder().decode(Said.self, from: $0) } }
    @discardableResult static func press(_ kind: String, _ what: String, _ arg: String = "") -> Bool { ask(["kind": kind, "do": what, "arg": arg]) != nil }

    static func ask(_ question: [String: String], from file: URL = Notch.file) -> Data? {
        guard let saved = try? Data(contentsOf: file), let door = try? JSONDecoder().decode(Door.self, from: saved) else { return nil }
        var all = question; all["key"] = door.key
        guard var line = try? JSONEncoder().encode(all) else { return nil }
        line.append(10)
        #if canImport(Darwin)
        let s = socket(AF_INET, SOCK_STREAM, 0)
        #else
        let s = socket(AF_INET, Int32(SOCK_STREAM.rawValue), 0)
        #endif
        guard s >= 0 else { return nil }
        defer { close(s) }
        var wait = timeval(); wait.tv_sec = 5
        setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &wait, socklen_t(MemoryLayout<timeval>.size)); setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &wait, socklen_t(MemoryLayout<timeval>.size))
        #if canImport(Darwin)
        var on: Int32 = 1; setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &on, socklen_t(MemoryLayout<Int32>.size))
        #endif
        var to = sockaddr_in(); to.sin_family = sa_family_t(AF_INET); to.sin_port = door.port.bigEndian; to.sin_addr.s_addr = inet_addr("127.0.0.1")
        let joined = withUnsafePointer(to: &to) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(s, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) } }
        guard joined == 0 else { return nil }
        var sent = 0
        while sent < line.count {
            let n = line.withUnsafeBytes { send(s, $0.baseAddress! + sent, line.count - sent, 0) }
            guard n > 0 else { return nil }
            sent += n
        }
        var found = Data(), part = [UInt8](repeating: 0, count: 16384)
        while true {
            let n = recv(s, &part, part.count, 0)
            guard n >= 0, found.count < 2_000_000 else { return nil }
            if n == 0 { break }
            found.append(contentsOf: part[0..<n])
        }
        return found.isEmpty ? nil : found
    }
}

// What the notch says about one widget: look() in widgets.py. Each kind fills in only its own.
struct Said: Codable {
    struct Item: Codable { var id, text, title, time, place, colour, name, author, cover: String?; var done, whole: Bool?; var start, end: Double?; var hearts: [Bool]?; var streak, days: Int? }
    struct Weather: Codable { var temp, high, low: Int?; var words, icon, unit: String? }
    struct Person: Codable { var name, avatar: String?; var mute, deaf: Bool? }
    var accent, status, title, artist, art, channel, font, light, text, name, place, hours, today: String?
    var playing, inCall, mute, deaf, running, started, off: Bool?
    var length, zero, at, until, left, glow, contrast: Double?
    var done, unread, glasses, goal, lit, full: Int?
    var part: Double?
    var days: [String]?
    var dots: [String]?  // the calendar's days that have something, as 2027-01-02
    var weather: Weather?
    var choices: [Int]?
    var items: [Item]?
    var people: [Person]?
}
