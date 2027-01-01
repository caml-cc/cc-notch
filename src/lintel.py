#!/usr/bin/env python3
"""Lintel: a notch for KDE Plasma and macOS. Run with no arguments to start it."""
import signal, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import core

def main():
    if sys.argv[1:] == ["discord-setup"]: return core.discord_setup()
    if len(sys.argv) > 1: sys.exit("use: lintel [discord-setup]")
    if sys.platform == "darwin": import plat_mac as system
    else: import plat_linux as system
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine

    signal.signal(signal.SIGINT, signal.SIG_DFL); signal.signal(signal.SIGTERM, signal.SIG_DFL)
    system.prepare()
    app = QGuiApplication(sys.argv); app.setApplicationName("lintel"); app.setDesktopFileName("lintel")
    problem = system.check(app)
    if problem: sys.exit(problem)
    conf = {**core.DEFAULTS, **core.read_json(core.CONF / "config.json", {})}
    work = core.Worker()
    parts = {"Discord": core.Discord(work, system.discord_paths), **system.build(work, conf), "Config": conf}
    engine = QQmlApplicationEngine(); engine.addImportPath(str(HERE / "ui" / system.UI))
    for name, part in parts.items(): engine.rootContext().setContextProperty(name, part)
    engine.setInitialProperties({"screen": next((s for s in app.screens() if s.name() == conf["screen"]), app.primaryScreen())})
    engine.load(QUrl.fromLocalFile(str(HERE / "ui" / system.UI / "Main.qml")))
    if not engine.rootObjects(): sys.exit(1)
    window = engine.rootObjects()[0]; parts["Shape"].attach(window); window.reshape()
    code = app.exec(); del engine  # the interface goes before the objects it reads
    sys.exit(code)

if __name__ == "__main__": main()
