import AppIntents
import SwiftUI
import WidgetKit

// A button on a widget. The notch does the work; macOS draws the widget again afterwards.
struct Press: AppIntent {
    static var title: LocalizedStringResource = "Press a button on the notch"
    static var isDiscoverable: Bool = false
    @Parameter(title: "Widget") var kind: String
    @Parameter(title: "Button") var what: String
    @Parameter(title: "Detail") var arg: String
    init() {}
    init(_ kind: String, _ what: String, _ arg: String = "") { self.kind = kind; self.what = what; self.arg = arg }
    func perform() async throws -> some IntentResult {
        Notch.press(kind, what, arg)
        return .result()
    }
}

struct Moment: TimelineEntry {
    let date: Date
    let said: Said?  // nil while the notch isn't running
    var pictures: [String: Data] = [:]  // the cover and the faces, by address
}

final class Found: @unchecked Sendable {  // pictures, as they come in
    private let lock = NSLock(); private var got: [String: Data] = [:]
    func add(_ address: String, _ data: Data) { lock.lock(); got[address] = data; lock.unlock() }
    var all: [String: Data] { lock.lock(); defer { lock.unlock() }; return got }
}
struct Teller: TimelineProvider {
    let kind: String
    func placeholder(in context: Context) -> Moment { Moment(date: .now, said: nil) }
    func getSnapshot(in context: Context, completion: @escaping (Moment) -> Void) { find { completion($0) } }
    func getTimeline(in context: Context, completion: @escaping (Timeline<Moment>) -> Void) {
        find { first in
            // Each moment at which it should look different, so that macOS can draw those ahead
            var turns: [Date] = [], next = first.date.addingTimeInterval(first.said == nil ? 300 : 1800)
            if let items = first.said?.items, kind == "calendar" {
                turns = items.flatMap { [$0.start, $0.end] }.compactMap { $0.map(Date.init(timeIntervalSince1970:)) } + [Calendar.current.startOfDay(for: first.date).addingTimeInterval(86400)]
            } else if kind == "clock" {  // a moment for each minute of the next hour, so the time moves on
                let minute = Calendar.current.dateInterval(of: .minute, for: first.date)?.start ?? first.date
                turns = (1...60).map { minute.addingTimeInterval(Double($0) * 60) }; next = minute.addingTimeInterval(3600)
            } else if let until = first.said?.until, first.said?.running == true {
                let end = Date(timeIntervalSince1970: until / 1000)
                turns = [end, end - 599, end - 3599]; next = max(end, first.date).addingTimeInterval(5)  // the clock has a digit fewer from there
            }
            let later = Set(turns).filter { $0 > first.date && $0 < next }.sorted().prefix(kind == "clock" ? 60 : 20).map { Moment(date: $0, said: first.said, pictures: first.pictures) }
            completion(Timeline(entries: [first] + later, policy: .after(next)))
        }
    }
    func find(_ done: @escaping (Moment) -> Void) {
        DispatchQueue.global().async {
            let said = Notch.read(kind), all = DispatchGroup(), found = Found()
            for address in Set(([said?.art, said?.items?.first?.cover] + (said?.people ?? []).prefix(6).map(\.avatar)).compactMap { $0 }) {
                guard let url = URL(string: address), url.scheme == "https" else { continue }
                all.enter()
                URLSession.shared.dataTask(with: URLRequest(url: url, timeoutInterval: 6)) { data, _, _ in
                    if let data, data.count < 5_000_000 { found.add(address, data) }
                    all.leave()
                }.resume()
            }
            all.notify(queue: .global()) { done(Moment(date: .now, said: said, pictures: found.all)) }
        }
    }
}

// Each widget is its tab in Notch.qml, in the room a widget has
struct Board: View {
    @Environment(\.widgetFamily) var family
    let kind: String, now: Moment
    var said: Said { now.said ?? Said() }
    var small: Bool { family == .systemSmall }
    // The notch's settings: theme() in widgets.py
    var accent: Color { Color(hex: said.accent) ?? Light.system.dim(1) }
    var contrast: Double { (said.contrast ?? 100) / 100 }
    var card: Color { Color.white.opacity(0.09 * contrast) }
    var raised: Color { Color.white.opacity(0.15 * contrast) }
    var shade: Light { said.light == nil ? Light(lights[kind] ?? 0) : Light(hex: said.light) ?? Light(hex: said.accent) ?? Light.system }
    var items: [Said.Item] {
        let all = said.items ?? [], t = now.date.timeIntervalSince1970
        return kind == "calendar" ? all.filter { ($0.end ?? 0) > t || ($0.start ?? 0) >= t } : all
    }
    func font(_ size: CGFloat, _ weight: Font.Weight = .regular) -> Font { (said.font ?? "").isEmpty ? .system(size: size, weight: weight) : .custom(said.font ?? "", fixedSize: size).weight(weight) }

    var body: some View {
        GeometryReader { g in
            page(CGSize(width: g.size.width - 32, height: g.size.height - 32)).frame(width: max(0, g.size.width - 32), height: max(0, g.size.height - 32), alignment: .topLeading).padding(16)
        }
        .foregroundStyle(.white)
        .environment(\.colorScheme, .dark)
        .containerBackground(for: .widget) { light }
    }
    // Black at the top, with the tab's light from the far corner
    var light: some View {
        GeometryReader { g in
            let w = g.size.width, h = g.size.height, c = shade, glow = (said.glow ?? 100) / 100, reach = max(w, h) * 0.95
            ZStack {
                Color.black
                RadialGradient(stops: [.init(color: c.dim(glow), location: 0), .init(color: c.dim(glow * 0.5), location: 0.45), .init(color: c.dim(glow * 0.1), location: 1)], center: UnitPoint(x: 0.06, y: 1), startRadius: 0, endRadius: reach)
                if kind == "call", said.inCall == true { RadialGradient(colors: [Color(0x34ad6b).opacity(0.8 * min(1, glow)), Color(0x1a6640).opacity(0)], center: .bottomTrailing, startRadius: 0, endRadius: w * 0.7) }
                LinearGradient(stops: [.init(color: .black, location: 0), .init(color: .black.opacity(0), location: 0.8)], startPoint: .top, endPoint: .bottom)
            }.frame(width: w, height: h)
        }
    }

    @ViewBuilder func page(_ room: CGSize) -> some View {
        if let (top, below) = nothing { empty(top, below) }
        else {
            switch kind {
            case "music": if small { smallMusic(room) } else { music(room) }
            case "call": if small { smallCall(room) } else { call(room) }
            case "focus": focus(room)
            case "calendar": agenda(room)
            case "clock": clock(room)
            case "habits": habits(room)
            case "countdown": countdown(room)
            case "water": water(room)
            case "moon": moon(room)
            case "notes": notes(room)
            case "reading": reading(room)
            default: list(room)
            }
        }
    }

    // What it says when there's nothing to show
    var nothing: (String, String)? {
        guard now.said != nil else { return ("The notch isn't running", "It fills in once it is") }
        let setup = said.status == "setup"
        let trouble = ["refused": ("Sign-in refused", "Try again in the notch"), "offline": ("No connection", "The server didn't answer"), "checking": ("Checking…", "")][said.status ?? ""]
        switch kind {
        case "music": return (said.title ?? "").isEmpty ? ("Nothing playing", "Play something and it shows up here") : nil
        case "call": return said.inCall == true ? nil : ["setup": ("Discord isn't set up", "See Settings in the notch"), "offline": ("Discord isn't running", "Calls show up here once it is"), "connect": ("Discord is running", "Connect it in the notch")][said.status ?? ""] ?? ("No call right now", "Join one and it shows up here")
        case "todo": return items.isEmpty ? ("Nothing to do", "Add something in the notch") : nil
        case "mail": return said.off == true ? ("Mail is off", "It's turned off in the notch") : !items.isEmpty ? nil : setup ? ("No mail yet", "Run cc-notch mail-setup") : trouble ?? ("All read", "New mail shows up here")
        case "habits": return items.isEmpty ? ("No habits yet", "In a terminal: cc-notch habit Stretch") : nil
        case "countdown": return items.isEmpty ? ("Nothing to count down to", "In a terminal: cc-notch countdown Trip 1 March") : nil
        case "reading": return items.isEmpty ? ("What are you reading?", "In a terminal: cc-notch book <title>") : nil
        case "calendar": return said.off == true ? ("The calendar is off", "It's turned off in the notch") : !items.isEmpty ? nil : setup ? ("No calendar yet", "Run cc-notch calendar-setup") : trouble ?? ("Nothing coming up", "")
        default: return nil
        }
    }
    var icon: String { ["music": "view-media-track", "call": "call-start", "focus": "chronometer", "todo": "view-task", "mail": "mail-message", "calendar": "view-calendar", "clock": "weather-few-clouds", "habits": "emblem-favorite", "countdown": "hourglass", "water": "drop", "moon": "moon", "notes": "note", "reading": "book"][kind] ?? "" }
    @ViewBuilder func empty(_ top: String, _ below: String) -> some View {
        let sign = Glyph(source: icon, size: small ? 20 : 24).frame(width: small ? 42 : 54, height: small ? 42 : 54).background(Circle().fill(raised))
        let words = VStack(alignment: .leading, spacing: 3) {
            Text(top).font(font(small ? 14 : 16, .semibold)).lineLimit(small ? 2 : 1)
            if !below.isEmpty { Text(below).font(font(small ? 11 : 13)).foregroundStyle(faint).lineLimit(2) }
        }
        if small { VStack(alignment: .leading, spacing: 0) { sign; Spacer(minLength: 6); words }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading) }
        else { HStack(spacing: 16) { sign; words; Spacer(minLength: 0) }.frame(maxWidth: .infinity, maxHeight: .infinity) }
    }

    // The notch's buttons: see-through, and white while what they stand for is on
    func pill(_ icon: String, _ name: String, _ press: Press, on: Bool = false, tint: Color = .white, height: CGFloat = 38, words: Bool = true) -> some View {
        let ink = on && tint == .white ? dark : Color.white
        return Button(intent: press) {
            HStack(spacing: 7) {
                if !icon.isEmpty { Glyph(source: icon, size: 17, tint: ink) }
                if words { Text(name).font(font(height < 30 ? 12 : 13, .semibold)).foregroundStyle(ink).lineLimit(1) }
            }.frame(maxWidth: .infinity).frame(height: height).background(Capsule().fill(on ? tint : raised))
        }.buttonStyle(.plain).accessibilityLabel(name)
    }
    func round(_ icon: String, _ name: String, _ press: Press, _ size: CGFloat, glyph: CGFloat, on: Bool = false, plain: Bool = false) -> some View {
        Button(intent: press) { Glyph(source: icon, size: glyph, tint: on ? dark : Color.white).frame(width: size, height: size).background(Circle().fill(on ? Color.white : plain ? Color.white.opacity(0.001) : raised)) }
            .buttonStyle(.plain).accessibilityLabel(name)
    }

    // ---- music
    func cover(_ size: CGFloat) -> some View {
        ZStack {
            RoundedRectangle(cornerRadius: size * 0.2).fill(raised)
            if let data = now.pictures[said.art ?? ""], let picture = NSImage(data: data) { Image(nsImage: picture).resizable().aspectRatio(contentMode: .fill).frame(width: size, height: size).clipShape(RoundedRectangle(cornerRadius: size * 0.2)) }
            else { Glyph(source: "view-media-track", size: size * 0.45, tint: faint) }
        }.frame(width: size, height: size)
    }
    var names: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(said.title ?? "").font(font(small ? 14 : 16, .semibold)).lineLimit(1)
            Text(said.artist ?? "").font(font(small ? 12 : 13)).foregroundStyle(faint).lineLimit(1)
        }
    }
    func keys(_ size: CGFloat) -> some View {
        HStack(spacing: small ? 0 : 8) {
            round("media-skip-backward-symbolic", "Previous", Press("music", "previous"), size, glyph: 19, plain: true)
            if small { Spacer(minLength: 0) }
            round(said.playing == true ? "media-playback-pause-symbolic" : "media-playback-start-symbolic", said.playing == true ? "Pause" : "Play", Press("music", "toggle"), size, glyph: 20, plain: !small)
            if small { Spacer(minLength: 0) }
            round("media-skip-forward-symbolic", "Next", Press("music", "next"), size, glyph: 19, plain: true)
        }
    }
    func smallMusic(_ room: CGSize) -> some View {
        VStack(alignment: .leading, spacing: 0) { cover(room.height - 78); Spacer(minLength: 0); names; Spacer(minLength: 0); keys(32) }
    }
    func music(_ room: CGSize) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 14) {
                cover(room.height - 32)
                VStack(alignment: .leading, spacing: 0) { names; Spacer(minLength: 0); keys(34).padding(.leading, -7) }.padding(.vertical, 2)
                Spacer(minLength: 0)
            }.frame(height: room.height - 32)
            Spacer(minLength: 0)
            if let length = said.length, length > 0 { progress(length) }
        }
    }
    @ViewBuilder func progress(_ length: Double) -> some View {
        let start = Date(timeIntervalSince1970: (said.zero ?? 0) / 1000), run = start...(start + length), going = said.playing == true && said.zero != nil
        HStack(spacing: 10) {
            // These two move by themselves, without the widget being drawn again
            if going { Text(timerInterval: run, countsDown: false).monospacedDigit().frame(width: 34, alignment: .leading) } else { Text(DotClock.text(said.at ?? 0)).monospacedDigit().frame(width: 34, alignment: .leading) }
            if going { ProgressView(timerInterval: run, countsDown: false) { EmptyView() } currentValueLabel: { EmptyView() }.progressViewStyle(.linear).tint(.white) }
            else { bar(min(1, (said.at ?? 0) / length)) }
            Text(DotClock.text(length)).monospacedDigit().frame(width: 34, alignment: .trailing)
        }.font(font(11)).foregroundStyle(faint).lineLimit(1).frame(height: 16)
    }
    func bar(_ part: Double) -> some View {
        GeometryReader { g in
            ZStack(alignment: .leading) { Capsule().fill(raised); Capsule().fill(Color.white).frame(width: max(5, g.size.width * CGFloat(part))) }.frame(height: 5).frame(maxHeight: .infinity)
        }
    }

    // ---- call
    var people: [Said.Person] { said.people ?? [] }
    func faces(_ count: Int, _ size: CGFloat, _ gap: CGFloat, named: Bool) -> some View {
        let some = people.count > count ? count - 1 : count
        return HStack(alignment: .top, spacing: gap) {
            ForEach(Array(people.prefix(some).enumerated()), id: \.offset) { _, who in
                VStack(spacing: 5) {
                    Face(who: who, size: size, picture: now.pictures[who.avatar ?? ""])
                    if named { Text(who.name ?? "").font(font(11, .medium)).foregroundStyle(faint).lineLimit(1).frame(width: size + gap - 4) }
                }.frame(width: size)
            }
            if people.count > some { Text("+\(people.count - some)").font(font(13, .semibold)).frame(width: size, height: size).background(Circle().fill(raised)) }
        }
    }
    func buttons(_ height: CGFloat) -> some View {
        HStack(spacing: small ? 6 : 10) {
            pill(said.mute == true ? "microphone-sensitivity-muted-symbolic" : "audio-input-microphone-symbolic", said.mute == true ? "Unmute" : "Mute", Press("call", "mute"), on: said.mute == true, height: height, words: !small)
            pill(said.deaf == true ? "audio-volume-muted-symbolic" : "audio-headphones-symbolic", said.deaf == true ? "Undeafen" : "Deafen", Press("call", "deafen"), on: said.deaf == true, height: height, words: !small)
            pill("call-stop-symbolic", "Leave", Press("call", "leave"), on: true, tint: leave, height: height, words: !small)
        }
    }
    var channel: some View { Text((said.channel ?? "").isEmpty ? "In a call" : said.channel ?? "").font(font(12)).foregroundStyle(faint).lineLimit(1) }
    func call(_ room: CGSize) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .top, spacing: 10) {
                faces(3, 44, 14, named: true).padding(.leading, 5)
                Spacer(minLength: 0)
                channel
            }
            Spacer(minLength: 0)
            buttons(40)
        }
    }
    func smallCall(_ room: CGSize) -> some View {
        VStack(alignment: .leading, spacing: 0) { channel; Spacer(minLength: 0); faces(3, 34, 8, named: false); Spacer(minLength: 0); buttons(32) }
    }

    // ---- focus
    @ViewBuilder func focus(_ room: CGSize) -> some View {
        let length = said.length ?? 1500, end = Date(timeIntervalSince1970: (said.until ?? 0) / 1000), going = said.running == true && end > now.date
        let left = going ? end.timeIntervalSince(now.date) : said.running == true ? 0 : said.left ?? length, started = said.started == true
        let dot = min(small ? 5 : 5.4, (small ? room.width : room.width - 116) / Dots.units(DotClock.text(left)))
        let clock = VStack(alignment: .leading, spacing: 8) {
            DotClock(seconds: left, dot: dot, counts: going ? now.date...end : nil)
            Text(going ? "Until " + end.formatted(date: .omitted, time: .shortened) : said.running == true ? "Done" : started ? "Paused" : small ? "Ready" : "Minutes to focus for").font(font(12)).foregroundStyle(faint).lineLimit(1)
        }
        let sign = said.running == true ? "media-playback-pause-symbolic" : "media-playback-start-symbolic", name = said.running == true ? "Pause" : "Start"
        if small {
            VStack(alignment: .leading, spacing: 0) {
                clock.padding(.top, 4); Spacer(minLength: 0)
                HStack(spacing: 8) { pill(sign, name, Press("focus", "toggle"), on: true, height: 38, words: !started); if started { round("view-refresh", "Start over", Press("focus", "reset"), 38, glyph: 18) } }
            }
        } else {
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .center, spacing: 8) {
                    clock; Spacer(minLength: 0)
                    if started { round("view-refresh", "Start over", Press("focus", "reset"), 38, glyph: 18) }
                    round(sign, name, Press("focus", "toggle"), 56, glyph: 24, on: true)
                }
                Spacer(minLength: 0)
                if started {
                    if going { ProgressView(timerInterval: (end - length)...end, countsDown: false) { EmptyView() } currentValueLabel: { EmptyView() }.progressViewStyle(.linear).tint(.white).frame(height: 16) }
                    else { bar(length > 0 ? 1 - left / length : 0).frame(height: 16) }
                } else { HStack(spacing: 8) { ForEach((said.choices ?? [15, 25, 50]).prefix(5), id: \.self) { n in pill("", (said.choices ?? []).count > 3 ? "\(n)" : "\(n) min", Press("focus", "pick", "\(n)"), on: Int(length) == n * 60, height: 34) } } }
            }
        }
    }

    // ---- to-do and mail
    func head(_ title: String, _ count: Int, dot: Bool = false) -> some View {
        HStack(spacing: 8) {
            Glyph(source: icon, size: 16).frame(width: 34, height: 26).background(Capsule().fill(raised)).overlay(alignment: .topTrailing) { if dot { Circle().fill(stop).frame(width: 7, height: 7).padding(.top, 3).padding(.trailing, 6) } }
            Text(title).font(font(14, .semibold)).lineLimit(1)
            if count > 0 { Text("\(count)").font(font(13)).foregroundStyle(faint) }
            Spacer(minLength: 0)
            if kind == "todo", (said.done ?? 0) > 0, !small { pill("", "Clear done", Press("todo", "clear"), height: 26).frame(width: 92) }
        }.frame(height: 26)
    }
    func list(_ room: CGSize) -> some View {
        let least: CGFloat = kind == "mail" ? 43 : small ? 38 : 40, space = room.height - 32 + 5, fit = max(1, Int((space + 0.5) / (least + 5)))
        let high = min(least + 8, space / CGFloat(fit) - 5)  // they share what's left over
        return VStack(alignment: .leading, spacing: 6) {
            head(kind == "mail" ? "Mail" : "To-do", kind == "mail" ? said.unread ?? 0 : items.count - (said.done ?? 0), dot: kind == "mail" && (said.unread ?? 0) > 0)
            VStack(spacing: 5) { ForEach(Array(items.prefix(fit).enumerated()), id: \.offset) { _, item in if kind == "mail" { letter(item, high) } else { task(item, high) } } }
        }
    }
    func task(_ item: Said.Item, _ high: CGFloat) -> some View {
        let done = item.done == true
        return Button(intent: Press("todo", "toggle", item.id ?? "")) {
            HStack(spacing: small ? 8 : 12) {
                ZStack { if done { Circle().fill(Color.white); Glyph(source: "dialog-ok", size: 14, tint: dark) } else { Circle().strokeBorder(faint, lineWidth: 1.5) } }.frame(width: 20, height: 20)
                Text(item.text ?? "").strikethrough(done).font(font(small ? 13 : 14, .medium)).foregroundStyle(done ? faint : Color.white).lineLimit(1)
                Spacer(minLength: 0)
            }.padding(.horizontal, small ? 9 : 12).frame(height: high).background(Capsule().fill(card))
        }.buttonStyle(.plain)
    }
    func letter(_ item: Said.Item, _ high: CGFloat) -> some View {
        Link(destination: link(item.id ?? "")) {
            HStack(alignment: .top, spacing: 8) {
                Circle().fill(accent).frame(width: 7, height: 7).padding(.top, 5)
                VStack(alignment: .leading, spacing: 1) {
                    HStack(spacing: 8) { Text(item.title ?? "").font(font(13, .semibold)).lineLimit(1); Spacer(minLength: 0); Text(item.time ?? "").font(font(11)).foregroundStyle(faint).lineLimit(1).fixedSize() }
                    Text(item.text ?? "").font(font(12)).lineLimit(1)
                }
            }.padding(.horizontal, 10).frame(height: high).background(RoundedRectangle(cornerRadius: 12).fill(card))
        }
    }
    func link(_ id: String) -> URL {
        var c = URLComponents(); c.scheme = "ccnotch-widget"; c.host = "mail"; c.queryItems = [URLQueryItem(name: "id", value: id)]
        return c.url ?? URL(string: "ccnotch-widget://mail")!
    }

    // ---- calendar
    struct Line { let day: String?, item: Said.Item }
    // As many as there's room for, with the day above the first of each
    func lines(_ room: CGFloat, _ high: CGFloat) -> [Line] {
        var left = room + 0.5, last = "", found: [Line] = []
        for item in items {
            let name = day(item), new = name != last, need = high + (new ? 19 : 0) + (found.isEmpty ? 0 : 5)
            guard need <= left else { break }
            found.append(Line(day: new ? name : nil, item: item)); left -= need; last = name
        }
        return found
    }
    func agenda(_ room: CGSize) -> some View {
        let titled = family == .systemLarge, high: CGFloat = small ? 42 : 38
        return VStack(alignment: .leading, spacing: 6) {
            if titled { head("Calendar", 0) }
            VStack(alignment: .leading, spacing: 5) {
                ForEach(Array(lines(room.height - (titled ? 32 : 0), high).enumerated()), id: \.offset) { _, line in
                    VStack(alignment: .leading, spacing: 4) {
                        if let day = line.day { Text(day).font(font(12, .semibold)).foregroundStyle(faint).lineLimit(1).padding(.leading, 4).frame(height: 15) }
                        event(line.item, high)
                    }
                }
            }
        }
    }
    func event(_ item: Said.Item, _ high: CGFloat) -> some View {
        let on = item.whole != true && (item.start ?? 0) <= now.date.timeIntervalSince1970
        return HStack(spacing: small ? 8 : 12) {
            Capsule().fill(Color(hex: item.colour) ?? accent).frame(width: 4, height: high - 16)
            if small {
                VStack(alignment: .leading, spacing: 1) { Text(item.title ?? "").font(font(12, .semibold)).lineLimit(1); Text(when(item)).font(font(11)).foregroundStyle(on ? Color.white : faint).lineLimit(1) }
                Spacer(minLength: 0)
            } else {
                Text(item.title ?? "").font(font(13, .semibold)).lineLimit(1).layoutPriority(1)
                Spacer(minLength: 0)
                if family == .systemLarge, let place = item.place, !place.isEmpty, place.count + (item.title ?? "").count < 34 { Text(place).font(font(11)).foregroundStyle(faint).lineLimit(1) }
                Text(when(item)).font(font(12)).foregroundStyle(on ? Color.white : faint).lineLimit(1).fixedSize()
            }
        }.padding(.horizontal, small ? 8 : 10).frame(height: high).background(RoundedRectangle(cornerRadius: 12).fill(on ? raised : card))
    }
    // Worked out here, because what's "today" has to be right for the moment it's drawn for
    func day(_ item: Said.Item) -> String {
        let start = Date(timeIntervalSince1970: item.start ?? 0), c = Calendar.current
        let days = c.dateComponents([.day], from: c.startOfDay(for: now.date), to: c.startOfDay(for: start)).day ?? 0
        return days <= 0 ? "Today" : days == 1 ? "Tomorrow" : start.formatted(.dateTime.weekday(small ? .abbreviated : .wide).day().month(.abbreviated))
    }
    func when(_ item: Said.Item) -> String {
        let start = Date(timeIntervalSince1970: item.start ?? 0), end = Date(timeIntervalSince1970: item.end ?? 0), c = Calendar.current
        func clock(_ d: Date) -> String { d.formatted(date: .omitted, time: .shortened) }
        func short(_ d: Date) -> String { d.formatted(.dateTime.weekday(.abbreviated)) }
        if item.whole == true { let last = end - 1; return last <= max(start, c.startOfDay(for: now.date)) + 86400 ? "All day" : "Until " + short(last) }
        if start < c.startOfDay(for: now.date) { return "Until " + (c.isDate(end, inSameDayAs: now.date) ? "" : short(end) + " ") + clock(end) }
        return clock(start) + (end > start ? " – " + clock(end) : "")
    }
    // ---- the small ones
    var timeStyle: Date.FormatStyle {
        let style = Date.FormatStyle().hour(.defaultDigits(amPM: .omitted)).minute()  // no AM or PM, so it's big enough to read
        switch said.hours { case "24": return style.locale(Locale(identifier: "en_GB")); case "12": return style.locale(Locale(identifier: "en_US")); default: return style }
    }
    @ViewBuilder func weather(_ big: Bool) -> some View {
        if let w = said.weather {
            VStack(alignment: big ? .trailing : .leading, spacing: 2) {
                HStack(spacing: 5) { Glyph(source: w.icon ?? "", size: big ? 26 : 18); Text("\(w.temp ?? 0)°").font(font(big ? 26 : 16, .semibold)) }
                Text(w.words ?? "").font(font(12)).lineLimit(1)
                Text("H \(w.high ?? 0)°  L \(w.low ?? 0)°").font(font(11)).foregroundStyle(faint).lineLimit(1)
                if big, let place = said.place, !place.isEmpty { Text(place).font(font(11)).foregroundStyle(faint).lineLimit(1) }
            }
        }
    }
    @ViewBuilder func clock(_ room: CGSize) -> some View {
        let time = Text(now.date.formatted(timeStyle)).font(font(small ? 38 : 50, .semibold)).monospacedDigit().lineLimit(1).minimumScaleFactor(0.6)
        let date = Text(now.date.formatted(.dateTime.weekday(.wide).day().month(.wide))).font(font(13)).foregroundStyle(faint).lineLimit(1)
        if small { VStack(alignment: .leading, spacing: 2) { time; date; Spacer(minLength: 0); weather(false) } }
        else { HStack(spacing: 10) { VStack(alignment: .leading, spacing: 2) { time; date }; Spacer(minLength: 0); weather(true) }.frame(maxHeight: .infinity) }
    }
    func heart(_ on: Bool, _ size: CGFloat, today: Bool) -> some View {
        Glyph(source: on ? "emblem-favorite-filled" : "emblem-favorite", size: size, tint: on ? Color(0xff5a7a) : faint).opacity(on || today ? 1 : 0.45)
    }
    func habits(_ room: CGSize) -> some View {
        let high: CGFloat = small ? 34 : 38, fit = max(1, Int((room.height - 32 + 5) / (high + 5)))
        return VStack(alignment: .leading, spacing: 6) {
            head("Habits", items.filter { $0.hearts?.last == true }.count)
            VStack(spacing: 5) {
                ForEach(Array(items.prefix(fit).enumerated()), id: \.offset) { _, h in
                    HStack(spacing: 4) {
                        VStack(alignment: .leading, spacing: 0) {
                            Text(h.name ?? "").font(font(13, .semibold)).lineLimit(1)
                            if (h.streak ?? 0) > 1, !small { Text("\(h.streak ?? 0) days in a row").font(font(10)).foregroundStyle(faint).lineLimit(1) }
                        }
                        Spacer(minLength: 4)
                        if !small { ForEach(Array((h.hearts ?? []).dropLast().enumerated()), id: \.offset) { _, on in heart(on, 14, today: false).frame(width: 17) } }
                        Button(intent: Press("habits", "toggle", h.id ?? "")) { heart(h.hearts?.last == true, 18, today: true).frame(width: 24, height: 24) }.buttonStyle(.plain).accessibilityLabel("Done today")
                    }.padding(.leading, 12).padding(.trailing, 6).frame(height: high).background(RoundedRectangle(cornerRadius: 12).fill(card))
                }
            }
        }
    }
    func countdown(_ room: CGSize) -> some View {
        let first = items.first, days = first?.days ?? 0
        return VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .bottom, spacing: 10) {
                Text("\(days)").font(font(small ? 40 : 46, .semibold)).monospacedDigit().fixedSize()
                if !small { Text(days == 0 ? "Today" : days == 1 ? "day until" : "days until").font(font(12)).foregroundStyle(faint) }
            }
            Text(first?.name ?? "").font(font(small ? 14 : 17, .semibold)).lineLimit(2)
            if small { Text(days == 0 ? "Today" : days == 1 ? "day to go" : "days to go").font(font(11)).foregroundStyle(faint) }
            Spacer(minLength: 0)
            if !small, items.count > 1 { Text(items.dropFirst().prefix(2).map { "\($0.name ?? "") in \($0.days ?? 0) \($0.days == 1 ? "day" : "days")" }.joined(separator: "  ·  ")).font(font(12)).foregroundStyle(faint).lineLimit(1) }
        }
    }
    func water(_ room: CGSize) -> some View {
        let had = said.glasses ?? 0, goal = max(1, said.goal ?? 8), size: CGFloat = small ? 16 : goal > 10 ? 20 : 24, across = max(1, Int((room.width + 2) / (size + 2)))
        return VStack(alignment: .leading, spacing: 8) {
            HStack { Text("Water").font(font(14, .semibold)); Spacer(minLength: 0); Text("\(had) of \(goal)").font(font(13)).foregroundStyle(faint) }
            VStack(alignment: .leading, spacing: 2) {
                ForEach(Array(stride(from: 0, to: max(goal, had), by: across)), id: \.self) { row in
                    HStack(spacing: 2) { ForEach(row..<min(row + across, max(goal, had)), id: \.self) { i in Glyph(source: i < had ? "drop-filled" : "drop", size: size, tint: i < had ? Color(0x5ac8fa) : faint).opacity(i < had ? 1 : 0.5) } }
                }
            }
            Spacer(minLength: 0)
            HStack(spacing: 8) {
                if !small { Text(had >= goal ? "That's all of them today" : "\(goal - had) more to go").font(font(12)).foregroundStyle(faint).lineLimit(1) }
                Spacer(minLength: 0)
                round("list-remove", "One less", Press("water", "less"), 32, glyph: 16)
                round("list-add", "A glass", Press("water", "add"), 32, glyph: 16, on: true)
            }
        }
    }
    @ViewBuilder func moon(_ room: CGSize) -> some View {
        let size = min(small ? room.height - 50 : room.height, small ? room.width : 110)
        let words = VStack(alignment: .leading, spacing: 3) {
            Text(said.name ?? "").font(font(small ? 13 : 16, .semibold)).lineLimit(1)
            Text("\(said.lit ?? 0)% lit").font(font(12)).foregroundStyle(faint)
            if !small, let full = said.full, full > 0 { Text(full == 1 ? "Full moon tomorrow" : "Full moon in \(full) days").font(font(12)).foregroundStyle(faint) }
        }
        if small { VStack(alignment: .leading, spacing: 6) { Disc(part: said.part ?? 0).frame(width: size, height: size); words } }
        else { HStack(spacing: 18) { Disc(part: said.part ?? 0).frame(width: size, height: size); words; Spacer(minLength: 0) }.frame(maxHeight: .infinity) }
    }
    func notes(_ room: CGSize) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            head("Notes", 0)
            Text((said.text ?? "").isEmpty ? "In a terminal: cc-notch note <text>" : said.text ?? "").font(font(small ? 12 : 14)).foregroundStyle((said.text ?? "").isEmpty ? faint : Color.white).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
    }
    @ViewBuilder func reading(_ room: CGSize) -> some View {
        let book = items.first, high = room.height, wide = high * 2 / 3
        let picture = ZStack {
            RoundedRectangle(cornerRadius: 6).fill(raised)
            if let data = now.pictures[book?.cover ?? ""], let p = NSImage(data: data) { Image(nsImage: p).resizable().aspectRatio(contentMode: .fill).frame(width: wide, height: high).clipShape(RoundedRectangle(cornerRadius: 6)) }
            else { Glyph(source: "book", size: 26, tint: faint) }
        }.frame(width: wide, height: high)
        let words = VStack(alignment: .leading, spacing: 3) {
            Text(book?.title ?? "").font(font(small ? 13 : 15, .semibold)).lineLimit(small ? 3 : 2)
            if let author = book?.author, !author.isEmpty { Text(author).font(font(12)).foregroundStyle(faint).lineLimit(1) }
            if !small, items.count > 1 { Text("Next: " + items.dropFirst().map { $0.title ?? "" }.joined(separator: ", ")).font(font(11)).foregroundStyle(faint).lineLimit(1) }
            Spacer(minLength: 0)
            pill("", "Done", Press("reading", "remove", book?.id ?? ""), height: 30).frame(width: 80)
        }
        if small { words } else { HStack(spacing: 14) { picture; words; Spacer(minLength: 0) } }
    }
}

// The moon as it looks tonight: `part` of the way from one new moon to the next
struct Disc: View {
    let part: Double
    var body: some View { ZStack { Circle().fill(Color.white.opacity(0.10)); Lit(part: part).fill(Color(0xf2eee3)) } }
}
struct Lit: Shape {  // the lit part: half the edge, and the line where light meets dark
    let part: Double
    func path(in rect: CGRect) -> Path {
        let r = min(rect.width, rect.height) / 2 - 1, x = rect.midX, y = rect.midY, side: CGFloat = part < 0.5 ? 1 : -1, a = side * r * CGFloat(cos(2 * .pi * part)), m: CGFloat = 0.5523
        var p = Path(); p.move(to: CGPoint(x: x, y: y - r))
        p.addCurve(to: CGPoint(x: x + side * r, y: y), control1: CGPoint(x: x + side * r * m, y: y - r), control2: CGPoint(x: x + side * r, y: y - r * m))
        p.addCurve(to: CGPoint(x: x, y: y + r), control1: CGPoint(x: x + side * r, y: y + r * m), control2: CGPoint(x: x + side * r * m, y: y + r))
        p.addCurve(to: CGPoint(x: x + a, y: y), control1: CGPoint(x: x + a * m, y: y + r), control2: CGPoint(x: x + a, y: y + r * m))
        p.addCurve(to: CGPoint(x: x, y: y - r), control1: CGPoint(x: x + a, y: y - r * m), control2: CGPoint(x: x + a * m, y: y - r))
        p.closeSubpath(); return p
    }
}

func board(_ kind: String, _ name: String, _ about: String, _ sizes: [WidgetFamily]) -> some WidgetConfiguration {
    StaticConfiguration(kind: kind, provider: Teller(kind: kind)) { Board(kind: kind, now: $0) }
        .configurationDisplayName(name).description(about).supportedFamilies(sizes).contentMarginsDisabled()
}
struct MusicWidget: Widget { var body: some WidgetConfiguration { board("music", "Music", "What's playing, with the buttons", [.systemSmall, .systemMedium]) } }
struct CallWidget: Widget { var body: some WidgetConfiguration { board("call", "Call", "Who is in your Discord call, mute and deafen", [.systemSmall, .systemMedium]) } }
struct FocusWidget: Widget { var body: some WidgetConfiguration { board("focus", "Focus", "The focus timer", [.systemSmall, .systemMedium]) } }
struct TodoWidget: Widget { var body: some WidgetConfiguration { board("todo", "To-do", "Your to-do list", [.systemSmall, .systemMedium, .systemLarge]) } }
struct MailWidget: Widget { var body: some WidgetConfiguration { board("mail", "Mail", "Your unread mail", [.systemMedium, .systemLarge]) } }
struct ClockWidget: Widget { var body: some WidgetConfiguration { board("clock", "Clock", "The time, the date and the weather", [.systemSmall, .systemMedium]) } }
struct HabitsWidget: Widget { var body: some WidgetConfiguration { board("habits", "Habits", "A heart for every day you did it", [.systemSmall, .systemMedium, .systemLarge]) } }
struct CountdownWidget: Widget { var body: some WidgetConfiguration { board("countdown", "Countdown", "Days until the trip, the exam or the birthday", [.systemSmall, .systemMedium]) } }
struct WaterWidget: Widget { var body: some WidgetConfiguration { board("water", "Water", "Glasses of water today", [.systemSmall, .systemMedium]) } }
struct MoonWidget: Widget { var body: some WidgetConfiguration { board("moon", "Moon", "Tonight's moon", [.systemSmall, .systemMedium]) } }
struct NotesWidget: Widget { var body: some WidgetConfiguration { board("notes", "Notes", "A note on the desktop", [.systemSmall, .systemMedium, .systemLarge]) } }
struct ReadingWidget: Widget { var body: some WidgetConfiguration { board("reading", "Reading", "What you're reading, with its cover", [.systemSmall, .systemMedium]) } }
struct CalendarWidget: Widget { var body: some WidgetConfiguration { board("calendar", "Calendar", "What's coming up in your calendars", [.systemSmall, .systemMedium, .systemLarge]) } }

@main
struct All: WidgetBundle {
    var body: some Widget { MusicWidget(); CallWidget(); FocusWidget(); TodoWidget(); MailWidget(); CalendarWidget(); More().body }
}
struct More: WidgetBundle {  // a bundle's body takes at most ten
    var body: some Widget { ClockWidget(); HabitsWidget(); CountdownWidget(); WaterWidget(); MoonWidget(); NotesWidget(); ReadingWidget() }
}
