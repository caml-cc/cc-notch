"""Draws the notch in each state with made-up content, so a UI change can be looked at without installing.
   python tests/preview.py [mac|linux|windows] [folder]     mac and windows work anywhere; linux needs KDE's Kirigami"""
import json, os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); SRC = Path(__file__).resolve().parent.parent / "src"; sys.path.insert(0, str(SRC))
import caldav, core, extras, grab, mail, pc, rooms, shots, sound, store, update, widgets
from PySide6.QtCore import Property, QObject, QTimer, QEventLoop, QUrl, Slot
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QImage, QLinearGradient, QPainter
from PySide6.QtQuick import QQuickView
system = sys.argv[1] if len(sys.argv) > 1 else "mac"; folder = Path(sys.argv[2] if len(sys.argv) > 2 else "preview"); folder.mkdir(parents=True, exist_ok=True)
core.STATE = core.CONF = Path(tempfile.mkdtemp())
app = QGuiApplication(sys.argv[:1]); QIcon.setThemeSearchPaths(["/usr/share/icons", *QIcon.themeSearchPaths()]); QIcon.setThemeName("breeze-dark"); work = core.Worker()
class Messages(core.MessagesBase): AVAILABLE = system != "mac"
class Call(core.Discord):
    def dial(self): pass  # stay off the real Discord
class ShapeStub(QObject):
    screens = Property("QVariantList", lambda s: ["DP-1", "HDMI-A-1"], constant=True)
    desk = Property(bool, lambda s: True, constant=True); inFull = Property(bool, lambda s: False, constant=True)
    @Slot(int, int, int, int)
    def set(self, *a): pass
    @Slot(bool)
    def type(self, on): pass
C = core.Config(); E = mail.MailBase(work, C); E.timer.stop()
D, M, S, T = Call(work, lambda: []), core.MusicBase(work, False), Messages(), core.ToolsBase(work)
parts = {"Discord": D, "Music": M, "Messages": S, "Tools": T, "Shape": ShapeStub(), "Sound": sound.SoundBase(), "Config": C, "Mail": E, "Focus": core.Focus(C), "Tasks": core.Tasks(), "Store": store.Store(work, lambda text: None, T.dropFile)}
shots.Shots.folder = staticmethod(lambda: core.STATE / "nowhere"); parts["Shots"] = shots.Shots(work, C, T, parts["Store"])
parts["Updates"] = update.Updates(work, core.STATE); G = parts["Calendar"] = caldav.Agenda(work, C); G.timer.stop(); G.tick = lambda: None
class Here: settle = staticmethod(lambda win: None) if system != "linux" else None
parts["PC"] = pcs = pc.PC(work, type("Sys", (), {"__name__": "plat_linux", "night": staticmethod(lambda on=None, before=None: False), "turbo": staticmethod(lambda on=None, before=None: True)})()); parts["Grab"] = Gr = grab.Grab(work, T); parts["Rooms"] = R = rooms.Rooms(work); parts["Things"] = Th = extras.Things(work, C); Th.sky.stop(); Th.folder = lambda: core.CONF / "prints"
parts["Desk"] = widgets.Desk(C, parts, Here)
view = QQuickView(); view.engine().addImportPath(str(SRC / "ui" / system))
for k, v in parts.items(): view.rootContext().setContextProperty(k, v)
cut = (180, 32) if system == "mac" else (0, 0)
view.setColor(QColor("#5d7286")); view.setInitialProperties({"cutWidth": cut[0], "cutHeight": cut[1], "pointer": False}); view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
view.resize(680, 460); view.setSource(QUrl.fromLocalFile(str(SRC / "ui" / "Notch.qml"))); view.show(); root = view.rootObject()
if root is None: sys.exit("\n".join(e.toString() for e in view.errors()))
def shot(name):
    loop = QEventLoop(); QTimer.singleShot(550, loop.quit); loop.exec(); view.grabWindow().save(str(folder / f"{name}.png")); print(folder / f"{name}.png")
def cards(names, suffix=""):
    """The widgets for the desktop, each as its own picture."""
    for kind in names:
        v = QQuickView(); v.setColor(QColor("#5d7286")); v.setInitialProperties({"kind": kind, "now": None if suffix == "-away" else json.loads(parts["Desk"].text(kind)), "font": "Inter"}); v.setSource(QUrl.fromLocalFile(str(SRC / "ui" / "Card.qml"))); v.show()
        loop = QEventLoop(); QTimer.singleShot(350, loop.quit); loop.exec(); v.grabWindow().save(str(folder / f"widget-{kind}{suffix}.png")); print(folder / f"widget-{kind}{suffix}.png"); v.close()
def face(i, n, **k): return {"id": i, "name": n, "avatar": "", "mute": False, "deaf": False, "speaking": False, **k}

cards(widgets.KINDS, "-empty"); cards(["music"], "-away"); D._status = "ready"; D.changed.emit(); shot("idle")
cover = QImage(200, 200, QImage.Format.Format_RGB32); q = QPainter(cover); g = QLinearGradient(0, 0, 200, 200); g.setColorAt(0, QColor("#e8a05c")); g.setColorAt(.5, QColor("#d2455f")); g.setColorAt(1, QColor("#40204f")); q.fillRect(cover.rect(), g); q.end(); cover.save(str(core.CONF / "cover.png"))
M.update("Night Drive", "Example Artist", (core.CONF / "cover.png").as_uri(), 214, True); M.moved(62); M.words = [(0, "first made-up line"), (70, "second made-up line")]; shot("music"); root.setProperty("open", True); shot("open-music-alone"); root.setProperty("open", False)
D.channel_id, D._channel, D._people = "1", "Late night", [face("111", "circuit", mute=True), face("222", "Noor", speaking=True), face("333", "Sami", deaf=True)]; D._mute = True; D.changed.emit(); shot("call")
if S.AVAILABLE: S.add({"app": "Telegram", "title": "Noor", "text": "Are you on tonight?", "time": "21:04", "entry": ""}); S.arrived.emit(); shot("peek"); root.setProperty("peek", False)
A, B = (mail.Account({"address": a, "host": "x", "password": "x"}) for a in ("you@example.com", "work@example.org")); A.status = B.status = "ready"; A.unread, A.fresh, B.unread = 2, {3}, 1; A.items = [
    {"uid": 3, "title": "Noor", "text": "Tickets for Saturday", "time": "21:10", "at": 3, "account": "you@example.com", "id": "a"}, {"uid": 2, "title": "Example Shop", "text": "Your parcel is on its way, and this subject line is long enough that it has to be cut off somewhere", "time": "18:02", "at": 1, "account": "you@example.com", "id": "b"}]; B.items = [
    {"uid": 1, "title": "Sami", "text": "Re: notes", "time": "19:30", "at": 2, "account": "work@example.org", "id": "c"}]; E.all = [A, B]; E._news = A.items[:1]; E.changed.emit(); shot("mail-closed"); E.arrived.emit(); shot("mail-peek"); root.setProperty("peek", False)
root.setProperty("open", True); root.setProperty("tab", 7); shot("open-call"); root.setProperty("tab", 0); shot("open-music")
if S.AVAILABLE: root.setProperty("tab", 1); shot("open-messages")
E.tick = lambda: None; root.setProperty("tab", 5); shot("open-mail"); B.status = "refused"; E.changed.emit(); shot("open-mail-refused"); i = B.items, A.items; B.items = A.items = []; E.changed.emit(); shot("open-mail-refused-empty"); B.status = "ready"; E.changed.emit(); shot("open-mail-none"); B.items, A.items = i; E.changed.emit()
T._clips = ["git push origin main", "https://example.com/some/long/link"]; T.clipsChanged.emit(); root.setProperty("tab", 2); shot("open-clipboard")
T.addFiles([(Path(__file__).resolve().parent.parent / "README.md").as_uri(), "file:///nowhere/holiday.png"]); root.setProperty("tab", 3); shot("open-shelf")
U = parts["Store"]; U._jobs = {T.shelf[0]["url"]: "sending", T.shelf[1]["url"]: "done"}; U._busy = True; U._note = ""; U.changed.emit(); shot("open-shelf-link")
U._jobs, U._busy, U._status, U._note = {}, False, "missing", store.MISSING; U.changed.emit(); shot("open-shelf-missing"); U._status, U._note = "setup", store.EMPTY; U.changed.emit(); shot("open-shelf-setup"); U._note = ""; U.changed.emit()
root.setProperty("open", False); U.finished.emit("Link copied", "README.md"); shot("link-peek"); root.setProperty("peek", False); root.setProperty("open", True)
T.putFirst((core.CONF / "cover.png").as_uri()); root.setProperty("tab", 3); shot("open-shelf-picture"); root.setProperty("open", False); parts["Shots"].arrived.emit("Screenshot 2027-01-01 at 21.04.11.png", (core.CONF / "cover.png").as_uri()); shot("screenshot-peek"); root.setProperty("peek", False); root.setProperty("open", True)
T._vol, T._wifi, T._ssid = .58, "enabled", "Home"; T.changed.emit(); root.setProperty("tab", 4); shot("open-controls")
T._outputs = [{"id": "1", "name": "Built-in Speakers", "on": False}, {"id": "2", "name": "Made-up Headphones", "on": True}, {"id": "3", "name": "A display with a name so long that it has to be cut off somewhere", "on": False}]; T._inputs = [{"id": "4", "name": "Built-in Microphone", "on": True}]; T._hears = True; T.soundsChanged.emit(); shot("open-controls-quiet")
fixed = system == "mac"; T._players = [{"id": str(i), "name": n, "volume": -1.0 if fixed else v, "muted": m} for i, (n, v, m) in enumerate((("Spotify", .8, False), ("Discord", 1, False), ("Firefox", .35, True)))]; T.soundsChanged.emit(); shot("open-controls-apps")
panel = next(iter(root.findChildren(QObject, "controls")), None); panel and panel.setProperty("choosing", "Output"); shot("open-controls-choosing"); panel and panel.setProperty("choosing", "")
F, K = parts["Focus"], parts["Tasks"]; root.setProperty("tab", 8); shot("open-focus"); F.toggle(); F.ends -= 395; F.tick(); shot("open-focus-running")
root.setProperty("tab", 9); shot("open-todo-empty"); [K.add(x) for x in ("book the dentist", "18:30 gym", "water the plants")]; K.toggle(K.items[0]["id"]); shot("open-todo")
T._clips = ["https://video.example.com/watch?v=made-up"]; T.clipsChanged.emit(); Gr._junk = {"caches": 2.4e9, "bin": 3.1e8}; Gr._drive = [{"name": "Free", "size": 120e9, "total": 500e9, "path": ""}, {"name": "Videos", "size": 84e9, "path": "/x"}, {"name": "Games", "size": 61e9, "path": "/x"}, {"name": "Downloads", "size": 12e9, "path": "/x"}, {"name": ".cache", "size": 3.2e9, "path": "/x"}]; Gr._note = "Saved to Downloads, and on the shelf"; Gr.changed.emit()
root.setProperty("tab", 11); shot("open-tools"); Gr.sure = True; Gr.changed.emit(); shot("open-tools-sure"); Gr.sure = False
root.setProperty("tab", 10); shot("open-calendar-empty"); W = caldav.Account({"name": "you@cloud.example.com", "url": "x", "user": "", "password": ""}); W.status = "ready"; W.calendars = [{"id": i, "name": n, "colour": c} for i, n, c in (("a", "Personal", "#30d158"), ("b", "Work", "#ff9f0a"), ("c", "Birthdays", ""))]
noon = caldav.window(1)[0]; W.events = [{"uid": t, "start": noon + a * 3600, "end": noon + b * 3600, "whole": w, "title": t, "place": p, "calendar": c} for t, a, b, w, p, c in (("Sami's birthday", 0, 24, True, "", "c"), ("Running late", 0, 23.99, False, "", "a"), ("Dentist", 33, 34, False, "12 Example Street", "a"), ("Planning, with a title that goes on for so long that it can't fit", 38, 39.5, False, "Room 2 on the far side of the building", "b"), ("Trip", 72, 144, True, "", "a"))]
G.all = [W]; G.show(); G.changed.emit(); shot("open-calendar"); G._news = [{"app": "Calendar", "title": "Dentist", "text": "In 10 minutes · 12 Example Street"}]; G.changed.emit(); root.setProperty("open", False); G.arrived.emit(); shot("calendar-peek"); root.setProperty("peek", False); root.setProperty("open", True)
Th.weather = {"temp": 7, "high": 9, "low": 2, "words": "Partly cloudy", "icon": "weather-few-clouds", "unit": "°C"}
for h in ("Stretch", "Read 20 pages", "No phone in bed"): Th.do("habits", "add", h)
for i, hb in enumerate(Th.d["habits"]): hb["days"] = [(Th.day - __import__("datetime").timedelta(n)).isoformat() for n in range(7) if (n + i) % 3]
for c in ("Trip to the coast in 30 days", "Exam in 12 days", "Sami's birthday in 64 days"): Th.do("countdown", "add", c)
Th.do("water", "add", ""); Th.do("water", "add", ""); Th.do("water", "add", ""); Th.do("notes", "set", "Call the landlord about the heating\nBuy more coffee\nThe film on Friday starts at 8"); C.set("book_covers", False)
Th.do("reading", "add", "A Made-up Novel About the Sea"); Th.do("reading", "add", "Another Book"); Th.d["reading"][0]["author"] = "Example Author"; Th.d["reading"][0]["cover"] = (core.CONF / "cover.png").as_uri()
Th.d["place"] = {"name": "Example Town", "lat": 0, "lon": 0}
for i, hb in enumerate(Th.d["habits"]): hb["days"] = [(Th.day - __import__("datetime").timedelta(n)).isoformat() for n in range(7) if (n + i) % 3]
(core.CONF / "prints").mkdir(exist_ok=True); [cover.save(str(core.CONF / "prints" / f"p{i}.png")) for i in range(3)]; Th.save(*extras.KINDS)
cards(widgets.KINDS); D.leave_state(); D._status = "connect"; D.changed.emit(); root.setProperty("tab", 7); shot("open-connect")
def find(item, test): return next(filter(None, [item if test(item) else None, *(find(c, test) for c in item.childItems())]), None)
setup = find(root, lambda i: i.property("mailWords") is not None); root.setProperty("tab", 6)
for i, name in enumerate(("place", "look", "content", "alerts", "mail", "calendar", "widgets", "advanced", "update")): setup.setProperty("page", i); shot(f"settings-{name}")
V = parts["Updates"]; V._version = "Version b48e97d, 2027-01-01"; V._branch, V._branches = "features", ["features", "main", "unstable"]; V.set("latest", "This is the newest version."); shot("settings-update-latest"); V.set("new", "", ["A made-up improvement", "A fix with a title so long that it can't fit on one line of this page and is cut off at the end of the row", "Another", "One more", "And this", "The last"]); shot("settings-update-new")
V.set("new", "Files in /home/someone/projects/cc-notch were changed, so git left it as it was.", ["A made-up improvement"]); shot("settings-update-trouble")
deep = find(setup, lambda i: i.property("sure") is not None and i.property("groups") is not None)
setup.setProperty("page", 7)
for i, g in enumerate([g["name"].lower() for g in C.advanced] + ["all"]): deep.setProperty("group", i); shot(f"advanced-{g}")
setup.setProperty("page", 0); C.set("accent", "#f0a04b"); C.set("edge", "bottom"); C.set("position", 0); view.setInitialProperties({}); root.setProperty("cutWidth", 0); root.setProperty("cutHeight", 0); shot("bottom-left-open"); root.setProperty("open", False); shot("bottom-left-closed")
root.setProperty("open", True); root.setProperty("tab", 9); root.setProperty("typing", True); shot("open-todo-typing"); root.setProperty("typing", False); root.setProperty("open", False); M.show(); D.changed.emit(); shot("closed-focus"); F.finished.emit(); shot("focus-peek")
C.set("edge", "top"); C.set("position", 50); root.setProperty("open", True); root.setProperty("tab", 6); setup.setProperty("page", 4); B.status = "refused"; E.changed.emit(); shot("settings-mail-refused"); E.all = []; E.changed.emit(); shot("settings-mail-empty")
def room(name, w, h):
    """The Tools tab's own windows, with made-up contents."""
    from PySide6.QtQml import QQmlComponent
    c = QQmlComponent(view.engine(), QUrl.fromLocalFile(str(SRC / "ui" / f"{name}.qml"))); win = c.create()
    if win is None: sys.exit(c.errorString())
    win.resize(w, h); loop = QEventLoop(); QTimer.singleShot(700, loop.quit); loop.exec(); win.grabWindow().save(str(folder / f"room-{name.lower()}.png")); print(folder / f"room-{name.lower()}.png"); win.close()
import math, datetime
R.keepDrawing(json.dumps({"paper": "blueprint", "strokes": [{"c": "white", "w": 3, "p": [v for t in range(60) for v in (200 + t * 8, 300 + 80 * math.sin(t / 6))]}, {"c": "#ffd166", "w": 9, "p": [v for t in range(40) for v in (500 + 90 * math.cos(t / 6.3), 420 + 90 * math.sin(t / 6.3))]}]}))
for i, col in enumerate(("#d2455f", "#e8a05c", "#2f7bf6", "#1f9d55", "#8a4fd8")):
    img = QImage(300, 200 + 60 * (i % 3), QImage.Format.Format_RGB32); img.fill(QColor(col)); img.save(str(core.STATE / f"p{i}.png")); R.dropOnBoard([QUrl.fromLocalFile(str(core.STATE / f"p{i}.png")).toString()])
monday = datetime.date.today() - datetime.timedelta(datetime.date.today().weekday())
for d, t in ((0, "09:30 stand-up"), (0, "gym"), (2, "18:00 dinner with Noor"), (4, "ship the update"), (5, "10am market")): R.plan(str(monday + datetime.timedelta(d)), t)
R.pictureForPlan(R.week[2]["id"], [QUrl.fromLocalFile(str(core.STATE / "p2.png")).toString()])
R._found = [{"name": "holiday-plan.pdf", "path": "/x", "where": "Documents", "folder": False}, {"name": "holiday photos", "path": "/x", "where": "Pictures", "folder": True}]; R.changed.emit()
room("Draw", 1100, 720); room("Board", 1100, 720); room("Week", 1180, 640); room("Find", 640, 460)
sys.stdout.flush(); os._exit(0)
