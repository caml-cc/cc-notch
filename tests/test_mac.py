"""macOS logic. Uses a fake AppKit, so it runs anywhere; it can't prove how a real Mac draws or places the window."""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace as N
from test_core import Base, core, until
sys.path.insert(0, str(Path(__file__).parent / "fake_macos"))
for m in ("AppKit", "Foundation", "objc", "plat_mac"): sys.modules.pop(m, None)
import AppKit, objc, plat_mac

class MacTest(Base):
    def setUp(self):
        super().setUp(); self.ran = []; self.say = {}; real = plat_mac.out; self.addCleanup(setattr, plat_mac, "out", real)
        def out(*a):
            self.ran.append(a[-1])
            for k, v in self.say.items():
                if k in " ".join(a): return v
            return ""
        plat_mac.out = out; AppKit.NSRunningApplication.open_apps = set()
    def test_wraps_the_housing_and_only_takes_the_mouse_there(self):
        s = plat_mac.Shape(core.DEFAULTS); self.assertEqual((s.cutWidth, s.cutHeight), (180, 32))
        s.attach(N(winId=lambda: 1, width=lambda: 680, height=lambda: 492)); f = objc.window.frame()
        self.assertEqual((f.origin.x, f.origin.y), (395, 464)); s.set(250, 0, 180, 32)
        AppKit.NSEvent.at = (735, 956); s.look(); self.assertTrue(s.hovered); self.assertFalse(objc.window.ignore)
        AppKit.NSEvent.at = (735, 900); s.look(); self.assertFalse(s.hovered); self.assertTrue(objc.window.ignore)
    def test_pointer_becomes_an_arrow_over_the_notch_only(self):
        s = plat_mac.Shape(core.DEFAULTS); s.attach(N(winId=lambda: 1, width=lambda: 680, height=lambda: 492)); s.set(250, 0, 180, 32); self.addCleanup(setattr, AppKit.App, "active", False)
        def at(x, y): AppKit.NSCursor.shape = "text"; AppKit.NSEvent.at = (x, y); s.look(); return AppKit.NSCursor.shape
        self.assertEqual(at(735, 900), "text"); self.assertEqual(at(735, 950), "arrow"); self.assertEqual(at(736, 950), "arrow")  # also when the app behind sets it back
        AppKit.App.active = True; self.assertEqual(at(737, 950), "text")
    def test_keyboard_is_borrowed_and_given_back(self):
        flags = []; s = plat_mac.Shape(core.DEFAULTS); s.type(True); s.attach(N(winId=lambda: 1, width=lambda: 680, height=lambda: 492, setFlag=lambda f, on: flags.append(on)))
        did = []; w = objc.window; self.addCleanup(lambda: [delattr(w, n) for n in ("makeKeyWindow", "orderOut_")]); w.makeKeyWindow = lambda: did.append("take"); w.orderOut_ = lambda x: did.append("give")
        s.type(True); s.type(False); self.assertEqual((flags, did), ([False, True], ["take", "give"]))
    def test_bottom_corner_is_a_plain_pill(self):
        s = plat_mac.Shape({**core.DEFAULTS, "edge": "bottom", "position": 0}); self.assertEqual((s.cutWidth, s.cutHeight, s.screens), (0, 0, ["Built-in"]))
        s.attach(N(winId=lambda: 1, width=lambda: 680, height=lambda: 460)); f = objc.window.frame(); self.assertEqual((f.origin.x, f.origin.y, f.size.width), (0, 0, 680))
        s.set(0, 428, 150, 32); AppKit.NSEvent.at = (40, 5); s.look(); self.assertTrue(s.hovered); self.assertEqual(s.eye.interval(), 12); AppKit.NSEvent.at = (40, 400); s.look(); self.assertFalse(s.hovered); self.assertEqual(s.eye.interval(), 50)
    def test_spotify(self):
        m = plat_mac.Music(core.Worker(), False); self.assertEqual(self.ran, [])  # never launches a player that isn't open
        AppKit.NSRunningApplication.open_apps = {"com.spotify.client"}; self.say = {"com.spotify.client": "playing\nSong\nArtist\n200000\n61,5\nhttps://example.com/a.jpg\n"}
        m.heard("com.spotify.client.PlaybackStateChanged", {"Player State": "Playing", "Name": "Song", "Artist": "Artist", "Duration": 200000}); self.assertEqual((m.title, m.playing, m.length), ("Song", True, 200))
        until(lambda: m.art); self.assertAlmostEqual(m.now(), 61.5, delta=1); m.toggle(); until(lambda: any("playpause" in r for r in self.ran))
        AppKit.NSRunningApplication.open_apps = set(); m.recheck(); self.assertEqual(m.title, "")
    def test_clipboard_skips_passwords(self):
        t = plat_mac.Tools(core.Worker()); b = AppKit.NSPasteboard.board
        b.put("one"); t.watch(); b.put("hunter2", "org.nspasteboard.ConcealedType"); t.watch(); b.put("two"); t.watch(); b.put("one"); t.watch(); self.assertEqual(t.clips, ["one", "two"])
    def test_controls(self):
        t = plat_mac.Tools(core.Worker()); self.say = {"get volume": "output volume:44, input volume:50, alert volume:100, output muted:false", "listallhardwareports": "Hardware Port: Wi-Fi\nDevice: en0\nEthernet Address: x", "getairportpower": "Wi-Fi Power (en0): On"}
        t.loadControls(); until(lambda: t.wifi); self.assertEqual((t.volume, t.wifi), (.44, "enabled")); t.setVolume(.1); t.setVolume(.7); until(lambda: "set volume output volume 70" in self.ran)

if __name__ == "__main__": unittest.main()
