"""Windows of their own, opened from the Tools tab: an endless page to draw on, and a mood board of pictures, which also has a widget.
The board's pictures and saved drawings go in the notch's folder (core.own); where each picture sits on the board is in board.json, and the drawing in drawing.json, both mode 600."""
import html, json, random, re, threading, time, urllib.parse, uuid
from pathlib import Path
from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
import core

PICTURE = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
def kind(data): return ".png" if data[:4] == b"\x89PNG" else ".jpg" if data[:2] == b"\xff\xd8" else ".gif" if data[:3] == b"GIF" else ".webp" if data[8:12] == b"WEBP" else None

def pictures_at(url, page):
    """The pictures a web page stands for: a Pinterest board's newest pins (from its feed), or else the page's own picture for sharing (a pin, an article)."""
    bits = urllib.parse.urlsplit(url); host = (bits.hostname or "").lower(); parts = [p for p in bits.path.split("/") if p]
    if re.search(r"(^|\.)pinterest\.[a-z.]+$", host) and len(parts) == 2 and parts[0] not in ("pin", "search", "ideas", "today"):
        try: feed = core.http_bytes(f"https://{host}/{parts[0]}/{parts[1]}.rss").decode("utf-8", "replace")
        except OSError: feed = ""
        found = re.findall(r"""<img[^>]+src=["'](https://i\.pinimg\.com/[^"']+)""", html.unescape(feed))
        if found: return list(dict.fromkeys(u.replace("/236x/", "/736x/") for u in found))[:24]  # a bigger size than the feed's
    text = page[:2_000_000].decode("utf-8", "replace")
    m = re.search(r"""<meta[^>]+?(?:property|name)=["'](?:og:image|twitter:image)["'][^>]+?content=["']([^"']+)""", text, re.I) or re.search(r"""<meta[^>]+?content=["']([^"']+)["'][^>]+?(?:property|name)=["']og:image["']""", text, re.I)
    return [urllib.parse.urljoin(url, html.unescape(m[1]))] if m else []

class Rooms(QObject):
    changed = Signal(); told = Signal()  # told: the board's widget has something new
    def __init__(self, work, conf):
        super().__init__(); self.work, self.conf, self.show = work, conf, lambda name: None  # show: cc_notch.py opens the window
        self._board, self._note, self.turn, self.unsaved, self.writing = self.read("board", []), "", 0, None, threading.Lock()
    def read(self, name, empty):
        v = core.read_json(core.STATE / f"{name}.json", empty); return v if isinstance(v, type(empty)) else empty
    def write(self, name, value):
        core.write_private(core.STATE / f"{name}.json", value); self.changed.emit()
        if name == "board": self.told.emit()
    def folder(self): return core.own(self.conf, "Mood board")
    note = Property(str, lambda s: s._note, notify=changed)
    def say(self, note): self._note = note; self.changed.emit()
    @Slot(str)
    def open(self, name):
        if name in ("Draw", "Board"): self.show(name)

    # ---- the drawing: strokes, each a colour, a width and its points, and the paper
    @Slot(result=str)
    def drawing(self): return json.dumps(self.read("drawing", {}))
    @Slot(str)
    def keepDrawing(self, text):
        try: d = json.loads(text)
        except ValueError: return
        if not isinstance(d, dict) or len(text) > 20_000_000: return
        first = self.unsaved is None; self.unsaved = d
        if first: self.work.run(self.write_drawing, lambda r: None)  # off the interface thread: a big drawing takes a while to write
    def write_drawing(self):
        """Writes the newest drawing it was given; ones given while it writes wait for the next round."""
        with self.writing:
            while self.unsaved is not None:
                d, self.unsaved = self.unsaved, None; core.write_private(core.STATE / "drawing.json", d)
    @Slot(QObject)
    def saveImage(self, grabbed):
        """The drawing as a picture, in Drawings in the notch's folder, which is then opened."""
        to = core.own(self.conf, "Drawings"); f = to / time.strftime("Drawing %Y-%m-%d %H.%M.%S.png")
        if grabbed.saveToFile(str(f)): core.launch(str(to))

    # ---- the mood board: pictures anywhere on a big page
    board = Property("QVariantList", lambda s: [{**p, "url": QUrl.fromLocalFile(str(s.folder() / p["file"])).toString()} for p in s._board], notify=changed)
    def put(self, data, ext):
        name = uuid.uuid4().hex[:12] + ext; (self.folder() / name).write_bytes(data)
        n = len(self._board); self._board.append({"id": name, "file": name, "x": 40 + n % 6 * 240, "y": 90 + n // 6 % 4 * 270, "w": 220}); self.write("board", self._board)
    @Slot()
    def pasteToBoard(self):
        """What was copied, only when Paste is pressed: a picture, a picture's file, or a link to a picture, a pin or a Pinterest board."""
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
                if p.is_file() and p.suffix.lower() in PICTURE and p.stat().st_size < 40_000_000 and (k := kind(p.read_bytes()[:16])): self.put(p.read_bytes(), k)
            elif re.fullmatch(r"https?://\S{3,2000}", u): self.fetch(u)
            else: self.say("Copy a picture, or a link to a picture, a pin or a Pinterest board")
    def fetch(self, url):
        self.say("Getting it…")
        def go():
            data = core.http_bytes(url)
            if kind(data): return [data]
            got = []
            for address in pictures_at(url, data)[:24]:
                try: more = core.http_bytes(address)
                except OSError: continue
                if kind(more): got.append(more)
            return got
        def done(r):
            if isinstance(r, Exception) or not r: return self.say("Nothing to put there. Copy the picture itself, or a pin's link")
            for data in r: self.put(data, kind(data))
            self.say("")
        self.work.run(go, done)
    @Slot(str, int, int, int)
    def placeOnBoard(self, id, x, y, w):
        for p in self._board:
            if p["id"] == id: p.update(x=max(-2000, min(20000, x)), y=max(-2000, min(20000, y)), w=max(60, min(2000, w)))
        self.write("board", self._board)
    @Slot(str)
    def takeOffBoard(self, id):
        for p in self._board:
            if p["id"] == id: (self.folder() / p["file"]).unlink(missing_ok=True)
        self._board = [p for p in self._board if p["id"] != id]; self.write("board", self._board)

    # ---- the board's widget: the newest pictures, or others each time "next" is pressed
    def look(self):
        have = [p for p in self._board if (self.folder() / p["file"]).exists()]
        pick = random.Random(self.turn).sample(have, min(5, len(have))) if self.turn else have[-5:][::-1]
        return {"items": [QUrl.fromLocalFile(str(self.folder() / p["file"])).toString() for p in pick], "count": len(have)}
    def do(self, what):
        if what == "open": self.show("Board")
        elif what == "next": self.turn += 1; self.told.emit()
