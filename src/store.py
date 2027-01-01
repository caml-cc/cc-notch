"""Links to files, made by the user's own cc-store command (github.com/caml-cc/cc-store). It keeps its own settings and key; the notch only checks that they're filled in."""
import os, re, shutil, subprocess, sys
from pathlib import Path
from PySide6.QtCore import QObject, QUrl, Signal, Slot
import core
from core import prop, spawn

PAGE = "https://github.com/caml-cc/cc-store#install"
MISSING = "Links need cc-store, which isn't on this computer yet."
EMPTY = "cc-store needs your server's address and key. Fill in url and key, save, and try again."
def settings(): return Path.home() / ".config/caml/cc-store/config.toml"  # where cc-store looks, whatever XDG_CONFIG_HOME says
def command():
    """Apps started at login don't get the terminal's PATH, so the places it gets installed to are looked at too."""
    home = Path.home(); return shutil.which("cc-store", path=os.pathsep.join([os.environ.get("PATH", ""), str(home / ".local/bin"), "/usr/local/bin", str(home / ".cargo/bin"), "/opt/homebrew/bin"]))
def value(key):
    try: m = re.search(rf"""^\s*{key}\s*=\s*(["'])(.*?)\1""", settings().read_text(), re.M)
    except (OSError, ValueError): return ""
    return m[2].strip() if m else ""
def plain(err):
    """What went wrong, in words that say what to do."""
    if "(401" in err: return "Your server didn't accept the key in cc-store's settings."
    if "(507" in err: return "Your server is full."
    if "delete request failed" in err: return "Couldn't reach your server, so the link still works. Try again."
    if "request failed" in err or "interrupted" in err: return "Couldn't reach your server. Try again and it carries on from there."
    return (err.strip().splitlines() or ["cc-store stopped without saying why."])[0].removeprefix("Error: ")[:160]

class Store(QObject):
    changed = Signal(); finished = Signal(str, str)  # a heading and the file it's about
    def __init__(self, work, copy, drop=lambda url: None):
        super().__init__(); self.work, self.copy, self.drop = work, copy, drop; d = core.read_json(core.STATE / "links.json", {})
        self._linked = {k: [i for i in v if isinstance(i, str)] for k, v in d.items() if isinstance(v, list)} if isinstance(d, dict) else {}
        self._jobs, self._note, self._status, self._busy = {}, "", "", False
        self.queue, self.links, self.proc, self.stopped = [], [], None, False; self.check()
    jobs = prop("QVariantMap", "_jobs", changed)    # by file: waiting, sending, done, failed or deleting
    linked = prop("QVariantMap", "_linked", changed)  # by file: the ids of its links on the server
    note = prop(str, "_note", changed)              # shown under the files when something needs doing
    status = prop(str, "_status", changed)          # missing, setup or ready
    busy = prop(bool, "_busy", changed)
    @Slot()
    def check(self):
        now = "missing" if not command() else "ready" if value("url") and value("key") else "setup"
        if now == self._status: return
        self._status = now
        if self._note in (MISSING, EMPTY): self._note = {"missing": MISSING, "setup": EMPTY}.get(now, "")
        self.changed.emit()
    def keep(self, url, ids):
        self._linked = {k: v for k, v in {**self._linked, url: ids}.items() if v}; core.write_private(core.STATE / "links.json", self._linked); self.changed.emit()
    def mark(self, url, state): self._jobs = {**self._jobs, url: state}; self.changed.emit()
    @Slot("QVariantList")
    def send(self, urls):
        """Uploads files or folders one after the other and copies their links. Only ever called because the user asked for a link."""
        self.check()
        if self._status != "ready": self._note = MISSING if self._status == "missing" else EMPTY; self.changed.emit(); return
        for u in urls:
            s = (u if isinstance(u, QUrl) else QUrl(str(u))).toString()
            if s.startswith("file://") and self._jobs.get(s) not in ("waiting", "sending", "deleting"): self.queue.append(s); self.mark(s, "waiting")
        self._note = ""; self.changed.emit(); self._busy or self.next()
    def next(self):
        if not self.queue: self._busy = False; self.links = []; self.changed.emit(); return
        url = self.queue.pop(0); path = QUrl(url).toLocalFile(); self._busy, self.stopped = True, False; self.mark(url, "sending")
        def go():
            self.proc = p = subprocess.Popen([command() or "cc-store", "upload", "--", path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
            if self.stopped: p.terminate()
            said, err = p.communicate(); return p.returncode, said, err
        self.work.run(go, lambda r: self.sent(url, r))
    def sent(self, url, r):
        self.proc = None; name = Path(QUrl(url).toLocalFile()).name; code, said, err = (1, "", str(r)) if isinstance(r, Exception) else r
        link = (said.strip().splitlines() or [""])[-1]
        if self.stopped: self._jobs = {k: v for k, v in self._jobs.items() if k != url}; self.changed.emit()
        elif code == 0 and re.fullmatch(r"[^\s/]+(/[^\s/]+)+", link):
            self.links.append(("https://" if value("url").startswith("https://") else "http://") + link)  # cc-store leaves that part out, and chats need it to make a link
            self.copy("\n".join(self.links)); self.keep(url, self._linked.get(url, []) + [link.rsplit("/", 1)[1]]); self.mark(url, "done"); self.finished.emit("Link copied" if len(self.links) == 1 else f"{len(self.links)} links copied", name)
        else: self._note = plain(err); self.mark(url, "failed"); self.finished.emit("Didn't upload", self._note)
        self.next()
    @Slot(str)
    def remove(self, url):
        """Takes a file off the shelf, and its links off the server first. The file itself is left alone."""
        if self._jobs.get(url) in ("waiting", "sending", "deleting"): return
        ids = self._linked.get(url, [])
        if not ids: self._jobs = {k: v for k, v in self._jobs.items() if k != url}; self.changed.emit(); self.drop(url); return
        self.check()
        if self._status != "ready": self._note = MISSING if self._status == "missing" else EMPTY; self.changed.emit(); return
        self._note = ""; self.mark(url, "deleting")
        def go():
            left, why = [], ""
            for i in ids:
                try: r = subprocess.run([command() or "cc-store", "delete", "--", i], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30); bad = r.stderr if r.returncode and "(404" not in r.stderr else ""  # not found: it had run out already
                except subprocess.TimeoutExpired: bad = "delete request failed"
                except OSError as e: bad = str(e)
                if bad: left.append(i); why = bad
            return left, why
        def done(r):
            left, why = (ids, str(r)) if isinstance(r, Exception) else r; self._jobs = {k: v for k, v in self._jobs.items() if k != url}; self.keep(url, left)
            if left: self._note = plain(why); self.changed.emit()
            else: self.drop(url)
        self.work.run(go, done)
    @Slot()
    def stop(self):
        """cc-store remembers how far it got, so asking again later carries on."""
        self.stopped = True; gone = set(self.queue); self.queue = []; self._jobs = {k: v for k, v in self._jobs.items() if k not in gone}; self.changed.emit()
        if self.proc: self.proc.terminate()
    @Slot()
    def get(self): spawn("open" if sys.platform == "darwin" else "xdg-open", PAGE)
    @Slot()
    def setUp(self):
        """Opens cc-store's own settings file. It writes an empty one itself the first time it runs."""
        def make():
            if not settings().exists(): subprocess.run([command(), "list"], stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        def show(r):
            if settings().exists(): spawn(*(["open", "-t"] if sys.platform == "darwin" else ["xdg-open"]), str(settings()))
        self.work.run(make, show)
