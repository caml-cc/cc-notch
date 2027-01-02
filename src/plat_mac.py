"""macOS 12 and later. Spotify and Music, clipboard, volume and Wi-Fi, and a window that wraps the camera housing."""
import ctypes, glob, hmac, json, os, re, secrets, shutil, socket, subprocess, tempfile, time, urllib.parse
from pathlib import Path
from types import SimpleNamespace
import objc
from AppKit import (NSApplication, NSApplicationActivationPolicyAccessory, NSCursor, NSEvent, NSMainMenuWindowLevel, NSPanel, NSPasteboard, NSPasteboardTypeString, NSRunningApplication, NSScreen, NSWorkspace,
                    NSWindowCollectionBehaviorCanJoinAllSpaces, NSWindowCollectionBehaviorFullScreenAuxiliary, NSWindowCollectionBehaviorIgnoresCycle,
                    NSWindowCollectionBehaviorStationary, NSWindowStyleMaskNonactivatingPanel, NSWindowStyleMaskTitled)
try: import Quartz
except ImportError: Quartz = None  # then fullscreen apps aren't noticed, only hidden under as macOS does
from Foundation import NSDistributedNotificationCenter, NSMakeRect, NSNotificationSuspensionBehaviorDeliverImmediately, NSObject
from PySide6.QtCore import Property, QCoreApplication, QEvent, QObject, QPointF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QMouseEvent
from PySide6.QtNetwork import QHostAddress, QTcpServer
import core
from core import MessagesBase, MusicBase, ToolsBase, out, prop, spawn
from mail import MailBase
from plasmoids import KINDS
from sound import SoundBase

DESKTOP_ICONS = -2147483603  # kCGDesktopIconWindowLevel
UI = "mac"

def prepare(): pass
def check(app): return None
def pick_screen(app, conf): return app.primaryScreen()  # Shape puts it on the right one
def chime(name=""): spawn("afplay", f"/System/Library/Sounds/{name or 'Glass'}.aiff")
def discord_paths():
    tmp = os.environ.get("TMPDIR") or os.confstr(65537) or "/tmp"  # 65537 is _CS_DARWIN_USER_TEMP_DIR
    return sorted(glob.glob(os.path.join(tmp, "discord-ipc-[0-9]")))

def script(text): return out("osascript", "-e", text)
def running(bundle): return len(NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle) or []) > 0

def own_pointer():
    """Lets this app set the pointer's shape while another app is in front. macOS has no public way to do it, so if this one goes away the pointer just stays as it was."""
    try:
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"); cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        cf.CFStringCreateWithCString.restype = ctypes.c_void_p; cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        cg.CGSMainConnectionID.restype = ctypes.c_int; cg.CGSMainConnectionID.argtypes = []
        cg.CGSSetConnectionProperty.restype = ctypes.c_int; cg.CGSSetConnectionProperty.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        me, key = cg.CGSMainConnectionID(), cf.CFStringCreateWithCString(None, b"SetsCursorInBackground", 0x08000100)  # UTF-8
        return cg.CGSSetConnectionProperty(me, me, key, ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue")) == 0
    except (OSError, AttributeError, ValueError): return False

class Ear(NSObject):
    """Forwards the announcements players make when the track or state changes."""
    def heard_(self, note): self.tell(str(note.name()), dict(note.userInfo() or {}))

class Music(MusicBase):
    # macOS lets no one read "now playing" from every app, so this covers the two players that announce themselves.
    APPS = {"com.spotify.client": ("com.spotify.client.PlaybackStateChanged", 1000, "artwork url of current track"),
            "com.apple.Music": ("com.apple.Music.playerInfo", 1, '""')}
    STATES = {"playing": 2, "paused": 1}
    STILL = 1.5  # seconds without questions after a player says it paused or stopped: it says so when it quits too, and a question then opens it again
    HOLD, GIVE_UP, GAP = 4, 5, 800  # seconds after a command before an answer that disagrees with it is believed, seconds of bad answers before it's really gone, ms between questions
    def __init__(self, work, lyrics):
        super().__init__(work, lyrics); self.players, self.name = {}, None
        # Each player is spoken to one thing at a time. `todo` holds commands, `ask` a question; `turn` moves on when something happens that makes an answer on its way out of date.
        # Until `hold`, `want` is how it should be after the last command; `goal` is where a seek should have got to, and when; `bad` is since when answers made no sense; `spot` is where the song last was, and when; no questions before `still`.
        self.talks = {b: SimpleNamespace(busy=False, todo=[], ask=False, soon=False, turn=0, hold=0.0, still=0.0, want=None, goal=None, bad=None, spot=None, met=False) for b in self.APPS}
        self.ear = Ear.alloc().init(); self.ear.tell = self.heard
        for note, _, _ in self.APPS.values():
            NSDistributedNotificationCenter.defaultCenter().addObserver_selector_name_object_suspensionBehavior_(self.ear, "heard:", note, None, NSNotificationSuspensionBehaviorDeliverImmediately)
        for b in self.APPS: self.ask(b)
        t = QTimer(self, interval=10000); t.timeout.connect(self.recheck); t.start()
    def heard(self, note, info):
        b = next(b for b, v in self.APPS.items() if v[0] == note); q = self.talks[b]; q.turn += 1
        ms = info.get("Duration") or info.get("Total Time") or 0
        state, title = str(info.get("Player State", "")).lower(), str(info.get("Name", ""))
        if title and state in self.STATES: self.know(b, self.expected(b, state), title, str(info.get("Artist", "")), float(ms) / 1000)  # anything else needs a closer look
        q.still = 0.0 if state == "playing" else time.monotonic() + self.STILL
        self.ask(b)
    def expected(self, b, state):
        """For a few seconds after a skip Spotify says "paused" or "stopped" while it plays on, so what was asked of it counts for more."""
        q = self.talks[b]; return q.want if q.want and time.monotonic() < q.hold else state
    def know(self, b, state, title, artist, length, art=None):
        old = self.players.get(b, {}); same = old.get("title") == title
        self.players[b] = {"state": state, "title": title, "artist": artist, "length": length, "art": art if art is not None else old.get("art", "") if same else "",
                           "t": old.get("t", 0) if old.get("state") == state else time.monotonic()}
        self.pick()
    def pick(self):
        self.name = max(self.players, key=lambda b: (self.STATES[self.players[b]["state"]], self.players[b]["t"]), default=None)
        p = self.players.get(self.name)
        self.update(p["title"], p["artist"], p["art"], p["length"], p["state"] == "playing") if p else self.update()
    def forget(self, b): self.players.pop(b, None) and self.pick()
    def recheck(self):
        for b, q in self.talks.items():
            if q.met: self.ask(b)  # also one that went quiet, in case that was a mistake
    def ask(self, b):
        """Position and artwork come from the player itself. macOS asks the user for permission the first time."""
        q = self.talks[b]
        if running(b): q.ask = True; self.talk(b)
        else: q.met, q.ask, q.todo, q.bad, q.spot = False, False, [], None, None; self.forget(b)
    def again(self, b):
        q = self.talks[b]
        if q.soon: return
        def go(): q.soon = False; self.ask(b)
        q.soon = True; QTimer.singleShot(self.GAP, go)
    def talk(self, b):
        q = self.talks[b]
        if q.busy or not (q.todo or q.ask): return
        if not q.todo and time.monotonic() < q.still: self.again(b); return  # by then ask() sees whether it's still open
        unit, art = self.APPS[b][1:]; turn, asking = q.turn, not q.todo
        if asking:
            q.ask = False; do = f'\nset s to player state as text\nreturn s & linefeed & (name of current track) & linefeed & (artist of current track) & linefeed & (duration of current track) & linefeed & (player position) & linefeed & ({art})\nend tell'
        else: do = " to " + q.todo.pop(0)
        def done(r):
            q.busy = False
            if not asking or turn != q.turn: q.ask = True  # see what came of it, or ask afresh
            else: self.answer(b, r, unit)
            if q.ask: self.ask(b)
            else: self.talk(b)
        # `tell` opens an app that isn't running, so the script looks for itself right before
        q.busy = True; self.work.run(lambda: script(f'if application id "{b}" is running then\ntell application id "{b}"{do}\nend if'), done)
    def answer(self, b, r, unit):
        q, now, old = self.talks[b], time.monotonic(), self.players.get(b)
        v = [] if isinstance(r, Exception) else r.rstrip("\n").split("\n")
        if len(v) < 5 or not v[1]:  # not allowed, nothing loaded, or the player was busy: keep what's showing until it's been like this for a while
            q.bad = q.bad or now
            if old and now - max(q.bad, q.hold - self.HOLD) < self.GIVE_UP: self.again(b)
            else: self.forget(b)
            return
        num = lambda x: float(x.replace(",", ".") or 0)
        q.met, state, pos = True, v[0].lower(), num(v[4]); sure = state in self.STATES
        if sure: q.bad = None
        else:  # "stopped", but with a song loaded: believe the position, which moves or doesn't
            q.bad = q.bad or now; state = old["state"] if old else "paused"
            if q.spot and now - q.spot[1] > self.GAP / 2000: state = "playing" if pos != q.spot[0] else "paused"
        if not q.spot or now - q.spot[1] > self.GAP / 2000: q.spot = pos, now
        if now < q.hold or (not sure and now - q.bad < self.GIVE_UP): self.again(b)
        self.know(b, self.expected(b, state), v[1], v[2], num(v[3]) / unit, v[5] if len(v) > 5 else "")
        lost = q.goal and now < q.hold and abs(pos - q.goal[0] - (now - q.goal[1] if self._playing else 0)) > 3  # not there yet
        if self.name == b and not lost: self.moved(pos); self.tick()
    def send(self, action, seconds=0.0):
        b = self.name
        if not b or not running(b): return
        q, now, was = self.talks[b], time.monotonic(), self.players[b]["state"]; q.turn += 1; q.hold = now + self.HOLD; q.goal = q.bad = q.spot = None
        if action == "seek":
            s = max(0.0, float(seconds)); q.goal, q.want = (s, now), was
            q.todo = [t for t in q.todo if not t.startswith("set player position")] + [f"set player position to {s:.1f}"]  # only the latest matters
        elif action == "toggle":
            q.want = "paused" if was == "playing" else "playing"; q.todo.append("playpause"); p = self.players[b]; self.know(b, q.want, p["title"], p["artist"], p["length"])
        else: q.want = "playing" if was == "playing" else None; q.todo.append("next track" if action == "next" else "previous track")
        self.talk(b)

class Line:
    """The helper's end of a socket. Hanging up ends the helper."""
    def __init__(self, s): self.s, self.f = s, s.makefile("rb")
    def read(self, n): return self.f.read(n)
    def close(self):
        try: self.s.shutdown(socket.SHUT_RDWR)  # also wakes a read that's waiting
        except OSError: pass
        self.s.close()

class Sound(SoundBase):
    """macOS only lets an app bundle hear other apps, so install.sh builds a small one (packaging/listener). It sends the sound here."""
    APP = Path.home() / ".local/share/cc-notch/cc-notch.app"
    def can(self): return self.APP.exists()
    def source(self):
        if not self.can(): return None
        d = tempfile.mkdtemp(prefix="ccn")  # private to this user
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.bind(d + "/s"); s.listen(1); s.settimeout(15); spawn("open", "-g", "-n", str(self.APP), "--args", d + "/s")
                c, _ = s.accept(); c.settimeout(None); return Line(c)
        finally: shutil.rmtree(d, ignore_errors=True)

class Messages(MessagesBase):
    AVAILABLE = False  # macOS has no supported way to read another app's notifications

class Mail(MailBase):
    def launch(self, mid): spawn("open", "message://" + urllib.parse.quote(f"<{mid}>")) if mid else spawn("open", "-a", "Mail")

class CoreAudio:
    """Apple's sound system, asked for one property at a time. They're named by four letters; the scope is global, output or input."""
    class Where(ctypes.Structure): _fields_ = [("what", ctypes.c_uint32), ("scope", ctypes.c_uint32), ("element", ctypes.c_uint32)]
    def __init__(self):
        self.lib = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio"); self.cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"); u, p = ctypes.c_uint32, ctypes.c_void_p
        for name, takes in (("AudioObjectGetPropertyDataSize", [u, p, u, p, p]), ("AudioObjectGetPropertyData", [u, p, u, p, p, p]), ("AudioObjectSetPropertyData", [u, p, u, p, u, p])): f = getattr(self.lib, name); f.restype, f.argtypes = ctypes.c_int32, takes
        self.cf.CFStringGetCString.restype, self.cf.CFStringGetCString.argtypes = ctypes.c_bool, [p, ctypes.c_char_p, ctypes.c_long, u]; self.cf.CFRelease.restype, self.cf.CFRelease.argtypes = None, [p]
    def where(self, what, scope): return ctypes.byref(self.Where(int.from_bytes(what.encode(), "big"), int.from_bytes(scope.encode(), "big"), 0))
    def raw(self, thing, what, scope="glob"):
        """The bytes, or nothing if it doesn't have that property."""
        at, n = self.where(what, scope), ctypes.c_uint32()
        if self.lib.AudioObjectGetPropertyDataSize(thing, at, 0, None, ctypes.byref(n)): return b""
        b = ctypes.create_string_buffer(n.value or 1)
        return b.raw[:n.value] if self.lib.AudioObjectGetPropertyData(thing, at, 0, None, ctypes.byref(n), b) == 0 else b""
    def numbers(self, thing, what, scope="glob"): b = self.raw(thing, what, scope); return [int.from_bytes(b[i:i + 4], "little") for i in range(0, len(b) - 3, 4)]
    def number(self, thing, what): return (self.numbers(thing, what) or [0])[0]
    def text(self, thing, what):
        p = int.from_bytes(self.raw(thing, what), "little"); b = ctypes.create_string_buffer(1024)
        if not p: return ""
        ok = self.cf.CFStringGetCString(p, b, 1024, 0x08000100); self.cf.CFRelease(p); return b.value.decode("utf-8", "replace") if ok else ""
    def use(self, what, device): n = ctypes.c_uint32(device); return self.lib.AudioObjectSetPropertyData(1, self.where(what, "glob"), 0, None, 4, ctypes.byref(n)) == 0  # 1 is the system itself

def brightness(to=None):
    """The brightness of the screen the menu bar is on, 0..1, through the framework macOS's own brightness keys use; set if `to` is given.
    None where there's none: an external screen, or an older macOS without it."""
    global screens
    if screens is False: return None
    try:
        if screens is None:
            screens = ctypes.CDLL("/System/Library/PrivateFrameworks/DisplayServices.framework/DisplayServices"), ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
            screens[0].DisplayServicesGetBrightness.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_float)]; screens[0].DisplayServicesSetBrightness.argtypes = [ctypes.c_uint32, ctypes.c_float]; screens[1].CGMainDisplayID.restype = ctypes.c_uint32
        ds, cg = screens; main = cg.CGMainDisplayID()
        if to is not None: return None if ds.DisplayServicesSetBrightness(main, ctypes.c_float(max(0.0, min(1.0, to)))) else to
        v = ctypes.c_float(-1); return float(v.value) if ds.DisplayServicesGetBrightness(main, ctypes.byref(v)) == 0 and 0 <= v.value <= 1 else None
    except (OSError, AttributeError): screens = False; return None
screens = None  # the two frameworks, once loaded; False if they aren't there

class Tools(ToolsBase):
    PRIVATE = {"org.nspasteboard.ConcealedType", "org.nspasteboard.TransientType", "org.nspasteboard.AutoGeneratedType"}  # password managers set these
    def __init__(self, work):
        super().__init__(work); self.board = NSPasteboard.generalPasteboard(); self.count = self.board.changeCount(); self.wdev = None; self.setting, self.want = False, None; self.audio = None
        t = QTimer(self, interval=800); t.timeout.connect(self.watch); t.start()
    def watch(self):
        n = self.board.changeCount()
        if n == self.count: return
        self.count = n
        if self.PRIVATE & {str(t) for t in self.board.types() or []}: return
        text = self.board.stringForType_(NSPasteboardTypeString)
        if text and text.strip(): text = str(text)[:100000]; self._clips = ([text] + [c for c in self._clips if c != text])[:self.clip_keep]; self.clipsChanged.emit()
    def writeClip(self, text): self.board.clearContents(); self.board.setString_forType_(text, NSPasteboardTypeString); self.watch()
    FORGETS = True
    @Slot(str)
    def forget(self, text):
        """Takes one off the list, which is the notch's own, in memory. If it's what would paste, the pasteboard is emptied too."""
        if text not in self._clips: return
        first = self._clips[0] == text; self._clips = [c for c in self._clips if c != text]; self.clipsChanged.emit()
        if first and str(self.board.stringForType_(NSPasteboardTypeString) or "") == text: self.board.clearContents(); self.count = self.board.changeCount()
    def look(self):
        r = {}
        try:
            v = script("get volume settings"); m = re.search(r"output volume:(\d+)", v)
            if m: r["vol"], r["mut"] = int(m[1]) / 100, "output muted:true" in v
        except (OSError, subprocess.SubprocessError): pass
        try: r.update(self.sounds())
        except (OSError, AttributeError): pass
        try:
            if not self.wdev: self.wdev = re.search(r"Hardware Port: Wi-Fi\nDevice: (\w+)", out("networksetup", "-listallhardwareports"))[1]
            r["wifi"] = "enabled" if out("networksetup", "-getairportpower", self.wdev).strip().endswith("On") else "disabled"
            r["ssid"] = "Wi-Fi is on"  # the network's name needs Location permission, so it isn't shown
        except (OSError, TypeError, subprocess.SubprocessError): pass
        return r
    def sounds(self):
        a = self.audio = self.audio or CoreAudio(); r = {"outputs": [], "inputs": []}; out_, in_ = a.number(1, "dOut"), a.number(1, "dIn ")
        for d in a.numbers(1, "dev#"):
            if a.number(d, "hidn"): continue
            for key, scope, used in (("outputs", "outp", out_), ("inputs", "inpt", in_)):
                if a.raw(d, "stm#", scope): r[key].append({"id": str(d), "name": a.text(d, "lnam") or "Unknown", "on": d == used})
        if a.raw(1, "prs#"):  # macOS 14.2 and later
            names = [self.appName(a.number(p, "ppid"), a.text(p, "pbid")) for p in a.numbers(1, "prs#") if a.number(p, "piro")]
            r["players"] = [{"id": n, "name": n, "volume": -1.0, "muted": False} for n in dict.fromkeys(names) if n]  # macOS has no way to set another app's volume
        return r
    @staticmethod
    def appName(pid, bundle):
        if bundle.startswith("com.circuitcamel.cc-notch"): return ""
        if bundle.startswith("com.apple.WebKit"): return "Safari"  # it plays through a helper that every web view shares
        main = re.sub(r"\.helper.*$", "", bundle, flags=re.I); app = next(iter(NSRunningApplication.runningApplicationsWithBundleIdentifier_(main) or []), None) if main else None
        app = app or NSRunningApplication.runningApplicationWithProcessIdentifier_(pid); return str(app.localizedName() or "") if app else ""  # the system's own services have no name
    def useDevice(self, output, did): self.work.run(lambda: self.audio and self.audio.use("dOut" if output else "dIn ", int(did)), lambda r: self.loadControls())
    def sendVolume(self, v):  # one at a time, always finishing on the latest value
        self.want = round(v * 100)
        if self.setting: return
        self.setting, n = True, self.want
        def done(r):
            self.setting = False
            if self.want != n: self.sendVolume(self.want / 100)
        self.work.run(lambda: script(f"set volume output volume {n}"), done)
    def flipMute(self): self.then("osascript", "-e", f"set volume output muted {'false' if self._volMuted else 'true'}")
    def flipWifi(self): self.wdev and self.then("networksetup", "-setairportpower", self.wdev, "off" if self._wifi == "enabled" else "on")
    def openWifi(self): spawn("open", "x-apple.systempreferences:com.apple.wifi-settings-extension")
    BRIGHTNESS_NOTE = "macOS only offers brightness control for a Mac's own screen."
    def readBrightness(self):
        v = brightness()
        if not self.pending: self._bright = v if v is not None else -1.0; self.changed.emit()
    def sendBrightness(self, v): brightness(v)

class Shape(QObject):
    """Places the window, and makes it ignore the mouse except over the visible notch."""
    changed = Signal(); hoverChanged = Signal()
    def __init__(self, conf, only=None):  # only: the one screen this one stays on, when there's a notch on every screen
        super().__init__(); self.conf, self.ns, self.qt, self.rect, self._hover, self._w, self._h = conf, None, None, (0, 0, 0, 0), False, 0, 0; self.seen, self.typing, self.spare, self.tried = None, False, None, 0
        self._screens = []; self.only = only; self._full, self._desk, self.calling = False, True, lambda: False
        self.measure()
    screens = prop("QVariantList", "_screens", changed)
    inFull = prop(bool, "_full", changed); desk = prop(bool, "_desk", changed)  # a fullscreen app in front on this screen; nothing but the desktop (Finder) in front
    def over(self): return self.conf["over_fullscreen"] or self.conf["call_over_fullscreen"] and self.calling()
    def follow(self): self.arrange()
    def name(self): s = self.screen(); return str(s.localizedName()) if s is not None else ""
    def another(self, screen): s = Shape(self.conf, screen); s.calling = self.calling; return s
    def leave(self): self.ns and self.ns.orderOut_(None); self.ns = None; [t.stop() for t in self.findChildren(QTimer)]
    cutWidth = prop(int, "_w", changed); cutHeight = prop(int, "_h", changed); hovered = prop(bool, "_hover", hoverChanged)
    def screen(self):
        all_ = list(NSScreen.screens()); named = [s for s in all_ if str(s.localizedName()) == (self.only or self.conf["screen"])]
        if self.only: return (named or [None])[0]
        return (named or [s for s in all_ if s.safeAreaInsets().top > 0] or all_ or [None])[0]
    def measure(self):
        s = self.screen(); w = h = 0
        if s is not None and s.safeAreaInsets().top > 0 and self.conf["edge"] == "top" and self.conf["position"] == 50:  # only wrap the housing when sitting on it
            h = round(s.safeAreaInsets().top); w = round(s.frame().size.width - s.auxiliaryTopLeftArea().size.width - s.auxiliaryTopRightArea().size.width)
        now = (w, h, [str(x.localizedName()) for x in NSScreen.screens()])
        if now != (self._w, self._h, self._screens): self._w, self._h, self._screens = now; self.changed.emit()
    def attach(self, win):
        NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)  # no Dock icon
        own_pointer()
        self.qt = win; self.ns = ns = objc.objc_object(c_void_p=ctypes.c_void_p(int(win.winId()))).window()
        self.dress()
        self.arrange(); ns.setIgnoresMouseEvents_(True); ns.orderFrontRegardless()
        self.eye = QTimer(self, interval=50); self.eye.setTimerType(Qt.TimerType.PreciseTimer); self.eye.timeout.connect(self.look); self.eye.start()
        t = QTimer(self, interval=2000); t.timeout.connect(self.place); t.start()
    def dress(self):  # Qt puts its own choices back whenever the window's flags change
        ns = self.ns; ns.setStyleMask_(ns.styleMask() | NSWindowStyleMaskNonactivatingPanel)
        ns.setBecomesKeyOnlyIfNeeded_(True)  # a click here mustn't take the keyboard from the app in front
        ns.setLevel_(NSMainMenuWindowLevel + 2); ns.setHidesOnDeactivate_(False); ns.setHasShadow_(False)
    @Slot(bool)
    def type(self, on):
        """Takes the keyboard for a to-do, without bringing this app to the front, and gives it back afterwards."""
        if not self.ns: return
        self.typing = on; self.qt.setFlag(Qt.WindowType.WindowDoesNotAcceptFocus, not on); self.dress(); self.arrange()
        if on: self.ns.makeKeyWindow(); self.ns.makeFirstResponder_(self.ns.contentView())
        else: self.giveBack()
    def giveBack(self):
        """macOS hands the keyboard back to the app in front only when the window that has it leaves. So that the notch doesn't blink, an invisible window takes it and leaves instead."""
        if not self.spare:
            self.spare = p = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(NSMakeRect(0, 0, 1, 1), NSWindowStyleMaskTitled | NSWindowStyleMaskNonactivatingPanel, 2, False)  # 2: buffered. Without a title bar it couldn't take the keyboard
            p.setReleasedWhenClosed_(False); p.setHidesOnDeactivate_(False); p.setAlphaValue_(0); p.setHasShadow_(False); p.setIgnoresMouseEvents_(True); p.setAnimationBehavior_(2)  # 2: none
            p.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary | NSWindowCollectionBehaviorIgnoresCycle | NSWindowCollectionBehaviorFullScreenAuxiliary)
        self.spare.orderFrontRegardless(); self.spare.makeKeyWindow(); self.spare.orderOut_(None)
    def arrange(self):
        if not self.ns: return
        self.ns.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary | NSWindowCollectionBehaviorIgnoresCycle
                                  | (NSWindowCollectionBehaviorFullScreenAuxiliary if self.over() else 0))
        self.place()
    def place(self):  # also catches a display being plugged in or moved
        self.measure(); s = self.screen()
        if s is None: return
        self.front(s)
        f = s.frame(); w, h = self.qt.width(), self.qt.height()
        x, y = f.origin.x + (f.size.width - w) * self.conf["position"] / 100, f.origin.y + (f.size.height - h if self.conf["edge"] == "top" else 0); now = self.ns.frame()
        if abs(now.origin.x - x) > .6 or abs(now.origin.y - y) > .6 or now.size.height != h or now.size.width != w: self.ns.setFrame_display_(NSMakeRect(x, y, w, h), True)
    def front(self, s):
        """Whether the app in front fills this screen, as a fullscreen app or game does. Its windows' sizes are all that's read, not their names."""
        app = NSWorkspace.sharedWorkspace().frontmostApplication(); desk = app is None or str(app.bundleIdentifier()) == "com.apple.finder"; full = False
        if app is not None and not desk and Quartz:
            f = s.frame(); top = NSScreen.screens()[0].frame().size.height; want = (f.origin.x, top - f.origin.y - f.size.height, f.size.width, f.size.height)  # Quartz counts from the top of the first screen
            for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, 0) or []:
                b = w.get("kCGWindowBounds") or {}
                if w.get("kCGWindowOwnerPID") == app.processIdentifier() and w.get("kCGWindowLayer") == 0 and tuple(float(b.get(k, -1)) for k in ("X", "Y", "Width", "Height")) == want: full = True; break
        if (full, desk) != (self._full, self._desk): self._full, self._desk = full, desk; self.changed.emit()
    def look(self):
        if self.typing or not self.ns.isKeyWindow(): self.tried = 0
        elif not NSEvent.pressedMouseButtons():
            if not self.tried: self.tried = 1; self.giveBack()
            elif self.tried == 1 and not self._hover: self.tried = 2; self.ns.orderOut_(None); self.ns.orderFrontRegardless()  # that didn't do it; the sure way blinks, so only once the pointer has left
        m, f = NSEvent.mouseLocation(), self.ns.frame(); x, y, w, h = self.rect
        px, py = m.x - f.origin.x, f.origin.y + f.size.height - m.y
        over = x <= px <= x + w and y - 1 <= py <= y + h + 1
        near = x - 150 <= px <= x + w + 150 and y - 150 <= py <= y + h + 150  # look more often when it's about to matter
        if self.eye.interval() != (ms := 12 if near else 50): self.eye.setInterval(ms)
        if over != self._hover: self._hover = over; self.ns.setIgnoresMouseEvents_(not over); self.hoverChanged.emit()
        self.point((px, py) if over else None)
        # The app behind, such as a terminal, keeps its own pointer and may set it again, so keep asking for the arrow. Once in front, Qt looks after it.
        if over and not NSApplication.sharedApplication().isActive(): NSCursor.arrowCursor().set()
    def point(self, at):
        """Tells Qt where the pointer is, so buttons light up and go dark again. macOS only does that for the app in front."""
        if at == self.seen or NSEvent.pressedMouseButtons(): return  # clicks and drags do arrive by themselves
        self.seen = at; none = Qt.MouseButton.NoButton
        QCoreApplication.sendEvent(self.qt, QMouseEvent(QEvent.Type.MouseMove, QPointF(*at), QPointF(*at), none, none, Qt.KeyboardModifier.NoModifier) if at else QEvent(QEvent.Type.Leave))
    @Slot(int, int, int, int)
    def set(self, x, y, w, h): self.rect = (x, y, w, h)

def native(): return Widgets.APP.exists()

class Widgets(QObject):
    """macOS's own widgets (packaging/widgets, built by install.sh) ask here what to show, over this Mac's loopback. The port and a password, new each time, are in a file only this user can read."""
    APP = Path.home() / "Applications/cc-notch Widgets.app"; FILE = property(lambda s: core.STATE / "widgets.json")
    GAPS = {"mail": 300, "calendar": 300}  # macOS only draws them again so many times a day, so these don't use that up
    def __init__(self, desk):
        super().__init__(); self.desk, self.key, self.asked, self.sent, self.has, self.soon = desk, secrets.token_hex(24), {}, {}, {}, set()
        self.timer = QTimer(self, singleShot=True); self.timer.timeout.connect(self.send)
        self.server = QTcpServer(self); self.server.newConnection.connect(self.meet); self.server.listen(QHostAddress(QHostAddress.SpecialAddress.LocalHost), 0)
        core.write_private(self.FILE, {"port": self.server.serverPort(), "key": self.key}); desk.waiting = lambda kind: time.monotonic() - self.asked.get(kind, -1e9) < 90000; desk.told.connect(self.tell); desk.themed.connect(lambda: self.sent.clear())  # one that hasn't asked for a day isn't on any desktop
        self.reload()
    def meet(self):
        while s := self.server.nextPendingConnection():
            s.setReadBufferSize(20000); s.readyRead.connect(lambda s=s: self.hear(s)); s.disconnected.connect(s.deleteLater); QTimer.singleShot(5000, s, s.abort)
    def hear(self, s):
        if not s.canReadLine(): return s.abort() if s.bytesAvailable() > 16000 else None
        try: d = json.loads(bytes(s.readLine().data())); ok = isinstance(d, dict) and all(isinstance(v, str) for v in d.values()) and hmac.compare_digest(d.get("key", "").encode(), self.key.encode())
        except ValueError: ok = False
        if not ok: return s.abort()
        kind = d.get("read", "")
        if kind in KINDS: self.asked[kind] = time.monotonic(); s.write(self.answer(kind).encode())
        elif d.get("kind") in KINDS: self.desk.do(d["kind"], d.get("do", ""), d.get("arg", "")); s.write(b"{}")
        s.disconnectFromHost()
    def answer(self, kind): self.has[kind] = t = self.text(kind); return t
    def text(self, kind):
        """What a widget shows, without the lyrics and who's speaking: those change all the time, and each change would cost one of the day's redraws."""
        d = json.loads(self.desk.text(kind))
        for k in ("line", "v", "solid", "corner"): d.pop(k, None)  # macOS decides on the last two
        for p in d.get("people", []): p.pop("speaking", None)
        return json.dumps(d)
    def tell(self, kind):
        self.soon.add(kind)
        if not self.timer.isActive(): self.timer.start(1000)  # after a button on a widget macOS draws it again by itself, and then there's nothing left to say
    def send(self):
        """Passes on what's new, all at once, but not too often for the same one."""
        self.soon = {k for k in self.soon if self.text(k) != self.has.get(k)}; now = time.monotonic(); left = {k: self.sent.get(k, -1e9) + self.GAPS.get(k, 2) - now for k in self.soon}; go = {k for k, w in left.items() if w <= 0}
        if go: self.soon -= go; self.sent.update(dict.fromkeys(go, now)); self.reload(*sorted(go))
        if self.soon: self.timer.start(int(min(left[k] for k in self.soon) * 1000) + 50)
    def reload(self, *kinds): spawn("open", "-g", "-n", str(self.APP), "--args", *kinds)

def settle(win):
    """Puts a widget on the desktop: over the icons, under every window, on every space."""
    ns = objc.objc_object(c_void_p=ctypes.c_void_p(int(win.winId()))).window(); ns.setStyleMask_(ns.styleMask() | NSWindowStyleMaskNonactivatingPanel)
    ns.setLevel_(DESKTOP_ICONS + 1); ns.setHidesOnDeactivate_(False); ns.setHasShadow_(False)
    ns.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary | NSWindowCollectionBehaviorIgnoresCycle); ns.orderFrontRegardless()

# ---- PC: night light
class Shift:
    """Night Shift, through the private framework that System Settings uses. If that goes away, the button does nothing."""
    client = None
    @classmethod
    def get(cls):
        if cls.client is None:
            try: found = {}; objc.loadBundle("CoreBrightness", found, bundle_path="/System/Library/PrivateFrameworks/CoreBrightness.framework"); cls.client = objc.lookUpClass("CBBlueLightClient").alloc().init()
            except Exception: cls.client = False
        return cls.client
def night(on=None, before=None):
    c = Shift.get()
    if not c: return None
    if on is None: return bool(before)  # macOS gives its state in a struct that's awkward to read from here, so the notch remembers its own
    c.setEnabled_(bool(on)); return on

def build(work, conf): return {"Music": Music(work, conf["lyrics"]), "Messages": Messages(), "Mail": Mail(work, conf), "Tools": Tools(work), "Shape": Shape(conf), "Sound": Sound()}
