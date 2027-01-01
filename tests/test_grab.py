"""The Tools tab: downloads from the copied link, videos for editing, the drive and cleaning up."""
import os, subprocess, time, unittest
from pathlib import Path
from PySide6.QtCore import QUrl
from test_core import Base, core, until
import grab

PNG = b"\x89PNG" + b"x" * 20000
class GrabTest(Base):
    def setUp(self):
        super().setUp(); self.tools = core.ToolsBase(core.Worker()); self.tools.writeClip = lambda t: None; self.g = grab.Grab(core.Worker(), self.tools)
        self.home = core.STATE / "home"; self.home.mkdir(parents=True); real = grab.downloads; self.addCleanup(setattr, grab, "downloads", real); grab.downloads = lambda: self.home / "Downloads/cc-notch"
    def copy(self, text): self.tools._clips = [text]; self.tools.clipsChanged.emit()
    def test_only_a_link_counts(self):
        for text, want in (("https://example.com/a?b=1", "https://example.com/a?b=1"), ("  http://x.example/v  ", "http://x.example/v"), ("file:///etc/passwd", ""), ("see https://example.com", ""), ("https://a b", ""), ("javascript:alert(1)", "")): self.assertEqual(grab.link(text), want, text)
        self.copy("not a link"); self.assertEqual(self.g.copied, ""); self.g.save("video"); self.assertEqual(self.g.note, "Copy a link first")
    def test_a_page_s_pictures(self):
        page = b'<img src="/big.png"><img data-src="https://cdn.example.com/small.png"><img srcset="/a.png 1x, /b.jpg 2x"><meta property="og:image" content="https://example.com/big.png"><img src="javascript:x">'
        self.pictures = {"https://example.com/page": page, "https://example.com/big.png": PNG, "https://cdn.example.com/small.png": b"\x89PNG tiny", "https://example.com/a.png": PNG, "https://example.com/b.jpg": b"\xff\xd8" + b"y" * 20000}
        into = self.home / "pics"; n = grab.pictures("https://example.com/page", into); self.assertEqual(n, 3); self.assertEqual(sorted(p.name for p in into.iterdir()), ["01.png", "02.png", "03.jpg"])
    def test_videos_need_yt_dlp(self):
        real = grab.ytdlp; self.addCleanup(setattr, grab, "ytdlp", real); grab.ytdlp = lambda: None; self.copy("https://video.example.com/v"); self.g.save("video"); self.assertIn("yt-dlp", self.g.note)
        ran = []; grab.ytdlp = lambda: ["yt-dlp"]; out = self.home / "Downloads/cc-notch/Made_up.mp4"
        real_run = subprocess.run; self.addCleanup(setattr, subprocess, "run", real_run)
        def fake(args, **k): ran.append(args); out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(b"v"); return subprocess.CompletedProcess(args, 0, str(out) + "\n", "")
        subprocess.run = fake; self.g.save("sound"); until(lambda: self.tools.shelf); self.assertEqual(self.tools.shelf[0]["name"], "Made_up.mp4"); self.assertEqual(ran[0][-2:], ["--", "https://video.example.com/v"])  # the link can't pass for an option
        self.assertTrue("-x" in ran[0] or "bestaudio[ext=m4a]/bestaudio" in ran[0])
        subprocess.run = lambda args, **k: subprocess.CompletedProcess(args, 1, "", "ERROR: Unsupported URL\n"); self.g.save("video"); until(lambda: "Unsupported URL" in self.g.note)
    def test_the_drive_and_cleaning_up(self):
        (self.home / "big").mkdir(); (self.home / "big/f").write_bytes(b"x" * 5000); (self.home / "small").mkdir(); (self.home / "small/f").write_bytes(b"x" * 10)
        self.assertEqual([(f["name"], f["size"]) for f in grab.sizes(self.home, time.monotonic() + 5)][:2], [("big", 5000), ("small", 10)])
        cache = self.home / "cache"; (cache / "cc-notch").mkdir(parents=True); (cache / "app/x").mkdir(parents=True); (cache / "app/x/f").write_bytes(b"x" * 100); (cache / "loose").write_bytes(b"x" * 50)
        self.assertEqual(grab.sweep(cache, keep=("cc-notch",)), 150); self.assertEqual([p.name for p in cache.iterdir()], ["cc-notch"])
        real = grab.junk; self.addCleanup(setattr, grab, "junk", real); grab.junk = lambda: ([cache], None); (cache / "more").write_bytes(b"x" * 70)
        self.g.measureJunk(); until(lambda: self.g.junkSize.get("caches") == 70); self.g.clean(); self.assertTrue(self.g.confirming); self.assertTrue((cache / "more").exists())  # asks first
        self.g.clean(); until(lambda: not (cache / "more").exists()); until(lambda: "freed" in self.g.note)
        opened = []; real_launch = core.launch; self.addCleanup(setattr, core, "launch", real_launch); core.launch = lambda *a: opened.append(a); self.g.openFolder("/etc"); self.assertEqual(opened, [])  # only inside home
    def test_for_editing_needs_ffmpeg_and_a_video(self):
        real = grab.shutil.which; self.addCleanup(setattr, grab.shutil, "which", real); grab.shutil.which = lambda n: None; v = self.home / "clip.mov"; v.write_bytes(b"v")
        self.g.forEditing(QUrl.fromLocalFile(str(self.home / "notes.txt")).toString()); self.assertEqual(self.g.note, ""); self.g.forEditing(QUrl.fromLocalFile(str(v)).toString()); self.assertIn("ffmpeg", self.g.note)

if __name__ == "__main__": unittest.main()
