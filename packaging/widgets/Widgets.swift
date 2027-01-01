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
            } else if let until = first.said?.until, first.said?.running == true {
                let end = Date(timeIntervalSince1970: until / 1000)
                turns = [end, end - 599, end - 3599]; next = max(end, first.date).addingTimeInterval(5)  // the clock has a digit fewer from there
            } else if let since = first.said?.since, first.said?.inCall == true {
                let start = Date(timeIntervalSince1970: since / 1000); turns = [start + 600, start + 3600]  // and here one more
            }
            let later = Set(turns).filter { $0 > first.date && $0 < next }.sorted().prefix(20).map { Moment(date: $0, said: first.said, pictures: first.pictures) }
            completion(Timeline(entries: [first] + later, policy: .after(next)))
        }
    }
    func find(_ done: @escaping (Moment) -> Void) {
        DispatchQueue.global().async {
            let said = Notch.read(kind), all = DispatchGroup(), found = Found()
            for address in Set(([said?.art] + (said?.people ?? []).prefix(6).map(\.avatar)).compactMap { $0 }) {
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
    var accent: Color { Color(hex: said.accent) ?? Color(0x0a84ff) }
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
            let w = g.size.width, h = g.size.height, c = kind == "music" ? Color(hex: said.tint) ?? Color(lights[kind] ?? 0) : Color(lights[kind] ?? 0), reach = max(w, h) * 0.95
            ZStack {
                Color.black
                RadialGradient(stops: [.init(color: c, location: 0), .init(color: c.opacity(0.5), location: 0.45), .init(color: c.opacity(0.1), location: 1)], center: UnitPoint(x: 0.06, y: 1), startRadius: 0, endRadius: reach)
                if kind == "call", said.inCall == true { RadialGradient(colors: [Color(0x2ead6b), Color(0x1a6640).opacity(0)], center: .bottomTrailing, startRadius: 0, endRadius: w * 0.7) }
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
        case "calendar": return said.off == true ? ("The calendar is off", "It's turned off in the notch") : !items.isEmpty ? nil : setup ? ("No calendar yet", "Run cc-notch calendar-setup") : trouble ?? ("Nothing coming up", "")
        default: return nil
        }
    }
    var icon: String { ["music": "view-media-track", "call": "call-start", "focus": "chronometer", "todo": "view-task", "mail": "mail-message", "calendar": "view-calendar"][kind] ?? "" }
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
    @ViewBuilder func talked(_ dot: CGFloat) -> some View {
        if let since = said.since { let start = Date(timeIntervalSince1970: since / 1000); DotClock(seconds: now.date.timeIntervalSince(start), dot: dot, counts: start...(start + 360000), down: false) }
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
                VStack(alignment: .trailing, spacing: 7) { talked(3); channel }
            }
            Spacer(minLength: 0)
            buttons(40)
        }
    }
    func smallCall(_ room: CGSize) -> some View {
        VStack(alignment: .leading, spacing: 0) { talked(2.7); channel.padding(.top, 5); Spacer(minLength: 0); faces(3, 34, 8, named: false); Spacer(minLength: 0); buttons(32) }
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
                } else { HStack(spacing: 8) { ForEach([15, 25, 50], id: \.self) { n in pill("", "\(n) min", Press("focus", "pick", "\(n)"), on: Int(length) == n * 60, height: 34) } } }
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
struct CalendarWidget: Widget { var body: some WidgetConfiguration { board("calendar", "Calendar", "What's coming up in your calendars", [.systemSmall, .systemMedium, .systemLarge]) } }

@main
struct All: WidgetBundle {
    var body: some Widget { MusicWidget(); CallWidget(); FocusWidget(); TodoWidget(); MailWidget(); CalendarWidget() }
}
