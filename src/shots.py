"""New screenshots go on the shelf by themselves. Only their place is kept; the files stay where the system saved them."""
import ctypes, os, plistlib, re, sys, time
from pathlib import Path
from PySide6.QtCore import QFileSystemWatcher, QObject, QStandardPaths, QTimer, QUrl, Signal
import core

PATIENCE = 10  # seconds a new file gets to turn out to be a screenshot
MARK = b"com.apple.metadata:kMDItemIsScreenCapture"  # macOS puts this on its screenshots, whatever they're called

def mac_folder():
    try: place = plistlib.loads((Path.home() / "Library/Preferences/com.apple.screencapture.plist").read_bytes()).get("location")
    except (OSError, ValueError, plistlib.InvalidFileException): place = None
    return Path(place).expanduser() if isinstance(place, str) and place else Path.home() / "Desktop"
def mac_shot(path):
    c = ctypes.CDLL(None).getxattr; c.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]; c.restype = ctypes.c_ssize_t
    return c(os.fsencode(path), MARK, None, 0, 0, 0) > 0

def spectacle():
    """Spectacle's own settings, as far as they've been changed."""
    try: text = (Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "spectaclerc").read_text()
    except (OSError, ValueError): return {}
    return {m[1]: os.path.expandvars(m[2].strip()) for m in re.finditer(r"^(\w+)(?:\[\$e\])?=(.*)$", text, re.M)}
def linux_folder():
    s = spectacle(); chosen = s.get("imageSaveLocation", "")
    if chosen: return Path(QUrl(chosen).toLocalFile() or chosen)
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)) / (s.get("translatedScreenshotsFolder") or "Screenshots")
def linux_shot(path):
    s = spectacle()
    if Path(path).suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".avif", ".jxl"): return False
    if not s.get("imageSaveLocation"): return True  # nothing else lives in the usual folder
    return Path(path).name.startswith(s.get("imageFilenameTemplate", "Screenshot").rsplit("/", 1)[-1].split("<")[0])

def windows_folder():
    """Where Win+Print Screen and the Snipping Tool save, even if it was moved or is in OneDrive."""
    import uuid; p = ctypes.c_wchar_p(); which = uuid.UUID("b7bede81-df94-4682-a7d8-57a52620b86f").bytes_le
    if ctypes.WinDLL("shell32").SHGetKnownFolderPath(which, 0, None, ctypes.byref(p)) == 0: return Path(p.value)
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)) / "Screenshots"
def windows_shot(path): return Path(path).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".jxr")

class Shots(QObject):
    changed = Signal(); arrived = Signal(str, str)  # its name and where it is
    folder, is_shot = (staticmethod(mac_folder), staticmethod(mac_shot)) if sys.platform == "darwin" else (staticmethod(windows_folder), staticmethod(windows_shot)) if sys.platform == "win32" else (staticmethod(linux_folder), staticmethod(linux_shot))
    def __init__(self, work, conf, tools, store):
        super().__init__(); self.work, self.conf, self.tools, self.store = work, conf, tools, store
        self.mine = [u for u in core.read_json(core.STATE / "shots.json", []) if isinstance(u, str)]
        self._note, self.busy, self.again = "", False, False; self.restart()
        self.eye = QFileSystemWatcher(self); self.eye.directoryChanged.connect(lambda _: self.soon.start())
        self.soon = QTimer(self, interval=400, singleShot=True); self.soon.timeout.connect(self.look)
        self.slow = QTimer(self, interval=15000); self.slow.timeout.connect(self.look); self.slow.start()  # the folder can appear later, or be changed
        QTimer.singleShot(0, self.look)
    note = core.prop(str, "_note", changed)
    def on(self): return self.conf["screenshots"] and "shelf" not in self.conf["hidden_tabs"]
    def restart(self): self.since, self.place, self.done, self.new = time.time() - 1, None, set(), {}
    def apply(self):
        """After a change in the settings. What was taken while this was off stays off the shelf."""
        if self.on(): self.restart(); self.look()
        else:
            if self.eye.directories(): self.eye.removePaths(self.eye.directories())
            self.say("")
    def say(self, note):
        if note != self._note: self._note = note; self.changed.emit()
    def look(self):
        if not self.on(): return
        if self.busy: self.again = True; return
        self.busy, since, place, done = True, self.since, self.place, set(self.done)
        def go():  # on a worker: macOS may hold the first look until the user has answered whether it's allowed
            folder = self.folder(); old, fresh, names = [], [], set()
            try:
                with os.scandir(folder) as files:
                    for f in files:
                        if f.name.startswith("."): continue  # macOS writes to a hidden name first
                        names.add(f.path)
                        if f.path in done: continue
                        try: s = f.stat()
                        except OSError: continue
                        if s.st_mtime <= since: old.append(f.path)
                        elif f.is_file(): fresh.append((s.st_mtime, f.path, s.st_size, self.is_shot(f.path)))
            except FileNotFoundError: return folder, None, [], set()
            return folder, old, sorted(fresh), names
        self.work.run(go, lambda r: self.looked(r, since))
    def looked(self, r, since):
        self.busy = False
        if self.again: self.again = False; self.soon.start()
        if not self.on() or since != self.since: return
        if isinstance(r, Exception):
            self.say("Allow it in Privacy > Files and Folders" if isinstance(r, PermissionError) and sys.platform == "darwin" else "Can't look in the folder screenshots are saved in."); return
        folder, old, fresh, names = r; self.say("")
        if old is None: return
        self.place = folder; self.done.update(old)
        if [Path(d) for d in self.eye.directories()] != [folder]:
            if self.eye.directories(): self.eye.removePaths(self.eye.directories())
            self.eye.addPath(str(folder))
        now, took = time.monotonic(), []
        for _, path, size, shot in fresh:
            first, before = self.new.get(path, (now, -1)); self.new[path] = (first, size)
            if shot and size and size == before: took.append(path)  # it has stopped growing
            elif not shot and now - first > PATIENCE: self.done.add(path)
            else: self.soon.start()
        for path in took: self.done.add(path); self.new.pop(path)
        self.tidy(took, str(folder), names)
        if took: self.arrived.emit(Path(took[-1]).name, QUrl.fromLocalFile(took[-1]).toString())
    def tidy(self, took, folder, names):
        """Puts the new ones first, and lets go of the oldest, unless they have a link, and of those that were moved or deleted."""
        was = list(self.mine)
        for path in took:
            u = QUrl.fromLocalFile(path).toString(); self.tools.putFirst(u); self.mine = [u] + [x for x in self.mine if x != u]
        self.mine = [u for u in self.mine if u in self.tools._shelf]; count = 0
        for u in list(self.mine):
            path = os.path.normpath(QUrl(u).toLocalFile()); count += 1
            if u in self.store._linked or self.store._jobs.get(u) in ("waiting", "sending", "deleting"): continue
            if count > self.conf["shots_keep"] or (os.path.dirname(path) == folder and path not in names): self.mine.remove(u); self.tools.dropFile(u)
        if self.mine != was: core.write_private(core.STATE / "shots.json", self.mine)
