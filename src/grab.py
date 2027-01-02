"""The Tools tab: a video or only its sound from a link pasted into it, videos made ready for editing, and clearing caches.
Downloads go to Downloads in the notch's folder (core.own) and onto the shelf, at the best quality there is. Videos need yt-dlp, and the best quality and converting need ffmpeg: without them it says so, and installs yt-dlp only when asked."""
import collections, os, re, shutil, subprocess, sys, threading
from pathlib import Path
from PySide6.QtCore import Property, QObject, Qt, QUrl, Signal, Slot
import core

VIDEO = (".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v")
def link(text):
    """What was pasted, if it's one web address and nothing else."""
    text = (text or "").strip()
    return text if re.fullmatch(r"https?://[^\s\"'<>]{3,2000}", text) else ""
def find(name):
    """A program, also where an app started at login doesn't look: Homebrew's, pip's own for this user, and winget's."""
    h = Path.home(); more = [h / ".local/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    if sys.platform == "darwin": more += sorted((h / "Library/Python").glob("*/bin"))
    if sys.platform == "win32": more = [Path(os.environ.get("LOCALAPPDATA") or h / "AppData/Local") / "Microsoft/WinGet/Links", *Path(os.environ.get("APPDATA") or h / "AppData/Roaming").glob("Python/Python*/Scripts")]
    return shutil.which(name) or shutil.which(name, path=os.pathsep.join(map(str, more)))
def ytdlp():
    found = find("yt-dlp")
    if found: return [found]
    try: subprocess.run([sys.executable, "-m", "yt_dlp", "--version"], capture_output=True, timeout=10, check=True, **core.QUIET); return [sys.executable, "-m", "yt_dlp"]
    except (OSError, subprocess.SubprocessError): return None
def asks(tool, what, into, ffmpeg):
    """What yt-dlp is told: the best video and sound there are, put together (which needs ffmpeg), or the best sound as it is, without making it worse.
    ffmpeg is where it is, if it isn't where yt-dlp would look."""
    args = tool + (["--ffmpeg-location", ffmpeg] if isinstance(ffmpeg, str) else []) + ["--no-playlist", "--newline", "--progress", "--restrict-filenames", "-o", str(into / "%(title).80s.%(ext)s"), "--print", "after_move:@@file %(filepath)s"]
    if what == "sound": args += ["-f", "ba/b", "-x", "--audio-format", "best", "--audio-quality", "0"] if ffmpeg else ["-f", "ba"]
    else: args += ["-f", "bv*+ba/b", "--merge-output-format", "mp4/mkv"] if ffmpeg else ["-f", "b"]
    return args
def plainly(lines):
    """The one line worth showing from what yt-dlp said when it stopped."""
    errors = [l.split("ERROR:", 1)[1].strip() for l in lines if "ERROR:" in l]
    said = (errors or [l.strip() for l in lines if l.strip()] or ["yt-dlp stopped without saying why"])[-1]
    said = re.sub(r"^\[[\w:]+\]\s*([\w-]+:\s+)?", "", said)  # "[youtube] abc123: " in front
    for hint, words in (("Unsupported URL", "That site isn't one yt-dlp knows"), ("Private video", "That video is private"), ("Sign in to confirm", "The site wants a sign-in for that one"), ("not available", "That video isn't available"), ("Unable to download webpage", "Couldn't reach the site"), ("HTTP Error 403", "The site refused it. Updating yt-dlp often helps")):
        if hint.lower() in said.lower(): return words
    return said[:140]

def junk():
    """Where the system and apps keep what they can make again, and the bin."""
    h = Path.home()
    if sys.platform == "darwin": return [h / "Library/Caches"], h / ".Trash"
    if sys.platform == "win32": return [Path(os.environ.get("TEMP") or h / "AppData/Local/Temp")], None
    return [Path(os.environ.get("XDG_CACHE_HOME") or h / ".cache")], Path(os.environ.get("XDG_DATA_HOME") or h / ".local/share") / "Trash"
def measure(p):
    n = 0
    for root, _, files in os.walk(p):
        for f in files:
            try: n += os.lstat(os.path.join(root, f)).st_size
            except OSError: pass
    return n
def sweep(folder, keep=()):
    """Empties a folder, skipping anything in use or not ours to delete. What's in `keep` stays."""
    freed = 0
    try: items = list(os.scandir(folder))
    except OSError: return 0
    for e in items:
        if e.name in keep: continue
        try:
            n = measure(e.path) if e.is_dir(follow_symlinks=False) else e.stat(follow_symlinks=False).st_size
            if e.is_dir(follow_symlinks=False): shutil.rmtree(e.path)
            else: os.remove(e.path)
            freed += n
        except OSError: pass
    return freed

class Grab(QObject):
    changed = Signal(); finished = Signal(str, str)  # a drop-down: title, text
    moved = Signal(float)                              # from the download's thread
    def __init__(self, work, tools, conf):
        super().__init__(); self.work, self.tools, self.conf, self._busy, self._note, self._junk, self.sure = work, tools, conf, "", "", {}, False
        self._state, self._progress, self._what, self._error, self._details, self._file, self.proc, self.stopped = "", 0.0, "", "", "", "", None, False
        self.moved.connect(self.got, Qt.ConnectionType.QueuedConnection)
    busy = Property(str, lambda s: s._busy, notify=changed)  # cleaning up, or getting yt-dlp; "" otherwise
    note = Property(str, lambda s: s._note, notify=changed)
    junkSize = Property("QVariantMap", lambda s: s._junk, notify=changed)
    confirming = Property(bool, lambda s: s.sure, notify=changed)
    # the download: state is "", working, done or failed
    state = Property(str, lambda s: s._state, notify=changed); progress = Property(float, lambda s: s._progress, notify=changed); what = Property(str, lambda s: s._what, notify=changed)
    error = Property(str, lambda s: s._error, notify=changed); details = Property(str, lambda s: s._details, notify=changed); file = Property(str, lambda s: Path(s._file).name if s._file else "", notify=changed)
    hasTool = Property(bool, lambda s: ytdlp() is not None, notify=changed)
    def say(self, busy="", note=""): self._busy, self._note = busy, note; self.changed.emit()
    def job(self, busy, fn, done):
        if self._busy: return
        self.say(busy); self.work.run(fn, lambda r: (self.say(note=f"That didn't work: {str(r)[:120]}") if isinstance(r, Exception) else done(r)))

    # ---- a video, or its sound, from the link pasted in
    @Slot(str, str)
    def save(self, url, what):
        url = link(url)
        if self._state == "working" or what not in ("video", "sound"): return
        if not url: self._state, self._error, self._details = "failed", "That isn't a link. Paste one that starts with https://", ""; self.changed.emit(); return
        tool = ytdlp()
        if not tool: self._state, self._error, self._details = "failed", "Saving videos needs yt-dlp. Press Get yt-dlp", ""; self.changed.emit(); return
        into = core.own(self.conf, "Downloads"); ff = find("ffmpeg"); args = asks(tool, what, into, ff) + ["--", url]  # after --, a link can't pass for an option
        parts = 2 if what == "video" and ff else 1  # the picture and the sound come one after the other
        self._state, self._progress, self._what, self._error, self._details, self._file, self.stopped = "working", 0.0, what, "", "", "", False; self.changed.emit()
        def go():
            said, found, part, last = collections.deque(maxlen=60), "", 0, 0.0
            self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", **core.QUIET)
            for line in self.proc.stdout:
                line = line.rstrip()
                if line.startswith("@@file "): found = line[7:]; continue
                if m := re.match(r"\[download\]\s+([\d.]+)%", line):
                    p = float(m[1]) / 100
                    if p < last - .5: part += 1  # the next part has started
                    last = p; self.moved.emit(min(.99, (min(part, parts - 1) + p) / parts)); continue
                said.append(line)
            code = self.proc.wait(); self.proc = None
            if self.stopped: return None
            if code or not found: raise RuntimeError("\n".join(said) or "yt-dlp stopped")
            return found
        self.work.run(go, self.ended)
    @Slot(float)
    def got(self, p):
        if self._state == "working" and abs(p - self._progress) >= .005: self._progress = p; self.changed.emit()
    def ended(self, r):
        if r is None: self._state = ""; self.changed.emit(); return  # stopped
        if isinstance(r, Exception):
            lines = str(r).splitlines(); self._state, self._error, self._details = "failed", plainly(lines), "\n".join(lines[-40:]); self.changed.emit(); return
        self._state, self._progress, self._file = "done", 1.0, r; self.tools.addFiles([QUrl.fromLocalFile(r).toString()]); self.changed.emit(); self.finished.emit("Saved", Path(r).name)
    @Slot()
    def stop(self):
        if self.proc: self.stopped = True; self.proc.terminate()
    @Slot()
    def dismiss(self):
        if self._state in ("done", "failed"): self._state = ""; self.changed.emit()
    @Slot()
    def showFile(self):
        if self._file and Path(self._file).exists(): core.launch(str(Path(self._file).parent))
    @Slot()
    def getTool(self):
        """Installs yt-dlp for this user, once asked."""
        self.job("Getting yt-dlp…", lambda: subprocess.run([sys.executable, "-m", "pip", "install", *(["--user"] if sys.prefix == sys.base_prefix else []), "--upgrade", "yt-dlp"], capture_output=True, timeout=600, check=True, **core.QUIET),
                 lambda r: (self.say(note="yt-dlp is ready"), self.dismiss()))

    # ---- videos ready for editing: the same frame rate all through, and a kind every editor takes
    @Slot(str)
    def forEditing(self, url):
        src = Path(QUrl(url).toLocalFile())
        if not src.is_file() or src.suffix.lower() not in VIDEO: return
        ff = find("ffmpeg")
        if not ff: return self.say(note="Making videos ready for editing needs ffmpeg")
        out = src.with_name(src.stem + " (for editing).mp4")
        args = [ff, "-y", "-i", str(src), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", str(out)]
        self.job("Making it ready for editing…", lambda: subprocess.run(args, capture_output=True, timeout=7200, check=True, **core.QUIET) and str(out),
                 lambda r: (self.tools.addFiles([QUrl.fromLocalFile(r).toString()]), self.say(note="Ready, and on the shelf")))

    # ---- caches and the bin
    @Slot()
    def measureJunk(self):
        caches, trash = junk()
        self.work.run(lambda: {"caches": sum(measure(c) for c in caches), "bin": measure(trash) if trash else 0}, lambda r: isinstance(r, dict) and (setattr(self, "_junk", r), self.changed.emit()))  # quietly, keeping what it last said
    @Slot()
    def clean(self):
        """Asks once more, and then empties the caches (not the notch's own) and the bin."""
        if not self.sure: self.sure = True; self.changed.emit(); return
        self.sure = False; caches, trash = junk()
        self.job("Cleaning up…", lambda: sum(sweep(c, keep=("cc-notch",)) for c in caches) + (sweep(trash / "files") + sweep(trash / "info") if trash and (trash / "files").exists() else sweep(trash) if trash else 0),
                 lambda n: (self.say(note=f"{n / 1e9:.1f} GB freed" if n > 1e8 else f"{n / 1e6:.0f} MB freed"), self.measureJunk()))
    @Slot()
    def notSure(self): self.sure = False; self.changed.emit()
