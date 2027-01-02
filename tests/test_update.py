"""Updating from Settings, against a made-up repository. Needs git."""
import os, subprocess, sys, unittest
from pathlib import Path
from test_core import Base, core, until
import update

class UpdateTest(Base):
    def setUp(self):
        super().setUp(); d = Path(self.dir.name); self.hub, self.copy, self.here = d / "hub", d / "my copy", d / "installed"; self.hub.mkdir(); self.here.mkdir(); self.ran = d / "ran"
        for k, v in {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}.items():
            old = os.environ.get(k); os.environ[k] = v; self.addCleanup(lambda k=k, old=old: os.environ.pop(k) if old is None else os.environ.__setitem__(k, old))
        self.git(self.hub, "init", "-q", "-b", "main"); self.commit("first"); self.git(d, "clone", "-q", str(self.hub), str(self.copy)); self.note()
    def git(self, where, *a): return subprocess.run(["git", "-C", str(where), "-c", "user.name=x", "-c", "user.email=x@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
    def commit(self, title, where=None, name="file"): where = where or self.hub; (where / name).write_text(title); self.git(where, "add", "-A"); self.git(where, "commit", "-q", "-m", title); return self.git(where, "rev-parse", "HEAD")
    def note(self): (self.here / "from").write_text(f"{self.copy}\n{self.git(self.copy, 'rev-parse', 'HEAD')}\n2027-01-01\n")
    def updates(self, code=0):
        u = update.Updates(core.Worker(), self.here); u.installer = lambda: [sys.executable, "-c", f"import os; open({str(self.ran)!r}, 'w').write(os.getcwd()); print('The reason.'); raise SystemExit({code})"]; return u
    def check(self, u): u.check(); self.assertEqual(u.status, "checking"); until(lambda: u.status != "checking")
    def test_finds_and_installs(self):
        u = self.updates(); self.assertEqual((u.status, u.version[:8], u.note), ("idle", "Version ", "")); u.install(); self.assertEqual(u.status, "idle")
        self.check(u); self.assertEqual((u.status, u.news), ("latest", [])); self.commit("second"); new = self.commit("third"); self.check(u); self.assertEqual((u.status, u.news), ("new", ["third", "second"]))
        self.commit("after looking"); u.install(); until(lambda: u.status != "updating"); self.assertEqual(self.git(self.copy, "rev-parse", "HEAD"), new); self.assertEqual(Path(self.ran.read_text()).resolve(), self.copy.resolve())  # what was shown, nothing later
    def test_says_how_it_went_after_starting_again(self):
        core.write_private(core.STATE / "update.json", {"to": self.git(self.copy, "rev-parse", "HEAD")}); self.assertEqual(self.updates().note, "Updated just now."); self.assertEqual(self.updates().note, "")
        core.write_private(core.STATE / "update.json", {"to": "0" * 40}); self.assertIn("didn't finish", self.updates().note)
    def test_a_failed_installer(self):
        self.commit("second"); u = self.updates(3); self.check(u); u.install(); until(lambda: u.status != "updating"); self.assertEqual((u.status, u.note, u.news), ("new", "The reason.", ["second"])); self.assertFalse((core.STATE / "update.json").exists())
        self.assertTrue(self.ran.exists()); self.ran.unlink(); u.install(); until(lambda: u.status != "updating"); self.assertTrue(self.ran.exists())  # can be tried again
    def test_pulled_but_not_installed(self):
        self.commit("second"); self.git(self.copy, "pull", "-q"); u = self.updates(); self.check(u); self.assertEqual((u.status, u.news), ("new", ["second"]))
    def test_own_changes_are_left_alone(self):
        (self.copy / "file").write_text("mine"); self.commit("second"); u = self.updates(); self.check(u); u.install(); until(lambda: u.status != "updating"); self.assertIn("were changed", u.note); self.assertEqual((self.copy / "file").read_text(), "mine"); self.assertFalse(self.ran.exists())
        self.git(self.copy, "checkout", "-q", "file"); self.commit("my own", self.copy, "other"); self.check(u); self.assertEqual(u.status, "idle"); self.assertIn("different way", u.note)
    def test_switching_branch(self):
        self.git(self.hub, "switch", "-q", "-c", "unstable"); new = self.commit("unstable work"); self.git(self.hub, "switch", "-q", "main")
        u = self.updates(); self.assertEqual((u.branch, [b[1] for b in u.branches]), ("main", ["main"]))  # before it looked, only what the clone knew
        self.check(u); self.assertEqual(u.branches, [["Stable", "main"], ["Unstable", "unstable"]])
        u.pick("nope"); u.pick("main"); self.assertEqual(u.wanted, ""); u.pick("unstable"); self.assertEqual(u.wanted, "unstable")
        u.install(); self.assertEqual(u.status, "updating"); until(lambda: u.status != "updating")
        self.assertEqual((self.git(self.copy, "rev-parse", "HEAD"), self.git(self.copy, "branch", "--show-current"), u.branch, u.wanted, u.status), (new, "unstable", "unstable", "", "idle")); self.assertTrue(self.ran.exists())
        self.note(); self.ran.unlink(); u = self.updates(); self.assertEqual(u.branch, "unstable"); u.pick("main"); u.install(); until(lambda: u.status != "updating")
        self.assertEqual(self.git(self.copy, "branch", "--show-current"), "main"); self.assertTrue(self.ran.exists())  # and back
    def test_switching_leaves_own_changes_alone(self):
        self.git(self.hub, "switch", "-q", "-c", "unstable"); self.commit("unstable work"); self.git(self.hub, "switch", "-q", "main"); (self.copy / "file").write_text("mine")
        u = self.updates(); self.check(u); u.pick("unstable"); u.install(); until(lambda: u.status != "updating")
        self.assertIn("were changed", u.note); self.assertEqual((u.status, u.wanted, self.git(self.copy, "branch", "--show-current")), ("idle", "unstable", "main")); self.assertFalse(self.ran.exists())
    def test_branch_names(self): self.assertEqual([update.okay(n) for n in ("main", "feature/x", "-x", "a..b", "HEAD", "x.lock", "a b")], [True, True, False, False, False, False, False])
    def test_ahead_is_not_an_update(self): self.commit("my own", self.copy, "other"); self.note(); u = self.updates(); self.check(u); self.assertEqual(u.status, "latest")
    def test_when_it_cannot(self):
        u = self.updates(); self.hub.rename(self.hub.with_name("away")); self.check(u); self.assertEqual(u.status, "idle"); self.assertIn("connection", u.note); self.copy.rename(self.copy.with_name("moved")); self.check(u); self.assertIn("is gone", u.note)
        (self.here / "from").write_text("/x\n\n"); u = self.updates(); self.assertEqual((u.status, u.version), ("none", "")); u.check(); self.assertEqual(u.status, "none"); (self.here / "from").unlink(); self.assertIn("git pull", self.updates().note)
    def test_the_mac_installer_uses_the_python_it_has(self):
        """The Update button starts it without the terminal's PATH."""
        text = (Path(__file__).parents[1] / "install.sh").read_text(); pick = text[text.index("    py=; for p in"):text.index("[[ -n $py ]]")]; d = Path(self.dir.name) / "share"; own = d / "venv/bin/python"; own.parent.mkdir(parents=True); own.symlink_to(sys.executable)
        r = subprocess.run(["/bin/bash", "-c", f"set -euo pipefail; D={str(d)!r}\n{pick}\necho $py"], capture_output=True, text=True, env={"PATH": "/nowhere"}); self.assertEqual(r.stdout.strip(), str(own), r.stderr)

if __name__ == "__main__": unittest.main()
