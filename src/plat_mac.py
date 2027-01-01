"""macOS 12 and later. Spotify and Music, clipboard, volume and Wi-Fi, and a window that wraps the camera housing."""
import ctypes, glob, os, re, shutil, socket, subprocess, tempfile, time, urllib.parse
from pathlib import Path
import objc
from AppKit import (NSApplication, NSApplicationActivationPolicyAccessory, NSCursor, NSEvent, NSMainMenuWindowLevel, NSPasteboard, NSPasteboardTypeString, NSRunningApplication, NSScreen,
                    NSWindowCollectionBehaviorCanJoinAllSpaces, NSWindowCollectionBehaviorFullScreenAuxiliary, NSWindowCollectionBehaviorIgnoresCycle,
                    NSWindowCollectionBehaviorStationary, NSWindowStyleMaskNonactivatingPanel)
from Foundation import NSDistributedNotificationCenter, NSMakeRect, NSNotificationSuspensionBehaviorDeliverImmediately, NSObject
from PySide6.QtCore import Property, QCoreApplication, QEvent, QObject, QPointF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QMouseEvent
from core import MessagesBase, MusicBase, ToolsBase, out, prop, spawn
from mail import MailBase
from sound import SoundBase

UI = "mac"

def prepare(): pass
def check(app): return None
def pick_screen(app, conf): return app.primaryScreen()  # Shape puts it on the right one
def chime(): spawn("afplay", "/System/Library/Sounds/Glass.aiff")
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
    def __init__(self, work, lyrics):
        super().__init__(work, lyrics); self.players, self.name, self.asked = {}, None, {}
        self.doubts, self.spot, self.seeking, self.goal = {}, {}, False, None  # bad answers in a row, the last position heard, and a seek under way
        self.ear = Ear.alloc().init(); self.ear.tell = self.heard
        for note, _, _ in self.APPS.values():
            NSDistributedNotificationCenter.defaultCenter().addObserver_selector_name_object_suspensionBehavior_(self.ear, "heard:", note, None, NSNotificationSuspensionBehaviorDeliverImmediately)
        for b in self.APPS: self.ask(b)
        t = QTimer(self, interval=10000); t.timeout.connect(self.recheck); t.start()
    def heard(self, note, info):
        b = next(b for b, v in self.APPS.items() if v[0] == note)
        ms = info.get("Duration") or info.get("Total Time") or 0
        state, title = str(info.get("Player State", "")), str(info.get("Name", ""))
        if title and state.lower() in self.STATES: self.know(b, state, title, str(info.get("Artist", "")), float(ms) / 1000)  # anything else needs a closer look
        self.ask(b)
    def know(self, b, state, title, artist, length, art=None):
        old = self.players.get(b, {}); same = old.get("title") == title
        self.players[b] = {"state": state.lower(), "title": title, "artist": artist, "length": length, "art": art if art is not None else old.get("art", "") if same else "",
                           "t": old.get("t", 0) if old.get("state") == state.lower() else time.monotonic()}
        self.pick()
    def pick(self):
        self.name = max(self.players, key=lambda b: (self.STATES[self.players[b]["state"]], self.players[b]["t"]), default=None)
        p = self.players.get(self.name)
        self.update(p["title"], p["artist"], p["art"], p["length"], p["state"] == "playing") if p else self.update()
    def ask(self, b):
        """Position and artwork come from the player itself. macOS asks the user for permission the first time."""
        if not running(b): self.drop(b); return
        unit, art = self.APPS[b][1:]
        text = f'tell application id "{b}"\nset s to player state as text\nreturn s & linefeed & (name of current track) & linefeed & (artist of current track) & linefeed & (duration of current track) & linefeed & (player position) & linefeed & ({art})\nend tell'
        turn = self.asked[b] = self.asked.get(b, 0) + 1
        def done(r):
            if turn != self.asked[b]: return  # something newer was heard or asked since, so this may be out of date
            if isinstance(r, Exception): self.doubt(b); return  # not allowed, nothing loaded, or the player was busy
            v = r.rstrip("\n").split("\n")
            if len(v) < 5 or not v[1]: self.doubt(b); return
            num = lambda x: float(x.replace(",", ".") or 0)
            state, pos = v[0].lower(), num(v[4])
            if state in self.STATES: self.doubts[b] = 0
            else:  # Spotify can say "stopped" in the middle of a song, for example after a seek. Believe the position: it moves or it doesn't.
                if not self.doubts.get(b): state = self.players.get(b, {}).get("state", "paused")
                else: state = "playing" if pos != self.spot.get(b) else "paused"
                self.doubt(b, False)
            self.spot[b] = pos; self.know(b, state, v[1], v[2], num(v[3]) / unit, v[5] if len(v) > 5 else "")
            if self.name == b and not self.seeking: self.moved(pos); self.tick()
        self.work.run(lambda: script(text), done)
    def recheck(self):
        for b in set(self.players) | set(self.spot): self.ask(b)  # also one that went quiet, in case that was a mistake
    def drop(self, b): self.spot.pop(b, None); self.forget(b)
    def forget(self, b): self.players.pop(b, None) and self.pick()
    def doubt(self, b, gone=True):
        """A bad answer: keep what's showing and ask again each second. Only after a few in a row is it really gone."""
        n = self.doubts[b] = self.doubts.get(b, 0) + 1
        if n < 5 and b in self.players: QTimer.singleShot(1000, lambda: self.ask(b))
        elif gone: self.forget(b)
    def send(self, action, seconds=0.0):
        b = self.name
        if not b or not running(b): return
        if action == "seek":  # one at a time, always finishing on the latest
            self.goal = (b, max(0.0, float(seconds))); self.asked[b] = self.asked.get(b, 0) + 1  # answers on their way are from before
            if not self.seeking: self.seekOn()
            return
        do = {"toggle": "playpause", "next": "next track", "previous": "previous track"}[action]
        self.work.run(lambda: script(f'tell application id "{b}" to {do}'), lambda r: self.ask(b))
    def seekOn(self):
        (b, s), self.goal, self.seeking = self.goal, None, True
        def done(r):
            if self.goal: self.seekOn()
            else: self.seeking = False; self.ask(b); QTimer.singleShot(1200, lambda: self.ask(b))  # it may take a moment to get there
        self.work.run(lambda: script(f'tell application id "{b}" to set player position to {s:.1f}'), done)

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

class Tools(ToolsBase):
    OPEN = "open"
    PRIVATE = {"org.nspasteboard.ConcealedType", "org.nspasteboard.TransientType", "org.nspasteboard.AutoGeneratedType"}  # password managers set these
    def __init__(self, work):
        super().__init__(work); self.board = NSPasteboard.generalPasteboard(); self.count = self.board.changeCount(); self.wdev = None; self.setting, self.want = False, None
        t = QTimer(self, interval=800); t.timeout.connect(self.watch); t.start()
    def watch(self):
        n = self.board.changeCount()
        if n == self.count: return
        self.count = n
        if self.PRIVATE & {str(t) for t in self.board.types() or []}: return
        text = self.board.stringForType_(NSPasteboardTypeString)
        if text and text.strip(): text = str(text)[:100000]; self._clips = ([text] + [c for c in self._clips if c != text])[:24]; self.clipsChanged.emit()
    def writeClip(self, text): self.board.clearContents(); self.board.setString_forType_(text, NSPasteboardTypeString); self.watch()
    def look(self):
        r = {}
        try:
            v = script("get volume settings"); m = re.search(r"output volume:(\d+)", v)
            if m: r["vol"], r["mut"] = int(m[1]) / 100, "output muted:true" in v
        except (OSError, subprocess.SubprocessError): pass
        try:
            if not self.wdev: self.wdev = re.search(r"Hardware Port: Wi-Fi\nDevice: (\w+)", out("networksetup", "-listallhardwareports"))[1]
            r["wifi"] = "enabled" if out("networksetup", "-getairportpower", self.wdev).strip().endswith("On") else "disabled"
            r["ssid"] = "Wi-Fi is on"  # the network's name needs Location permission, so it isn't shown
        except (OSError, TypeError, subprocess.SubprocessError): pass
        return r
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

class Shape(QObject):
    """Places the window, and makes it ignore the mouse except over the visible notch."""
    changed = Signal(); hoverChanged = Signal()
    def __init__(self, conf):
        super().__init__(); self.conf, self.ns, self.qt, self.rect, self._hover, self._w, self._h = conf, None, None, (0, 0, 0, 0), False, 0, 0; self.seen, self.typing = None, False
        self._screens = []
        self.measure()
    screens = prop("QVariantList", "_screens", changed)
    cutWidth = prop(int, "_w", changed); cutHeight = prop(int, "_h", changed); hovered = prop(bool, "_hover", hoverChanged)
    def screen(self):
        all_ = list(NSScreen.screens()); named = [s for s in all_ if str(s.localizedName()) == self.conf["screen"]]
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
    def giveBack(self): self.ns.orderOut_(None); self.ns.orderFrontRegardless()  # macOS hands the keyboard back only when the window leaves
    def arrange(self):
        if not self.ns: return
        self.ns.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary | NSWindowCollectionBehaviorIgnoresCycle
                                  | (NSWindowCollectionBehaviorFullScreenAuxiliary if self.conf["over_fullscreen"] else 0))
        self.place()
    def place(self):  # also catches a display being plugged in or moved
        self.measure(); s = self.screen()
        if s is None: return
        f = s.frame(); w, h = self.qt.width(), self.qt.height()
        x, y = f.origin.x + (f.size.width - w) * self.conf["position"] / 100, f.origin.y + (f.size.height - h if self.conf["edge"] == "top" else 0); now = self.ns.frame()
        if abs(now.origin.x - x) > .6 or abs(now.origin.y - y) > .6 or now.size.height != h or now.size.width != w: self.ns.setFrame_display_(NSMakeRect(x, y, w, h), True)
    def look(self):
        if not self.typing and not NSEvent.pressedMouseButtons() and self.ns.isKeyWindow(): self.giveBack()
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

def build(work, conf): return {"Music": Music(work, conf["lyrics"]), "Messages": Messages(), "Mail": Mail(work, conf), "Tools": Tools(work), "Shape": Shape(conf), "Sound": Sound()}
