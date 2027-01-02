"""The Tools tab's windows: the drawing, the mood board, the week and finding a file keep what they should, and take only what they should."""
import datetime, json, os, stat, time, unittest
from pathlib import Path
from PySide6.QtCore import QUrl
from test_core import Base, core, until
import rooms

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 100
class RoomsTest(Base):
    def setUp(self): super().setUp(); self.r = rooms.Rooms(core.Worker()); self.shown = []; self.r.show = self.shown.append
    def file(self, name, data=PNG): core.STATE.mkdir(parents=True, exist_ok=True); p = core.STATE / name; p.write_bytes(data); return QUrl.fromLocalFile(str(p)).toString()
    def test_only_its_own_windows_open(self):
        for n in ("Draw", "Board", "Week", "Find", "../Notch", "Main"): self.r.open(n)
        self.assertEqual(self.shown, ["Draw", "Board", "Week", "Find"])
    def test_the_drawing_is_kept(self):
        self.assertEqual(json.loads(self.r.drawing()), {}); d = {"paper": "dark", "strokes": [{"c": "white", "w": 3, "p": [1, 2, 3, 4]}]}
        self.r.keepDrawing(json.dumps(d)); self.r.keepDrawing("not json"); self.r.keepDrawing("[1]")
        self.assertEqual(json.loads(rooms.Rooms(core.Worker()).drawing()), d); self.assertEqual(stat.S_IMODE(os.stat(core.STATE / "drawing.json").st_mode), 0o600)
    def test_the_board_takes_pictures_only(self):
        self.r.dropOnBoard([self.file("a.png"), self.file("b.txt", b"hello"), self.file("c.png", b"not really a png"), "just words"])
        self.assertEqual(len(self.r.board), 1); self.assertIn("Copy a picture", self.r.note); p = self.r.board[0]; kept = rooms.folder() / p["file"]
        self.assertEqual(kept.read_bytes(), PNG); self.assertEqual(stat.S_IMODE(kept.stat().st_mode), 0o600)
        self.r.placeOnBoard(p["id"], 10**9, -10**9, 1); q = rooms.Rooms(core.Worker()).board[0]; self.assertEqual((q["x"], q["y"], q["w"]), (20000, -2000, 60))
        self.r.takeOffBoard(p["id"]); self.assertEqual(self.r.board, []); self.assertFalse(kept.exists())
    def test_a_link_to_a_picture(self):
        self.pictures = {"https://example.com/p.png": PNG, "https://example.com/page": b"<html>"}
        self.r.dropOnBoard(["https://example.com/p.png"]); until(lambda: self.r.board); self.r.dropOnBoard(["https://example.com/page"]); until(lambda: "isn't a picture" in self.r.note); self.assertEqual(len(self.r.board), 1)
    def test_the_week(self):
        self.r.plan("2027-01-04", "gym"); self.r.plan("2027-01-04", "09:30 stand-up"); self.r.plan("not a day", "x"); self.r.plan("2027-01-05", "   ")
        self.assertEqual([(p["day"], p["time"], p["text"]) for p in self.r.week], [("2027-01-04", "09:30", "stand-up"), ("2027-01-04", "", "gym")])
        gym = self.r.week[1]["id"]; self.r.movePlan(gym, "2027-01-06"); self.r.movePlan(gym, "../x"); self.assertEqual(self.r.week[1]["day"], "2027-01-06")
        self.r.pictureForPlan(gym, [self.file("g.png")]); self.r.pictureForPlan(gym, [self.file("g.txt", b"hi")]); pic = self.r.week[1]["picture"]; self.assertTrue((rooms.folder() / pic).exists())
        self.r.pictureForPlan(gym, [self.file("h.png")]); self.assertFalse((rooms.folder() / pic).exists())  # the old one goes
        self.r.dropPlan(gym); self.assertEqual(len(rooms.Rooms(core.Worker()).week), 1); self.assertEqual(list(rooms.folder().iterdir()), [])
    def test_finding_a_file(self):
        core.STATE.mkdir(parents=True, exist_ok=True); home = core.STATE / "home"; (home / "Documents").mkdir(parents=True); (home / ".secret").mkdir(); (home / "Documents/Holiday Plan.pdf").write_text("x"); (home / ".secret/holiday plan.txt").write_text("x"); (home / "plan holiday.md").write_text("x")
        found = rooms.search(home, ["holiday", "plan"], time.monotonic() + 5); self.assertEqual(sorted(f["name"] for f in found), ["Holiday Plan.pdf", "plan holiday.md"])  # not in hidden folders
        self.assertEqual([f["where"] for f in found if f["name"].endswith("pdf")], ["Documents"])
        opened = []; real = core.launch; self.addCleanup(setattr, core, "launch", real); core.launch = lambda *a: opened.append(a); self.r.openFound("/etc/passwd"); self.assertEqual(opened, [])

if __name__ == "__main__": unittest.main()
