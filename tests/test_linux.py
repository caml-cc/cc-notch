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
        m = self.messages(); opened = []; m.launch = opened.append
        m.go({"entry": "", "kind": ["discord"]}); m.go({"entry": "org.kde.neochat", "kind": ["neochat"]}); m.go({"entry": "../../etc/x", "kind": ["discord"]}); m.go({"kind": ["signal"]})
        self.assertEqual(opened, ["vesktop", "", "vesktop", ""]); self.assertFalse(self.pl.desktop_file("a b"))
    def messages(self):
        m = self.pl.Messages.__new__(self.pl.Messages); core.MessagesBase.__init__(m); m.apps, m.polite, m.bring = ["discord", "telegram"], False, lambda names: None; return m
    def test_kwin_is_asked_to_bring_the_app_up(self):
        asked = []; real = self.pl.scripting; self.addCleanup(lambda: setattr(self.pl, "scripting", real))
        def scripting(bus, what, *a, then=lambda *a: None): asked.append((what,) + a); then(1 if what == "loadScript" else None)
        self.pl.scripting = scripting; m = self.pl.Messages.__new__(self.pl.Messages); m.bus = None
        m.bring(["discord", "", "com.discordapp.Discord", "a\"b"]); self.assertEqual(asked, [("unloadScript", "cc-notch-bring"), ("loadScript", str(core.STATE / "bring.js"), "cc-notch-bring"), ("start",)])
        js = (core.STATE / "bring.js").read_text(); self.assertIn('var names = ["com.discordapp.discord", "discord"], until = ', js); self.assertNotIn("@", js)
        asked.clear(); m.bring(["", "../x"]); self.assertEqual(asked, [])  # nothing safe to look for
    def test_a_click_opens_the_chat_and_takes_the_message_off(self):
        m = self.messages(); did = []; m.launch = lambda e: did.append(("launch", e)); m.press = lambda nid, act, then: (did.append(("press", nid, act)), then()); m.bring = lambda names: did.append(("bring", names))
        m.take("discord", 0, "", "Noor", "hi", ["default", "View"], {}); m.take("discord", 0, "", "Sami", "yo", [], {}); m._items[1]["nid"] = 7; m._items[0]["nid"] = 8
        shown = [dict(i) for i in m.items]; m.go({"id": shown[1]["id"], "nid": 99, "act": "other", "kind": ["discord"]})  # what's kept counts, not what's sent
        self.assertEqual(did, [("press", 7, "default"), ("launch", ""), ("bring", ["discord", ""])]); self.assertEqual([i["title"] for i in m.items], ["Sami"])
        did.clear(); m.go(shown[0]); self.assertEqual(did, [("launch", ""), ("bring", ["discord", ""])]); self.assertEqual(m.items, [])  # no action to press: only the app
    def test_messages_read_in_their_app_leave_the_notch(self):
        m = self.messages(); m.launch = lambda e: None
        for who in ("Noor", "Sami", "Ali"): m.take("discord", 0, "", who, "hi", [], {})
        m.take("telegram", 0, "", "Kim", "hey", [], {}); m._items[3]["nid"], m._items[2]["nid"] = 1, 2
        class Msg:
            def __init__(s, member, *args): s.member, s.args = member, list(args)
            def get_member(s): return s.member
            def get_args_list(s): return s.args
            def get_type(s): return 1
        m.seen(None, Msg("NotificationClosed", 1, 1)); self.assertEqual(len(m.items), 4)  # only timed out
        m.seen(None, Msg("NotificationClosed", 1, 2)); m.seen(None, Msg("CloseNotification", 2)); self.assertEqual([i["title"] for i in m.items], ["Kim", "Ali"])
        m.front("discord discord"); self.assertEqual([i["title"] for i in m.items], ["Kim"]); m.front(""); self.assertEqual(len(m.items), 1)

if __name__ == "__main__": unittest.main()
