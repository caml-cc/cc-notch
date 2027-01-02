"""Everything that is the same on every system: settings, Discord calls, lyrics timing, the file shelf."""
import datetime, getpass, json, math, os, re, struct, subprocess, sys, threading, time, uuid
import urllib.error, urllib.parse, urllib.request
from pathlib import Path
from PySide6.QtCore import Property, QCoreApplication, QFileSystemWatcher, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QImage
from PySide6.QtNetwork import QLocalSocket
import options

CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "caml" / "cc-notch"
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "cc-notch"
REDIRECT = "http://localhost"
AGENT = "cc-notch/1.2"
TOKEN_URL = "https://discord.com/api/oauth2/token"
LYRICS_URL = "https://lrclib.net/api/get"
DEFAULTS = {
    "message_apps": ["whatsapp", "zapzap", "telegram"],  # matched against the sending app; add "discord" if you want those too
    "lyrics": True,            # sends song title and artist to lrclib.net
    "message_peek": True,      # drop down for a moment when a message arrives
    "mail_peek": True,
    "peek_seconds": 5,
    "mail_minutes": 2,         # how often to look for new mail
    "screen": "",              # e.g. "DP-1"; empty means the main one, "*" every screen
    "edge": "top",             # or "bottom"
    "position": 50,            # along that edge: 0 is the left end, 100 the right
    "over_fullscreen": False,  # true keeps the notch above fullscreen apps and games
    "call_over_fullscreen": True,  # and this only while in a call
    "quiet_fullscreen": True,  # no drop-downs while a fullscreen app is in front
    "over_panels": True,       # Linux and Windows: at the very edge, over Plasma's panel or the taskbar; false sits beside it
    "accent": "",              # e.g. "#5fb3d9"; empty is blue on Linux and the system's on macOS; "system" is Plasma's
    "show_clock": True,        # on the closed notch
    "show_song": True,         # on the closed notch
    "bars_follow_sound": True,  # or just sway
    "show_lyric": True,        # the line being sung, in place of the title
    "open_delay": 110,         # milliseconds of hovering before it opens
    "close_delay": 380,
    "screenshots": True,       # new ones go on the shelf
    "screenshot_peek": True,
    "focus_minutes": 25,
    "focus_sound": True,       # when the time is up
    "calendar_minutes": 15,    # how often to look at the calendars
    "calendar_remind": 10,     # minutes before an event; 0 is never
    "hidden_calendars": [],
    "hidden_tabs": [],         # any of: call, music, focus, todo, messages, mail, calendar, clipboard, shelf, controls, tools
    "widgets": {},             # macOS and Windows: which are on the desktop, and where. Plasma keeps its own
    "folder": "~/cc-notch",    # where downloads, photos for the widget and drawings go; not the settings
    **options.DEFAULTS,        # the ones under Advanced
}
ALLOWED = {
    "edge": lambda v: v in ("top", "bottom"), "position": lambda v: 0 <= v <= 100, "accent": lambda v: v in ("", "system") or re.fullmatch(r"#[0-9a-fA-F]{6}", v),
    "peek_seconds": lambda v: 1 <= v <= 60, "focus_minutes": lambda v: 1 <= v <= 600, "mail_minutes": lambda v: 1 <= v <= 1440, "open_delay": lambda v: 0 <= v <= 5000, "close_delay": lambda v: 0 <= v <= 10000,
    "message_apps": lambda v: all(isinstance(a, str) for a in v), "hidden_tabs": lambda v: all(isinstance(a, str) for a in v), "hidden_calendars": lambda v: all(isinstance(a, str) for a in v), "calendar_minutes": lambda v: 1 <= v <= 1440, "calendar_remind": lambda v: 0 <= v <= 1440,
    "folder": lambda v: isinstance(v, str) and 0 < len(v) < 400 and "\0" not in v,
    "widgets": lambda v: all(isinstance(p, list) and len(p) in (0, 2) and all(type(n) is int for n in p) for p in v.values()),
    **options.ALLOWED,
}

def read_json(path, default):
    try: return json.loads(Path(path).read_text("utf-8-sig"))
    except (OSError, ValueError): return default

PARTS = ("Downloads", "Photos", "Drawings")
def top(conf):
    """Where the notch's own folder is: the "folder" setting, ~/cc-notch at first."""
    t = Path(os.path.expanduser(os.path.expandvars(conf["folder"] or "~/cc-notch")))
    return t if t.is_absolute() else Path.home() / t

def own(conf, part=""):
    """The notch's own folder, or one of PARTS in it, made if it isn't there."""
    where = top(conf) / part if part in PARTS else top(conf); where.mkdir(parents=True, exist_ok=True); return where

def write_private(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp"); tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: json.dump(data, f, indent=2)
    for left in range(20, -1, -1):
        try: return os.replace(tmp, path)
        except PermissionError:  # Windows, while something else is reading the old one
            if sys.platform != "win32" or not left: raise
            time.sleep(.01)

def move_old_settings():
    """This used to be called lintel. Brings its settings and shelf along the first time."""
    for new, old in ((CONF, CONF.parent.parent / "lintel"), (STATE, STATE.parent / "lintel")):
        if old.is_dir() and not new.exists(): new.parent.mkdir(parents=True, exist_ok=True, mode=0o700); old.rename(new)

def http_json(url, form=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode() if form else None, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=12) as r: return json.load(r)

def http_bytes(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=12) as r: return r.read(8_000_000)

def main_colour(data):
    """The colour a picture leaves you with, as "#rrggbb": vivid parts count for more, and it's kept dark enough for white text. Empty if it isn't a picture."""
    img = QImage.fromData(data)
    if img.isNull(): return ""
    img = img.scaled(24, 24); total, r, g, b = 0, 0, 0, 0
    for x in range(24):
        for y in range(24):
            c = img.pixelColor(x, y); w = (c.hsvSaturationF() * c.valueF()) ** 1.5 + .02; total += w; r += c.redF() * w; g += c.greenF() * w; b += c.blueF() * w
    c = QColor.fromRgbF(r / total, g / total, b / total)
    return QColor.fromHsvF(max(0, c.hsvHueF()), min(.7, c.hsvSaturationF() * 1.15), max(.4, min(.72, c.valueF() * 1.1))).name()

def discord_setup():
    print("Create your own app at https://discord.com/developers/applications , then on its OAuth2 page")
    print(f"add this redirect exactly and save:  {REDIRECT}\n")
    cid = input("Client ID: ").strip()
    if not cid.isdigit(): sys.exit("That does not look like a client ID (digits only).")
    secret = getpass.getpass("Client secret (hidden): ").strip()
    if not secret: sys.exit("No secret entered.")
    write_private(CONF / "discord.json", {"client_id": cid, "client_secret": secret})
    print("\nSaved, readable only by you. Now hover the notch and press Connect; Discord will ask you to approve.")

def put_on(window, screen): window.setScreen(screen); window.setPosition(screen.geometry().topLeft())  # some systems go by one, some by the other
QUIET = {"creationflags": 0x08000000} if sys.platform == "win32" else {}  # or a terminal window would flash up
def spawn(*a): subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, **QUIET)
def out(*a): return subprocess.run(a, capture_output=True, text=True, errors="replace", timeout=6, check=True, **QUIET, env={**os.environ, "LC_ALL": "C.UTF-8" if sys.platform != "darwin" else "en_US.UTF-8"}).stdout

def launch(target, text=False):
    """Opens a file, folder or address with whatever the system uses for it, or as text."""
    if sys.platform != "win32": spawn(*(["xdg-open"] if sys.platform != "darwin" else ["open", "-t"] if text else ["open"]), target)
    elif text: spawn("notepad", target)
    else:
        try: os.startfile(QUrl(target).toLocalFile() if target.startswith("file:") else target)
        except OSError: pass  # nothing opens this

class Worker(QObject):
    """Runs slow things off the UI thread and hands the result back on it."""
    done = Signal(object, object)
    def __init__(self): super().__init__(); self.done.connect(lambda cb, r: cb(r))
    def run(self, fn, cb):
        def go():
            try: r = fn()
            except Exception as e: r = e
            self.done.emit(cb, r)
        threading.Thread(target=go, daemon=True).start()

def prop(kind, name, sig):
    return Property(kind, lambda s: getattr(s, name), notify=sig)

class Config(QObject):
    """config.json. The Settings tab changes it through set(); `edited` carries the name of what changed."""
    changed = Signal(); edited = Signal(str)
    def __init__(self):
        super().__init__(); self.file, self.before, self.eye = CONF / "config.json", None, None; self.saved = read_json(self.file, {})
        if not isinstance(self.saved, dict): self.saved = {}
        self._values = {k: self.clean(k, self.saved[k], d) if k in self.saved else d for k, d in DEFAULTS.items()}
    values = prop("QVariantMap", "_values", changed)
    def __getitem__(self, key): return self._values[key]
    @staticmethod
    def clean(key, v, otherwise):
        """v if it's usable for this setting, so a slip in a hand-edited file can't stop the notch from starting."""
        d = DEFAULTS[key]
        if isinstance(d, int) and not isinstance(d, bool) and isinstance(v, float): v = round(v)
        return v if type(v) is type(d) and ALLOWED.get(key, lambda v: True)(v) else otherwise
    @Slot(str, "QVariant")
    def set(self, key, v):
        if key not in DEFAULTS: return
        if hasattr(v, "toVariant"): v = v.toVariant()  # QML hands lists over wrapped
        v = self.clean(key, v, self._values[key])
        if v == self._values[key]: return
        self._values = {**self._values, key: v}; self.saved[key] = v
        if self.file.exists() and not isinstance(read_json(self.file, None), dict): os.replace(self.file, self.file.with_suffix(".broken.json"))  # a typo in it shouldn't cost the rest
        write_private(self.file, self.saved); self.changed.emit(); self.edited.emit(key)
        self.before = None; self.undoable.emit()
    undoable = Signal()
    advanced = Property("QVariantList", lambda s: options.menu(), constant=True)
    defaults = Property("QVariantMap", lambda s: DEFAULTS, constant=True)
    canUndo = Property(bool, lambda s: s.before is not None, notify=undoable)
    def become(self, saved):
        """Takes on a whole set of settings and tells about each one that's different."""
        old = self._values; self.saved = saved; self._values = {k: self.clean(k, saved[k], d) if k in saved else d for k, d in DEFAULTS.items()}
        changed = [k for k in DEFAULTS if self._values[k] != old[k]]
        if changed: self.changed.emit()
        for k in changed: self.edited.emit(k)
    def write(self): write_private(self.file, self.saved)
    @Slot("QVariantList")
    def reset(self, keys):
        """Puts these back to how they come, or everything if there are none. undo() takes it back until something else is changed."""
        keys = set(keys or DEFAULTS); before = dict(self.saved); self.become({k: v for k, v in self.saved.items() if k not in keys}); self.write(); self.before = before; self.undoable.emit()
    @Slot()
    def undo(self):
        if self.before is not None: self.become(self.before); self.write(); self.before = None; self.undoable.emit()
    @Slot()
    def openFile(self):
        if not self.file.exists(): self.write()
        launch(str(self.file), text=True)
    @Slot()
    def openFolder(self): launch(str(own(self)))
    where = Property(str, lambda s: str(top(s)).replace(str(Path.home()), "~", 1), notify=changed)  # the notch's folder, as it is now
    def watch(self):
        """Notices when the file is edited by hand. A half-typed one is left alone until it reads as JSON again."""
        self.file.parent.mkdir(parents=True, exist_ok=True, mode=0o700); self.eye = QFileSystemWatcher([str(self.file.parent)], self)
        self.calm = QTimer(self, interval=200, singleShot=True); self.calm.timeout.connect(self.reread)
        def look():  # some editors write into the same file, which only watching the file itself shows
            if self.file.exists() and str(self.file) not in self.eye.files(): self.eye.addPath(str(self.file))
            self.calm.start()
        self.eye.directoryChanged.connect(look); self.eye.fileChanged.connect(look); look()
    def reread(self):
        now = read_json(self.file, None)
        if isinstance(now, dict) and now != self.saved: self.before = None; self.undoable.emit(); self.become(now)
    @Slot(str, str)
    def toggleIn(self, key, item): self.set(key, [x for x in self[key] if x != item] if item in self[key] else self[key] + [item])

class Discord(QObject):
    changed = Signal()
    SCOPES = ["identify", "rpc", "rpc.voice.read", "rpc.voice.write"]
    CHANNEL_EVENTS = ["VOICE_STATE_CREATE", "VOICE_STATE_UPDATE", "VOICE_STATE_DELETE", "SPEAKING_START", "SPEAKING_STOP"]

    def __init__(self, work, paths):
        super().__init__()
        self.work, self.paths, self.buf, self.waiting = work, paths, b"", {}
        self._status, self._error, self._channel, self._people, self._mute, self._deaf = "offline", "", "", [], False, False
        self.channel_id, self.speaking, self.talking = None, set(), False
        self.sock = QLocalSocket(self)
        self.sock.connected.connect(self.hello); self.sock.readyRead.connect(self.read); self.sock.disconnected.connect(self.gone)
        self.retry = QTimer(self, interval=4000); self.retry.timeout.connect(self.dial); self.retry.start(); QTimer.singleShot(0, self.dial)

    status = prop(str, "_status", changed)      # setup, offline, connect, waiting, ready
    error = prop(str, "_error", changed)
    channel = prop(str, "_channel", changed)
    people = prop("QVariantList", "_people", changed)
    mute = prop(bool, "_mute", changed)
    deaf = prop(bool, "_deaf", changed)
    inCall = Property(bool, lambda s: s.channel_id is not None, notify=changed)

    def set(self, status=None, error=""):
        if status: self._status = status
        self._error = error; self.changed.emit()
    def creds(self): return read_json(CONF / "discord.json", {})
    def dial(self):
        if self.sock.state() != QLocalSocket.LocalSocketState.UnconnectedState: return
        if not self.creds().get("client_id"):
            if self._status != "setup": self.set("setup")
            return
        paths = self.paths()
        if not paths:
            if self._status != "offline": self.set("offline")
            return
        self.turn = getattr(self, "turn", -1) + 1  # a dead socket can be left behind, so try the next one each time
        self.sock.connectToServer(paths[self.turn % len(paths)])
    def gone(self):
        self.buf, self.waiting, self.talking = b"", {}, False; self.leave_state()
        if self._status != "setup": self.set("offline", self._error)
    def leave_state(self): self.channel_id, self._channel, self._people, self.speaking = None, "", [], set()

    # --- wire format: little-endian opcode, length, JSON
    def raw(self, op, obj):
        b = json.dumps(obj).encode(); self.sock.write(struct.pack("<II", op, len(b)) + b); self.sock.flush()
    def cmd(self, name, args=None, cb=None, evt=None):
        n = str(uuid.uuid4()); m = {"cmd": name, "args": args or {}, "nonce": n}
        if evt: m["evt"] = evt
        if cb: self.waiting[n] = cb
        self.raw(1, m)
    def hello(self): self.raw(0, {"v": 1, "client_id": self.creds().get("client_id", "")})
    def read(self):
        self.buf += bytes(self.sock.readAll())
        while len(self.buf) >= 8:
            op, n = struct.unpack("<II", self.buf[:8])
            if n > 8_000_000: self.sock.abort(); return
            if len(self.buf) < 8 + n: return
            body, self.buf = self.buf[8:8+n], self.buf[8+n:]
            try: m = json.loads(body)
            except ValueError: continue
            if op == 3: self.raw(4, m)
            elif op == 2: self._error = str(m.get("message", "Discord closed the connection")); self.sock.abort(); return
            elif op == 1: self.handle(m)
    def handle(self, m):
        evt, data = m.get("evt"), m.get("data") or {}
        cb = self.waiting.pop(m.get("nonce"), None)
        if cb: cb(data, evt == "ERROR"); return
        if m.get("cmd") != "DISPATCH": return
        if evt == "READY": self.authenticate()
        elif evt == "VOICE_SETTINGS_UPDATE": self.settings(data)
        elif evt == "VOICE_CHANNEL_SELECT": self.enter(data.get("channel_id"))
        elif evt in ("VOICE_STATE_CREATE", "VOICE_STATE_UPDATE"): self.person(data)
        elif evt == "VOICE_STATE_DELETE":
            uid = (data.get("user") or {}).get("id"); self._people = [p for p in self._people if p["id"] != uid]; self.changed.emit()
        elif evt in ("SPEAKING_START", "SPEAKING_STOP"):
            (self.speaking.add if evt.endswith("START") else self.speaking.discard)(data.get("user_id"))
            self._people = [{**p, "speaking": p["id"] in self.speaking} for p in self._people]; self.changed.emit()

    # --- sign-in. The approval window only ever opens from the Connect button.
    def authenticate(self):
        tok = self.creds().get("access_token")
        if not tok: self.set("connect"); return
        self.cmd("AUTHENTICATE", {"access_token": tok}, lambda d, err: self.refresh() if err else self.ready())
    @Slot()
    def connectNow(self):
        if self._status != "connect": return
        self.set("waiting")
        def got(d, err):
            if err or not d.get("code"): self.set("connect", str(d.get("message") or "Discord did not approve the request")); return
            self.exchange({"grant_type": "authorization_code", "code": d["code"], "redirect_uri": REDIRECT})
        self.cmd("AUTHORIZE", {"client_id": self.creds()["client_id"], "scopes": self.SCOPES}, got)
    def refresh(self):
        t = self.creds().get("refresh_token")
        if t: self.exchange({"grant_type": "refresh_token", "refresh_token": t})
        else: self.set("connect")
    def exchange(self, form):
        c = self.creds(); form = {**form, "client_id": c["client_id"], "client_secret": c["client_secret"]}
        url = TOKEN_URL
        def done(r):
            if isinstance(r, urllib.error.HTTPError):
                if form["grant_type"] == "refresh_token": write_private(CONF / "discord.json", {k: c[k] for k in ("client_id", "client_secret")})
                self.set("connect", "Sign-in was refused. Check the client secret and the redirect address." if form["grant_type"] != "refresh_token" else "Sign-in expired, connect again."); return
            if isinstance(r, Exception) or not r.get("access_token"): self.set("connect", "Could not reach Discord to finish signing in."); return
            write_private(CONF / "discord.json", {**c, "access_token": r["access_token"], "refresh_token": r.get("refresh_token", "")})
            if self.sock.state() == QLocalSocket.LocalSocketState.ConnectedState:
                self.cmd("AUTHENTICATE", {"access_token": r["access_token"]}, lambda d, err: self.set("connect", str(d.get("message", "Sign-in failed"))) if err else self.ready())
        self.work.run(lambda: http_json(url, form), done)
    def ready(self):
        self.set("ready")
        for e in ("VOICE_SETTINGS_UPDATE", "VOICE_CHANNEL_SELECT"): self.cmd("SUBSCRIBE", evt=e)
        self.cmd("GET_VOICE_SETTINGS", cb=lambda d, err: err or self.settings(d))
        self.cmd("GET_SELECTED_VOICE_CHANNEL", cb=lambda d, err: err or self.fill(d))

    # --- call state
    def settings(self, d):
        if "mute" in d: self._mute = bool(d["mute"])
        if "deaf" in d: self._deaf = bool(d["deaf"])
        self.changed.emit()
    def enter(self, cid):
        if self.channel_id and self.channel_id != cid:
            for e in self.CHANNEL_EVENTS: self.cmd("UNSUBSCRIBE", {"channel_id": self.channel_id}, evt=e)
        if not cid: self.leave_state(); self.changed.emit(); return
        self.cmd("GET_SELECTED_VOICE_CHANNEL", cb=lambda d, err: err or self.fill(d))
    def fill(self, d):
        if not d.get("id"): self.leave_state(); self.changed.emit(); return
        new = d["id"] != self.channel_id
        self.channel_id, self._channel, self._people = d["id"], d.get("name") or "Call", []
        if new: self.speaking = set()
        for v in d.get("voice_states") or []: self.person(v, False)
        if new:
            for e in self.CHANNEL_EVENTS: self.cmd("SUBSCRIBE", {"channel_id": d["id"]}, evt=e)
        self.changed.emit()
    def person(self, v, emit=True):
        u, s = v.get("user") or {}, v.get("voice_state") or {}
        if not u.get("id"): return
        uid, av = str(u["id"]), str(u.get("avatar") or "")
        p = {"id": uid, "name": v.get("nick") or u.get("global_name") or u.get("username") or "?",
             "avatar": f"https://cdn.discordapp.com/avatars/{uid}/{av}.png?size=64" if uid.isdigit() and re.fullmatch(r"\w+", av) else "",
             "mute": bool(s.get("mute") or s.get("self_mute")), "deaf": bool(s.get("deaf") or s.get("self_deaf")), "speaking": uid in self.speaking}
        ids = [q["id"] for q in self._people]
        self._people = [p if q["id"] == uid else q for q in self._people] if uid in ids else self._people + [p]
        if emit: self.changed.emit()

    def change(self, args): self.cmd("SET_VOICE_SETTINGS", args, lambda d, err: self.set(error=str(d.get("message", "Discord refused that"))) if err else (self.settings(d), self.set()))
    @Slot()
    def toggleMute(self): self._status == "ready" and self.change({"mute": not self._mute})
    @Slot()
    def toggleDeaf(self): self._status == "ready" and self.change({"deaf": not self._deaf})
    @Slot()
    def leave(self):
        if self._status == "ready" and self.channel_id: self.cmd("SELECT_VOICE_CHANNEL", {"channel_id": None}, lambda d, err: self.set(error=str(d.get("message", "Could not leave"))) if err else self.enter(None))

LEAD = .25  # seconds early, so a line has arrived by the time it's sung
class MusicBase(QObject):
    """Holds what the notch shows and keeps lyrics in time. Systems call update() and moved(), and implement send()."""
    changed = Signal(); lyricChanged = Signal()
    def __init__(self, work, lyrics):
        super().__init__(); self.work, self.want, self.off, self.lead = work, lyrics, False, LEAD
        self._tint = ""; self._title = self._artist = self._art = self._line = self._after = ""; self._playing, self._pos, self._len = False, 0.0, 0.0
        self.base, self.at, self.words, self.key = 0.0, time.monotonic(), [], None
        t = QTimer(self, interval=250); t.timeout.connect(self.tick); t.start()
        self.gone = QTimer(self, singleShot=True, interval=1500); self.gone.timeout.connect(self.show)
        self.bare = QTimer(self, singleShot=True, interval=1500); self.bare.timeout.connect(lambda: self.setArt(""))
    title = prop(str, "_title", changed); artist = prop(str, "_artist", changed); art = prop(str, "_art", changed)
    tint = prop(str, "_tint", changed)  # the cover's colour, empty until known
    playing = prop(bool, "_playing", changed); length = prop(float, "_len", changed); position = prop(float, "_pos", lyricChanged)
    line = prop(str, "_line", lyricChanged); after = prop(str, "_after", lyricChanged)

    def update(self, title="", artist="", art="", length=0.0, playing=False):
        """Players often say "nothing", or leave out the cover, for a moment when pausing or changing track. Wait before believing it."""
        if self._title and not title:
            if not self.gone.isActive(): self.gone.start()
            return
        self.gone.stop(); self.show(title, artist, art, length, playing)
    def show(self, title="", artist="", art="", length=0.0, playing=False):
        if playing != self._playing: self.moved(self.now())  # freeze or restart the clock where it stands
        new = title != self._title; self._title, self._artist, self._len, self._playing = title, artist, length, playing
        art = art if art.startswith(("https://", "http://", "file://", "data:image/")) else ""
        if art or not title: self.bare.stop(); self.setArt(art)
        elif new and self._art: self.bare.start()  # the last song's cover, until this one's turns up
        key = (title, artist)
        if key != self.key: self.key, self.words = key, []; self.fetch(key, length)
        self.changed.emit(); self.tick()
    def gotTint(self, art, colour):
        if art == self._art: self._tint = colour if isinstance(colour, str) else ""; self.changed.emit()
    def setArt(self, art):  # the old colour stays until the new one is known
        if art == self._art: return
        self._art = art
        if art: self.work.run(lambda: main_colour(http_bytes(art)), lambda c: self.gotTint(art, c))
        else: self._tint = ""
        self.changed.emit()
    def moved(self, seconds): self.base, self.at = seconds, time.monotonic()
    def now(self): return self.base + (time.monotonic() - self.at if self._playing else 0)
    def tick(self):
        pos = self.now() if self._title else 0
        past = [w for w in self.words if w[0] <= pos + self.lead]; line = past[-1][1] if past else ""; after = next((w[1] for w in self.words[len(past):] if w[1]), "")  # empty lines are breaks in the singing
        if self.off: line = after = ""
        if abs(pos - self._pos) > .2 or line != self._line or after != self._after: self._pos, self._line, self._after = pos, line, after; self.lyricChanged.emit()
        if self._playing and len(past) < len(self.words) and (wait := self.words[len(past)][0] - self.lead - pos) < .25: QTimer.singleShot(math.ceil(wait * 1000) + 1, self.tick)  # on time, not at the next tick
    def fetch(self, key, length):
        if not self.want or not all(key): return
        q = {"track_name": key[0], "artist_name": key[1]}
        if length: q["duration"] = round(length)
        def done(r):
            if key != self.key or not self.want or not isinstance(r, dict): return
            self.words = [(int(m) * 60 + float(s), t.strip()) for m, s, t in re.findall(r"^\[(\d+):(\d+(?:\.\d+)?)\](.*)$", r.get("syncedLyrics") or "", re.M)]
        self.work.run(lambda: http_json(LYRICS_URL + "?" + urllib.parse.urlencode(q)), done)
    def setLyrics(self, on):
        self.want, self.off = on, not on  # lyrics already here are kept, for when it's turned on again
        if on and self.key and not self.words: self.fetch(self.key, self._len)
        self.tick()
    def send(self, action, seconds=0.0): raise NotImplementedError  # toggle, next, previous, seek
    @Slot()
    def toggle(self): self.send("toggle")
    @Slot()
    def next(self): self.send("next")
    @Slot()
    def previous(self): self.send("previous")
    @Slot(float)
    def seek(self, s): self.send("seek", s); self.moved(s); self.tick()

class Focus(QObject):
    """A countdown. It goes by the clock on the wall, so sleeping the computer doesn't stretch it."""
    changed = Signal(); finished = Signal()
    def __init__(self, conf, chime=lambda name: None):
        super().__init__(); self.conf, self.chime, self.ends = conf, chime, 0.0
        self._running, self._started, self._left = False, False, conf["focus_minutes"] * 60
        self.timer = QTimer(self, interval=250); self.timer.timeout.connect(self.tick)
    running = prop(bool, "_running", changed); started = prop(bool, "_started", changed)  # started stays true while paused
    left = prop(int, "_left", changed); length = Property(int, lambda s: s.conf["focus_minutes"] * 60, notify=changed)
    until = Property(float, lambda s: s.ends * 1000, notify=changed)
    def tick(self):
        left = max(0, round(self.ends - time.time()))
        if left != self._left: self._left = left; self.changed.emit()
        if not left:
            self.reset(); self.finished.emit()
            if self.conf["focus_sound"]: self.chime(self.conf["focus_chime"])
    @Slot()
    def toggle(self):
        self._running = not self._running
        if self._running: self._started, self.ends = True, time.time() + self._left; self.timer.start()
        else: self.timer.stop()
        self.changed.emit()
    @Slot()
    def reset(self): self.timer.stop(); self._running = self._started = False; self._left = self.length; self.changed.emit()
    @Slot(int)
    def pick(self, minutes): self.conf.set("focus_minutes", minutes); self.reset()

def reminder(text, now=None):
    """A time at the start makes a to-do a reminder: "18:00 call mum", "at 6pm call mum", "in 20 minutes tea". Gives the moment (the next one) and the rest of the words."""
    now = now or datetime.datetime.now()
    if m := re.match(r"in (\d{1,3}) ?(m|min|mins|minutes?|h|hours?)\b\.? *(.+)", text, re.I):
        return (now + datetime.timedelta(**{"hours" if m[2].lower().startswith("h") else "minutes": int(m[1])})).timestamp(), m[3]
    m = re.match(r"(?:at )?(\d{1,2})(?:[:.](\d{2}))? ?(am|pm)?\b\.? *(.+)", text, re.I)
    if not m or not (m[2] or m[3]): return None, text  # "3 eggs" is no time
    h, mins = int(m[1]), int(m[2] or 0)
    if m[3]: h = h % 12 + (12 if m[3].lower() == "pm" else 0)
    if h > 23 or mins > 59: return None, text
    at = now.replace(hour=h, minute=mins, second=0, microsecond=0)
    return (at if at > now else at + datetime.timedelta(1)).timestamp(), m[4]

class Tasks(QObject):
    """The to-do list. Read again before every change, because `cc-notch todo` writes to the same file. A to-do with a time is also a reminder: `due` says so when it comes."""
    changed = Signal(); due = Signal(str, str)  # what, and when
    def __init__(self):
        super().__init__(); self._items = []; self.chime = lambda: None; self.load()
        self.clock = QTimer(self, interval=15000); self.clock.timeout.connect(self.remind)
        if QCoreApplication.instance(): self.clock.start()  # not for `cc-notch todo`
    def remind(self):
        now = time.time(); self.load(); told = [i for i in self._items if i.get("at") and not i["done"] and not i.get("told") and i["at"] <= now]
        if not told: return
        self.save([{**i, "told": True} if i in told else i for i in self._items])
        for i in told:
            if now - i["at"] < 3600: self.due.emit(i["text"], time.strftime("%H:%M", time.localtime(i["at"]))); self.chime()  # not one the computer slept through long ago
    items = prop("QVariantList", "_items", changed)
    done = Property(int, lambda s: sum(i["done"] for i in s._items), notify=changed)
    @Slot()
    def load(self):
        raw = read_json(STATE / "todo.json", [])
        self._items = [{"id": str(i["id"]), "text": i["text"], "done": bool(i.get("done")), **({"at": float(i["at"]), "told": bool(i.get("told"))} if isinstance(i.get("at"), (int, float)) else {})}
                       for i in (raw if isinstance(raw, list) else []) if isinstance(i, dict) and isinstance(i.get("text"), str) and i.get("id")]; self.changed.emit()
    def save(self, items): self._items = sorted(items, key=lambda i: i["done"]); write_private(STATE / "todo.json", self._items); self.changed.emit()
    @Slot(str)
    def add(self, text):
        text = re.sub(r"\s+", " ", text).strip()[:300]; self.load()
        at, words = reminder(text)
        if text: self.save([{"id": uuid.uuid4().hex, "text": words, "done": False, **({"at": at, "told": False} if at else {})}] + self._items)
    @Slot(str)
    def toggle(self, id): self.load(); self.save([{**i, "done": not i["done"]} if i["id"] == id else i for i in self._items])
    @Slot(str)
    def remove(self, id): self.load(); self.save([i for i in self._items if i["id"] != id])
    @Slot()
    def clearDone(self): self.load(); self.save([i for i in self._items if not i["done"]])

class MessagesBase(QObject):
    """Recent messages, in memory only. `available` hides the tab where a system can't do it."""
    changed = Signal(); arrived = Signal()
    AVAILABLE, keep = False, 30
    def __init__(self): super().__init__(); self._items = []
    items = prop("QVariantList", "_items", changed); unread = Property(int, lambda s: sum(m.get("new", False) for m in s._items), notify=changed)
    available = Property(bool, lambda s: s.AVAILABLE, notify=changed)
    def add(self, item): item["new"] = True; item.setdefault("id", uuid.uuid4().hex[:12]); self._items = ([item] + self._items)[:self.keep]; self.changed.emit()
    def gone_where(self, which):
        """Takes the messages which(message) picks off the list: they've been read where they came from."""
        left = [m for m in self._items if not which(m)]
        if len(left) != len(self._items): self._items = left; self.changed.emit()
    def mine(self, message):
        """The message as it's kept here, for one that came back from QML or a widget, by its id; None if it's gone."""
        return next((m for m in self._items if m.get("id") == str(message.get("id") or "")), None)
    def seen_where(self, which):
        """Marks the messages which(message) picks as read."""
        found = [m for m in self._items if m.get("new") and which(m)]
        for m in found: m["new"] = False
        if found: self.changed.emit()
    @Slot()
    def read(self): self.seen_where(lambda m: True)
    @Slot()
    def clear(self): self._items = []; self.changed.emit()
    @Slot(str)
    def open(self, entry): self.launch(entry)
    @Slot("QVariantMap")
    def go(self, message):
        """A message or its drop-down was clicked: brings up the app it came from, and it's off the list."""
        m = self.mine(message) or message; self.launch(str(m.get("entry") or "")); self.gone_where(lambda x: x is m)
    def launch(self, entry): pass
    def listenFor(self, apps): pass

class ToolsBase(QObject):
    """Clipboard, shelf and controls. Systems fill in the methods at the bottom."""
    clipsChanged = Signal(); shelfChanged = Signal(); changed = Signal(); soundsChanged = Signal()
    BRIGHTNESS_NOTE, clip_keep = "", 24
    def __init__(self, work):
        super().__init__(); self.work, self._clips, self.gone, self.top, self.emptied = work, [], set(), None, False
        self._shelf = [u for u in read_json(STATE / "shelf.json", []) if isinstance(u, str)]
        self._vol, self._volMuted, self._wifi, self._ssid, self._bright = -1.0, False, "", "", -1.0
        self._outputs, self._inputs, self._players, self._hears, self.touched = [], [], [], False, 0.0
        self.pending = {}; self.flush = QTimer(self, interval=60, singleShot=True); self.flush.timeout.connect(self.push)
    clips = prop("QVariantList", "_clips", clipsChanged)
    volume = prop(float, "_vol", changed); volumeMuted = prop(bool, "_volMuted", changed)
    wifi = prop(str, "_wifi", changed); ssid = prop(str, "_ssid", changed); brightness = prop(float, "_bright", changed)
    outputs = prop("QVariantList", "_outputs", soundsChanged); inputs = prop("QVariantList", "_inputs", soundsChanged)  # id, name, and on for the one in use
    players = prop("QVariantList", "_players", soundsChanged)  # the apps playing sound: id, name, muted, and volume, which is below 0 where the system doesn't let others set it
    hearsPlayers = prop(bool, "_hears", soundsChanged)         # false where the system doesn't say who's playing
    brightnessNote = Property(str, lambda s: s.BRIGHTNESS_NOTE, constant=True)
    shelf = Property("QVariantList", lambda s: [{"url": u, "strict": bytes(QUrl(u).toEncoded()).decode(), "name": QUrl(u).fileName() or u, "gone": not os.path.exists(QUrl(u).toLocalFile())} for u in s._shelf], notify=shelfChanged)

    # shelf: remembers where files are, never copies or moves them
    def save(self): write_private(STATE / "shelf.json", self._shelf); self.shelfChanged.emit()
    @Slot("QVariantList")
    def addFiles(self, urls):
        for u in urls:
            s = (u if isinstance(u, QUrl) else QUrl(str(u))).toString()
            if s.startswith("file://") and s not in self._shelf: self._shelf.append(s)
        self.save()
    def putFirst(self, u): self._shelf = [u] + [x for x in self._shelf if x != u]; self.save()
    @Slot(str)
    def dropFile(self, u):
        if u in self._shelf: self._shelf.remove(u); self.save()
    @Slot(str)
    def openFile(self, u):
        if u in self._shelf: launch(u)

    # sliders: shown at once, sent at most every 60 ms
    def soon(self, what, value=1): self.pending[what] = value; self.touched = time.monotonic(); self.changed.emit(); self.flush.isActive() or self.flush.start()
    def push(self):
        p, self.pending = self.pending, {}
        if "volume" in p: self.sendVolume(self._vol)
        if "brightness" in p: self.sendBrightness(self._bright)
        for k, v in p.items():
            if isinstance(k, tuple): self.sendPlayer(k[1], v)
    # The list isn't changed here: its rows would be made anew, and the slider lost from under the pointer
    @Slot(str, float)
    def setPlayer(self, pid, v): self.soon(("player", pid), max(0.0, min(1.0, v)))
    @Slot(str)
    def togglePlayer(self, pid):
        p = next((p for p in self._players if p["id"] == pid), None)
        if p: self.touched = time.monotonic(); self.mutePlayer(pid, not p["muted"])
    @Slot(bool, str)
    def choose(self, output, did): self.touched = time.monotonic(); self.useDevice(output, did)
    @Slot(float)
    def setVolume(self, v): self._vol = max(0.0, min(1.0, v)); self.soon("volume")
    @Slot(float)
    def setBrightness(self, v): self._bright = max(0.02, min(1.0, v)); self.soon("brightness")
    def gotControls(self, r, asked=float("inf")):
        if isinstance(r, Exception) or self.pending or asked < self.touched: return  # something was changed since, so this is how it was before
        sounds = (r.get("outputs", []), r.get("inputs", []), r.get("players", []), "players" in r)
        if sounds != (self._outputs, self._inputs, self._players, self._hears): self._outputs, self._inputs, self._players, self._hears = sounds; self.soundsChanged.emit()
        self._vol, self._volMuted, self._wifi, self._ssid = r.get("vol", -1.0), r.get("mut", False), r.get("wifi", ""), r.get("ssid", ""); self.changed.emit()
    def then(self, *a): self.work.run(lambda: out(*a), lambda r: self.loadControls())
    @Slot()
    def loadControls(self): now = time.monotonic(); self.work.run(self.look, lambda r: self.gotControls(r, now)); self.readBrightness()
    @Slot()
    def loadClips(self): self.readClips()
    @Slot(str)
    def copy(self, text): self.writeClip(text)
    canForget = Property(bool, lambda s: s.FORGETS, constant=True); FORGETS = False
    def fresh(self, history):
        """What the clipboard history says, less what was taken off it here. Copied again, it comes back."""
        history = [str(x) for x in history]
        if history and history[0] != self.top and not self.emptied: self.gone.discard(history[0])  # after emptying, the next one only moved up
        self.emptied = False
        self.top = history[0] if history else None; self._clips = [c for c in history if c not in self.gone][:self.clip_keep]; self.clipsChanged.emit()
    @Slot(str)
    def forget(self, text):
        """Takes one off the list, in memory only. Klipper can't remove one, so it's hidden; the one that would paste is emptied."""
        if text not in self._clips: return
        first = self._clips[0] == text and self.top == text; self.gone.add(text); self._clips = [c for c in self._clips if c != text]; self.clipsChanged.emit()
        if first: self.emptied = True; self.emptyClip()
    def emptyClip(self): pass
    @Slot()
    def toggleVolume(self): self.flipMute()
    @Slot()
    def toggleWifi(self): self.flipWifi()
    @Slot()
    def wifiSettings(self): self.openWifi()

    def look(self): return {}            # runs on a worker thread: vol 0..1, mut, wifi "enabled"/"disabled", ssid, outputs, inputs, players
    def readBrightness(self): pass
    def sendVolume(self, v): pass
    def sendBrightness(self, v): pass
    def readClips(self): pass
    def writeClip(self, text): pass
    def flipMute(self): pass
    def sendPlayer(self, pid, v): pass
    def mutePlayer(self, pid, on): pass
    def useDevice(self, output, did): pass
    def flipWifi(self): pass
    def openWifi(self): pass
