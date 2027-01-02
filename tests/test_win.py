"""Windows logic. Uses a fake Windows, so it runs anywhere; it can't prove how a real one draws or places the window."""
import array, sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from test_core import Base, core, until
sys.path.insert(0, str(Path(__file__).parent)); sys.modules.pop("plat_win", None)
import fake_windows as fake, plat_win
from PySide6.QtCore import QObject, QPoint

class Win(QObject):
    def __init__(self): super().__init__(); self.at, self.shown, self.flags = (0, 0), True, []
    def winId(self): return 7
    def width(self): return 680
    def height(self): return 460
    def x(self): return self.at[0]
    def y(self): return self.at[1]
    def setPosition(self, x, y): self.at = (x, y)
    def isVisible(self): return self.shown
    def setVisible(self, on): self.shown = on
    def setFlag(self, f, on): self.flags.append(on)
    def requestActivate(self): pass

class ClipboardTest(Base):
    def test_one_can_be_taken_off(self):
        t = plat_win.Tools.__new__(plat_win.Tools); core.ToolsBase.__init__(t, core.Worker()); board = []
        class Board:
            def text(s): return board[-1] if board else ""
            def clear(s): board.clear()
        t.board = Board(); t._clips = ["b", "a"]; board.append("b"); self.assertTrue(t.canForget)
        t.forget("a"); self.assertEqual((t.clips, board), (["b"], ["b"])); t.forget("b"); self.assertEqual((t.clips, board), ([], []))  # the one that would paste is emptied
        t._clips = ["c"]; board.append("other"); t.forget("c"); self.assertEqual(board, ["other"])  # something else was copied since

class WidgetsTest(Base):
    def test_bottom_and_show_desktop(self):
        front, above, top, put = [50], {}, set(), []; names = {1: "Progman", 50: "App", 7: "Qt"}
        def place(h, after, *a): put.append(after); (top.add if after == -1 else top.discard)(h); return 1
        def name(h, buf, n): buf.value = names[h]; return 1
        fake.calls.clear(); self.addCleanup(fake.calls.clear); fake.calls.update(GetForegroundWindow=lambda: front[0], GetClassNameW=name, GetWindowLongPtrW=lambda h, i: 8 if h in top else 0, SetWindowPos=place, GetWindow=lambda h, which: above.get(h), IsWindowVisible=lambda h: 1)
        w = plat_win.Widgets(); win = Win(); win.flags = lambda: plat_win.Qt.WindowType.Tool; w.add(win); w.timer.stop(); self.assertEqual(put, [1]); w.look(); put.clear(); w.look(); self.assertEqual(put, [])  # nothing to do while the same app stays in front
        front[0] = 1; w.look(); self.assertEqual(put, [])  # the desktop was only clicked
        above[7] = 1; w.look(); w.look(); self.assertEqual((put, top), ([-1], {7}))  # Win+D put it over the widget
        front[0], above[7] = 50, None; w.look(); self.assertEqual((put, top), ([-1, 1], set())); win.shown = False; w.timer.start(); w.look(); self.assertFalse(w.timer.isActive())

class WinTest(Base):
    def setUp(self):
        super().setUp(); self.style = 0x80000; self.front = 99; fake.calls.clear(); fake.Listener.allowed, fake.Listener.toasts = 1, []; fake.Manager.sessions, fake.Manager.current = [], None; self.conf = dict(core.DEFAULTS)
        def style(h, i, v): self.style = v; return 1
        def front(h): self.front = h; return 1
        fake.calls.update(GetWindowLongPtrW=lambda h, i: self.style, SetWindowLongPtrW=style, GetForegroundWindow=lambda: self.front, SetForegroundWindow=front)
    def shape(self):
        s = plat_win.Shape(self.conf); s.attach(Win()); s.eye.stop(); s.slow.stop(); s.set(265, 0, 150, 34); return s
    def point(self, s, x, y):
        real = plat_win.QCursor; plat_win.QCursor = type("C", (), {"pos": staticmethod(lambda: QPoint(s.qt.x() + x, s.qt.y() + y))})
        try: s.look()
        finally: plat_win.QCursor = real
    def test_only_the_notch_takes_the_mouse(self):
        s = self.shape(); self.assertTrue(self.style & 0x20); self.point(s, 300, 0); self.assertTrue(s.hovered); self.assertFalse(self.style & 0x20)
        self.assertTrue(self.style & 0x8000000)  # a click doesn't take the keyboard
        self.point(s, 300, 90); self.assertFalse(s.hovered); self.assertTrue(self.style & 0x20)
    def test_typing_gives_the_keyboard_back(self):
        s = self.shape(); s.type(True); self.assertEqual(self.front, 7); self.assertFalse(self.style & 0x8000000); s.type(False); self.assertEqual(self.front, 99); self.assertTrue(self.style & 0x8000000)
        s.type(True); self.front = 50; s.type(False); self.assertEqual(self.front, 50)  # the user has gone elsewhere
    def test_one_on_every_screen(self):
        s = self.shape(); here = plat_win.QGuiApplication.primaryScreen(); self.conf["screen"] = "*"; self.assertEqual(s.name(), here.name())
        t = s.another(here.name()); self.assertEqual(t.where(), here); t.attach(Win()); t.leave(); self.assertFalse(t.eye.isActive() or t.slow.isActive())
        gone = s.another("unplugged"); self.assertIsNone(gone.where()); gone.attach(Win()); gone.place(); gone.leave()  # nowhere to go, nothing breaks
    def test_hides_for_fullscreen(self):
        s = self.shape(); s.fills = lambda f: True; s.around(); self.assertFalse(s.qt.shown); s.fills = lambda f: False; s.around(); self.assertTrue(s.qt.shown)
        def desktop(h, b, n): b.value = "WorkerW"; return 7
        s.fills = lambda f: True; fake.calls["GetClassNameW"] = desktop; s.around(); self.assertTrue(s.qt.shown)  # the desktop itself fills the screen too
        self.assertEqual((s.inFull, s.desk), (False, True)); fake.calls.pop("GetClassNameW"); s.around(); self.assertEqual((s.qt.shown, s.inFull, s.desk), (False, True, False))
        in_call = [True]; s.calling = lambda: in_call[0]; s.around(); self.assertTrue(s.qt.shown); self.assertTrue(s.inFull)  # friends in a call stay
        self.conf["call_over_fullscreen"] = False; s.around(); self.assertFalse(s.qt.shown); in_call[0] = False
        self.conf["over_fullscreen"] = True; s.around(); self.assertTrue(s.qt.shown)
    def test_music(self):
        now = datetime.now(timezone.utc); one = fake.Session(stamp=now - timedelta(seconds=5)); other = fake.Session("Paused", 5, stamp=now); fake.Manager.sessions, fake.Manager.current = [other, one], other
        m = plat_win.Music(plat_win.Runtime(), core.Worker(), False); m.eye.stop(); until(lambda: m.title); self.assertEqual((m.title, m.artist, m.playing, m.length), ("Night Drive", "Example Artist", True, 200)); self.assertAlmostEqual(m.position, 15, delta=1)
        m.send("seek", 42.5); m.send("toggle"); until(lambda: len(one.asked) == 2); self.assertEqual(one.asked, [425000000, "toggle"])
    def messages(self): m = plat_win.Messages(plat_win.Runtime(), ["whatsapp", "telegram"]); m.eye.stop(); return m
    def test_messages(self):
        fake.Listener.toasts = [fake.toast(1, "WhatsApp", "Old", "from before")]; m = self.messages(); self.assertFalse(m.available); until(lambda: m.available); self.assertEqual(m.items, [])
        fake.Listener.toasts += [fake.toast(2, "WhatsApp", "Noor", "made-up text"), fake.toast(3, "Shop", "Sale", "x"), fake.toast(4, "Browser", "Sami", "hello", "web.telegram.org")]; m.look(); until(lambda: len(m.items) == 2)
        self.assertEqual({(i["app"], i["title"], i["text"]) for i in m.items}, {("WhatsApp", "Noor", "made-up text"), ("Telegram", "Sami", "hello")}); self.assertEqual(m.unread, 2)
        fake.Listener.toasts.pop(); m.look(); until(lambda: len(m.items) == 1); self.assertEqual(m.items[0]["title"], "Noor")  # taken back: it leaves the notch
        launched = []; m.launch = launched.append; m.go({"id": m.items[0]["id"], "entry": "other"}); self.assertEqual((launched, m.items), (["WhatsApp.App"], []))  # its own app, as it's kept
        fake.Listener.toasts += [fake.toast(5, "WhatsApp", "Kim", "hey")]; m.look(); until(lambda: m.items); m.front("WhatsApp.exe"); self.assertEqual(m.items, [])  # read in the app
    def test_messages_not_allowed(self):
        fake.Listener.allowed = 2; m = self.messages()
        for i in range(1, 4): until(lambda: m.failed == i); m.look()
        self.assertFalse(m.available)
    def test_sound_is_thinned_out(self):
        l = plat_win.Loopback.__new__(plat_win.Loopback); l.channels, l.step, l.scale, l.at = 2, 6.0, 32767, 0.0
        got = l.thin(array.array("f", [.5] * 960), 480); self.assertEqual(len(got), 80); self.assertAlmostEqual(got[0], 16383, delta=2); self.assertEqual(list(l.thin(None, 48)), [0] * 8)
        l.step = 44100 / 8000; l.at = 0.0; self.assertAlmostEqual(sum(len(l.thin(None, 441)) for _ in range(100)), 8000, delta=100)
    def test_slider_ends_on_the_newest(self):
        t = plat_win.Tools.__new__(plat_win.Tools); t.want, t.setting, sent, waiting = {}, {}, [], []
        class Work:
            def run(self, fn, cb): fn(); waiting.append(cb)
        t.work = Work()
        for v in (1, 2, 3): plat_win.Tools.latest(t, "volume", v, sent.append)
        waiting.pop()(None); waiting.pop()(None); self.assertEqual((sent, waiting), ([1, 3], []))

if __name__ == "__main__": unittest.main()
