"""The Tools tab's drawing window: only it opens, and the drawing is kept as it should be."""
import json, os, stat, unittest
from test_core import Base, core, until
import rooms

class RoomsTest(Base):
    def setUp(self): super().setUp(); self.conf = core.Config(); self.r = rooms.Rooms(core.Worker(), self.conf); self.shown = []; self.r.show = self.shown.append
    def test_only_its_own_windows_open(self):
        for n in ("Draw", "Board", "Week", "Find", "../Notch", "Main"): self.r.open(n)
        self.assertEqual(self.shown, ["Draw"])
    def test_the_drawing_is_kept(self):
        self.assertEqual(json.loads(self.r.drawing()), {}); d = {"paper": "dark", "strokes": [{"c": "white", "w": 3, "p": [1, 2, 3, 4]}]}
        self.r.keepDrawing(json.dumps(d)); self.r.keepDrawing("not json"); self.r.keepDrawing("[1]")
        until(lambda: (core.STATE / "drawing.json").exists() and not self.r.unsaved); self.assertEqual(json.loads(rooms.Rooms(core.Worker(), self.conf).drawing()), d); self.assertEqual(stat.S_IMODE(os.stat(core.STATE / "drawing.json").st_mode), 0o600)
    def test_the_old_mood_board_s_places_are_forgotten(self):
        core.write_private(core.STATE / "board.json", [{"id": "a", "file": "a.png"}]); rooms.Rooms(core.Worker(), self.conf); self.assertFalse((core.STATE / "board.json").exists())

if __name__ == "__main__": unittest.main()
