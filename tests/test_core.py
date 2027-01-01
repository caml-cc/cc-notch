"""Shared code against a fake Discord. Run: python -m unittest discover tests"""
import json, os, sys, tempfile, threading, time, unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent / "src")]
import core
from fake_discord import FakeDiscord
from PySide6.QtCore import QBuffer, QEventLoop, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage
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
        core.http_json = fake; real_bytes = core.http_bytes; self.addCleanup(setattr, core, "http_bytes", real_bytes); self.pictures = {}
        core.http_bytes = lambda url: self.pictures[url]

class ControlsTest(Base):
    def test_apps_and_devices(self):
        t = core.ToolsBase(core.Worker()); did = []; told = []; t.soundsChanged.connect(lambda: told.append(1)); t.sendPlayer = lambda *a: did.append(a); t.mutePlayer = lambda *a: did.append(a); t.useDevice = lambda *a: did.append(a)
        now = {"outputs": [{"id": "1", "name": "A", "on": True}], "inputs": [], "players": [{"id": "7", "name": "P", "volume": .5, "muted": False}]}
        t.gotControls(now); t.gotControls(dict(now)); self.assertEqual((len(told), t.hearsPlayers, t.outputs, t.players), (1, True, now["outputs"], now["players"]))  # rows are only made anew when something is different
        asked = time.monotonic(); t.setPlayer("7", .2); t.setPlayer("7", 3); until(lambda: did); self.assertEqual(did, [("7", 1.0)]); t.gotControls({}, asked); self.assertEqual(t.players, now["players"])  # an answer from before the change
        t.togglePlayer("7"); t.togglePlayer("gone"); t.choose(True, "1"); self.assertEqual(did[1:], [("7", True), (True, "1")]); t.gotControls({}); self.assertEqual((t.players, t.hearsPlayers), ([], False))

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
    def test_start_time_if_discord_gives_one(self):
        now = time.time(); self.assertEqual([core.start_of({"voice_start_time": v}) for v in (None, True, "x", 0, now + 9999, 5)] + [core.start_of(None)], [0.0] * 7)
        self.start({"client_id": "1", "client_secret": "s", "access_token": "tok"}); until(lambda: self.d.inCall); until(lambda: "GET_CHANNEL" in self.cmds()); self.assertEqual((self.d.began, self.d.error), (0.0, ""))
        t = int(now) - 600; self.fake.event("VOICE_CHANNEL_START_TIME_UPDATE", {"id": "900", "voice_start_time": t}); until(lambda: self.d.began); self.assertEqual(self.d.began, t * 1000); self.d.leave(); until(lambda: not self.d.inCall); self.assertEqual(self.d.began, 0)
        self.fake.in_call, self.fake.more = True, {"voice_start_time": t - 60}; self.fake.event("VOICE_CHANNEL_SELECT", {"channel_id": "900"}); until(lambda: self.d.began); self.assertEqual(self.d.began, (t - 60) * 1000)
    def test_looking_for_the_start_time(self):
        import calltime, contextlib, io
        self.start({"client_id": "1", "client_secret": "s", "access_token": "tok"}); self.d.retry.stop(); until(lambda: self.d.inCall); self.fake.log.clear(); self.fake.more = {"made_up_since": int(time.time()) - 300, "guild_id": "123456789012345678"}
        with contextlib.redirect_stdout(io.StringIO()) as o: calltime.main(lambda: [self.fake.path], 900)
        said = o.getvalue(); self.assertIn("made_up_since: int   <-- could be a time", said); self.assertIn("5 min ago", said); self.assertIn("REQUEST_CHANNEL_INFO: refused (code 4002)", said)
        for private in ("circuit", "Noor", "Late night", "123456789", "tok"): self.assertNotIn(private, said)
        self.assertFalse({"AUTHORIZE", "SET_VOICE_SETTINGS", "SELECT_VOICE_CHANNEL"} & set(self.cmds())); self.fake.accept_token = False
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as e: calltime.main(lambda: [self.fake.path], 900)
        self.assertIn("sign-in", str(e.exception)); self.assertEqual(self.http, [])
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
    def test_colour_comes_from_the_cover(self):
        before = threading.active_count()
        def picture(colour): i = QImage(40, 40, QImage.Format.Format_RGB32); i.fill(QColor(colour)); b = QBuffer(); b.open(QBuffer.OpenModeFlag.WriteOnly); i.save(b, "PNG"); return bytes(b.data())
        self.pictures = {"https://a/red": picture("#ff2030"), "https://a/bad": b"not a picture"}; m = core.MusicBase(core.Worker(), False)
        m.update("Song", "Artist", "https://a/red", 1, True); until(lambda: m.tint); c = QColor(m.tint); self.assertGreater(c.red(), 2 * c.green()); self.assertLess(c.valueF(), .75)
        m.update("Next", "Artist", "https://a/bad", 1, True); until(lambda: not m.tint); m.gotTint("https://a/red", "#ffffff"); self.assertEqual(m.tint, ""); until(lambda: threading.active_count() <= before)
    def test_lines_change_on_time(self):
        m, seen = core.MusicBase(core.Worker(), False), []; m.update("Song", "Artist", "", 9, True); m.words = [(0, "one"), (core.LEAD + .1, "two")]; m.moved(0); m.tick(); self.assertEqual((m.line, m.after), ("one", "two"))
        m.lyricChanged.connect(lambda: m.line == "two" and seen.append(m.now())); until(lambda: seen); self.assertGreaterEqual(seen[0], .1); self.assertLess(seen[0], .17)
    def test_a_moment_of_nothing_is_ignored(self):
        self.pictures = {"https://a/1": b""}; m = core.MusicBase(core.Worker(), False); m.gone.setInterval(60); m.bare.setInterval(60); m.update("Song", "Artist", "https://a/1", 9, True)
        m.update(); self.assertEqual(m.title, "Song"); m.update("Song", "Artist", "", 9, False); self.assertEqual((m.art, m.playing, m.gone.isActive()), ("https://a/1", False, False))
        m.update("Next", "Artist", "", 9, True); self.assertEqual((m.title, m.art), ("Next", "https://a/1")); until(lambda: not m.art); m.update(); until(lambda: not m.title)
    def test_breaks_show_what_comes_next(self):
        m = core.MusicBase(core.Worker(), False); m.update("Song", "Artist", "", 99, False); m.words = [(0, "one"), (10, ""), (30, "two")]
        m.moved(5); m.tick(); self.assertEqual((m.line, m.after), ("one", "two")); m.moved(15); m.tick(); self.assertEqual((m.line, m.after), ("", "two"))
        m.setLyrics(False); self.assertEqual((m.line, m.after), ("", "")); self.http.clear(); m.setLyrics(True); self.assertEqual((m.after, self.http), ("two", []))  # not asked for again
    def test_lyrics_off_sends_nothing(self): core.MusicBase(core.Worker(), False).update("Song", "Artist", "", 1, True); self.assertEqual(self.http, [])

class FocusTest(Base):
    def test_counts_down_pauses_and_says_when_it_is_over(self):
        rang, over = [], []; conf = core.Config(); f = core.Focus(conf, lambda name: rang.append(1)); f.finished.connect(lambda: over.append(1))
        f.pick(15); self.assertEqual((f.left, core.Config()["focus_minutes"]), (900, 15)); f.toggle(); f.ends -= 60; f.tick(); self.assertEqual(f.left, 840)
        f.toggle(); self.assertEqual((f.running, f.started), (False, True)); time.sleep(.05); f.toggle(); self.assertAlmostEqual(f.ends - time.time(), 840, delta=1)
        f.ends = 0; f.tick(); self.assertEqual((rang, over, f.running, f.started, f.left), ([1], [1], False, False, 900)); self.assertFalse(f.timer.isActive())

class TasksTest(Base):
    def test_add_tick_and_clear(self):
        t = core.Tasks(); t.add("  gym \n at 6 "); t.add("   "); t.add("call mum"); self.assertEqual([i["text"] for i in t.items], ["call mum", "gym at 6"])
        t.toggle(t.items[0]["id"]); self.assertEqual([(i["text"], i["done"]) for i in t.items], [("gym at 6", False), ("call mum", True)]); self.assertEqual(t.done, 1)
        core.Tasks().add("from the terminal"); t.clearDone(); self.assertEqual([i["text"] for i in core.Tasks().items], ["from the terminal", "gym at 6"])
        self.assertEqual((core.STATE / "todo.json").stat().st_mode & 0o777, 0o600); t.remove(t.items[0]["id"]); self.assertEqual(len(t.items), 1)
    def test_a_damaged_file_is_survived(self):
        core.write_private(core.STATE / "todo.json", [1, {"id": "a"}, {"id": "b", "text": "ok"}]); self.assertEqual([i["text"] for i in core.Tasks().items], ["ok"])

class ShelfTest(Base):
    def test_files_only_and_remembered(self):
        t = core.ToolsBase(core.Worker()); t.addFiles(["file:///tmp/a%20b.pdf", "file:///tmp/a%20b.pdf", "https://example.com/x"])
        self.assertEqual([f["name"] for f in core.ToolsBase(core.Worker()).shelf], ["a b.pdf"]); t.dropFile(t.shelf[0]["url"]); self.assertEqual(t.shelf, [])

if __name__ == "__main__": unittest.main()
