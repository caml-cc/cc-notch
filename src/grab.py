"""The Tools tab: a video, its sound or a page's pictures from the copied link, videos made ready for editing, what fills the drive, and clearing caches.
Downloads go to Downloads/cc-notch and onto the shelf. Videos and sound need yt-dlp, and converting needs ffmpeg: without them it says so, and installs yt-dlp only when asked."""
import html, os, re, shutil, subprocess, sys, time, urllib.parse
from pathlib import Path
from PySide6.QtCore import Property, QObject, QStandardPaths, QUrl, Signal, Slot
import core

VIDEO = (".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v")
def downloads(): return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or Path.home() / "Downloads") / "cc-notch"
def link(text):
    """The copied text, if it's one web address and nothing else."""
    text = (text or "").strip()
    return text if re.fullmatch(r"https?://[^\s\"'<>]{3,2000}", text) else ""
def ytdlp():
    found = shutil.which("yt-dlp")
    if found: return [found]
    try: subprocess.run([sys.executable, "-m", "yt_dlp", "--version"], capture_output=True, timeout=10, check=True, **core.QUIET); return [sys.executable, "-m", "yt_dlp"]
    except (OSError, subprocess.SubprocessError): return None
def safe(name): return re.sub(r"[^\w .,()-]+", "", name).strip(" .")[:80] or "download"

def pictures(url, into, limit=60):
    """The page's own pictures: <img>, srcset and the one for sharing. Only ones big enough to be pictures rather than icons."""
    page = core.http_bytes(url)[:3_000_000].decode("utf-8", "replace"); found = []
    for m in re.finditer(r"""<img[^>]+?(?:data-src|src)=["']([^"']+)|srcset=["']([^"']+)|<meta[^>]+?property=["']og:image["'][^>]+?content=["']([^"']+)""", page, re.I):
        for part in filter(None, m.groups()):
            for piece in part.split(","): found.append(html.unescape(piece.strip().split(" ")[0]))
    seen, kept = set(), 0; into.mkdir(parents=True, exist_ok=True)
    for src in found:
        address = urllib.parse.urljoin(url, src)
        if address in seen or not address.startswith(("http://", "https://")) or kept >= limit: continue
        seen.add(address)
        try: data = core.http_bytes(address)
        except Exception: continue
        kind = ".png" if data[:4] == b"\x89PNG" else ".jpg" if data[:2] == b"\xff\xd8" else ".gif" if data[:3] == b"GIF" else ".webp" if data[8:12] == b"WEBP" else None
        if not kind or len(data) < 12000: continue  # not a picture, or an icon
        kept += 1; (into / f"{kept:02d}{kind}").write_bytes(data)
    return kept

def sizes(where, deadline):
    """How much is in each folder there, biggest first, looking for at most a few seconds."""
    def total(p):
        n = 0
        try:
            for e in os.scandir(p):
                if time.monotonic() > deadline: break
                try: n += total(e.path) if e.is_dir(follow_symlinks=False) else e.stat(follow_symlinks=False).st_size
                except OSError: pass
        except OSError: pass
        return n
    found = []
    try:
        for e in os.scandir(where):
            try: found.append({"name": e.name, "path": e.path, "size": total(e.path) if e.is_dir(follow_symlinks=False) else e.stat(follow_symlinks=False).st_size})
            except OSError: pass
    except OSError: pass
    return sorted(found, key=lambda f: -f["size"])[:8]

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
    def __init__(self, work, tools):
        super().__init__(); self.work, self.tools = work, tools; self._busy, self._note, self._drive, self._junk, self.sure = "", "", [], {}, False
        tools.clipsChanged.connect(self.changed)
    copied = Property(str, lambda s: link(s.tools.clips[0] if s.tools.clips else ""), notify=changed)
    busy = Property(str, lambda s: s._busy, notify=changed)  # what it's doing, or ""
    note = Property(str, lambda s: s._note, notify=changed)
    drive = Property("QVariantList", lambda s: s._drive, notify=changed)
    junkSize = Property("QVariantMap", lambda s: s._junk, notify=changed)
    confirming = Property(bool, lambda s: s.sure, notify=changed)
    def say(self, busy="", note=""): self._busy, self._note = busy, note; self.changed.emit()
    def job(self, busy, fn, done):
        if self._busy: return
        self.say(busy); self.work.run(fn, lambda r: (self.say(note=f"That didn't work: {str(r)[:120]}") if isinstance(r, Exception) else done(r)))

    # ---- from the copied link
    @Slot(str)
    def save(self, what):
        url = self.copied
        if not url: return self.say(note="Copy a link first")
        if what == "pictures":
            into = downloads() / f"{safe(urllib.parse.urlsplit(url).hostname or 'page')} {time.strftime('%Y-%m-%d %H.%M')}"
            return self.job("Finding pictures…", lambda: pictures(url, into), lambda n: (self.say(note=f"{n} pictures saved" if n else "No pictures found there"), n and core.launch(str(into)), n and self.finished.emit("Pictures saved", f"{n} from {urllib.parse.urlsplit(url).hostname}")))
        tool = ytdlp()
        if not tool: return self.say(note="Saving videos needs yt-dlp")
        into = downloads(); sound = what == "sound"; ffmpeg = bool(shutil.which("ffmpeg"))
        args = tool + ["--no-playlist", "--no-progress", "-o", str(into / "%(title).80s.%(ext)s"), "--print", "after_move:filepath", "--restrict-filenames"]
        args += (["-x", "--audio-format", "mp3"] if ffmpeg else ["-f", "bestaudio[ext=m4a]/bestaudio"]) if sound else (["-f", "bv*+ba/b", "--merge-output-format", "mp4"] if ffmpeg else ["-f", "b"])
        def go():
            into.mkdir(parents=True, exist_ok=True); r = subprocess.run(args + ["--", url], capture_output=True, text=True, timeout=3600, **core.QUIET)
            if r.returncode: raise RuntimeError((r.stderr.strip().splitlines() or ["yt-dlp stopped"])[-1].replace("ERROR: ", ""))
            return r.stdout.strip().splitlines()[-1]
        self.job("Saving the sound…" if sound else "Saving the video…", go, self.saved)
    def saved(self, path):
        u = QUrl.fromLocalFile(path).toString(); self.tools.addFiles([u]); self.say(note="Saved to Downloads, and on the shelf"); self.finished.emit("Saved", Path(path).name)
    @Slot()
    def getTool(self):
        """Installs yt-dlp for this user, once asked."""
        self.job("Getting yt-dlp…", lambda: subprocess.run([sys.executable, "-m", "pip", "install", "--user", "--upgrade", "yt-dlp"], capture_output=True, timeout=600, check=True, **core.QUIET), lambda r: self.say(note="yt-dlp is ready"))
    hasTool = Property(bool, lambda s: ytdlp() is not None, notify=changed)

    # ---- videos ready for editing: the same frame rate all through, and a kind every editor takes
    @Slot(str)
    def forEditing(self, url):
        src = Path(QUrl(url).toLocalFile())
        if not src.is_file() or src.suffix.lower() not in VIDEO: return
        if not shutil.which("ffmpeg"): return self.say(note="Making videos ready for editing needs ffmpeg")
        out = src.with_name(src.stem + " (for editing).mp4")
        args = ["ffmpeg", "-y", "-i", str(src), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", str(out)]
        self.job("Making it ready for editing…", lambda: subprocess.run(args, capture_output=True, timeout=7200, check=True, **core.QUIET) and str(out), self.saved)

    # ---- the drive
    @Slot()
    def look(self):
        home = Path.home()
        def go():
            u = shutil.disk_usage(home); return {"free": u.free, "total": u.total, "folders": sizes(home, time.monotonic() + 12)}
        self.job("Looking…", go, lambda r: (setattr(self, "_drive", [{"name": "Free", "size": r["free"], "total": r["total"], "path": ""}] + r["folders"]), self.say()))
    @Slot(str)
    def openFolder(self, path):
        if path and Path(path).resolve().is_relative_to(Path.home().resolve()) and Path(path).exists(): core.launch(path)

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
