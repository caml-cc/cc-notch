"""Screenshots finding their way to the shelf, in a folder of our own."""
import os, plistlib, time, unittest
from pathlib import Path
from unittest import mock
from test_core import Base, core, until
import shots
from PySide6.QtCore import QEventLoop, QTimer, QUrl

def rest(ms): loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()
class Store: _linked, _jobs = {}, {}

class ShotsTest(Base):
    def setUp(self):
        super().setUp(); self.place = Path(self.dir.name) / "Desk top"; self.place.mkdir(); self.store = Store(); self.store._linked, self.store._jobs = {}, {}; self.heard = []
    def start(self):
        c = core.Config(); self.t = core.ToolsBase(core.Worker()); s = shots.Shots(core.Worker(), c, self.t, self.store); self.c = c
        s.folder, s.is_shot = lambda: self.place, lambda p: "shot" in p; s.arrived.connect(lambda n, u: self.heard.append(n)); self.addCleanup(lambda: (s.soon.stop(), s.slow.stop())); self.s = s
        until(lambda: s.place or not self.place.exists()); rest(60); return s
    def names(self): return [f["name"] for f in self.t.shelf]
    def test_new_ones_only(self):
        old = self.place / "shot old.png"; old.write_bytes(b"x"); os.utime(old, (1, 1)); self.start()
        (self.place / ".shot hidden.png").write_bytes(b"x"); (self.place / "notes.txt").write_bytes(b"x"); (self.place / "shot #1 100%.png").write_bytes(b"x")
        until(lambda: self.heard); self.assertEqual((self.names(), self.heard), (["shot #1 100%.png"],) * 2); self.assertFalse(self.t.shelf[0]["gone"]); self.assertTrue(self.t.shelf[0]["strict"].endswith("/Desk%20top/shot%20%231%20100%25.png"))
        self.t.dropFile(self.t.shelf[0]["url"]); old.write_bytes(b"edited"); (self.place / "shot #1 100%.png").write_bytes(b"edited"); rest(1200); self.assertEqual(self.names(), [])
    def test_waits_for_the_whole_file(self):
        self.start(); f = self.place / "shot.png"; f.write_bytes(b"")
        for i in range(4): rest(300); f.write_bytes(b"x" * (i + 1)); self.assertEqual(self.heard, [])
        until(lambda: self.heard)
    def test_keeps_five_and_the_linked(self):
        self.start(); self.t.addFiles([(self.place / "mine.txt").as_uri()])
        for i in range(8):
            f = self.place / f"shot{i}.png"; f.write_bytes(b"x"); os.utime(f, (time.time() + i, time.time() + i))
            if i == 0: self.store._linked[QUrl.fromLocalFile(str(f)).toString()] = ["id"]
        until(lambda: self.heard); self.assertEqual(self.names(), [f"shot{i}.png" for i in (7, 6, 5, 4, 3, 0)] + ["mine.txt"])
        (self.place / "shot6.png").unlink(); until(lambda: "shot6.png" not in self.names()); self.assertIn("mine.txt", self.names())
        self.assertEqual((core.STATE / "shots.json").stat().st_mode & 0o777, 0o600)
    def test_off_and_on(self):
        self.start(); self.c.set("screenshots", False); self.s.apply(); (self.place / "shot1.png").write_bytes(b"x"); rest(600); self.assertEqual(self.names(), [])
        os.utime(self.place / "shot1.png", (time.time() - 9,) * 2); self.c.set("screenshots", True); self.s.apply(); rest(100); (self.place / "shot2.png").write_bytes(b"x"); until(lambda: self.heard); self.assertEqual(self.names(), ["shot2.png"])
    def test_folder_appears_later(self):
        self.place.rmdir(); self.start(); self.place.mkdir(); (self.place / "shot.png").write_bytes(b"x"); self.s.look(); until(lambda: self.heard)
    def test_not_allowed(self):
        s = self.start()
        def no(): raise PermissionError(1, "Operation not permitted")
        s.folder = no; s.look(); until(lambda: s.note); s.folder = lambda: self.place; s.look(); until(lambda: not s.note)
    def test_where_they_are_saved(self):
        home = Path(self.dir.name)
        with mock.patch.dict(os.environ, {"HOME": str(home), "XDG_CONFIG_HOME": str(home / "c")}):
            self.assertEqual(shots.mac_folder(), home / "Desktop"); p = home / "Library/Preferences"; p.mkdir(parents=True)
            (p / "com.apple.screencapture.plist").write_bytes(plistlib.dumps({"location": "~/Shots"}, fmt=plistlib.FMT_BINARY)); self.assertEqual(shots.mac_folder(), home / "Shots")
            self.assertEqual(shots.linux_folder().name, "Screenshots"); self.assertTrue(shots.linux_shot("/a/anything.png")); self.assertFalse(shots.linux_shot("/a/x.txt"))
            (home / "c").mkdir(); (home / "c/spectaclerc").write_text("[ImageSave]\nimageFilenameTemplate=Shot_<yyyy>\nimageSaveLocation[$e]=file://$HOME/My%20Pics/\n")
            self.assertEqual(shots.linux_folder(), home / "My Pics"); self.assertTrue(shots.linux_shot("/a/Shot_2027.png")); self.assertFalse(shots.linux_shot("/a/cat.png"))

if __name__ == "__main__": unittest.main()
