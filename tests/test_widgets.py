"""The widgets on the desktop: what they're told, what they can do, and the folders Plasma gets."""
import json, os, re, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace as N
from test_core import Base, core, until
import caldav, extras, mail, plasmoids, widgets

class Call(core.Discord):
    def dial(self): pass

class DeskTest(Base):
    def desk(self, **system):
        w = core.Worker(); self.conf = c = core.Config(); self.did = did = []
        m = core.MusicBase(w, False); m.send = lambda a, s=0.0: did.append((a, s)); box = mail.MailBase(w, c); box.timer.stop(); box.tick = lambda: None; talk = core.MessagesBase(); talk.launch = did.append
        self.parts = {"Music": m, "Discord": Call(w, lambda: []), "Focus": core.Focus(c), "Tasks": core.Tasks(), "Messages": talk, "Mail": box, "Calendar": caldav.Agenda(w, c), "Things": extras.Things(w, c)}; self.addCleanup(self.parts["Calendar"].timer.stop); self.parts["Things"].sky.stop(); d = widgets.Desk(c, self.parts, N(**system)); self.told = []; d.told.connect(self.told.append); return d
    def test_only_tells_what_is_new_and_looked_at(self):
        d = self.desk(); self.parts["Tasks"].add("one"); self.assertFalse(d.timer.isActive())  # nobody is asking
        d.waiting = lambda kind: kind in ("music", "focus"); m = self.parts["Music"]; m.update("Song", "Artist", "", 200, True); until(lambda: self.told); self.assertEqual(self.told, ["music"])
        v = json.loads(d.text("music"))["v"]; end = time.monotonic() + .8; until(lambda: time.monotonic() > end); self.assertEqual((self.told, json.loads(d.text("music"))["v"]), (["music"], v))  # the song goes on, and the widget counts that itself
        m.seek(90); until(lambda: len(self.told) == 2); self.assertAlmostEqual(time.time() - json.loads(d.text("music"))["zero"] / 1000, 90, delta=1)
        self.told.clear(); f = self.parts["Focus"]; f.toggle(); until(lambda: self.told); end = time.monotonic() + 1.3; until(lambda: time.monotonic() > end); self.assertEqual(self.told, ["focus"]); f.reset()
    def test_buttons(self):
        d = self.desk(); m = self.parts["Music"]; m.update("Song", "Artist", "", 200, True)
        for a in ("toggle", "next", "send", "__init__", "deleteLater"): d.do("music", a, "")
        d.do("music", "seek", "900"); d.do("music", "seek", "nan"); d.do("music", "seek", "-3"); self.assertEqual(self.did, [("toggle", 0.0), ("next", 0.0), ("seek", 200.0)])
        d.do("todo", "add", "milk"); t = self.parts["Tasks"]; d.do("todo", "toggle", t.items[0]["id"]); self.assertEqual(t.done, 1); d.do("todo", "clear", ""); self.assertEqual(t.items, [])
        d.do("focus", "pick", "50"); self.assertEqual(self.conf["focus_minutes"], 50); d.do("focus", "toggle", ""); d.do("focus", "pick", "15"); self.assertEqual(self.conf["focus_minutes"], 50); d.do("focus", "reset", "")
        self.did.clear(); self.parts["Messages"].add({"app": "Telegram", "title": "N", "text": "t", "time": "", "entry": "org.telegram.desktop"}); d.do("messages", "open", "org.telegram.desktop"); self.assertEqual(self.did, []); d.do("messages", "open", self.parts["Messages"].items[0]["id"]); self.assertEqual((self.did, self.parts["Messages"].items), (["org.telegram.desktop"], []))
        d.do("nonsense", "x", ""); self.assertEqual(d.text("nonsense"), "{}"); self.assertNotIn("kind", d.text("messages"))
    def test_they_follow_the_look_of_the_notch(self):
        d = self.desk(); light = lambda kind: d.look(kind)["light"]; m = self.parts["Music"]; m._tint = "#c0394b"; self.assertEqual([light(k) for k in ("music", "call", "mail")], ["#c0394b", "#555560", widgets.LIGHTS["mail"]]); self.parts["Discord"].channel_id = "1"; self.assertEqual(light("call"), widgets.LIGHTS["call"])
        for k, v in {"glow_from": "accent", "accent": "#30d158", "glow": 50, "contrast": 200, "corner_open": 10, "focus_choices": "5 10 15 20"}.items(): self.conf.set(k, v)
        self.assertEqual((light("mail"), light("music")), ("#30d158", "#c0394b")); self.conf.set("glow_cover", False); self.assertEqual(light("music"), "#30d158"); now = d.look("focus"); self.assertEqual((now["glow"], now["contrast"], now["corner"], now["choices"]), (50, 200, 10, [5, 10, 15, 20]))
        d.waiting = lambda kind: kind == "todo"; d.text("todo"); d.flush(); self.told.clear(); self.conf.set("contrast", 70); until(lambda: self.told); self.assertEqual(self.told, ["todo"])
        d = self.desk(native=lambda: True); new = []; d.themed.connect(lambda: new.append(1)); [self.conf.set("glow", v) for v in (10, 20, 30)]; self.assertEqual((new, d.calm.isActive()), ([], True))  # macOS's own wait until the slider rests
    def test_lights_are_the_notch_s(self):
        root = Path(widgets.__file__).parent; shade = re.search(r"color shade: opt\.glow_from.*", (root / "ui/Notch.qml").read_text()).group(); tabs = dict(re.findall(r'(\d+): (?:calling \? |opt\.glow_cover && Music\.tint \|\| )?"(#\w+)"', shade)); there = {k: tabs[n] for k, n in {"music": "0", "messages": "1", "mail": "5", "call": "7", "focus": "8", "todo": "9", "calendar": "10"}.items()}; self.assertEqual({k: widgets.LIGHTS[k] for k in there}, there)
        swift = re.search(r"let lights.*", (root.parent / "packaging/widgets/Look.swift").read_text()).group(); mac = {k: "#" + v for k, v in re.findall(r'"(\w+)": 0x(\w+)', swift)}; self.assertEqual({k: mac.get(k) for k in widgets.LIGHTS if k not in ("messages", "photos", "board")}, {k: v for k, v in widgets.LIGHTS.items() if k not in ("messages", "photos", "board")})  # macOS's own have none of these
    def test_the_sizes_are_macos_s_and_the_same_in_the_card(self):
        card = (Path(widgets.__file__).parent / "ui/Card.qml").read_text(); fam = re.search(r'property string family: \[(.*?)\]\.includes\(kind\) \? "small" : \[(.*?)\]\.includes\(kind\) \? "large"', card)
        small, large = (re.findall(r'"(\w+)"', g) for g in fam.groups()); self.assertEqual({k: "small" for k in small} | {k: "large" for k in large}, widgets.FAMILY)
        self.assertIn("implicitWidth: family === \"small\" ? 170 : 364; implicitHeight: family === \"large\" ? 382 : 170", card); self.assertEqual(widgets.SIZES, {"small": (170, 170), "medium": (364, 170), "large": (364, 382)})
        self.assertTrue(set(widgets.FAMILY) <= set(widgets.KINDS))
    def test_the_small_ones(self):
        d = self.desk(); t = self.parts["Things"]; t.sky.stop(); t.tick.stop(); d.waiting = lambda kind: kind == "water"; d.text("water"); d.flush(); self.told.clear()
        d.do("water", "add", ""); until(lambda: self.told); self.assertEqual((self.told, json.loads(d.text("water"))["glasses"]), (["water"], 1)); self.assertEqual(json.loads(d.text("water"))["light"], widgets.LIGHTS["water"])
        m = json.loads(d.text("moon")); self.assertEqual(len(m["week"]), 7); self.assertEqual(m["name"], extras.moon(t.day)["name"]); self.conf.set("water_goal", 10); self.assertEqual(json.loads(d.text("water"))["goal"], 10)
        for n in range(30): d.do("water", "add", "")
        self.assertEqual(json.loads(d.text("water"))["glasses"], 20)  # no more than fit
    def test_mail_opens_only_its_own(self):
        d = self.desk(); box = self.parts["Mail"]; a = mail.Account({"address": "you@example.com", "host": "x", "password": "made-up-secret"}); a.status, a.items = "ready", [{"uid": 1, "title": "Noor", "text": "Hi", "time": "", "at": 1, "account": "you@example.com", "id": "a@b"}]; box.all = [a]; opened = []; box.open = lambda *x: opened.append(x)
        d.do("mail", "open", "other"); d.do("mail", "open", "a@b"); self.assertEqual(opened, [("you@example.com", "a@b")]); self.assertNotIn("made-up-secret", d.text("mail"))
    def test_places(self):
        d = self.desk(settle=lambda w: None); self.assertTrue(d.drawn); self.assertNotIn("messages", [k["key"] for k in d.kinds]); [d.toggle(k) for k in ("music", "todo", "nonsense")]; self.assertEqual(d.shown, ["music", "todo"])
        a, b = d.spot("music"), d.spot("todo"); self.assertGreaterEqual(b["y"], a["y"] + a["h"]) if a["x"] == b["x"] else self.assertLess(b["x"], a["x"])
        d.place("todo", 30, 60); self.assertEqual((d.spot("todo")["x"], d.spot("todo")["y"]), (30, 60)); d.place("todo", 90000, 60); self.assertLess(d.spot("todo")["x"], 5000); self.assertEqual(self.conf["widgets"]["todo"], [90000, 60])  # that screen may come back
        d.toggle("todo"); self.assertEqual(d.shown, ["music"]); d.place("todo", 1, 1); self.assertEqual(d.shown, ["music"]); self.assertEqual(core.Config()["widgets"], {"music": []})
        for bad in ({"music": [1]}, {"music": ["a", 2]}, {"music": 3}): self.conf.set("widgets", bad); self.assertEqual(self.conf["widgets"], {"music": []})
        self.assertEqual(self.desk().shown, [])  # on KDE, Plasma has them

class PlasmaTest(unittest.TestCase):
    def test_folders(self):
        with tempfile.TemporaryDirectory() as t:
            made = plasmoids.write(t); self.assertEqual(len(made), len(plasmoids.KINDS))
            for folder, kind in zip(made, plasmoids.KINDS):
                about = json.loads((folder / "metadata.json").read_text()); self.assertEqual((about["KPlugin"]["Id"], about["KPackageStructure"]), (folder.name, "Plasma/Applet")); ui = folder / "contents/ui"; main = (ui / "main.qml").read_text(); self.assertIn(f'kind: "{kind}"', main); self.assertNotIn("@KIND@", main)
                own = ui / ("v" + plasmoids.build()); self.assertEqual(sorted(p.name for p in own.iterdir()), sorted(plasmoids.DRAWN)); self.assertTrue(all((own / f).read_bytes() == (ui / f).read_bytes() for f in plasmoids.DRAWN))  # the card also in a folder of its own version
                for f in ui.glob("*.qml"): self.assertFalse([l for l in f.read_text().splitlines() if l.startswith("import") and "Platform" in l], f)  # Plasma doesn't have that
                for name in ("Discord.", "Music.", "Tasks.", "Mail.", "Config."): self.assertNotIn(" " + name, (ui / "Card.qml").read_text())
    def test_install_and_remove(self):
        if os.name == "nt": self.skipTest("only for Plasma")
        with tempfile.TemporaryDirectory() as t:
            old = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old))); tool = Path(t, "bin/kpackagetool6"); tool.parent.mkdir(); os.environ.update(XDG_DATA_HOME=t + "/data", PATH=f"{tool.parent}:{old['PATH']}", LOG=t + "/log")
            tool.write_text('#!/bin/sh\necho "$3" >> "$LOG"; d="$XDG_DATA_HOME/plasma/plasmoids"; mkdir -p "$d"\ncase $3 in --remove) rm -r "$d/$4";; *) rm -rf "$d/${4##*/}"; cp -r "$4" "$d/";; esac\n'); tool.chmod(0o755); log = Path(t, "log")
            self.assertFalse(plasmoids.install()); self.assertEqual(log.read_text().split(), ["--install"] * len(plasmoids.KINDS)); log.write_text(""); self.assertFalse(plasmoids.install()); self.assertEqual(log.read_text(), "")  # nothing new
            (plasmoids.home() / "com.circuitcamel.ccnotch.todo/contents/ui/Card.qml").write_text("old"); self.assertFalse(plasmoids.install()); self.assertEqual(log.read_text().split(), ["--upgrade"])  # a new card shows at once
            log.write_text(""); (plasmoids.home() / "com.circuitcamel.ccnotch.todo/contents/ui/main.qml").write_text("old"); self.assertTrue(plasmoids.install()); self.assertEqual(log.read_text().split(), ["--upgrade"])  # a new main.qml waits for Plasma to start again
            other = plasmoids.home() / "org.example.other"; other.mkdir(); plasmoids.remove(); self.assertEqual(list(plasmoids.home().iterdir()), [other]); plasmoids.remove()

if __name__ == "__main__": unittest.main()
