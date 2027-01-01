"""Shared code against a fake Discord. Run: python -m unittest discover tests"""
import json, os, sys, tempfile, time, unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent / "src")]
import core
from fake_discord import FakeDiscord
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication
app = QGuiApplication.instance() or QGuiApplication([])

def until(cond, ms=4000):
    end = time.monotonic() + ms / 1000
    while not cond():
        if time.monotonic() > end: raise AssertionError("timed out")
        loop = QEventLoop(); QTimer.singleShot(15, loop.quit); loop.exec()

class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup); d = Path(self.dir.name)
        core.CONF, core.STATE = d / "conf", d / "state"; self.http = []; self.reply = {}
        real = core.http_json; self.addCleanup(setattr, core, "http_json", real)
        def fake(url, form=None): self.http.append((url, form)); return self.reply
        core.http_json = fake

class DiscordTest(Base):
    def start(self, creds):
        core.write_private(core.CONF / "discord.json", creds); path = os.path.join(self.dir.name, "discord-ipc-0")
        self.fake = FakeDiscord(path); self.addCleanup(self.fake.close)
        self.d = core.Discord(core.Worker(), lambda: [path]); self.addCleanup(lambda: (self.d.retry.stop(), self.d.sock.abort()))
    def cmds(self): return [k for k, _, _ in self.fake.log]
    def test_never_asks_until_connect_is_pressed(self):
        self.start({"client_id": "1", "client_secret": "s"}); until(lambda: self.d.status == "connect"); self.assertNotIn("AUTHORIZE", self.cmds())
        self.reply = {"access_token": "tok", "refresh_token": "ref"}; self.d.connectNow(); until(lambda: self.d.inCall)
        self.assertEqual(self.http[0][1]["redirect_uri"], core.REDIRECT)
        f = core.CONF / "discord.json"; self.assertEqual(json.loads(f.read_text())["access_token"], "tok"); self.assertEqual(f.stat().st_mode & 0o777, 0o600)
    def test_call_controls(self):
        self.start({"client_id": "1", "client_secret": "s", "access_token": "tok"}); until(lambda: self.d.inCall)
        self.assertEqual([p["name"] for p in self.d.people], ["circuit", "Noor", "Sami"]); self.assertTrue(self.d.people[2]["mute"])
        until(lambda: any(e == "SPEAKING_STOP" for _, e, _ in self.fake.log)); self.fake.event("SPEAKING_START", {"channel_id": "900", "user_id": "222"}); until(lambda: self.d.people[1]["speaking"])
        self.fake.event("SPEAKING_STOP", {"channel_id": "900", "user_id": "222"}); until(lambda: not self.d.people[1]["speaking"])
        self.d.toggleMute(); until(lambda: self.d.mute); self.d.toggleDeaf(); until(lambda: self.d.deaf)
        self.fake.event("VOICE_STATE_DELETE", self.fake.person("333", "Sami")); until(lambda: len(self.d.people) == 2)
        self.d.leave(); until(lambda: not self.d.inCall); self.assertFalse(self.fake.in_call)
    def test_expired_sign_in_is_refreshed(self):
        self.start({"client_id": "1", "client_secret": "s", "access_token": "old", "refresh_token": "ref"}); self.fake.accept_token = False
        until(lambda: self.http); self.assertEqual(self.http[0][1]["grant_type"], "refresh_token")
    def test_discord_quitting_clears_the_call(self):
        self.start({"client_id": "1", "client_secret": "s", "access_token": "tok"}); until(lambda: self.d.inCall)
        for c in self.fake.conns: c.shutdown(2)
        until(lambda: self.d.status == "offline"); self.assertFalse(self.d.inCall)

class MusicTest(Base):
    def test_lines_follow_the_clock(self):
        self.reply = {"syncedLyrics": "[00:01.00] line one\n[00:05.50] line two"}; m = core.MusicBase(core.Worker(), True)
        m.update("Song", "Artist", "javascript:x", 100, True); self.assertEqual(m.art, ""); until(lambda: m.words)
        m.moved(2); m.tick(); self.assertEqual((m.line, m.after), ("line one", "line two")); m.moved(6); m.tick(); self.assertEqual((m.line, m.after), ("line two", ""))
        m.update("Song", "Artist", "", 100, False); a = m.now(); time.sleep(.05); self.assertEqual(a, m.now()); self.assertEqual(len(self.http), 1)
    def test_lyrics_off_sends_nothing(self): core.MusicBase(core.Worker(), False).update("Song", "Artist", "", 1, True); self.assertEqual(self.http, [])

class ShelfTest(Base):
    def test_files_only_and_remembered(self):
        t = core.ToolsBase(core.Worker()); t.addFiles(["file:///tmp/a%20b.pdf", "file:///tmp/a%20b.pdf", "https://example.com/x"])
        self.assertEqual([f["name"] for f in core.ToolsBase(core.Worker()).shelf], ["a b.pdf"]); t.dropFile(t.shelf[0]["url"]); self.assertEqual(t.shelf, [])

if __name__ == "__main__": unittest.main()
