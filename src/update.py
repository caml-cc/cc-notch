"""Updating from Settings: fetches the folder the notch was installed from, and runs its installer again. Nothing is looked up until the user presses the button."""
import os, re, shutil, subprocess, sys
from pathlib import Path
from PySide6.QtCore import QObject, Signal, Slot
import core
from core import QUIET, launch, prop

PAGE = "https://github.com/caml-cc/cc-notch"
class Trouble(Exception): pass

class Updates(QObject):
    changed = Signal()
    def __init__(self, work, here):
        super().__init__(); self.work, self.target, self._status, self._note, self._news = work, "", "idle", "", []
        try: self.folder, self.commit, day = ((here / "from").read_text("utf-8-sig").splitlines() + ["", "", ""])[:3]  # the installer wrote it
        except OSError: self.folder = self.commit = day = ""
        if not re.fullmatch(r"[0-9a-f]{40,64}", self.commit): self.commit = day = ""
        self._version = f"Version {self.commit[:7]}, {day}" if self.commit else ""
        if not self.commit:
            self._status = "none"; self._note = "This copy can't update itself, because it wasn't installed from a git clone." if self.folder else "This is running straight from a folder, so update that with git pull."
        mark = core.STATE / "update.json"; was = core.read_json(mark, None)
        if isinstance(was, dict):
            self._note = "Updated just now." if was.get("to") == self.commit else f"The last update didn't finish. What happened is in {self.log()}"
            try: mark.unlink()
            except OSError: pass
    status = prop(str, "_status", changed)    # none (not possible here), idle, checking, latest, new or updating
    note = prop(str, "_note", changed)
    version = prop(str, "_version", changed)
    news = prop("QVariantList", "_news", changed)  # the titles of what's new, newest first
    @staticmethod
    def log(): return core.STATE / "update.log"
    def set(self, status, note="", news=()): self._status, self._note, self._news = status, note, list(news); self.changed.emit()

    def env(self):
        """Nobody can answer a question from git here, and programs started at login don't get the terminal's PATH."""
        more = [] if sys.platform == "win32" else ["/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / ".local/bin")]
        return {"GIT_SSH_COMMAND": "ssh -o BatchMode=yes", **os.environ, "PATH": os.pathsep.join([os.environ.get("PATH", ""), *more]), "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "LC_ALL": "C"}
    def git(self, *a):
        env = self.env(); git = shutil.which("git", path=env["PATH"])
        if not git: raise Trouble("Updating needs git, which isn't on this computer.")
        try: return subprocess.run([git, "-C", self.folder, *a], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env=env, **QUIET)
        except subprocess.TimeoutExpired: raise Trouble("GitHub didn't answer. Try again later.")
    def has(self, old, new): return self.git("merge-base", "--is-ancestor", old, new).returncode == 0

    @Slot()
    def check(self):
        if self._status in ("idle", "latest", "new"): self.set("checking"); self.work.run(self.look, self.looked)
    def look(self):
        if not (Path(self.folder) / ".git").exists(): raise Trouble(f"The folder it was installed from is gone: {self.folder}")
        if self.git("fetch", "--quiet").returncode: raise Trouble("Couldn't get the new version. Check your connection, and that git fetch works in a terminal.")
        r = self.git("rev-parse", "--verify", "--quiet", "@{upstream}^{commit}")
        if r.returncode: raise Trouble(f"The branch in {self.folder} doesn't follow one on GitHub.")
        new = r.stdout.strip()
        if self.has(new, self.commit): return new, None
        if not (self.has("HEAD", new) or self.has(new, "HEAD")): raise Trouble(f"{self.folder} has gone a different way than GitHub. See Updating in the README.")
        return new, self.git("log", "--format=%s", "-n", "50", f"{self.commit}..{new}").stdout.splitlines() if self.has(self.commit, new) else []
    def looked(self, r):
        if isinstance(r, Exception): self.set("idle", str(r) if isinstance(r, Trouble) else "That didn't work. Try again later."); return
        self.target, news = r
        if news is None: self.set("latest", "This is the newest version.")
        else: self.set("new", "" if news else "There's a new version.", news)

    @Slot()
    def install(self):
        """Exactly the version that check() found. The installer stops this program and starts the new one."""
        if self._status == "new": self.set("updating", "The notch goes away for a moment and comes back.", self._news); self.work.run(self.bring, self.ended)
    def bring(self):
        if not self.has(self.target, "HEAD") and self.git("merge", "--ff-only", "--quiet", self.target).returncode: raise Trouble(f"Files in {self.folder} were changed, so git left it as it was.")
        core.write_private(core.STATE / "update.json", {"to": self.target})
        with open(self.log(), "wb") as f: code = subprocess.run(self.installer(), cwd=self.folder, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=self.env(), start_new_session=True, **QUIET).returncode
        (core.STATE / "update.json").unlink(missing_ok=True)  # still here, so it stopped early
        if code: raise Trouble(next((l.strip() for l in reversed(self.log().read_text("utf-8", "replace").splitlines()) if l.strip()), "The installer stopped without saying why.")[:200])
    def installer(self):
        if sys.platform == "win32": return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(self.folder) / "install.ps1")]
        if sys.platform == "darwin": return ["/bin/bash", "./install.sh"]
        # systemd ends everything the notch started together with it, so the installer has to be started by systemd itself
        return ["systemd-run", "--user", "--collect", "--wait", "--quiet", "--unit=cc-notch-update", f"--working-directory={self.folder}", f"--setenv=PATH={self.env()['PATH']}", "/bin/bash", "-c", 'exec ./install.sh > "$1" 2>&1', "update", str(self.log())]
    def ended(self, r): self.set("new" if isinstance(r, Exception) else "idle", str(r) if isinstance(r, Trouble) else "The installer couldn't be started." if r else "", self._news if r else [])
    @Slot()
    def openPage(self): launch(PAGE)
