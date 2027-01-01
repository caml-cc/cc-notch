"""Draws the notch in each state with made-up content, so a UI change can be looked at without installing.
   python tests/preview.py [mac|linux] [folder]     mac works anywhere; linux needs KDE's Kirigami"""
import os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); SRC = Path(__file__).resolve().parent.parent / "src"; sys.path.insert(0, str(SRC))
import core
from PySide6.QtCore import Property, QObject, QTimer, QEventLoop, QUrl, Slot
from PySide6.QtGui import QColor, QGuiApplication, QIcon
from PySide6.QtQuick import QQuickView
system = sys.argv[1] if len(sys.argv) > 1 else "mac"; folder = Path(sys.argv[2] if len(sys.argv) > 2 else "preview"); folder.mkdir(parents=True, exist_ok=True)
core.STATE = core.CONF = Path(tempfile.mkdtemp())
app = QGuiApplication(sys.argv[:1]); QIcon.setThemeSearchPaths(["/usr/share/icons", *QIcon.themeSearchPaths()]); QIcon.setThemeName("breeze-dark"); work = core.Worker()
class Messages(core.MessagesBase): AVAILABLE = system == "linux"
class Call(core.Discord):
    def dial(self): pass  # stay off the real Discord
class ShapeStub(QObject):
    @Slot(int, int, int, int)
    def set(self, *a): pass
D, M, S, T = Call(work, lambda: []), core.MusicBase(work, False), Messages(), core.ToolsBase(work)
parts = {"Discord": D, "Music": M, "Messages": S, "Tools": T, "Shape": ShapeStub(), "Config": core.DEFAULTS}
view = QQuickView(); view.engine().addImportPath(str(SRC / "ui" / system))
for k, v in parts.items(): view.rootContext().setContextProperty(k, v)
cut = (180, 32) if system == "mac" else (0, 0)
view.setColor(QColor("#5d7286")); view.setInitialProperties({"cutWidth": cut[0], "cutHeight": cut[1], "pointer": False}); view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
view.resize(680, 460); view.setSource(QUrl.fromLocalFile(str(SRC / "ui" / "Notch.qml"))); view.show(); root = view.rootObject()
if root is None: sys.exit("\n".join(e.toString() for e in view.errors()))
def shot(name):
    loop = QEventLoop(); QTimer.singleShot(550, loop.quit); loop.exec(); view.grabWindow().save(str(folder / f"{name}.png")); print(folder / f"{name}.png")
def face(i, n, **k): return {"id": i, "name": n, "avatar": "", "mute": False, "deaf": False, "speaking": False, **k}

D._status = "ready"; D.changed.emit(); shot("idle")
M.update("Night Drive", "Example Artist", "", 214, True); M.moved(62); M.words = [(0, "first made-up line"), (70, "second made-up line")]; shot("music")
D.channel_id, D._channel, D._people = "1", "Late night", [face("111", "circuit", mute=True), face("222", "Noor", speaking=True), face("333", "Sami", deaf=True)]; D._mute = True; D.changed.emit(); shot("call")
if S.AVAILABLE: S.add({"app": "Telegram", "title": "Noor", "text": "Are you on tonight?", "time": "21:04", "entry": ""}); S.arrived.emit(); shot("peek"); root.setProperty("peek", False)
root.setProperty("open", True); shot("open-music")
if S.AVAILABLE: root.setProperty("tab", 1); shot("open-messages")
T._clips = ["git push origin main", "https://example.com/some/long/link"]; T.clipsChanged.emit(); root.setProperty("tab", 2); shot("open-clipboard")
T.addFiles([(Path(__file__).resolve().parent.parent / "README.md").as_uri(), "file:///nowhere/holiday.png"]); root.setProperty("tab", 3); shot("open-shelf")
T._vol, T._wifi, T._ssid = .58, "enabled", "Home"; T.changed.emit(); root.setProperty("tab", 4); shot("open-controls")
D.leave_state(); D._status = "connect"; D.changed.emit(); root.setProperty("tab", 0); shot("open-connect")
os._exit(0)
