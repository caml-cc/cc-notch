"""Updating from Settings: fetches the folder the notch was installed from, and runs its installer again. It can also move that folder to another branch (main is the stable one) and install that. Nothing is looked up until the user presses a button."""
import os, re, shutil, subprocess, sys
from pathlib import Path
from PySide6.QtCore import Property, QObject, Signal, Slot
import core
from core import QUIET, launch, prop

PAGE = "https://github.com/caml-cc/cc-notch"
NAMES = {"main": "Stable", "unstable": "Unstable"}  # how branches are shown; others by their own name, capitalised
def okay(name): return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,60}", name)) and ".." not in name and not name.endswith((".lock", "/")) and name != "HEAD"
class Trouble(Exception): pass

class Updates(QObject):
    changed = Signal()
    def __init__(self, work, here):
        super().__init__(); self.work, self.target, self._status, self._note, self._news, self._wanted = work, "", "idle", "", [], ""
        try: self.folder, self.commit, day = ((here / "from").read_text("utf-8-sig").splitlines() + ["", "", ""])[:3]  # the installer wrote it
        except OSError: self.folder = self.commit = day = ""
        if not re.fullmatch(r"[0-9a-f]{40,64}", self.commit): self.commit = day = ""
        self._version = f"Version {self.commit[:7]}, {day}" if self.commit else ""
        if not self.commit:
            self._status = "none"; self._note = "This copy can't update itself, because it wasn't installed from a git clone." if self.folder else "This is running straight from a folder, so update that with git pull."
        self._branch, self._branches = self.read_branches()
        mark = core.STATE / "update.json"; was = core.read_json(mark, None)
        if isinstance(was, dict):
            self._note = "Updated just now." if was.get("to") == self.commit else f"The last update didn't finish. What happened is in {self.log()}"
            try: mark.unlink()
            except OSError: pass
    status = prop(str, "_status", changed)    # none (not possible here), idle, checking, latest, new or updating
    note = prop(str, "_note", changed)
    version = prop(str, "_version", changed)
    news = prop("QVariantList", "_news", changed)  # the titles of what's new, newest first
    branch = prop(str, "_branch", changed)    # the one it's on now, "" if not on one
    wanted = prop(str, "_wanted", changed)    # the one picked to switch to, until Switch Now
    branches = Property("QVariantList", lambda s: [[NAMES.get(b, b[:1].upper() + b[1:]), b] for b in sorted(s._branches, key=lambda b: (b not in NAMES, list(NAMES).index(b) if b in NAMES else 0, b))], notify=changed)
    def read_branches(self):
        """From the files git keeps, without running it: this runs while the notch starts."""
        g = Path(self.folder) / ".git"
        try: head = (g / "HEAD").read_text().strip()
        except OSError: return "", []
        now = head[16:] if head.startswith("ref: refs/heads/") else ""; found = set()
        remotes = g / "refs/remotes/origin"
        if remotes.is_dir(): found |= {p.relative_to(remotes).as_posix() for p in remotes.rglob("*") if p.is_file()}
        try: found |= {l.split(" refs/remotes/origin/", 1)[1] for l in (g / "packed-refs").read_text().splitlines() if " refs/remotes/origin/" in l}
        except OSError: pass
        return now, sorted(b for b in found | ({now} if now else set()) if okay(b))
    @Slot(str)
    def pick(self, name):
        if self._status in ("checking", "updating", "none") or name not in self._branches: return
        self._wanted = "" if name == self._branch else name; self._note = f"Press Switch Now to install {NAMES.get(name, name)}." if self._wanted else ""; self.changed.emit()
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
        listed = self.git("for-each-ref", "--format=%(refname:strip=3)", "refs/remotes/origin").stdout.split()
        self._branches = sorted({b for b in listed if okay(b)} | ({self._branch} if self._branch else set()))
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
        """Exactly the version that check() found, or the branch picked. The installer stops this program and starts the new one."""
        if self._wanted and self._status in ("idle", "latest", "new"):
            self.set("updating", f"Switching to {NAMES.get(self._wanted, self._wanted)}. The notch goes away for a moment and comes back."); self.work.run(self.move, self.ended); return
        if self._status == "new": self.set("updating", "The notch goes away for a moment and comes back.", self._news); self.work.run(self.bring, self.ended)
    def move(self):
        """To another branch: fetched, and only if nothing in the folder was changed by hand."""
        name = self._wanted
        if not okay(name): raise Trouble("That isn't a branch.")
        if not (Path(self.folder) / ".git").exists(): raise Trouble(f"The folder it was installed from is gone: {self.folder}")
        if self.git("fetch", "--quiet").returncode: raise Trouble("Couldn't reach GitHub. Check your connection, and that git fetch works in a terminal.")
        if self.git("status", "--porcelain", "--untracked-files=no").stdout.strip(): raise Trouble(f"Files in {self.folder} were changed, so git left it as it was.")
        if self.git("rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}").returncode: raise Trouble(f"GitHub has no branch called {name} any more.")
        local = self.git("rev-parse", "--verify", "--quiet", f"refs/heads/{name}").returncode == 0
        r = self.git("switch", "--quiet", name) if local else self.git("switch", "--quiet", "--track", f"origin/{name}")
        if r.returncode: raise Trouble(f"Git couldn't switch {self.folder} to {name}.")
        if self.git("merge", "--ff-only", "--quiet", f"origin/{name}").returncode: raise Trouble(f"{name} in {self.folder} has gone a different way than GitHub. See Updating in the README.")
        self._branch = name; self.target = self.git("rev-parse", "HEAD").stdout.strip(); self.run_installer()
    def bring(self):
        if not self.has(self.target, "HEAD") and self.git("merge", "--ff-only", "--quiet", self.target).returncode: raise Trouble(f"Files in {self.folder} were changed, so git left it as it was.")
        self.run_installer()
    def run_installer(self):
        core.write_private(core.STATE / "update.json", {"to": self.target})
        with open(self.log(), "wb") as f: code = subprocess.run(self.installer(), cwd=self.folder, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=self.env(), start_new_session=True, **QUIET).returncode
        (core.STATE / "update.json").unlink(missing_ok=True)  # still here, so it stopped early
        if code: raise Trouble(next((l.strip() for l in reversed(self.log().read_text("utf-8", "replace").splitlines()) if l.strip()), "The installer stopped without saying why.")[:200])
    def installer(self):
        if sys.platform == "win32": return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(self.folder) / "install.ps1")]
        if sys.platform == "darwin": return ["/bin/bash", "./install.sh"]
        # systemd ends everything the notch started together with it, so the installer has to be started by systemd itself
        return ["systemd-run", "--user", "--collect", "--wait", "--quiet", "--unit=cc-notch-update", f"--working-directory={self.folder}", f"--setenv=PATH={self.env()['PATH']}", "/bin/bash", "-c", 'exec ./install.sh > "$1" 2>&1', "update", str(self.log())]
    def ended(self, r):
        failed, switching = isinstance(r, Exception), bool(self._wanted)
        if not failed: self._wanted = ""
        self.set(("idle" if switching else "new") if failed else "idle", str(r) if isinstance(r, Trouble) else "The installer couldn't be started." if r else "", self._news if r else [])
    @Slot()
    def openPage(self): launch(PAGE)
