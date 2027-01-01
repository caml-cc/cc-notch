#!/usr/bin/env python3
"""cc-notch: a notch for KDE Plasma, macOS and Windows. Run with no arguments to start it."""
import signal, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import caldav, core, mail, shots, sound, store, update, widgets

USE = "use: cc-notch [discord-setup | discord-time | mail-setup | mail-remove [address] | calendar-setup | calendar-remove [name] | todo <something to do>]"

def main():
    core.move_old_settings()
    if sys.argv[1:] == ["discord-setup"]: return core.discord_setup()
    if sys.argv[1:] == ["mail-setup"]: return mail.setup()
    if sys.argv[1:2] == ["mail-remove"] and len(sys.argv) < 4: return mail.remove(*sys.argv[2:])
    if sys.argv[1:] == ["calendar-setup"]: return caldav.setup()
    if sys.argv[1:2] == ["calendar-remove"] and len(sys.argv) < 4: return caldav.remove(*sys.argv[2:])
    if sys.argv[1:2] == ["todo"] and sys.argv[2:]: return core.Tasks().add(" ".join(sys.argv[2:]))
    if sys.argv[1:] != ["discord-time"] and len(sys.argv) > 1: sys.exit(USE)
    if sys.platform == "darwin": import plat_mac as system
    elif sys.platform == "win32": import plat_win as system
    else: import plat_linux as system
    if sys.argv[1:] == ["discord-time"]: import calltime; return calltime.main(system.discord_paths)
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine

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
    parts["Desk"] = widgets.Desk(conf, parts, system)
    engine = QQmlApplicationEngine(); engine.addImportPath(str(HERE / "ui" / system.UI))
    for name, part in parts.items(): engine.rootContext().setContextProperty(name, part)
    engine.load(QUrl.fromLocalFile(str(HERE / "ui" / system.UI / "Main.qml")))
    if not engine.rootObjects(): sys.exit(1)
    window = engine.rootObjects()[0]
    core.put_on(window, system.pick_screen(app, conf)); window.show()  # a Wayland panel stays on the screen it first appears on
    parts["Shape"].attach(window); window.reshape()
    if parts["Desk"].drawn: engine.load(QUrl.fromLocalFile(str(HERE / "ui" / "Desktop.qml")))
    elif hasattr(system, "Widgets"): parts["Widgets"] = system.Widgets(parts["Desk"])
    def apply(key):  # the rest is read from Config as it's needed
        if key == "lyrics": parts["Music"].setLyrics(conf[key])
        elif key == "message_apps": parts["Messages"].listenFor(conf[key])
        elif key in ("screenshots", "hidden_tabs"): parts["Shots"].apply()
        elif key in ("screen", "edge", "position", "over_fullscreen"): parts["Shape"].arrange()
        elif key == "focus_chime": system.chime(conf[key])
        elif key == "focus_minutes" and not parts["Focus"].started: parts["Focus"].reset()
        elif key in ("mail_shown", "gmail_primary"): parts["Mail"].checkNow()
        tune()
    def tune():  # for the parts that don't have the settings themselves
        parts["Music"].lead = conf["lyric_shift"] / 1000; parts["Messages"].keep, parts["Messages"].polite = conf["message_keep"], conf["respect_dnd"]
        parts["Tools"].clip_keep = conf["clip_keep"]; sound.Bands.mood = conf["bars_mood"]
    tune(); conf.edited.connect(apply); conf.watch()
    code = app.exec(); del engine  # the interface goes before the objects it reads
    sys.exit(code)

if __name__ == "__main__": main()
