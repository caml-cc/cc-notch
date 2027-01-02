"""Night light: what the system is asked, and that turning off puts back what was there."""
import json, unittest
from types import SimpleNamespace as N
from test_core import Base, core, until
import pc

class PCTest(Base):
    def system(self, night=False):
        did = []; state = {"night": night}
        def n(on=None, before=None):
            if on is None: return state["night"]
            did.append(("night", on, before)); state["night"] = on; return on
        return N(__name__="plat_linux", night=n, night_before=lambda: {"Active": "false", "Mode": "Automatic"}), did, state
    def test_night_light_puts_back_what_was_there(self):
        s, did, state = self.system(); p = pc.PC(core.Worker(), s); until(lambda: p.hasNight); self.assertFalse(p.nightLight)
        p.toggleNight(); until(lambda: p.nightLight); self.assertEqual(json.loads((core.STATE / "before.json").read_text())["night"], {"Active": "false", "Mode": "Automatic"})
        q = pc.PC(core.Worker(), s); until(lambda: q.nightLight)  # after a restart it still knows
        q.toggleNight(); until(lambda: not q.nightLight); self.assertEqual(did[-1], ("night", False, {"Active": "false", "Mode": "Automatic"})); self.assertNotIn("night", json.loads((core.STATE / "before.json").read_text()))
    def test_it_hears_plasma_s_own_switch(self):
        s, did, state = self.system(); p = pc.PC(core.Worker(), s); until(lambda: p.hasNight); state["night"] = True; p.refresh(); until(lambda: p.nightLight)
    def test_where_a_system_cant(self):
        p = pc.PC(core.Worker(), N(__name__="plat_mac", night=lambda on=None, before=None: None)); until(lambda: True); self.assertFalse(p.hasNight); p.toggleNight()

class KDENightTest(Base):
    """plat_linux.night against a KWin that answers as Plasma 6 does."""
    def setUp(self):
        super().setUp()
        try: import plat_linux
        except ImportError: self.skipTest("needs dbus-python")
        self.pl = plat_linux; self.state = {"available": True, "enabled": True, "running": True, "inhibited": False}; self.calls = []; self.config = {"Active": "true", "Mode": "Automatic"}
        test = self
        class Light:
            def inhibit(self, timeout=0): test.calls.append("inhibit"); test.state.update(inhibited=True, running=False); return 7
            def uninhibit(self, cookie, timeout=0): test.calls.append(("uninhibit", int(cookie))); test.state.update(inhibited=False, running=test.state["enabled"] and test.config["Mode"] != "Night")
        for name, fake in (("night_light", lambda: (Light(), dict(self.state))), ("reconfigure", lambda: self.calls.append("reconfigure")), ("kwin", self.kwin)):
            real = getattr(plat_linux, name); self.addCleanup(setattr, plat_linux, name, real); setattr(plat_linux, name, fake)
        real = plat_linux.shutil.which; self.addCleanup(setattr, plat_linux.shutil, "which", real); plat_linux.shutil.which = lambda n: "/usr/bin/" + n
        self.addCleanup(setattr, plat_linux, "night_cookie", None)
    def kwin(self, key, value=None):
        if value is None: return self.config[key]
        self.config[key] = value; self.calls.append((key, value))
        if key == "Mode" and value == "Constant": self.state["running"] = True
    def test_off_pauses_it_as_plasma_does(self):
        self.assertTrue(self.pl.night()); self.assertFalse(self.pl.night(False, {"Active": "true", "Mode": "Automatic"})); self.assertEqual(self.calls, ["inhibit"]); self.assertFalse(self.pl.night())
        self.assertTrue(self.pl.night(True)); self.assertEqual(self.calls[-1], ("uninhibit", 7)); self.assertNotIn("reconfigure", self.calls)  # Plasma's settings weren't touched
    def test_on_in_the_day_turns_it_on_in_settings_and_off_puts_them_back(self):
        self.state.update(running=False); before = self.pl.night_before(); self.assertTrue(self.pl.night(True, before)); self.assertEqual(self.config, {"Active": "true", "Mode": "Constant"})
        self.pl.night(False, before); self.assertEqual(self.config, {"Active": "true", "Mode": "Automatic"}); self.assertIn("inhibit", self.calls)
    def test_without_night_light(self): self.state["available"] = False; self.assertIsNone(self.pl.night())

if __name__ == "__main__": unittest.main()
