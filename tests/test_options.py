"""The advanced settings: that the table holds together, and taking changes back."""
import json, re, unittest
from pathlib import Path
from test_core import Base, core, until
import options

class OptionsTest(Base):
    def test_the_table(self):
        keys = [r["key"] for r in options.ROWS]; self.assertEqual(len(keys), len(set(keys)))
        here = Path(__file__).resolve().parent.parent / "src"; used = "".join(f.read_text() for f in [*here.glob("*.py"), *here.glob("ui/*.qml")] if f.name != "options.py")
        for r in options.ROWS:
            with self.subTest(r["key"]):
                self.assertEqual(core.DEFAULTS[r["key"]], r["default"]); ok = core.ALLOWED.get(r["key"], lambda v: True); self.assertTrue(ok(r["default"]))
                if r["kind"] == "slide":
                    self.assertTrue(ok(r["low"]) and ok(r["high"])); self.assertTrue(r.get("shared") or not ok(r["high"] + 1))
                    self.assertEqual((r["high"] - r["low"]) % r["by"], 0); self.assertEqual((r["default"] - r["low"]) % r["by"], 0)  # or the buttons couldn't get back to it
                for o in r.get("options", []): self.assertTrue(ok(o[1]))
                self.assertRegex(used, rf'(opt\.|values\.|conf\[")' + r["key"] + r"\b")  # it does something
    def test_reset_and_undo(self):
        c = core.Config(); told = []; c.edited.connect(told.append); c.saved["mine"] = 1
        c.set("glow", 50); c.set("motion", 0); c.set("glow", 151); self.assertEqual(c["glow"], 50); del told[:]
        c.reset(["glow"]); self.assertEqual((c["glow"], c["motion"], told, c.canUndo), (100, 0, ["glow"], True)); c.undo(); self.assertEqual((c["glow"], c.canUndo), (50, False))
        c.reset([]); self.assertEqual((c["glow"], c["motion"], json.loads(c.file.read_text())), (100, 100, {"mine": 1})); self.assertEqual(core.Config()["motion"], 100)
        c.set("flare", 3); self.assertFalse(c.canUndo); c.undo(); self.assertEqual(c["flare"], 3)
    def test_edits_by_hand_apply(self):
        c = core.Config(); c.watch(); self.addCleanup(c.eye.deleteLater); told = []; c.edited.connect(told.append)
        c.file.write_text('{"glow": 70, "open_width": 9999}'); until(lambda: told); self.assertEqual((c["glow"], c["open_width"], told), (70, 580, ["glow"]))
        c.file.write_text('{"glow": 7'); c.file.write_text('{"glow": 80}'); until(lambda: c["glow"] == 80)
        core.write_private(c.file, {"glow": 90}); until(lambda: c["glow"] == 90); c.set("motion", 50); self.assertEqual(json.loads(c.file.read_text()), {"glow": 90, "motion": 50})

if __name__ == "__main__": unittest.main()
