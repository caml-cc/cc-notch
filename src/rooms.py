"""Windows of their own, opened from the Tools tab: an endless page to draw on, a mood board of pictures, a week of plans, and finding a file by its name.
What's in them is saved in the state folder (drawing.json, board.json, week.json, and the pictures in board/), mode 600, and goes nowhere."""
import json, os, re, time, uuid
from pathlib import Path
from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage
import core

PICTURE = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
def search(home, words, deadline, most=40):
    found = []
    for root, dirs, files in os.walk(home):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "Library", "AppData", "__pycache__")]
        for name in dirs + files:
            low = name.lower()
            if all(w in low for w in words):
                p = os.path.join(root, name); found.append({"name": name, "path": p, "where": os.path.relpath(root, home) if root != str(home) else "", "folder": name in dirs})
                if len(found) >= most: return found
        if time.monotonic() > deadline: break
    return sorted(found, key=lambda f: (not f["name"].lower().startswith(words[0]), len(f["name"])))

def folder(): f = core.STATE / "board"; f.mkdir(parents=True, exist_ok=True, mode=0o700); return f

class Rooms(QObject):
    changed = Signal()
    def __init__(self, work):
        super().__init__(); self.work, self.show = work, lambda name: None  # show: cc_notch.py opens the window
        self._board, self._week, self._note, self._found, self.asked = self.read("board", []), self.read("week", []), "", [], 0
    def read(self, name, empty):
        v = core.read_json(core.STATE / f"{name}.json", empty); return v if isinstance(v, type(empty)) else empty
    def write(self, name, value): core.write_private(core.STATE / f"{name}.json", value); self.changed.emit()
    note = Property(str, lambda s: s._note, notify=changed)
    @Slot(str)
    def open(self, name):
        if name in ("Draw", "Board", "Week", "Find"): self.show(name)

    # ---- the drawing: strokes, each a colour, a width and its points, and the paper
    @Slot(result=str)
    def drawing(self): return json.dumps(self.read("drawing", {}))
    @Slot(str)
    def keepDrawing(self, text):
        try: d = json.loads(text)
        except ValueError: return
        if isinstance(d, dict) and len(text) < 20_000_000: core.write_private(core.STATE / "drawing.json", d)
    @Slot(QObject)
    def saveImage(self, grabbed):
        """The drawing as a picture, in Downloads/cc-notch, opened in the folder."""
        import grab
        to = grab.downloads(); to.mkdir(parents=True, exist_ok=True); f = to / time.strftime("Drawing %Y-%m-%d %H.%M.%S.png")
        if grabbed.saveToFile(str(f)): core.launch(str(to))

    # ---- the mood board: pictures anywhere on a big page
    board = Property("QVariantList", lambda s: [{**p, "url": QUrl.fromLocalFile(str(folder() / p["file"])).toString()} for p in s._board], notify=changed)
    def put(self, data, kind):
        name = uuid.uuid4().hex[:12] + kind; (folder() / name).write_bytes(data); (folder() / name).chmod(0o600)
        n = len(self._board); self._board.append({"id": name, "file": name, "x": 40 + n % 6 * 240, "y": 90 + n // 6 % 4 * 270, "w": 220}); self.write("board", self._board)
    @staticmethod
    def kind(data): return ".png" if data[:4] == b"\x89PNG" else ".jpg" if data[:2] == b"\xff\xd8" else ".gif" if data[:3] == b"GIF" else ".webp" if data[8:12] == b"WEBP" else None
    @Slot()
    def pasteToBoard(self):
        """What was copied: a picture, a picture's file, or a link to one, from any browser or app."""
        clip = QGuiApplication.clipboard(); mime = clip.mimeData(); self._note = ""
        if mime is not None and mime.hasImage():
            img = clip.image(); path = core.STATE / "paste.png"
            if not img.isNull() and img.save(str(path)): self.put(path.read_bytes(), ".png"); path.unlink(); return
        if mime is not None and mime.hasUrls(): return self.dropOnBoard([u.toString() for u in mime.urls()])
        self.dropOnBoard([clip.text().strip()])
    @Slot("QVariantList")
    def dropOnBoard(self, urls):
        for u in urls[:20]:
            u = str(u).strip(); q = QUrl(u)
            if q.isLocalFile():
                p = Path(q.toLocalFile())
                if p.is_file() and p.suffix.lower() in PICTURE and p.stat().st_size < 40_000_000 and (k := self.kind(p.read_bytes()[:16])): self.put(p.read_bytes(), k)
            elif re.fullmatch(r"https?://\S+", u):
                def got(data, u=u):
                    k = self.kind(data) if isinstance(data, bytes) else None
                    if k: self.put(data, k)
                    else: self._note = "That link isn't a picture. Copy the picture itself, or its address"; self.changed.emit()
                self.work.run(lambda u=u: core.http_bytes(u), got)
            else: self._note = "Copy a picture or a picture's address first"; self.changed.emit()
    @Slot(str, int, int, int)
    def placeOnBoard(self, id, x, y, w):
        for p in self._board:
            if p["id"] == id: p.update(x=max(-2000, min(20000, x)), y=max(-2000, min(20000, y)), w=max(60, min(2000, w)))
        self.write("board", self._board)
    @Slot(str)
    def takeOffBoard(self, id):
        for p in self._board:
            if p["id"] == id: (folder() / p["file"]).unlink(missing_ok=True)
        self._board = [p for p in self._board if p["id"] != id]; self.write("board", self._board)

    # ---- finding a file: every word has to be in its name; the home folder only, without hidden folders, for a few seconds at most
    found = Property("QVariantList", lambda s: s._found, notify=changed)
    @Slot(str)
    def find(self, words):
        self.asked += 1; n = self.asked; words = words.lower().split()
        if not words: self._found = []; self.changed.emit(); return
        self.work.run(lambda: search(Path.home(), words, time.monotonic() + 4), lambda r: n == self.asked and isinstance(r, list) and (setattr(self, "_found", r), self.changed.emit()))
    @Slot(str)
    def openFound(self, path):
        p = Path(path)
        if p.exists() and p.resolve().is_relative_to(Path.home().resolve()): core.launch(str(p))
    @Slot(str)
    def showFound(self, path):
        p = Path(path)
        if p.exists() and p.resolve().is_relative_to(Path.home().resolve()): core.launch(str(p.parent))

    # ---- the week: plans on days, each with a time if it starts with one, and a picture if one was dropped on it
    week = Property("QVariantList", lambda s: [{**p, "url": QUrl.fromLocalFile(str(folder() / p["picture"])).toString() if p.get("picture") else ""} for p in s._week], notify=changed)
    @Slot(str, str)
    def plan(self, day, text):
        text = re.sub(r"\s+", " ", text).strip()[:200]
        if not text or not re.fullmatch(r"\d{4}-\d\d-\d\d", day): return
        at, words = core.reminder(text); when = time.strftime("%H:%M", time.localtime(at)) if at else ""
        self._week.append({"id": uuid.uuid4().hex, "day": day, "text": words if at else text, "time": when, "picture": ""}); self._week.sort(key=lambda p: (p["day"], p["time"] or "99")); self.write("week", self._week)
    @Slot(str, str)
    def movePlan(self, id, day):
        if re.fullmatch(r"\d{4}-\d\d-\d\d", day):
            for p in self._week:
                if p["id"] == id: p["day"] = day
            self._week.sort(key=lambda p: (p["day"], p["time"] or "99")); self.write("week", self._week)
    @Slot(str)
    def dropPlan(self, id):
        for p in self._week:
            if p["id"] == id and p.get("picture"): (folder() / p["picture"]).unlink(missing_ok=True)
        self._week = [p for p in self._week if p["id"] != id]; self.write("week", self._week)
    @Slot(str, "QVariantList")
    def pictureForPlan(self, id, urls):
        p = Path(QUrl(str(urls[0])).toLocalFile()) if urls else None
        if not p or not p.is_file() or p.suffix.lower() not in PICTURE or p.stat().st_size > 40_000_000: return
        data = p.read_bytes(); k = self.kind(data[:16])
        if not k: return
        name = uuid.uuid4().hex[:12] + k; (folder() / name).write_bytes(data)
        for plan in self._week:
            if plan["id"] == id:
                if plan.get("picture"): (folder() / plan["picture"]).unlink(missing_ok=True)
                plan["picture"] = name
        self.write("week", self._week)
