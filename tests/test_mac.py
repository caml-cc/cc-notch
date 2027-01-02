"""macOS logic. Uses a fake AppKit, so it runs anywhere; it can't prove how a real Mac draws or places the window."""
import json, re, socket, sys, threading, unittest
from pathlib import Path
from types import SimpleNamespace as N
from test_core import Base, core, until
from fake_spotify import Spotify
sys.path.insert(0, str(Path(__file__).parent / "fake_macos"))
for m in ("AppKit", "Foundation", "objc", "plat_mac"): sys.modules.pop(m, None)
import AppKit, objc, plat_mac
from PySide6.QtCore import QEventLoop, QObject, QTimer, Signal
from PySide6.QtQml import QQmlComponent
from PySide6.QtQuick import QQuickView

def pause(ms): l = QEventLoop(); QTimer.singleShot(ms, l.quit); l.exec()
class Win(QObject):
    def __init__(self, **k): super().__init__(); self.__dict__.update(k)
class Later:
    """Holds answers back, so a test can choose when they come."""
    def __init__(self): self.waiting = []
    def run(self, fn, cb): self.waiting.append(cb)

def plasmoids_digits():
    """DotClock.qml's letters, as the Mac's widgets must draw them too."""
    found = re.search(r"shapes: \(\{(.*?)\}\)", (Path(__file__).parents[1] / "src/ui/DotClock.qml").read_text(), re.S).group(1)
    return {k: json.loads(v) for k, v in re.findall(r'"(.)": (\[[^]]*\])', found)}

class MacTest(Base):
    def setUp(self):
        super().setUp(); self.ran = []; self.say = {}; real = plat_mac.out; self.addCleanup(setattr, plat_mac, "out", real)
        def out(*a):
            self.ran.append(a[-1])
            for k, v in self.say.items():
                if k in " ".join(a): return v
            return ""
        plat_mac.out = out; AppKit.NSRunningApplication.open_apps = set()
    def test_devices_and_who_is_playing(self):
        class Audio:
            has = {(1, "dOut"): 10, (1, "dIn "): 11, (12, "hidn"): 1, (21, "piro"): 1, (22, "piro"): 0, (23, "piro"): 1, (24, "piro"): 1, (25, "piro"): 1}; names = {10: "Speakers", 11: "Microphone", 12: "Hidden"}; used = []
            bundles = {21: "com.google.Chrome.helper", 22: "com.quiet", 23: "com.apple.WebKit.GPU", 24: "com.circuitcamel.cc-notch.listener", 25: ""}
            def number(self, t, w): return self.has.get((t, w), 0)
            def numbers(self, t, w): return {"dev#": [10, 11, 12], "prs#": [21, 22, 23, 24, 25]}[w]
            def raw(self, t, w, scope="glob"): return b"x" if w == "prs#" or (t, scope) in ((10, "outp"), (11, "inpt"), (12, "outp")) else b""
            def text(self, t, w): return self.names[t] if w == "lnam" else self.bundles[t]
            def use(self, w, d): self.used.append((w, d))
        t = plat_mac.Tools(core.Worker()); t.audio = Audio(); real = plat_mac.NSRunningApplication; self.addCleanup(setattr, plat_mac, "NSRunningApplication", real)
        plat_mac.NSRunningApplication = N(runningApplicationsWithBundleIdentifier_=lambda b: [N(localizedName=lambda: "Google Chrome")] if b == "com.google.Chrome" else [], runningApplicationWithProcessIdentifier_=lambda p: None)
        r = t.sounds(); self.assertEqual((r["outputs"], r["inputs"]), ([{"id": "10", "name": "Speakers", "on": True}], [{"id": "11", "name": "Microphone", "on": True}])); self.assertEqual([(p["name"], p["volume"]) for p in r["players"]], [("Google Chrome", -1), ("Safari", -1)])
        done = []; t.loadControls = lambda: done.append(1); t.useDevice(False, "11"); until(lambda: done); self.assertEqual(Audio.used, [("dIn ", 11)])
    def native(self):
        sent = []; real = plat_mac.spawn; self.addCleanup(setattr, plat_mac, "spawn", real); plat_mac.spawn = lambda *a: sent.append(a[5:])
        class Desk(QObject):
            told = Signal(str); themed = Signal()
            def __init__(s): super().__init__(); s.did, s.now = [], "one"
            def text(s, kind): return json.dumps({"kind": kind, "title": s.now})
            def do(s, *a): s.did.append(a)
        desk = Desk(); w = plat_mac.Widgets(desk); self.addCleanup(w.server.close); self.addCleanup(w.timer.stop); return w, desk, sent
    def ask(self, w, line):
        got = []
        def go():
            with socket.create_connection(("127.0.0.1", w.server.serverPort()), 3) as s:
                s.sendall(line); b = b""
                try:
                    while part := s.recv(9999): b += part
                except ConnectionResetError: pass
            got.append(b)
        threading.Thread(target=go, daemon=True).start(); until(lambda: got); return got[0]
    def test_native_widgets(self):
        w, desk, sent = self.native(); f = core.STATE / "widgets.json"; door = json.loads(f.read_text()); self.assertEqual((f.stat().st_mode & 0o777, door["port"], sent), (0o600, w.server.serverPort(), [()])); self.assertEqual(w.server.serverAddress().toString(), "127.0.0.1")
        say = lambda **d: self.ask(w, json.dumps({"key": door["key"], **d}).encode() + b"\n"); self.assertFalse(desk.waiting("todo")); self.assertEqual(json.loads(say(read="todo"))["title"], "one"); self.assertTrue(desk.waiting("todo"))
        self.assertEqual(say(kind="todo", do="toggle", arg="é"), b"{}"); self.assertEqual(desk.did, [("todo", "toggle", "é")])
        for bad in (b'{"read": "todo"}\n', b'{"key": "wrong", "read": "todo"}\n', b"[]\n", b"\xff\n", b'{"key": 1}\n', b"x" * 18000, json.dumps({"key": door["key"], "read": "nonsense"}).encode() + b"\n"): self.assertEqual(self.ask(w, bad), b"", bad[:40])
        self.assertEqual(len(desk.did), 1)
    def test_native_widgets_hear_only_what_is_news(self):
        w, desk, sent = self.native(); sent.clear(); w.answer("todo"); w.tell("todo"); w.timer.stop(); w.send(); self.assertEqual(sent, [])  # it already has that
        desk.now = "two"; w.tell("todo"); w.tell("calendar"); w.timer.stop(); w.send(); self.assertEqual(sent, [("calendar", "todo")]); desk.now = "three"; w.tell("calendar"); w.timer.stop(); w.send(); self.assertEqual(len(sent), 1); self.assertGreater(w.timer.interval(), 200000)  # the calendar waits
        desk.themed.emit(); w.send(); self.assertEqual(sent[1:], [("calendar",)])  # but not for a new look
    def test_lyrics_and_speaking_cost_no_redraw(self):
        w, desk, sent = self.native(); sent.clear(); now = {"title": "Song", "line": "one", "v": "1", "people": [{"name": "Noor", "speaking": False}]}; desk.text = lambda kind: json.dumps(now)
        self.assertEqual(json.loads(w.answer("music")), {"title": "Song", "people": [{"name": "Noor"}]}); now |= {"line": "two", "v": "2", "people": [{"name": "Noor", "speaking": True}]}; w.tell("music"); w.timer.stop(); w.send(); self.assertEqual(sent, [])
        now["title"] = "Other"; w.tell("music"); w.timer.stop(); w.send(); self.assertEqual(sent, [("music",)])
    def test_native_widgets_have_the_notch_s_drawings(self):
        import importlib.util
        here = Path(__file__).parents[1] / "packaging/widgets"; spec = importlib.util.spec_from_file_location("art", here / "art.py"); art = importlib.util.module_from_spec(spec); spec.loader.exec_module(art)
        self.assertEqual((here / "Art.swift").read_text(), art.icons(), "run packaging/widgets/art.py"); look = (here / "Look.swift").read_text(); digits = {c: r for c, r in art.digits().items() if c in "0123456789:"}; self.assertEqual(len(digits), 11)  # AM and PM are only for the notch's own widgets
        for c, rows in digits.items(): self.assertIn(f'"{c}": {rows}', look)
        for name in re.findall(r'"((?:media|audio|microphone|call|view|mail|dialog)-[a-z-]+|chronometer)"', look + (here / "Widgets.swift").read_text()): self.assertIn(f'"{name}": [', art.icons()) if name != "mail-setup" else None
    def test_native_widgets_are_the_others_in_the_same_sizes(self):
        import plasmoids, widgets
        swift = (Path(__file__).parents[1] / "packaging/widgets/Widgets.swift").read_text(); made = re.findall(r'struct (\w+): Widget \{ var body: some WidgetConfiguration \{ board\("(\w+)", "[^"]*", "[^"]*", \[\.system(\w+)\]\)', swift)
        self.assertEqual({k: f.lower() for _, k, f in made}, {k: widgets.FAMILY.get(k, "medium") for k in plasmoids.KINDS if k != "photos"})  # photos can't be: the sandbox can't read the folder
        bundles = " ".join(re.findall(r"struct \w+: WidgetBundle \{[^\n]*\n    var body: some Widget \{ (.*) \}", swift)); self.assertEqual(sorted(re.findall(r"(\w+Widget)\(\)", bundles)), sorted(n for n, _, _ in made))
        for half in re.findall(r"struct \w+: WidgetBundle \{[^\n]*\n    var body: some Widget \{ (.*) \}", swift): self.assertLessEqual(half.count("()"), 10)  # a bundle takes ten at most
        look = (Path(__file__).parents[1] / "packaging/widgets/Look.swift").read_text()
        for c in "APM-°": self.assertIn(f'"{c}": {json.dumps(plasmoids_digits()[c])}', look)
    def test_widgets_sit_on_the_desktop(self):
        did = {}
        class Ns:
            def __getattr__(self, n): return lambda *a: did.__setitem__(n, a) or 0
        real = plat_mac.objc.objc_object; self.addCleanup(setattr, plat_mac.objc, "objc_object", real); plat_mac.objc.objc_object = lambda c_void_p: N(window=lambda: Ns())
        plat_mac.settle(N(winId=lambda: 1)); self.assertEqual((did["setLevel_"], did["setHidesOnDeactivate_"]), ((plat_mac.DESKTOP_ICONS + 1,), (False,))); self.assertIn("orderFrontRegardless", did); self.assertNotIn("makeKeyWindow", did)
    def test_wraps_the_housing_and_only_takes_the_mouse_there(self):
        s = plat_mac.Shape(core.DEFAULTS); self.assertEqual((s.cutWidth, s.cutHeight), (180, 32))
        s.attach(Win(winId=lambda: 1, width=lambda: 680, height=lambda: 492)); f = objc.window.frame()
        self.assertEqual((f.origin.x, f.origin.y), (395, 464)); s.set(250, 0, 180, 32)
        AppKit.NSEvent.at = (735, 956); s.look(); self.assertTrue(s.hovered); self.assertFalse(objc.window.ignore)
        AppKit.NSEvent.at = (735, 900); s.look(); self.assertFalse(s.hovered); self.assertTrue(objc.window.ignore)
    def test_pointer_becomes_an_arrow_over_the_notch_only(self):
        s = plat_mac.Shape(core.DEFAULTS); s.attach(Win(winId=lambda: 1, width=lambda: 680, height=lambda: 492)); s.set(250, 0, 180, 32); self.addCleanup(setattr, AppKit.App, "active", False)
        def at(x, y): AppKit.NSCursor.shape = "text"; AppKit.NSEvent.at = (x, y); s.look(); return AppKit.NSCursor.shape
        self.assertEqual(at(735, 900), "text"); self.assertEqual(at(735, 950), "arrow"); self.assertEqual(at(736, 950), "arrow")  # also when the app behind sets it back
        AppKit.App.active = True; self.assertEqual(at(737, 950), "text")
    def typist(self):
        flags, did = [], []; s = plat_mac.Shape(core.DEFAULTS); s.type(True); s.attach(Win(winId=lambda: 1, width=lambda: 680, height=lambda: 492, setFlag=lambda f, on: flags.append(on))); s.eye.stop()
        w = objc.window; w.makeKeyWindow = lambda: did.append("take"); w.orderOut_ = lambda x: did.append("blink"); w.isKeyWindow = lambda: False; AppKit.NSPanel.did.clear()
        self.addCleanup(lambda: [delattr(w, n) for n in ("makeKeyWindow", "orderOut_", "isKeyWindow")]); s.set(250, 0, 180, 32); return s, w, flags, did, AppKit.NSPanel.did
    def test_keyboard_is_borrowed_and_given_back(self):
        s, w, flags, did, spare = self.typist(); s.type(True); s.type(False); self.assertEqual((flags, did, spare), ([False, True], ["take"], ["take", "leave"]))  # the notch itself never leaves
    def test_a_click_never_keeps_the_keyboard(self):
        s, w, flags, did, spare = self.typist(); w.isKeyWindow = lambda: True; AppKit.NSEvent.at = (735, 950); s._hover = True
        s.look(); s.look(); s.look(); self.assertEqual((did, spare), ([], ["take", "leave"]))  # once, and no blinking under the pointer
        AppKit.NSEvent.at = (40, 40); s.look(); s.look(); s.look(); s.look(); self.assertEqual(did, ["blink"]); w.isKeyWindow = lambda: False; s.look(); self.assertFalse(s.tried)
    def test_bottom_corner_is_a_plain_pill(self):
        s = plat_mac.Shape({**core.DEFAULTS, "edge": "bottom", "position": 0}); self.assertEqual((s.cutWidth, s.cutHeight, s.screens), (0, 0, ["Built-in"]))
        s.attach(Win(winId=lambda: 1, width=lambda: 680, height=lambda: 460)); f = objc.window.frame(); self.assertEqual((f.origin.x, f.origin.y, f.size.width), (0, 0, 680))
        s.set(0, 428, 150, 32); AppKit.NSEvent.at = (40, 5); s.look(); self.assertTrue(s.hovered); self.assertEqual(s.eye.interval(), 12); AppKit.NSEvent.at = (40, 400); s.look(); self.assertFalse(s.hovered); self.assertEqual(s.eye.interval(), 50)
    def test_spotify(self):
        m = plat_mac.Music(core.Worker(), False); self.assertEqual(self.ran, [])  # never launches a player that isn't open
        AppKit.NSRunningApplication.open_apps = {"com.spotify.client"}; self.say = {"com.spotify.client": "playing\nSong\nArtist\n200000\n61,5\nhttps://example.com/a.jpg\n"}
        m.heard("com.spotify.client.PlaybackStateChanged", {"Player State": "Playing", "Name": "Song", "Artist": "Artist", "Duration": 200000}); self.assertEqual((m.title, m.playing, m.length), ("Song", True, 200))
        until(lambda: m.art); self.assertAlmostEqual(m.now(), 61.5, delta=1); m.toggle(); until(lambda: any("playpause" in r for r in self.ran))
        AppKit.NSRunningApplication.open_apps = set(); m.recheck(); until(lambda: not m.title)
    def test_pausing_shows_no_gap(self):
        work = Later(); m = plat_mac.Music(work, False); m.setArt = lambda a: setattr(m, "_art", a); b = "com.spotify.client"; AppKit.NSRunningApplication.open_apps = {b}; seen = []
        def hear(state): m.heard(f"{b}.PlaybackStateChanged", {"Player State": state, "Name": "Song", "Artist": "Artist", "Duration": 200000})
        answer = lambda state: f"{state}\nSong\nArtist\n200000\n61\nhttps://example.com/a.jpg\n"
        m.STILL = 0; hear("Playing"); work.waiting.pop()(answer("playing")); m.changed.connect(lambda: seen.append((m.title, m.art)))
        m.ask(b); old = work.waiting.pop(); hear("Paused"); old(answer("playing")); self.assertFalse(m.playing)  # an answer from before the pause
        work.waiting.pop()("stopped\n"); self.assertEqual(m.title, "Song"); hear("Paused"); work.waiting.pop()(answer("paused")); self.assertFalse(m.gone.isActive())
        self.assertEqual(set(seen), {("Song", "https://example.com/a.jpg")})
    def test_one_on_every_screen(self):
        s = plat_mac.Shape({**core.DEFAULTS, "screen": "*"}); self.assertEqual(s.name(), "Built-in"); t = s.another("Built-in"); self.assertEqual((t.name(), t.cutWidth), ("Built-in", 180))
        gone = s.another("Studio Display"); self.assertEqual((gone.name(), gone.cutWidth), ("", 0)); gone.leave()
    def test_fullscreen_apps(self):
        import sys; from types import ModuleType; Q = ModuleType("Quartz"); Q.kCGWindowListOptionOnScreenOnly, Q.kCGWindowListExcludeDesktopElements = 1, 16; wins = []; Q.CGWindowListCopyWindowInfo = lambda o, w: wins
        real = plat_mac.Quartz; self.addCleanup(setattr, plat_mac, "Quartz", real); plat_mac.Quartz = Q; self.addCleanup(setattr, AppKit.NSWorkspace, "front", None)
        s = plat_mac.Shape(dict(core.DEFAULTS)); seen = []; s.changed.connect(lambda: seen.append((s.inFull, s.desk))); scr = AppKit.NSScreen.screens()[0]; s.front(scr); self.assertEqual((s.inFull, s.desk), (False, True))
        AppKit.NSWorkspace.front = N(bundleIdentifier=lambda: "com.example.game", processIdentifier=lambda: 42); wins[:] = [{"kCGWindowOwnerPID": 42, "kCGWindowLayer": 0, "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 1200, "Height": 800}}]; s.front(scr); self.assertEqual((s.inFull, s.desk), (False, False))
        wins.append({"kCGWindowOwnerPID": 42, "kCGWindowLayer": 0, "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 1470, "Height": 956}}); s.front(scr); s.front(scr); self.assertEqual(seen, [(False, False), (True, False)])
        AppKit.NSWorkspace.front = N(bundleIdentifier=lambda: "com.apple.finder", processIdentifier=lambda: 1); s.front(scr); self.assertEqual((s.inFull, s.desk), (False, True))
        c = s.conf; self.assertFalse(s.over()); s.calling = lambda: True; self.assertTrue(s.over()); c["call_over_fullscreen"] = False; self.assertFalse(s.over()); c["over_fullscreen"] = True; self.assertTrue(s.over())
    def player(self):
        """Spotify in the middle of a song, and a way to answer its questions by hand."""
        work = Later(); m = plat_mac.Music(work, False); m.setArt = lambda a: setattr(m, "_art", a); b = "com.spotify.client"; AppKit.NSRunningApplication.open_apps = {b}; m.gone.setInterval(0)
        reply = lambda state, pos: f"{state}\nSong\nArtist\n200000\n{pos}\nhttps://example.com/a.jpg\n"
        m.ask(b); work.waiting.pop()(reply("playing", 5)); self.assertTrue(m.playing); return m, b, work.waiting, reply
    def test_a_seek_keeps_the_song(self):
        m, b, waiting, reply = self.player(); m.seek(35); m.seek(60); m.seek(90); self.assertEqual(len(waiting), 1); waiting.pop()("")  # one thing at a time
        self.assertEqual(len(waiting), 1); self.assertEqual(m.talks[b].todo, []); waiting.pop()("")  # the seek to 60 was skipped; this was the one to 90
        waiting.pop()(reply("stopped", 5)); self.assertEqual((m.title, m.playing), ("Song", True)); self.assertAlmostEqual(m.now(), 90, delta=1)  # it hasn't got there yet, so the bar stays put
    def test_bad_answers_are_doubted_but_not_for_ever(self):
        m, b, waiting, reply = self.player(); m.STILL = 0; m.heard(f"{b}.PlaybackStateChanged", {"Player State": "Stopped"}); waiting.pop()(OSError())
        for _ in range(20): m.ask(b); waiting.pop()("stopped\n")  # many, but all at once
        self.assertEqual((m.title, m.playing), ("Song", True)); m.talks[b].bad -= 9; m.ask(b); waiting.pop()("stopped\n"); until(lambda: not m.title)
        m.recheck(); waiting.pop()(reply("playing", 50)); self.assertEqual((m.title, m.playing), ("Song", True))  # and it comes back by itself
    def test_quitting_the_player_does_not_open_it_again(self):
        for says in ("Stopped", "Paused"):  # it says so on its way out, while macOS still counts it as open
            m, b, waiting, reply = self.player(); m.STILL, m.GAP = .2, 50; m.heard(f"{b}.PlaybackStateChanged", {"Player State": says, "Name": "Song"}); m.recheck(); pause(100); self.assertEqual(waiting, []); AppKit.NSRunningApplication.open_apps = set(); until(lambda: not m.title); pause(300); self.assertEqual(waiting, [])
            m, b, waiting, reply = self.player(); m.ask(b); m.heard(f"{b}.PlaybackStateChanged", {"Player State": says}); AppKit.NSRunningApplication.open_apps = set(); waiting.pop()(OSError()); pause(100); self.assertEqual(waiting, [])  # it was being asked something just then
        m, b, waiting, reply = self.player(); m.STILL, m.GAP = .2, 50; m.heard(f"{b}.PlaybackStateChanged", {"Player State": "Paused", "Name": "Song"}); self.assertFalse(m.playing); until(lambda: waiting); waiting.pop()(reply("paused", 7)); self.assertAlmostEqual(m.now(), 7, delta=.5)  # a pause is shown at once and asked about a little later
        said = []; real = plat_mac.script; self.addCleanup(setattr, plat_mac, "script", real); plat_mac.script = lambda text: said.append(text) or reply("playing", 5); m = plat_mac.Music(core.Worker(), False); m.GAP = 50; until(lambda: m.playing); m.next(); until(lambda: len(said) > 2); AppKit.NSRunningApplication.open_apps = set(); until(lambda: not m.title); pause(100)
        for text in said: self.assertTrue(text.startswith(f'if application id "{b}" is running then\ntell ') and text.endswith("\nend if"), text)
    def test_skipping_fast_never_looks_stopped(self):
        b = "com.spotify.client"; AppKit.NSRunningApplication.open_apps = {b}; real = plat_mac.script; self.addCleanup(setattr, plat_mac, "script", real)
        for seed in range(2):
            fake = Spotify(seed); plat_mac.script = fake.run; m = plat_mac.Music(core.Worker(), False); m.HOLD, m.GIVE_UP, m.GAP, m.STILL = .5, .6, 40, .15; m.gone.setInterval(50); until(lambda: m.playing)
            wrong = []; m.changed.connect(lambda: (m.playing and m.title) or wrong.append((m.title, m.playing)))
            for _ in range(14):
                if fake.rnd.random() < .75: m.seek(fake.rnd.uniform(10, 250))
                else: m.next()
                pause(fake.rnd.choice((5, 20, 60, 120)))
            pause(700); self.assertEqual(wrong, [], seed); self.assertEqual(m.title, f"Song {fake.track}"); self.assertAlmostEqual(m.now(), fake.position(), delta=.1); self.assertEqual(fake.most, 1)  # never talked over itself
            m.toggle(); until(lambda: not m.playing); self.assertEqual(m.title, f"Song {fake.track}")  # a real pause still counts, at once
            plat_mac.script = lambda text: "stopped\n"; m.recheck(); until(lambda: not m.title)  # and so does a real end
    def test_buttons_light_up_and_go_dark(self):
        v = QQuickView(); c = QQmlComponent(v.engine()); c.setData(b"import QtQuick; Item { width: 680; height: 492; property bool lit: h.hovered; Item { x: 300; width: 40; height: 30; HoverHandler { id: h } } }", "")
        r = c.create(); v.resize(680, 492); v.setContent("", c, r); v.show(); s = plat_mac.Shape(core.DEFAULTS); s.attach(v); s.set(250, 0, 180, 32)
        def at(x): AppKit.NSEvent.at = (395 + x, 946); s.look(); return r.property("lit")
        self.assertEqual([at(310), at(380), at(311)], [True, False, True]); AppKit.NSEvent.at = (735, 300); s.look(); self.assertFalse(r.property("lit"))
    def test_sound_comes_from_the_helper(self):
        import array, socket, threading
        s = plat_mac.Sound(); s.can = lambda: True; real = plat_mac.spawn; self.addCleanup(setattr, plat_mac, "spawn", real); ended = []
        def helper(path):
            with socket.socket(socket.AF_UNIX) as c: c.connect(path); c.sendall(array.array("h", [9000, -9000] * 128).tobytes()); ended.append(c.recv(1))
        plat_mac.spawn = lambda *a: threading.Thread(target=helper, args=(a[-1],), daemon=True).start()
        s.listen(True); until(lambda: s.src); until(lambda: s.turn and s.src); s.stop(); until(lambda: ended); self.assertEqual(ended, [b""])  # hanging up ends it
    def test_brightness_only_where_there_is_some(self):
        t = plat_mac.Tools(core.Worker()); real = plat_mac.screens; self.addCleanup(setattr, plat_mac, "screens", real); plat_mac.screens = False
        t.readBrightness(); self.assertEqual(t.brightness, -1.0); self.assertIn("own screen", t.brightnessNote)  # no such framework here, as on an external screen
        now = [.4]; set_to = []
        class DS:
            def DisplayServicesGetBrightness(s, d, v): v._obj.value = now[0]; return 0
            def DisplayServicesSetBrightness(s, d, v): set_to.append(round(v.value, 2)); return 0
        plat_mac.screens = (DS(), plat_mac.SimpleNamespace(CGMainDisplayID=lambda: 1)); t.readBrightness(); self.assertAlmostEqual(t.brightness, .4, places=5)
        t.sendBrightness(.7); t.sendBrightness(3); self.assertEqual(set_to, [.7, 1.0])
    def test_clipboard_skips_passwords(self):
        t = plat_mac.Tools(core.Worker()); b = AppKit.NSPasteboard.board
        b.put("one"); t.watch(); b.put("hunter2", "org.nspasteboard.ConcealedType"); t.watch(); b.put("two"); t.watch(); b.put("one"); t.watch(); self.assertEqual(t.clips, ["one", "two"])
        self.assertTrue(t.canForget); t.forget("two"); self.assertEqual((t.clips, b.text), (["one"], "one")); t.forget("one"); t.watch(); self.assertEqual((t.clips, b.text), ([], None))  # the one that would paste is emptied
        b.put("one"); t.watch(); self.assertEqual(t.clips, ["one"])  # copied again, it's back
    def test_controls(self):
        t = plat_mac.Tools(core.Worker()); self.say = {"get volume": "output volume:44, input volume:50, alert volume:100, output muted:false", "listallhardwareports": "Hardware Port: Wi-Fi\nDevice: en0\nEthernet Address: x", "getairportpower": "Wi-Fi Power (en0): On"}
        t.loadControls(); until(lambda: t.wifi); self.assertEqual((t.volume, t.wifi), (.44, "enabled")); t.setVolume(.1); t.setVolume(.7); until(lambda: "set volume output volume 70" in self.ran)

if __name__ == "__main__": unittest.main()
