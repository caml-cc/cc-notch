"""A window of its own, opened from the Tools tab: an endless page to draw on. The drawing is kept in drawing.json, mode 600; saved pictures of it go in the notch's folder (core.own)."""
import json, threading, time
from PySide6.QtCore import QObject, Slot
import core

class Rooms(QObject):
    def __init__(self, work, conf):
        super().__init__(); self.work, self.conf, self.show = work, conf, lambda name: None  # show: cc_notch.py opens the window
        self.unsaved, self.writing = None, threading.Lock()
        (core.STATE / "board.json").unlink(missing_ok=True)  # where the mood board, now gone, had its pictures; the pictures themselves are the user's, in the notch's folder
    def read(self, name, empty):
        v = core.read_json(core.STATE / f"{name}.json", empty); return v if isinstance(v, type(empty)) else empty
    @Slot(str)
    def open(self, name):
        if name == "Draw": self.show(name)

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
