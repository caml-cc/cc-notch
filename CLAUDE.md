# cc-notch

A notch for the edge of the screen: Discord call controls, music with timed lyrics, messages, mail, clipboard, file shelf, quick controls. Python + Qt Quick (PySide6). Three targets: KDE Plasma 6 on Wayland (Fedora), macOS 12+ (Apple silicon, wraps the camera housing) and Windows 11.

## Commands

- `./dev.sh` runs this checkout in place of the installed copy; Ctrl+C puts the installed one back.
- `./install.sh` installs or updates for the current user; `./install.sh remove` removes.
- `install.ps1` and `dev.ps1` do the same on Windows. `install.bat` only runs `install.ps1`, so it can be double-clicked.
- `uninstall.sh` and `uninstall.ps1` (`uninstall.bat`) also delete everything the notch saved. A new place that it saves something in has to be added to both.
- `python -m unittest discover tests` runs the tests. They need PySide6 and run on any system, without Discord, a Mac or Windows. On Windows itself the ones that use Unix sockets, file modes or shell scripts fail.
- `python tests/preview.py mac|linux|windows preview` draws every state to PNGs. **After any change to the interface, run it and look at the images.** `mac` and `windows` work anywhere; `linux` needs Kirigami.
- Logs: `journalctl --user -u cc-notch -f` on Linux, `~/Library/Logs/cc-notch.log` on macOS.

On Fedora use `/usr/bin/python3` (system PySide6). A pip PySide6 can't load Plasma's layershell and Kirigami modules. On macOS use `.venv/bin/python`, which `dev.sh` creates.

## Branches

- `unstable` gets all work. Commit and push there.
- `main` is the stable version, which people's Update button installs. Move it only when the user says so, by fast-forwarding it to `unstable`. Never commit to it directly.
- No branch or repo for each system: the differences live in `plat_*.py` and `ui/<system>/`.
- No GitHub Actions; the user tests by hand.
- New features only when the user asks for one; don't suggest more.

## Layout

- `src/cc_notch.py` starts up, picks the system, hands the objects to QML.
- `src/core.py` everything shared: `Config`, `Discord`, `Focus`, `Tasks`, and the bases `MusicBase`, `MessagesBase`, `ToolsBase`.
- `src/options.py` every setting in the groups of More Settings…
- `src/mail.py` mail over IMAP: `mail-setup`, `mail-remove`, the checking, and `MailBase`.
- `src/caldav.py` calendars: `calendar-setup`, `calendar-remove`, `Reader` (the requests) and `Agenda` (the QML object `Calendar`). `src/ical.py` reads the files and works out repeating events.
- `src/store.py` links to files, by running the user's `cc-store upload` and `cc-store delete`. Which file has which ids is kept in `links.json`, so × on the shelf can delete them.
- `src/update.py` Settings > Update: fetches the folder in `from`, which the installers write, and runs the installer. **Branch** switches that folder to another branch first (only with no changes in it), and installs it. On Linux through `systemd-run`, because systemd ends whatever the notch started together with it.
- `src/shots.py` puts new screenshots on the shelf: watches the folder the system saves them in, on a worker, because macOS can hold the first look until the user allows it.
- `src/sound.py` bar heights from what's playing: `Bands` measures, `SoundBase` starts and stops the listening.
- `src/extras.py` the widgets that aren't tabs: clock and weather (also shown by the small `time` and `forecast`, through `SAME` in widgets.py), photos, countdown, moon. Habits and water, and the messages, mail and big music widgets, were taken out at the user's request (`RETIRED` in plasmoids.py). What they keep is in `desk.json`; `change()` is the one place it's changed, from a widget, from `cc-notch countdown`, or from Settings > More Settings > Widgets (`addCountdown()`, `findPlace()`). The widgets themselves have no text boxes.
- `src/pc.py` night light in the controls tab; the systems' `night()` does the work, on Linux through KWin's own night light (inhibited to turn it off, and set to always on in kwinrc only if it isn't on at that hour). What it changes is kept in `before.json`, and turning off or uninstalling puts it back (both uninstall scripts read it).
- `src/grab.py` the Tools tab: a video or its sound, at the best quality there is, from a link pasted into the tab (yt-dlp, which it installs with pip only when the button is pressed), with its progress, a ring and then a tick on the closed notch (`Fetch` in `Notch.qml`), and a short reason with the details when it fails; videos made ready for editing (ffmpeg); and emptying caches and the bin after asking twice. It never reads the clipboard.
- `src/rooms.py` the Tools tab's own window, `Draw.qml` (buttons in `Chip.qml`): an endless drawing. `cc_notch.py` makes it the first time it's asked for; closing only hides it. It's an ordinary window, so it may take the keyboard. The mood board was taken out at the user's request; `board` is in `RETIRED` in `plasmoids.py`. A drawing has at most 300,000 points, paints only what's in view, and is written on a worker.
- `core.own()` is the notch's own folder, the `folder` setting (`~/cc-notch`): Downloads, Photos and Drawings go in it, never the settings. It's made only when something is saved there. Both uninstall scripts ask about it on its own and keep it with `--yes`.
- The notch's own settings keep only the basics (Place, Look, Tabs, Update). Everything else is in More Settings…, a window of its own (`advanced` in `Notch.qml`), made only while it's open: the rest of Place, Alerts, Mail, Calendars, Widgets, then the groups in `options.py`, the folder and all settings. It may take the keyboard, so the folder, countdowns and the weather's place are typed there.
- Plasma keeps a QML file it has loaded until plasmashell starts again. So `plasmoids.py` also puts the card in `v<build>/`, the notch sends `build` with each answer, and `main.qml` loads from that folder: a new card shows at once, only a new `main.qml` needs a new login. The widgets are installed before the notch restarts.
- In the notch, a text field is `enabled` only while the notch has the keyboard, or it takes the click that should ask for it.
- `src/widgets.py` the widgets on the desktop: what each one shows (`look()`) and what its buttons do (`do()`). `src/ui/Card.qml` draws all of them everywhere. Every one is one of macOS's sizes, on every system: small 170×170, medium 364×170 or large 364×382 (`SIZES` and `FAMILY` in widgets.py, `family` in Card.qml; a test compares them).
- `src/plasmoids.py` packs them for Plasma, with `src/ui/plasma/main.qml`; `install.sh` runs it. `src/ui/Desktop.qml` puts them in windows on macOS and Windows.
- `packaging/widgets` macOS's own widgets: an Xcode project with an app that has no window and the widgets inside it. `install.sh` builds it into `~/Applications`. `Notch.swift` asks `plat_mac.Widgets` over the loopback. `Widgets.swift` draws each one as `Card.qml` does, in the one size it has everywhere (`FAMILY` in widgets.py; `tests/test_mac.py` compares them), and `Look.swift`'s dots have `DotClock.qml`'s letters; change them together. There's no Photos among them: the sandbox can't read the folder. `art.py` makes its icons and clock font from `Glyph.qml` and `DotClock.qml`. When it's there, `Desk.native` is true and nothing is drawn by the notch. Each build needs a higher version, and the running extension and `chronod` have to be ended after it, or macOS can go on showing the old widgets.
- `packaging/listener` the macOS app that hears other apps and sends the sound to `plat_mac.Sound` over a socket. `install.sh` builds it.
- `src/plat_linux.py` MPRIS, notification monitoring, Klipper, wpctl, nmcli, PowerDevil.
- `src/bring.js` runs inside KWin for a few seconds after a message is clicked and puts its app in front.
- `src/fullscreen.js` runs inside KWin and tells `plat_linux.Fullscreen` which screens have a fullscreen window in front, and which app is in front.
- `src/plat_mac.py` Spotify/Music, pasteboard, volume, Wi-Fi, window placement.
- `src/plat_win.py` Windows' media controls, notification centre, sound (plain COM through ctypes), clipboard, window placement.
- `src/ui/Notch.qml` the whole interface. `src/ui/<system>/Main.qml` is only the window; `src/ui/<system>/Platform/` supplies `Look` (accent, font). `src/ui/Glyph.qml` draws every icon.

QML sees these context objects: `Discord`, `Music`, `Messages`, `Mail`, `Focus`, `Tasks`, `Calendar`, `Tools`, `Store`, `Shots`, `Shape`, `Sound`, `Updates`, `Desk`, `PC`, `Things`, `Grab`, `Rooms`, `Config`.

## Rules that aren't obvious

- A new advanced setting is one line in `src/options.py`; the menu, default, limits and reset come from it. In QML it's `win.opt.x`. Parts without the settings get theirs in `tune()` in `cc_notch.py`. `tests/test_options.py` fails if nothing uses it.
- A new setting for the other pages goes in `DEFAULTS` (and `ALLOWED` if it has limits) in `core.py`. QML reads `Config.values.x` and writes `Config.set("x", v)`; if Python has to react, add it to `apply()` in `cc_notch.py`.
- The notch has the keyboard only while `typing` is true (adding a to-do); `Shape.type()` borrows it and must give it back, on macOS through an invisible window (`giveBack()`), because hiding the notch itself makes it blink. On macOS a click can make the window key anyway, which greys the app in front; `setBecomesKeyOnlyIfNeeded_` and the check in `Shape.look()` stop that. Everything else is buttons and sliders, and secrets belong in a terminal command such as `mail-setup`.
- A tab's number is its place in the `StackLayout`, not its place in the column of buttons. See `tabs` in `Notch.qml`.
- On Linux the window is as wide as the screen and the notch moves inside it. On macOS it's 680 wide and `Shape.place()` moves it. Both put `position` percent of the spare room on the left, which comes to the same place.
- Anything that changes the notch's size moves with `Glide`. Don't use a curve that starts at full speed (`OutQuint`, `OutCubic`) for it.
- Keep animations cheap, and don't call Python from a property that changes every frame. What's on the closed notch is on screen all day: nothing there may keep moving on every frame, except `Bars` while music plays. A short move when something changes, such as the next lyric, is fine.
- The preview draws without a GPU: covers and avatars stay blank, and icons can leave ghosts after the notch closes. Neither happens for real.
- On Windows `Shape.look()` polls the pointer as on macOS and turns `WS_EX_TRANSPARENT` on and off. Don't use `setMask` (it cuts the drawing) or Qt's `WindowTransparentForInput`. Qt sets its own styles again when a window flag changes, so `dress()` follows every change; it must not call `SetLayeredWindowAttributes` on a window that's already layered.
- On Windows everything through `winrt` runs on `Runtime`'s thread; use `rt.ask(coroutine, callback)`. Open things with `core.launch`, and give every subprocess `**QUIET`, or a terminal window flashes up.
- PySide6 has to be 6.10 or later: before that `Shape` is undefined in `Main.qml` once `Notch.qml` loads QtQuick.Shapes, so the notch never opens on hover.
- "lintel" is the old name. It stays only in `core.move_old_settings()` and `retire()` in `install.sh`.
- `Notch.qml` must not import Kirigami, layershell or anything else that exists on one system. Put differences in `Platform/` or behind a property such as `Messages.available`.
- The look follows Windrobe's notch (windrobe.yunocreates.pro) on both systems: black at the screen's edge, a light in the far corner (`shade`, the cover's colour for music), tabs along the edge, white pills for what's on, and only as tall as the tab needs (`bodyHeight`). Use our own drawings, not theirs, and no app logos. Don't use the desktop's icon theme; a new icon has to be drawn in `Glyph.qml`.
- `Shape` in QML is our own object. Import QtQuick.Shapes under a name (`Vector`), or it hides ours and clicks stop passing through.
- Don't name a QML property `on` plus a capital letter. Qt reads it as a signal handler, and on Fedora's Qt it silently comes back empty.
- `Card.qml`, `DotClock.qml` and `Glyph.qml` are copied into Plasma's widgets, so they can't use `Platform`, `win` or the context objects. Everything comes in through `now`. Nothing in `look()` may change by itself (seconds, positions), or the widgets are told about it all the time.
- Plasma's widgets ask over D-Bus with `Read` and the notch answers when there's something new, so messages and mail are never broadcast. `Do` can be called by any program of the user: `Desk.do()` allows only what's listed there. Don't add anything that opens Discord's approval window or takes a path or an address.
- Widgets look like the open notch and follow its settings: `theme()` in `widgets.py` sends them, `Card.qml` and `Widgets.swift` use them. A setting that changes the look goes in `THEME` there. Each tab's light is written three times (`shade` in `Notch.qml`, `LIGHTS`, `lights` in `Look.swift`); a test compares them. Corners and see-through are macOS's own there, and it hears of a change 1.5 s after the last one, so a slider doesn't use up its redraws.
- macOS's widgets are sandboxed: the entitlements let them read `widgets.json` (port and a password, new each time the notch starts) and connect out, nothing else. macOS allows only so many redraws a day: `plat_mac.Widgets.send()` leaves out what a widget already has, and lyrics and who's speaking, and holds back mail and calendar. Anything a widget shows ends up in macOS's own cache on disk.
- A widget the notch draws has a window only while it's on (`Desktop.qml`), so Python must expect those windows to go away.
- Plasma's widgets must work on Plasma 6.3, whose D-Bus module has no `SignalWatcher`. Plasma keeps old copies of a widget until it starts again; never restart plasmashell for the user.
- In the sound tab, `setPlayer()` must not change `players`: that makes the rows anew and the slider is lost while it's being dragged. `gotControls()` drops answers that were asked for before the last change.
- Never block the interface thread. Use `Worker.run(fn, callback)` or D-Bus reply handlers.
- With `screen` "*" each other screen gets its own window, made in `spread()` in `cc_notch.py` from `Main.qml` in a child context whose `Shape` is that screen's (`Shape.another()`). Everything else is shared, so a new part of Shape must work for more than one at a time; on Linux they share one `Fullscreen`.
- The window is bigger than the notch. `Shape.set()` gets the visible rectangle so clicks elsewhere pass through; it's told where the notch is heading (`goal`), once, not on every frame.
- On Linux the notch covers Plasma's panel from the overlay layer: in the top layer, where the panel is, a click on the panel raises it over the notch. The overlay layer is also over fullscreen apps, so `Shape.clear` moves it back to the top layer while one is in front, and until KWin has answered.
- The Linux window's scope has to be `dock`. KWin takes that for a panel and leaves it alone on Super+D; any other name makes it an ordinary window.
- On macOS, hover comes from polling the pointer (`Shape.hovered`), because apps that aren't in front don't get hover events. `Shape.point()` passes the position on to Qt, so `HoverHandler` works inside the notch.
- Players say "nothing" or drop the cover for a moment when pausing. `MusicBase.update()` waits before believing it; `show()` doesn't. For a few seconds after a skip Spotify can also say "stopped" or "paused" while it plays on. `plat_mac.Music` speaks to it one thing at a time (`talk()`) and until `hold` trusts what was asked of it over its answers. `tests/fake_spotify.py` misbehaves the same way; test any change there against it. `tell` opens an app that isn't running, so every script checks `is running` first, and after "paused" or "stopped", which Spotify also says while quitting, nothing is asked for `STILL` seconds. The pointer's shape has the same limit: `own_pointer()` lifts it with a private call, and `Shape.look()` keeps the arrow while hovering.
- Clicking a message or its drop-down calls `Messages.go()`, and the message leaves the list. On Linux Plasma is asked to press the notification's `default` action (`org.kde.NotificationManager.InvokeAction`, as KDE Connect does), so the app shows that chat, and then the app is started too, which brings it back from the tray. Wayland doesn't let an app take the focus for a click that wasn't on it, so `bring()` loads `bring.js` into KWin for 8 s, which makes that app's top window (or the next one it opens) the active one; it does nothing after its time, should it stay loaded. Discord's notifications don't name it, so it's looked for by name in `APPS`. `go()` works from the message as it's kept (`mine()`, by `id`), never from what QML or a widget sends: only the kept one has the notification's number, and a widget's `Do` can come from any program.
- A message leaves the list when it's read where it came from: its notification is closed (`CloseNotification`, or `NotificationClosed` for any reason but 1, which is a popup timing out) or its app comes to the front, which `fullscreen.js` reports. A chat in a browser counts only by the first. Opening the tab in the notch only takes the dots away.
- The notification monitor's D-Bus connection must never send a reply, or the bus disconnects it.
- Discord's approval window may open only when the user presses Connect.

## Discord

Uses Discord's documented local RPC socket with the user's own application. Creds and tokens are in `~/.config/caml/cc-notch/discord.json`, mode 600. Never print, log or commit them. Don't use user tokens, client mods or another app's client ID.

The notch shows no call time: the user had it removed, because Discord's RPC gives no start time (tried on 2027-01-02, also the events that bots get, which it refuses).

Discord reports voice settings changed by one RPC app as locked to other RPC apps while it stays connected.

## Mail

The addresses and app passwords of all accounts are in `~/.config/caml/cc-notch/mail.json`, mode 600. Never print, log or commit them. Open the inbox read-only and fetch with `BODY.PEEK`, so nothing is marked read. After a refused sign-in, don't retry until the user asks: it can lock the account. "Check now" leaves a refused account alone while another one works; only its own "Try Again" signs in again.

## Calendar

Read-only, as the user asked: never add writing, not even behind a setting. Everything goes out through `Reader.ask()`, which refuses any method but PROPFIND, REPORT and GET; `tests/test_caldav.py` checks that there's no other way out. Sign-ins and private links are in `~/.config/caml/cc-notch/calendar.json`, mode 600. Never print, log or commit them; a private link is as good as a password. The password goes only where `Reader.trusted()` says, also after a redirect. After a refused sign-in, don't retry until the user asks. Google takes no passwords for CalDAV, only the private link.

## Links

Only through the `cc-store` command and its own settings: don't talk to the server directly, ask for the key, or copy it anywhere. Nothing is uploaded unless the user drops it on "Get a link" or presses the link button. Without cc-store, say so and offer it; never install it unasked.

## Privacy

Messages, mail, events and clipboard stay in memory. Sound is captured only while the bars show and music plays, and is never kept. Screenshots are never opened except to draw their small picture, and only their place is saved. To-dos are saved, mode 600, and go nowhere else. Clipboard entries marked private by password managers are skipped on macOS. The only outside requests are Discord sign-in and avatars, album art, the user's own mail and calendar servers, uploads by cc-store to the user's own server, a `git fetch` when the user presses Check for Updates, what the Tools tab fetches from the link the user pasted and pressed a button for, lyrics lookups to lrclib.net (off with `"lyrics": false`), the weather from open-meteo.com for the place set under Settings > More Settings > Widgets or with `cc-notch weather` (off with `"weather": false`), and finding that place by name there. Countdowns and the drawing are saved, mode 600, and go nowhere else. Downloads and saved drawings are in the notch's folder. Photos come only from its Photos folder. Clipboard entries taken off the list are hidden in memory only. Don't store lyrics in the repo or in tests; use made-up lines.

## Status

Parts that have never run on a real computer, so look there first when something breaks:

- Linux: runs on Fedora 44, Plasma 6. Widgets ran in Plasma 6.3 (X11, without a graphics card).
- macOS: written without a Mac to hand; the logic is tested against `tests/fake_macos`. The user has run the notch, the drawn widgets (too heavy) and `packaging/widgets` in its first, plain look. Never tried: `packaging/listener`, the widgets' clock font and faces, screenshots to the shelf, choosing sound devices. Written on 2027-01-02 and never built: the widgets' new looks (Music Square, Time, Weather, the wide calendar, the clocks and countdown in dots), brightness (DisplayServices), taking clipboard entries off, and the Tools tab.
- Windows: written without Windows to hand. The window, hover, focus, hiding for fullscreen, clipboard, widgets, sound and Discord's pipe were run with Windows' Python under Wine (Qt 6.8, no graphics card). Never tried: media controls, notifications (and messages leaving when read), switching sound devices, Wi-Fi, brightness, `install.ps1`, Win+D, drawing with a graphics card, the Tools tab, the drawing window and More Settings' window.
- Calendar: tried with Radicale only.
