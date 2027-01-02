"""The Tools tab's windows: the drawing and the mood board keep what they should, and take only what they should."""
import json, os, stat, unittest
from pathlib import Path
from PySide6.QtCore import QUrl
from test_core import Base, core, until
import rooms

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 100
class RoomsTest(Base):
    def setUp(self): super().setUp(); self.conf = core.Config(); self.r = rooms.Rooms(core.Worker(), self.conf); self.shown = []; self.r.show = self.shown.append
    def file(self, name, data=PNG): core.STATE.mkdir(parents=True, exist_ok=True); p = core.STATE / name; p.write_bytes(data); return QUrl.fromLocalFile(str(p)).toString()
    def test_only_its_own_windows_open(self):
        for n in ("Draw", "Board", "Week", "Find", "../Notch", "Main"): self.r.open(n)
        self.assertEqual(self.shown, ["Draw", "Board"])
    def test_the_drawing_is_kept(self):
        self.assertEqual(json.loads(self.r.drawing()), {}); d = {"paper": "dark", "strokes": [{"c": "white", "w": 3, "p": [1, 2, 3, 4]}]}
        self.r.keepDrawing(json.dumps(d)); self.r.keepDrawing("not json"); self.r.keepDrawing("[1]")
        until(lambda: (core.STATE / "drawing.json").exists() and not self.r.unsaved); self.assertEqual(json.loads(rooms.Rooms(core.Worker(), self.conf).drawing()), d); self.assertEqual(stat.S_IMODE(os.stat(core.STATE / "drawing.json").st_mode), 0o600)
    def test_the_board_takes_pictures_only_into_the_notch_s_folder(self):
        self.r.dropOnBoard([self.file("a.png"), self.file("b.txt", b"hello"), self.file("c.png", b"not really a png"), "just words"])
        self.assertEqual(len(self.r.board), 1); self.assertIn("Copy a picture", self.r.note); p = self.r.board[0]; kept = self.r.folder() / p["file"]
        self.assertEqual(kept.read_bytes(), PNG); self.assertEqual(kept.parent, Path(self.conf["folder"]) / "Mood board")
        self.r.placeOnBoard(p["id"], 10**9, -10**9, 1); q = rooms.Rooms(core.Worker(), self.conf).board[0]; self.assertEqual((q["x"], q["y"], q["w"]), (20000, -2000, 60))
        self.r.takeOffBoard(p["id"]); self.assertEqual(self.r.board, []); self.assertFalse(kept.exists())
    def test_links_pins_and_pinterest_boards(self):
        pin = b'<html><meta property="og:image" content="https://i.pinimg.com/736x/aa/pin.jpg"></html>'
        feed = b'<rss><item><description>&lt;img src="https://i.pinimg.com/236x/bb/one.jpg"&gt;</description></item><item><description>&lt;img src="https://i.pinimg.com/236x/cc/two.jpg"&gt;</description></item></rss>'
        jpg = b"\xff\xd8" + b"y" * 50
        self.pictures = {"https://example.com/p.png": PNG, "https://example.com/page": b"<html>", "https://www.pinterest.com/pin/123/": pin, "https://i.pinimg.com/736x/aa/pin.jpg": jpg,
                         "https://www.pinterest.com/someone/ideas-board/": b"<html>", "https://www.pinterest.com/someone/ideas-board.rss": feed, "https://i.pinimg.com/736x/bb/one.jpg": jpg, "https://i.pinimg.com/736x/cc/two.jpg": jpg}
        self.r.dropOnBoard(["https://example.com/p.png"]); until(lambda: len(self.r.board) == 1)
        self.r.dropOnBoard(["https://example.com/page"]); until(lambda: "Nothing to put there" in self.r.note)
        self.r.dropOnBoard(["https://www.pinterest.com/pin/123/"]); until(lambda: len(self.r.board) == 2)
        self.r.dropOnBoard(["https://www.pinterest.com/someone/ideas-board/"]); until(lambda: len(self.r.board) == 4)
    def test_the_widget(self):
        for n in range(7): self.r.dropOnBoard([self.file(f"{n}.png")])
        told = []; self.r.told.connect(lambda: told.append(1)); a = self.r.look(); self.assertEqual((len(a["items"]), a["count"]), (5, 7))
        self.r.do("next"); self.assertEqual(len(told), 1); self.assertEqual(len(self.r.look()["items"]), 5); self.r.do("open"); self.assertEqual(self.shown, ["Board"])

if __name__ == "__main__": unittest.main()
