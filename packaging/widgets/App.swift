import AppKit
import WidgetKit

// macOS only takes widgets that come inside an app, so this is that app. It has no window. It passes the notch's "there's something new" on to the widgets, and clicks on a mail to the notch, and quits.
@main
final class Host: NSObject, NSApplicationDelegate {
    static let shared = Host()
    static func main() { NSApplication.shared.delegate = shared; NSApplication.shared.run() }

    func applicationDidFinishLaunching(_ note: Notification) {
        let kinds = CommandLine.arguments.dropFirst().filter { !$0.hasPrefix("-") }
        if kinds.isEmpty { WidgetCenter.shared.reloadAllTimelines() } else { kinds.forEach { WidgetCenter.shared.reloadTimelines(ofKind: $0) } }
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) { NSApplication.shared.terminate(nil) }  // time for a click to arrive, and for macOS to take the message
    }
    func application(_ app: NSApplication, open urls: [URL]) {
        for url in urls where url.host == "mail" {
            guard let id = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first(where: { $0.name == "id" })?.value else { continue }
            DispatchQueue.global().async { Notch.press("mail", "open", id) }
        }
    }
}
