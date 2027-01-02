#!/usr/bin/env python3
"""cc-notch: a notch for KDE Plasma, macOS and Windows. Run with no arguments to start it."""
import signal, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import caldav, core, extras, grab, mail, pc, rooms, shots, sound, store, update, widgets

def main():
    core.move_old_settings()
    if sys.argv[1:] == ["discord-setup"]: return core.discord_setup()
    if sys.argv[1:] == ["mail-setup"]: return mail.setup()
    if sys.argv[1:2] == ["mail-remove"] and len(sys.argv) < 4: return mail.remove(*sys.argv[2:])
    if sys.argv[1:] == ["calendar-setup"]: return caldav.setup()
    if sys.argv[1:2] == ["calendar-remove"] and len(sys.argv) < 4: return caldav.remove(*sys.argv[2:])
    if sys.argv[1:2] == ["todo"] and sys.argv[2:]: return core.Tasks().add(" ".join(sys.argv[2:]))
    if sys.argv[1:2] == ["weather"] and sys.argv[2:]: return extras.set_place(sys.argv[2:])
    if sys.argv[1:2] in (["habit"], ["countdown"], ["book"], ["note"]) and sys.argv[2:]: return extras.add(sys.argv[1], sys.argv[2:])
    if len(sys.argv) > 1: sys.exit("use: cc-notch [discord-setup | mail-setup | mail-remove [address] | calendar-setup | calendar-remove [name] | todo <something to do> | weather <town> | weather off | habit <name> | countdown <name> <date> | book <title> | note <text>]")
    if sys.platform == "darwin": import plat_mac as system
    elif sys.platform == "win32": import plat_win as system
    else: import plat_linux as system
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtCore import QTimer
    from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent, QQmlContext

    signal.signal(signal.SIGINT, signal.SIG_DFL); signal.signal(signal.SIGTERM, signal.SIG_DFL)
    system.prepare()
    app = QGuiApplication(sys.argv); app.setApplicationName("cc-notch"); app.setDesktopFileName("cc-notch")
    app.setQuitOnLastWindowClosed(False)  # it hides for a moment when it moves to another screen
    problem = system.check(app)
    if problem: sys.exit(problem)
    conf, work = core.Config(), core.Worker()
    parts = {"Discord": core.Discord(work, system.discord_paths), **system.build(work, conf), "Focus": core.Focus(conf, system.chime), "Tasks": core.Tasks(), "Calendar": caldav.Agenda(work, conf, getattr(system, "politely", None) and (lambda show: system.politely(conf, show))), "Config": conf}
    parts["Store"] = store.Store(work, parts["Tools"].copy, parts["Tools"].dropFile)
    parts["Shots"] = shots.Shots(work, conf, parts["Tools"], parts["Store"])
    parts["Updates"] = update.Updates(work, HERE)
    parts["Things"] = extras.Things(work, conf); parts["PC"] = pc.PC(work, system); parts["Grab"] = grab.Grab(work, parts["Tools"]); parts["Rooms"] = rooms.Rooms(work); parts["Tasks"].chime = lambda: system.chime(conf["focus_chime"])
    parts["Desk"] = widgets.Desk(conf, parts, system)
    engine = QQmlApplicationEngine(); engine.addImportPath(str(HERE / "ui" / system.UI))
    for name, part in parts.items(): engine.rootContext().setContextProperty(name, part)
    main_qml = QUrl.fromLocalFile(str(HERE / "ui" / system.UI / "Main.qml")); engine.load(main_qml)
    if not engine.rootObjects(): sys.exit(1)
    window = engine.rootObjects()[0]
    core.put_on(window, system.pick_screen(app, conf)); window.show()  # a Wayland panel stays on the screen it first appears on
    parts["Shape"].calling = lambda: parts["Discord"].inCall; parts["Discord"].changed.connect(parts["Shape"].follow)
    parts["Shape"].attach(window); window.reshape()
    copies = {}  # screen: (window, its Shape, what keeps them), for a notch on every screen
    def spread():
        main = parts["Shape"]; want = [n for n in main.screens if n != main.name()] if conf["screen"] == "*" else []
        for n in [n for n in copies if n not in want]: w, s, _ = copies.pop(n); s.leave(); w.hide(); w.deleteLater(); s.deleteLater()
        for n in want:
            if n in copies: continue
            s = main.another(n); s.calling = main.calling; ctx = QQmlContext(engine.rootContext(), engine); ctx.setContextProperty("Shape", s)  # it sees its own Shape, and the rest as the first one does
            c = QQmlComponent(engine, main_qml); w = c.create(ctx)
            if w is None: print(c.errorString(), file=sys.stderr); continue
            where = s.where() if hasattr(s, "where") else None; core.put_on(w, where or app.primaryScreen()); w.show(); s.attach(w); w.reshape(); copies[n] = (w, s, (ctx, c))
    parts["Discord"].changed.connect(lambda: [s.follow() for _, s, _ in copies.values()])
    for sig in (app.screenAdded, app.screenRemoved): sig.connect(lambda _: QTimer.singleShot(800, spread))  # once the screen has settled
    spread()
    if parts["Desk"].drawn: engine.load(QUrl.fromLocalFile(str(HERE / "ui" / "Desktop.qml")))
    elif hasattr(system, "Widgets"): parts["Widgets"] = system.Widgets(parts["Desk"])
    opened = {}
    def show(name):
        """The Tools tab's windows (Draw, Board, Week, Find) are made the first time they're asked for; closing only hides one."""
        from shiboken6 import isValid
        w = opened.get(name)
        if w is None or not isValid(w):
            c = QQmlComponent(engine, QUrl.fromLocalFile(str(HERE / "ui" / f"{name}.qml"))); w = c.create()
            if w is None: print(f"{name}.qml:", c.errorString(), file=sys.stderr, flush=True); return
            opened[name] = w
        w.show(); w.raise_(); w.requestActivate()
    parts["Rooms"].show = show
    def apply(key):  # the rest is read from Config as it's needed
        if key == "lyrics": parts["Music"].setLyrics(conf[key])
        elif key == "message_apps": parts["Messages"].listenFor(conf[key])
        elif key in ("screenshots", "hidden_tabs"): parts["Shots"].apply()
        elif key in ("screen", "edge", "position", "over_fullscreen", "call_over_fullscreen"): parts["Shape"].arrange(); [s.arrange() for _, s, _ in copies.values()]; key == "screen" and spread()
        elif key == "focus_chime": system.chime(conf[key])
        elif key in ("focus_minutes", "focus_sprints", "sprint_minutes", "sprint_break") and not parts["Focus"].started: parts["Focus"].reset()
        elif key in ("mail_shown", "gmail_primary"): parts["Mail"].checkNow()
        tune()
    def tune():  # for the parts that don't have the settings themselves
        parts["Music"].lead = conf["lyric_shift"] / 1000; parts["Messages"].keep, parts["Messages"].polite = conf["message_keep"], conf["respect_dnd"]
        parts["Tools"].clip_keep = conf["clip_keep"]; sound.Bands.mood = conf["bars_mood"]
    tune(); conf.edited.connect(apply); conf.watch()
    code = app.exec(); del engine  # the interface goes before the objects it reads
    sys.exit(code)

if __name__ == "__main__": main()
