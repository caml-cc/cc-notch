"""KDE Plasma 6 on Wayland. Talks to Plasma, media players and notifications over D-Bus."""
import glob, html, os, re, shutil, subprocess, sys, time
import dbus, dbus.lowlevel, dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from pathlib import Path
from PySide6.QtCore import Property, QObject, QRect, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication, QRegion
import core
from core import MessagesBase, MusicBase, ToolsBase, out, put_on, spawn
from mail import MailBase
from sound import RATE, SoundBase

UI = "linux"
RUN = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
IGNORE = dict(reply_handler=lambda *a: None, error_handler=lambda e: None)
PROPS = "org.freedesktop.DBus.Properties"

def prepare(): DBusGMainLoop(set_as_default=True)
def check(app): return None if app.platformName() in ("wayland", "offscreen") else "cc-notch needs a Plasma Wayland session."
def pick_screen(app, conf): return next((s for s in app.screens() if s.name() == conf["screen"]), app.primaryScreen())
def chime(name=""):
    name = name or "complete"
    for player, *rest in (("canberra-gtk-play", "-i", name), ("pw-play", f"/usr/share/sounds/freedesktop/stereo/{name}.oga"), ("paplay", f"/usr/share/sounds/freedesktop/stereo/{name}.oga")):
        if shutil.which(player): return spawn(player, *rest)
def unless_quiet(bus, show):
    """Calls show() unless Do Not Disturb is on."""
    try: bus.get_object("org.freedesktop.Notifications", "/org/freedesktop/Notifications", introspect=False).Get("org.freedesktop.Notifications", "Inhibited",
        dbus_interface=PROPS, reply_handler=lambda quiet: quiet or show(), error_handler=lambda e: show())
    except dbus.DBusException: show()  # nothing is handling notifications
def discord_paths():
    found = []
    for base in ("app/com.discordapp.Discord", ".flatpak/com.discordapp.Discord/xdg-run", ""): found += sorted(glob.glob(os.path.join(RUN, base, "discord-ipc-[0-9]")))
    return found

class Music(MusicBase):
    PRE, P = "org.mpris.MediaPlayer2.", "org.mpris.MediaPlayer2.Player"
    def __init__(self, work, lyrics):
        super().__init__(work, lyrics); self.bus = bus = dbus.SessionBus(); self.players, self.name = {}, None
        bus.add_signal_receiver(self.props, "PropertiesChanged", PROPS, path="/org/mpris/MediaPlayer2", sender_keyword="sender")
        bus.add_signal_receiver(self.seeked, "Seeked", self.P, sender_keyword="sender")
        bus.add_signal_receiver(self.owner, "NameOwnerChanged", "org.freedesktop.DBus", arg0namespace="org.mpris.MediaPlayer2")
        for n in bus.list_names():
            if str(n).startswith(self.PRE): self.add(str(n))
    def add(self, n):
        if n.endswith(".playerctld"): return  # only mirrors the others
        def ok(p): self.players[n] = {"id": self.bus.get_name_owner(n), "p": dict(p), "t": time.monotonic()}; self.pick()
        self.bus.get_object(n, "/org/mpris/MediaPlayer2", introspect=False).GetAll(self.P, dbus_interface=PROPS, reply_handler=ok, error_handler=lambda e: None)
    def owner(self, name, old, new):
        self.players.pop(str(name), None)
        if new: self.add(str(name))
        self.pick()
    def props(self, iface, ch, inv, sender=None):
        if iface != self.P: return
        for d in self.players.values():
            if d["id"] == sender:
                d["p"].update(ch)
                if "PlaybackStatus" in ch: d["t"] = time.monotonic()
        self.pick()
    def seeked(self, pos, sender=None):
        if self.name and self.players.get(self.name, {}).get("id") == sender: self.moved(pos / 1e6)
    def pick(self):
        rank = {"Playing": 2, "Paused": 1}
        self.name = max(self.players, key=lambda n: (rank.get(str(self.players[n]["p"].get("PlaybackStatus")), 0), self.players[n]["t"]), default=None)
        p = self.players[self.name]["p"] if self.name else {}; m = p.get("Metadata") or {}
        if p.get("PlaybackStatus") == "Stopped": m = {}
        self.update(str(m.get("xesam:title", "")), ", ".join(map(str, m.get("xesam:artist") or [])), str(m.get("mpris:artUrl", "")), float(m.get("mpris:length", 0)) / 1e6, p.get("PlaybackStatus") == "Playing")
        if self.name: self.obj().Get(self.P, "Position", dbus_interface=PROPS, reply_handler=lambda v: self.moved(float(v) / 1e6), error_handler=lambda e: None)
    def obj(self): return self.bus.get_object(self.name, "/org/mpris/MediaPlayer2", introspect=False)
    def send(self, action, seconds=0.0):
        if not self.name: return
        if action != "seek": self.obj().get_dbus_method({"toggle": "PlayPause", "next": "Next", "previous": "Previous"}[action], self.P)(**IGNORE); return
        tid = (self.players[self.name]["p"].get("Metadata") or {}).get("mpris:trackid")
        if tid: self.obj().SetPosition(dbus.ObjectPath(str(tid)), dbus.Int64(int(seconds * 1e6)), dbus_interface=self.P, **IGNORE)

class Recorder:
    def __init__(self, *a): self.p = subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    def read(self, n): return self.p.stdout.read(n)
    def close(self): self.p.terminate(); self.p.wait()

class Sound(SoundBase):
    """What goes to the speakers, whichever they are: PipeWire moves the stream along when the default changes."""
    def can(self): return bool(shutil.which("pw-record") or shutil.which("parec"))
    def source(self):
        if shutil.which("pw-record"):  # don't add stream.monitor=true: PipeWire then sends only the peaks
            return Recorder("pw-record", "--raw", "--rate", str(RATE), "--channels", "1", "--format", "s16", "--latency", "32ms", "-P", "{ stream.capture.sink=true node.name=cc-notch-bars }", "-")
        if shutil.which("parec"): return Recorder("parec", "--raw", f"--rate={RATE}", "--channels=1", "--format=s16le", "--latency-msec=32", "-d", "@DEFAULT_MONITOR@")

class Messages(MessagesBase):
    """Listens to desktop notifications as they are sent. Nothing is stored on disk."""
    AVAILABLE, polite = True, True
    def __init__(self, apps):
        super().__init__(); self.bus, self.asked = dbus.SessionBus(), {}; self.listenFor(apps)
        self.mon = dbus.SessionBus(private=True); self.mon.add_message_filter(self.seen)
        self.mon.call_blocking("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.Monitoring", "BecomeMonitor", "asu",
                               ([f"type='{t}',interface='org.freedesktop.Notifications',member='{m}'" for t, m in (("method_call", "Notify"), ("method_call", "CloseNotification"), ("signal", "NotificationClosed"))]
                                + ["type='method_return',sender='org.freedesktop.Notifications'"], 0))
    def listenFor(self, apps): self.apps = [a.lower() for a in apps]
    def seen(self, conn, m):
        try:
            what, a = m.get_member(), m.get_args_list()
            if what == "Notify": self.take(*a[:7]) and self.asked.update({(m.get_sender(), m.get_serial()): self._items[0]}); self.asked = dict(list(self.asked.items())[-50:])
            elif what == "CloseNotification" or what == "NotificationClosed" and a[1] != 1: self.seen_where(lambda i: i.get("nid") == a[0])  # the app takes it back once it's read; 1 means it only timed out
            elif m.get_type() == dbus.lowlevel.MESSAGE_TYPE_METHOD_RETURN and (m.get_destination(), m.get_reply_serial()) in self.asked: self.asked.pop((m.get_destination(), m.get_reply_serial()))["nid"] = a[0]  # the number it was given
        except Exception as e: print("notification skipped:", type(e).__name__, file=sys.stderr)
        return dbus.lowlevel.HANDLER_RESULT_HANDLED  # a monitor must never answer
    def take(self, app, rid, icon, title, body, actions, hints):
        entry, body = str(hints.get("desktop-entry", "")), str(body)
        site = next((n for h, n in (("web.whatsapp.com", "whatsapp"), ("web.telegram.org", "telegram")) if h in body), "")
        who = f"{app} {entry} {site}".lower(); kind = next((a for a in self.apps if a in who), None)
        if not kind: return
        text = html.unescape(re.sub(r"<[^>]*>", "", body)); text = re.sub(r"^\s*web\.(whatsapp\.com|telegram\.org)\s*", "", text).strip()
        self.add({"app": {"zapzap": "WhatsApp", "whatsapp": "WhatsApp"}.get(kind, kind.capitalize()), "title": str(title), "text": text[:600], "time": time.strftime("%H:%M"), "entry": entry, "kind": ("zapzap", "whatsapp") if kind in ("zapzap", "whatsapp") else (kind,)})
        unless_quiet(self.bus, self.arrived.emit) if self.polite else self.arrived.emit(); return True
    def front(self, app):
        """An app's window has come to the front. Not every app takes its notifications back, so this counts as having read them."""
        self.seen_where(lambda m: any(k in app.lower() for k in m["kind"]))
    def launch(self, entry):
        if re.fullmatch(r"[\w.\-]+", entry) and shutil.which("kstart"): spawn("kstart", "--application", entry)

class Mail(MailBase):
    def announce(self): unless_quiet(dbus.SessionBus(), self.arrived.emit) if self.conf["respect_dnd"] else self.arrived.emit()
    def launch(self, mid):
        def go(r):
            app = r.strip().removesuffix(".desktop") if isinstance(r, str) else ""
            if app and shutil.which("kstart"): spawn("kstart", "--application", app)
        self.work.run(lambda: out("xdg-mime", "query", "default", "x-scheme-handler/mailto"), go)

class Tools(ToolsBase):
    BRIGHTNESS_NOTE = "Plasma isn't offering brightness control for this screen."
    LIGHT = "org.kde.Solid.PowerManagement.Actions.BrightnessControl"
    def __init__(self, work): super().__init__(work); self.bus, self.maxb = dbus.SessionBus(), 0
    def klip(self): return dbus.Interface(self.bus.get_object("org.kde.klipper", "/klipper", introspect=False), "org.kde.klipper.klipper")
    def readClips(self):
        def ok(v): self._clips = [str(x) for x in v][:self.clip_keep]; self.clipsChanged.emit()
        try: self.klip().getClipboardHistoryMenu(reply_handler=ok, error_handler=lambda e: ok([]))
        except dbus.DBusException: ok([])
    def writeClip(self, text): self.klip().setClipboardContents(text, reply_handler=lambda *a: self.readClips(), error_handler=lambda e: None)
    def look(self):
        r = {}
        try: v = out("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"); r["vol"], r["mut"] = float(v.split()[1]), "MUTED" in v
        except Exception: pass
        try:
            r["wifi"] = out("nmcli", "-t", "-f", "WIFI", "general").strip()
            r["ssid"] = next((l[4:].replace("\\:", ":") for l in out("nmcli", "-t", "-f", "ACTIVE,SSID", "device", "wifi", "list", "--rescan", "no").splitlines() if l.startswith("yes:")), "")
        except Exception: pass
        return r
    def light(self): return self.bus.get_object("org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/Actions/BrightnessControl", introspect=False)
    def readBrightness(self):
        def none(e=None): self._bright = -1.0; self.changed.emit()
        def cur(v):
            if self.maxb and not self.pending: self._bright = v / self.maxb; self.changed.emit()
        def top(v): self.maxb = int(v); self.light().brightness(dbus_interface=self.LIGHT, reply_handler=cur, error_handler=none) if v > 0 else none()
        try: self.light().brightnessMax(dbus_interface=self.LIGHT, reply_handler=top, error_handler=none)
        except dbus.DBusException: none()
    def sendVolume(self, v): spawn("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v:.2f}")
    def sendBrightness(self, v):
        if self.maxb: self.light().setBrightnessSilent(dbus.Int32(round(v * self.maxb)), dbus_interface=self.LIGHT, **IGNORE)
    def flipMute(self): self.then("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle")
    def flipWifi(self): self.then("nmcli", "radio", "wifi", "off" if self._wifi == "enabled" else "on")
    def openWifi(self): spawn("kcmshell6", "kcm_networkmanagement")

class Fullscreen(dbus.service.Object):
    """Which screens have a fullscreen window in front, and which app is. Wayland doesn't tell, so a small script inside KWin does."""
    KWIN, NAME = "org.kde.KWin", "cc-notch"
    def __init__(self, told):
        self.bus, self.told, self.tries, self.front = dbus.SessionBus(), told, 0, lambda app: None; super().__init__(self.bus, "/Fullscreen")
        self.bus.watch_name_owner(self.KWIN, lambda owner: self.load() if owner else told(None))  # now, and again if KWin restarts
    def ask(self, what, *a, then=lambda *a: None): self.bus.get_object(self.KWIN, "/Scripting", introspect=False).get_dbus_method(what, "org.kde.kwin.Scripting")(*a, reply_handler=then, error_handler=lambda e: then(None))
    def load(self):
        f = core.STATE / "fullscreen.js"
        try: f.parent.mkdir(parents=True, exist_ok=True, mode=0o700); f.write_text((Path(__file__).parent / "fullscreen.js").read_text().replace("@BUS@", self.bus.get_unique_name()))
        except OSError: return
        self.ask("unloadScript", self.NAME, then=lambda *_: self.ask("loadScript", str(f), self.NAME, then=self.loaded))  # one from last time may still be there
    def loaded(self, n=None):
        if n is not None and n >= 0: self.tries = 0; self.ask("start")
        elif self.tries < 5: self.tries += 1; QTimer.singleShot(500, self.load)  # the old one takes a moment to go
    def unload(self):
        try: self.bus.call_blocking(self.KWIN, "/Scripting", "org.kde.kwin.Scripting", "unloadScript", "s", (self.NAME,), timeout=1)
        except dbus.DBusException: pass
    @dbus.service.method("cc.notch.Fullscreen", in_signature="s", out_signature="")
    def set(self, screens): self.told(str(screens).split("\n"))
    @dbus.service.method("cc.notch.Fullscreen", in_signature="s", out_signature="")
    def app(self, name): self.front(str(name))

class Shape(QObject):
    """Only the visible notch takes the mouse; the rest of the window lets clicks through."""
    changed = Signal()
    screens = Property("QVariantList", lambda s: [x.name() for x in QGuiApplication.screens()], notify=changed)
    def __init__(self, conf):
        super().__init__(); self.conf, self.win, app = conf, None, QGuiApplication.instance(); self.full = None
        self.watch = Fullscreen(self.told); app.aboutToQuit.connect(self.watch.unload)
        for s in (app.screenAdded, app.screenRemoved): s.connect(lambda _: (self.changed.emit(), self.arrange()))
    def attach(self, win): self.win = win; win.screenChanged.connect(lambda _: self.changed.emit()); self.changed.emit()
    def told(self, full): self.full = full; self.changed.emit()
    # Above Plasma's panel means above everything, so it has to step down for fullscreen apps, and until KWin has said there are none
    clear = Property(bool, lambda s: s.full is not None and s.win is not None and s.win.screen().name() not in s.full, notify=changed)
    @Slot(bool)
    def type(self, on):  # Main.qml has asked for the keyboard by now
        if on and self.win: self.win.requestActivate()
    def arrange(self):
        """Moves to the chosen screen. Wayland fixes a panel's screen when it appears, so it has to appear again."""
        s = pick_screen(QGuiApplication.instance(), self.conf)
        if self.win and s and self.win.screen() != s: self.win.hide(); put_on(self.win, s); self.win.show()
    @Slot(int, int, int, int)
    def set(self, x, y, w, h):
        if self.win: self.win.setMask(QRegion(QRect(x, y, w, h)))

def build(work, conf):
    messages, shape = Messages(conf["message_apps"]), Shape(conf); shape.watch.front = messages.front
    return {"Music": Music(work, conf["lyrics"]), "Messages": messages, "Mail": Mail(work, conf), "Tools": Tools(work), "Shape": shape, "Sound": Sound()}
