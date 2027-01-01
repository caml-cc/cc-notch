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

class ReminderTest(Base):
    def test_times_at_the_start(self):
        import datetime; now = datetime.datetime(2027, 1, 1, 17, 30); at = lambda t: (lambda r: (datetime.datetime.fromtimestamp(r[0]).strftime("%d %H:%M") if r[0] else None, r[1]))(core.reminder(t, now))
        self.assertEqual([at(t) for t in ("18:00 call mum", "at 6pm call mum", "9.15 stand-up", "7am gym", "in 20 minutes tea", "in 2h oven", "3 eggs", "25:00 nothing", "buy milk")],
                         [("01 18:00", "call mum"), ("01 18:00", "call mum"), ("02 09:15", "stand-up"), ("02 07:00", "gym"), ("01 17:50", "tea"), ("01 19:30", "oven"), (None, "3 eggs"), (None, "25:00 nothing"), (None, "buy milk")])
    def test_a_reminder_comes_once(self):
        t = core.Tasks(); got = []; t.due.connect(lambda *a: got.append(a)); t.add("in 5 minutes tea"); i = t.items[0]; self.assertEqual((i["text"], i["told"]), ("tea", False))
        t.remind(); self.assertEqual(got, []); d = core.read_json(core.STATE / "todo.json", []); d[0]["at"] -= 400; core.write_private(core.STATE / "todo.json", d)
        t.remind(); t.remind(); self.assertEqual([g[0] for g in got], ["tea"]); self.assertTrue(t.items[0]["told"])
        t.add("12:00 long ago"); d = core.read_json(core.STATE / "todo.json", []); d[0]["at"] -= 86400 * 2; core.write_private(core.STATE / "todo.json", d); t.remind(); self.assertEqual(len(got), 1)  # slept through it

class FocusSprintTest(Base):
    def test_sprints_go_on_by_themselves(self):
        c = core.Config(); c.set("focus_sprints", True); c.set("sprint_minutes", 10); c.set("sprint_break", 3); f = core.Focus(c); ends = []; f.finished.connect(lambda: ends.append(f.resting))
        self.assertEqual(f.length, 600); f.toggle(); f.ends = time.time() - 1; f.tick(); self.assertEqual((f.resting, f.running, f.length, ends), (True, True, 180, [True]))
        f.ends = time.time() - 1; f.tick(); self.assertEqual((f.resting, f.running, f.length), (False, True, 600)); f.reset(); self.assertFalse(f.resting)
        c.set("focus_sprints", False); f.reset(); self.assertEqual(f.length, c["focus_minutes"] * 60)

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
