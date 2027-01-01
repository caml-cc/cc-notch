"""Night light, turbo and screen recording: what each system is asked, and that turning off puts back what was there."""
import json, unittest
from types import SimpleNamespace as N
from test_core import Base, core, until
import pc

class PCTest(Base):
    def system(self, night=False, turbo="balanced"):
        did = []; state = {"night": night, "turbo": turbo}
        def n(on=None, before=None):
            if on is None: return state["night"]
            did.append(("night", on, before)); state["night"] = on; return on
        def t(on=None, before=None):
            if on is None: return state["turbo"] == "performance"
            did.append(("turbo", on, before)); state["turbo"] = "performance" if on else before; return on
        return N(__name__="plat_linux", night=n, turbo=t, turbo_before=lambda: state["turbo"], night_before=lambda: {"Active": "false", "Mode": "Automatic"}, record=lambda: did.append(("record",))), did, state
    def test_turbo_goes_back_to_what_it_was(self):
        s, did, state = self.system(turbo="power-saver"); p = pc.PC(core.Worker(), s); until(lambda: p.hasTurbo); self.assertFalse(p.turbo)
        p.toggleTurbo(); until(lambda: p.turbo); self.assertEqual(json.loads((core.STATE / "before.json").read_text())["turbo"], "power-saver")
        q = pc.PC(core.Worker(), s); until(lambda: q.turbo)  # after a restart it still knows
        q.toggleTurbo(); until(lambda: not q.turbo); self.assertEqual((did[-1], state["turbo"]), (("turbo", False, "power-saver"), "power-saver")); self.assertNotIn("turbo", json.loads((core.STATE / "before.json").read_text()))
    def test_night_light_and_recording(self):
        s, did, _ = self.system(); p = pc.PC(core.Worker(), s); until(lambda: p.hasNight); p.toggleNight(); until(lambda: p.nightLight); p.toggleNight(); until(lambda: not p.nightLight)
        self.assertEqual(did[-1], ("night", False, {"Active": "false", "Mode": "Automatic"})); p.record(); until(lambda: ("record",) in did)
    def test_where_a_system_cant(self):
        p = pc.PC(core.Worker(), N(__name__="plat_mac", turbo=lambda on=None, before=None: None)); until(lambda: True); self.assertFalse(p.hasTurbo or p.hasNight or p.canRecord)
        p.toggleNight(); p.toggleTurbo()  # nothing to do, nothing breaks

if __name__ == "__main__": unittest.main()
