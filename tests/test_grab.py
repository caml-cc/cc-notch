"""The Tools tab: a video or its sound from a pasted link, with its progress; videos for editing; cleaning up."""
import os, subprocess, time, unittest
from pathlib import Path
from PySide6.QtCore import QUrl
from test_core import Base, core, until
import grab

class FakePopen:
    """Stands in for yt-dlp: says what it's told to say, line by line."""
    said, code, last = [], 0, None
    def __init__(self, args, **k): FakePopen.last = args; self.stdout = iter(FakePopen.said); self.returncode = None
    def wait(self): return FakePopen.code
    def terminate(self): pass

class GrabTest(Base):
    def setUp(self):
        super().setUp(); self.tools = core.ToolsBase(core.Worker()); self.conf = core.Config(); self.g = grab.Grab(core.Worker(), self.tools, self.conf)
        for mod, name, fake in ((grab, "ytdlp", lambda: ["yt-dlp"]), (subprocess, "Popen", FakePopen)):
            real = getattr(mod, name); self.addCleanup(setattr, mod, name, real); setattr(mod, name, fake)
    def test_only_a_link_counts(self):
        for text, want in (("https://example.com/a?b=1", "https://example.com/a?b=1"), ("  http://x.example/v  ", "http://x.example/v"), ("file:///etc/passwd", ""), ("see https://example.com", ""), ("https://a b", ""), ("javascript:alert(1)", "")): self.assertEqual(grab.link(text), want, text)
        self.g.save("not a link", "video"); self.assertEqual(self.g.state, "failed"); self.assertIn("isn't a link", self.g.error)
    def test_best_quality(self):
        into = Path("/x"); video, sound = grab.asks(["yt-dlp"], "video", into, True), grab.asks(["yt-dlp"], "sound", into, True)
        self.assertIn("bv*+ba/b", video); self.assertEqual(sound[sound.index("--audio-format") + 1], "best"); self.assertEqual(sound[sound.index("--audio-quality") + 1], "0")
        self.assertNotIn("-x", grab.asks(["yt-dlp"], "sound", into, False))  # without ffmpeg the sound stays as it came
    def test_a_download_shows_how_far_it_is(self):
        out = core.own(self.conf, "Downloads") / "Made_up.mp4"; out.write_bytes(b"v"); moved = []; self.g.moved.connect(moved.append)
        FakePopen.said, FakePopen.code = ["[youtube] abc: Downloading", "[download]  10.0% of 5MiB", "[download]  80.0% of 5MiB", "[download] 100% of 5MiB", "[download]   5.0% of 1MiB", "[download] 100% of 1MiB", f"@@file {out}"], 0
        real = grab.shutil.which; self.addCleanup(setattr, grab.shutil, "which", real); grab.shutil.which = lambda n, path=None: "/usr/bin/" + n
        self.g.save("https://video.example.com/v", "video"); self.assertEqual(self.g.state, "working"); until(lambda: self.g.state == "done")
        self.assertEqual(FakePopen.last[-2:], ["--", "https://video.example.com/v"])  # the link can't pass for an option
        self.assertEqual([round(m, 3) for m in moved], [.05, .4, .5, .525, .99]); self.assertEqual(self.tools.shelf[0]["name"], "Made_up.mp4"); self.assertEqual(self.g.file, "Made_up.mp4")
        self.assertEqual(out.parent, Path(self.conf["folder"]) / "Downloads")
    def test_a_failure_says_why_simply_with_the_details(self):
        FakePopen.said, FakePopen.code = ["[youtube] abc: Downloading webpage", "ERROR: [youtube] abc: Private video. Sign in if you've been granted access to this video"], 1
        self.g.save("https://video.example.com/v", "sound"); until(lambda: self.g.state == "failed")
        self.assertEqual(self.g.error, "That video is private"); self.assertIn("Downloading webpage", self.g.details); self.g.dismiss(); self.assertEqual(self.g.state, "")
        self.assertEqual(grab.plainly(["ERROR: [generic] Some odd thing happened"]), "Some odd thing happened")
    def test_programs_are_found_where_login_apps_don_t_look(self):
        asked = []; real = grab.shutil.which; self.addCleanup(setattr, grab.shutil, "which", real)
        grab.shutil.which = lambda n, path=None: asked.append(path) or ("/opt/homebrew/bin/" + n if path and "/opt/homebrew/bin" in path.split(grab.os.pathsep) else None)
        self.assertEqual(grab.find("ffmpeg"), "/opt/homebrew/bin/ffmpeg" if grab.sys.platform != "win32" else None); self.assertIsNone(asked[0])  # the usual PATH first
        self.assertEqual(grab.asks(["yt-dlp"], "video", Path("/x"), "/opt/homebrew/bin/ffmpeg")[1:3], ["--ffmpeg-location", "/opt/homebrew/bin/ffmpeg"])
    def test_needs_yt_dlp(self): grab.ytdlp = lambda: None; self.g.save("https://video.example.com/v", "video"); self.assertIn("yt-dlp", self.g.error)
    def test_cleaning_up(self):
        cache = core.STATE / "cache"; (cache / "cc-notch").mkdir(parents=True); (cache / "app/x").mkdir(parents=True); (cache / "app/x/f").write_bytes(b"x" * 100); (cache / "loose").write_bytes(b"x" * 50)
        self.assertEqual(grab.sweep(cache, keep=("cc-notch",)), 150); self.assertEqual([p.name for p in cache.iterdir()], ["cc-notch"])
        real = grab.junk; self.addCleanup(setattr, grab, "junk", real); grab.junk = lambda: ([cache], None); (cache / "more").write_bytes(b"x" * 70)
        self.g.measureJunk(); until(lambda: self.g.junkSize.get("caches") == 70); self.g.clean(); self.assertTrue(self.g.confirming); self.assertTrue((cache / "more").exists())  # asks first
        self.g.clean(); until(lambda: not (cache / "more").exists()); until(lambda: "freed" in self.g.note)
    def test_for_editing_needs_ffmpeg_and_a_video(self):
        real = grab.shutil.which; self.addCleanup(setattr, grab.shutil, "which", real); grab.shutil.which = lambda n, path=None: None; core.STATE.mkdir(parents=True, exist_ok=True); v = core.STATE / "clip.mov"; v.write_bytes(b"v")
        self.g.forEditing(QUrl.fromLocalFile(str(core.STATE / "notes.txt")).toString()); self.assertEqual(self.g.note, ""); self.g.forEditing(QUrl.fromLocalFile(str(v)).toString()); self.assertIn("ffmpeg", self.g.note)

if __name__ == "__main__": unittest.main()
