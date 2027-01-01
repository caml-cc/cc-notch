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
    var cover: Data? = nil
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
                turns = [end]; next = max(end, first.date).addingTimeInterval(5)
            }
            let later = Set(turns).filter { $0 > first.date && $0 < next }.sorted().prefix(20).map { Moment(date: $0, said: first.said, cover: first.cover) }
            completion(Timeline(entries: [first] + later, policy: .after(next)))
        }
    }
    func find(_ done: @escaping (Moment) -> Void) {
        DispatchQueue.global().async {
            let said = Notch.read(kind)
            guard let art = said?.art, let url = URL(string: art), url.scheme == "https" else { return done(Moment(date: .now, said: said)) }
            URLSession.shared.dataTask(with: URLRequest(url: url, timeoutInterval: 6)) { data, _, _ in done(Moment(date: .now, said: said, cover: data.flatMap { $0.count < 5_000_000 ? $0 : nil })) }.resume()
        }
    }
}

extension Color {
    init?(hex: String?) {
        guard let hex, hex.hasPrefix("#"), hex.count == 7, let n = UInt32(hex.dropFirst(), radix: 16) else { return nil }
        self.init(red: Double(n >> 16 & 255) / 255, green: Double(n >> 8 & 255) / 255, blue: Double(n & 255) / 255)
    }
}
let blue = Color(red: 0.04, green: 0.52, blue: 1), green = Color(red: 0.19, green: 0.82, blue: 0.35), red = Color(red: 1, green: 0.27, blue: 0.23), faint = Color.white.opacity(0.66)

struct Push: View {  // a round button
    let icon: String, name: String, press: Press
    var fill = Color.white.opacity(0.15)
    var body: some View {
        Button(intent: press) { Image(systemName: icon).font(.system(size: 13, weight: .semibold)).frame(width: 32, height: 32).background(Circle().fill(fill)) }
            .buttonStyle(.plain).accessibilityLabel(name)
    }
}

struct Board: View {
    @Environment(\.widgetFamily) var family
    let kind: String, now: Moment
    var said: Said { now.said ?? Said() }
    var accent: Color { said.accent == "system" ? Color.accentColor : Color(hex: said.accent) ?? blue }
    var glow: Color { kind == "music" ? Color(hex: said.tint) ?? accent : kind == "call" && said.inCall == true ? green : accent }
    var small: Bool { family == .systemSmall }
    var rows: Int { family == .systemLarge ? 7 : 2 }
    var items: [Said.Item] {
        let all = said.items ?? []
        return kind == "calendar" ? all.filter { ($0.end ?? 0) > now.date.timeIntervalSince1970 || ($0.start ?? 0) >= now.date.timeIntervalSince1970 } : all
    }

    // What it says when there's nothing to show
    var words: String? {
        guard now.said != nil else { return "The notch isn't running" }
        let trouble = ["setup": "Not set up yet", "refused": "The sign-in was refused", "offline": "Couldn't reach the server", "checking": "Checking…"][said.status ?? ""]
        switch kind {
        case "music": return (said.title ?? "").isEmpty ? "Nothing is playing" : nil
        case "call": return said.inCall == true ? nil : ["setup": "Discord isn't set up", "offline": "Discord isn't running", "connect": "Connect Discord in the notch"][said.status ?? ""] ?? "Not in a call"
        case "todo": return items.isEmpty ? "Nothing to do" : nil
        case "mail": return said.off == true ? "Mail is turned off in the notch" : items.isEmpty ? trouble ?? "No unread mail" : nil
        case "calendar": return said.off == true ? "The calendar is turned off in the notch" : items.isEmpty ? trouble ?? "Nothing coming up" : nil
        default: return nil
        }
    }
    var icon: String { ["music": "music.note", "call": "phone", "focus": "timer", "todo": "checklist", "mail": "envelope", "calendar": "calendar"][kind] ?? "square" }

    var body: some View {
        Group {
            if let words { VStack(spacing: 8) { Image(systemName: icon).font(.title2); Text(words).font(.callout).multilineTextAlignment(.center) }.foregroundStyle(faint).frame(maxWidth: .infinity, maxHeight: .infinity) }
            else {
                switch kind {
                case "music": music
                case "call": call
                case "focus": focus
                default: list
                }
            }
        }
        .foregroundStyle(.white)
        .environment(\.colorScheme, .dark)
        .containerBackground(for: .widget) { ZStack { Color(red: 0.047, green: 0.047, blue: 0.055); RadialGradient(colors: [glow.opacity(0.42), glow.opacity(0)], center: .bottomTrailing, startRadius: 0, endRadius: 260) } }
    }

    @ViewBuilder var cover: some View {
        if let data = now.cover, let picture = NSImage(data: data) { Image(nsImage: picture).resizable().aspectRatio(contentMode: .fill).frame(width: small ? 48 : 72, height: small ? 48 : 72).clipShape(RoundedRectangle(cornerRadius: 12)) }
        else { RoundedRectangle(cornerRadius: 12).fill(Color.white.opacity(0.15)).frame(width: small ? 48 : 72, height: small ? 48 : 72).overlay { Image(systemName: "music.note").foregroundStyle(faint) } }
    }
    var names: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(said.title ?? "").font(.headline).lineLimit(1)
            Text(said.artist ?? "").font(.subheadline).foregroundStyle(faint).lineLimit(1)
        }
    }
    var keys: some View {
        HStack(spacing: 8) {
            if !small { Push(icon: "backward.fill", name: "Previous", press: Press("music", "previous")) }
            Push(icon: said.playing == true ? "pause.fill" : "play.fill", name: said.playing == true ? "Pause" : "Play", press: Press("music", "toggle"))
            Push(icon: "forward.fill", name: "Next", press: Press("music", "next"))
        }
    }
    @ViewBuilder var music: some View {
        if small { VStack(alignment: .leading, spacing: 6) { cover; names; Spacer(minLength: 0); keys }.frame(maxWidth: .infinity, alignment: .leading) }
        else {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 14) { cover; VStack(alignment: .leading, spacing: 8) { names; keys } }
                // Moves by itself, without the widget being drawn again
                if said.playing == true, let zero = said.zero, let length = said.length, length > 0 { ProgressView(timerInterval: Date(timeIntervalSince1970: zero / 1000)...Date(timeIntervalSince1970: zero / 1000 + length), countsDown: false).tint(.white) }
                else if let at = said.at, let length = said.length, length > 0 { ProgressView(value: min(at, length), total: length).tint(.white) }
            }.frame(maxWidth: .infinity, alignment: .leading)
        }
    }
    var call: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text((said.channel ?? "").isEmpty ? "In a call" : said.channel ?? "").font(.headline).lineLimit(1)
            Text((said.people ?? []).compactMap(\.name).joined(separator: ", ")).font(.subheadline).foregroundStyle(faint).lineLimit(2)
            Spacer(minLength: 0)
            HStack(spacing: 8) {
                Push(icon: said.mute == true ? "mic.slash.fill" : "mic.fill", name: "Mute", press: Press("call", "mute"), fill: said.mute == true ? red : Color.white.opacity(0.15))
                Push(icon: said.deaf == true ? "speaker.slash.fill" : "headphones", name: "Deafen", press: Press("call", "deafen"), fill: said.deaf == true ? red : Color.white.opacity(0.15))
                Spacer(minLength: 0)
                Push(icon: "phone.down.fill", name: "Leave", press: Press("call", "leave"), fill: red)
            }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
    var focus: some View {
        let length = said.length ?? 1500, end = Date(timeIntervalSince1970: (said.until ?? 0) / 1000), going = said.running == true && end > now.date
        return VStack(spacing: 10) {
            Group {
                if going { Text(timerInterval: now.date...end, countsDown: true) }
                else { Text(Duration.seconds(said.running == true ? 0 : said.left ?? length).formatted(.time(pattern: .minuteSecond))) }
            }.font(.system(size: small ? 34 : 44, weight: .semibold, design: .rounded)).monospacedDigit().multilineTextAlignment(.center)
            if going { ProgressView(timerInterval: end.addingTimeInterval(-length)...end, countsDown: false) { EmptyView() } currentValueLabel: { EmptyView() }.tint(accent) }
            HStack(spacing: 8) {
                if said.started == true { Push(icon: "arrow.counterclockwise", name: "Reset", press: Press("focus", "reset")) }
                Push(icon: said.running == true ? "pause.fill" : "play.fill", name: said.running == true ? "Pause" : "Start", press: Press("focus", "toggle"), fill: accent)
            }
        }.frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    var list: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Text(kind == "todo" ? "To-do" : kind == "mail" ? "Mail" : "Calendar").font(.headline)
                if kind == "mail", let n = said.unread, n > 0 { Text("\(n)").foregroundStyle(faint) }
                if kind == "todo" { Text("\(items.count - (said.done ?? 0))").foregroundStyle(faint) }
                Spacer(minLength: 0)
            }
            ForEach(Array(items.prefix(rows + (kind == "todo" && !small ? 1 : 0)).enumerated()), id: \.offset) { _, item in row(item) }
            Spacer(minLength: 0)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
    @ViewBuilder func row(_ item: Said.Item) -> some View {
        switch kind {
        case "todo":
            Button(intent: Press("todo", "toggle", item.id ?? "")) {
                HStack(spacing: 8) {
                    Image(systemName: item.done == true ? "checkmark.circle.fill" : "circle").foregroundStyle(item.done == true ? accent : faint)
                    Text(item.text ?? "").strikethrough(item.done == true).foregroundStyle(item.done == true ? faint : Color.white).lineLimit(1)
                }.frame(maxWidth: .infinity, minHeight: 24, alignment: .leading)
            }.buttonStyle(.plain)
        case "mail":
            Link(destination: link(item.id ?? "")) { lines(item.title ?? "", item.text ?? "", accent, item.time ?? "") }
        default: lines(item.title ?? "", when(item) + ((item.place ?? "").isEmpty ? "" : " · " + (item.place ?? "")), Color(hex: item.colour) ?? accent, "")
        }
    }
    func lines(_ top: String, _ below: String, _ mark: Color, _ side: String) -> some View {
        HStack(spacing: 8) {
            RoundedRectangle(cornerRadius: 2).fill(mark).frame(width: 4, height: 32)
            VStack(alignment: .leading, spacing: 1) { Text(top).font(.subheadline.weight(.semibold)).lineLimit(1); Text(below).font(.caption).foregroundStyle(faint).lineLimit(1) }
            Spacer(minLength: 0)
            if !side.isEmpty && !small { Text(side).font(.caption).foregroundStyle(faint) }
        }
    }
    func link(_ id: String) -> URL {
        var c = URLComponents(); c.scheme = "ccnotch-widget"; c.host = "mail"; c.queryItems = [URLQueryItem(name: "id", value: id)]
        return c.url ?? URL(string: "ccnotch-widget://mail")!
    }
    // Worked out here, because what's "today" has to be right for the moment it's drawn for
    func when(_ item: Said.Item) -> String {
        let start = Date(timeIntervalSince1970: item.start ?? 0), end = Date(timeIntervalSince1970: item.end ?? 0), c = Calendar.current
        let days = c.dateComponents([.day], from: c.startOfDay(for: now.date), to: c.startOfDay(for: start)).day ?? 0
        let day = days <= 0 ? "Today" : days == 1 ? "Tomorrow" : start.formatted(.dateTime.weekday(.abbreviated).day().month(.abbreviated))
        if item.whole == true { return day + ", all day" }
        if start <= now.date { return "Now, until " + end.formatted(date: .omitted, time: .shortened) }
        return day + " " + start.formatted(date: .omitted, time: .shortened)
    }
}

func board(_ kind: String, _ name: String, _ about: String, _ sizes: [WidgetFamily]) -> some WidgetConfiguration {
    StaticConfiguration(kind: kind, provider: Teller(kind: kind)) { Board(kind: kind, now: $0) }
        .configurationDisplayName(name).description(about).supportedFamilies(sizes)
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
