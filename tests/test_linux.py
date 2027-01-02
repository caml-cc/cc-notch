"""Plasma's clipboard and messages, with Klipper and the apps faked: what's taken off the list, and which app a message opens."""
import os, unittest
from pathlib import Path
from test_core import Base, core

class LinuxTest(Base):
    def setUp(self):
        super().setUp()
        try: import plat_linux
        except ImportError: self.skipTest("needs dbus-python")
        self.pl = plat_linux
    def test_clipboard_items_can_be_taken_off(self):
        asked = []; history = ["third", "second", "first"]
        class Klipper:
            def getClipboardHistoryMenu(self, reply_handler, error_handler): reply_handler(list(history))
            def clearClipboardContents(self, reply_handler, error_handler): asked.append("clear"); history.pop(0); reply_handler()
            def setClipboardContents(self, text, reply_handler, error_handler): history[:] = [text] + [h for h in history if h != text]; reply_handler()  # as Klipper, it moves up
        t = self.pl.Tools.__new__(self.pl.Tools); core.ToolsBase.__init__(t, core.Worker()); t.klip = lambda: Klipper(); self.assertTrue(t.canForget)
        t.readClips(); self.assertEqual(t.clips, ["third", "second", "first"])
        t.forget("second"); self.assertEqual((t.clips, asked), (["third", "first"], [])); t.readClips(); self.assertEqual(t.clips, ["third", "first"])  # stays off
        t.forget("third"); self.assertEqual(asked, ["clear"]); t.readClips(); self.assertEqual(t.clips, ["first"])  # the one that would paste is emptied
        t.copy("second"); self.assertEqual(t.clips, ["second", "first"])  # copied again, it's back
        t.forget("first"); history[:] = ["first"] + [h for h in history if h != "first"]; t.readClips(); self.assertEqual(t.clips[0], "first")  # copied again somewhere else
    def test_a_message_opens_its_app(self):
        apps = core.STATE / "share/applications"; apps.mkdir(parents=True); (apps / "vesktop.desktop").write_text("[Desktop Entry]\n")
        env = {"XDG_DATA_HOME": str(core.STATE / "share"), "XDG_DATA_DIRS": str(core.STATE / "none")}; real = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(real))); os.environ.update(env)
        m = self.pl.Messages.__new__(self.pl.Messages); opened = []; m.launch = opened.append
        m.go({"entry": "", "kind": ["discord"]}); m.go({"entry": "org.kde.neochat", "kind": ["neochat"]}); m.go({"entry": "../../etc/x", "kind": ["discord"]}); m.go({"kind": ["signal"]})
        self.assertEqual(opened, ["vesktop", "", "vesktop", ""]); self.assertFalse(self.pl.desktop_file("a b"))

if __name__ == "__main__": unittest.main()
