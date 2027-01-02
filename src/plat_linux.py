"""KDE Plasma 6 on Wayland. Talks to Plasma, media players and notifications over D-Bus."""
import glob, html, json, os, re, shutil, subprocess, sys, time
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
def politely(conf, show): unless_quiet(dbus.SessionBus(), show) if conf["respect_dnd"] else show()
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
            elif what == "CloseNotification" or what == "NotificationClosed" and a[1] != 1: self.gone_where(lambda i: i.get("nid") == a[0])  # the app takes it back once it's read, or it was dismissed; 1 means it only timed out
            elif m.get_type() == dbus.lowlevel.MESSAGE_TYPE_METHOD_RETURN and (m.get_destination(), m.get_reply_serial()) in self.asked: self.asked.pop((m.get_destination(), m.get_reply_serial()))["nid"] = a[0]  # the number it was given
        except Exception as e: print("notification skipped:", type(e).__name__, file=sys.stderr)
        return dbus.lowlevel.HANDLER_RESULT_HANDLED  # a monitor must never answer
    def take(self, app, rid, icon, title, body, actions, hints):
        entry, body = str(hints.get("desktop-entry", "")), str(body)
        site = next((n for h, n in (("web.whatsapp.com", "whatsapp"), ("web.telegram.org", "telegram")) if h in body), "")
        who = f"{app} {entry} {site}".lower(); kind = next((a for a in self.apps if a in who), None)
        if not kind: return
        text = html.unescape(re.sub(r"<[^>]*>", "", body)); text = re.sub(r"^\s*web\.(whatsapp\.com|telegram\.org)\s*", "", text).strip()
        self.add({"app": {"zapzap": "WhatsApp", "whatsapp": "WhatsApp"}.get(kind, kind.capitalize()), "title": str(title), "text": text[:600], "time": time.strftime("%H:%M"), "entry": entry, "act": "default" if "default" in [str(k) for k in actions[::2]] else "", "kind": ("zapzap", "whatsapp") if kind in ("zapzap", "whatsapp") else (kind,)})
        unless_quiet(self.bus, self.arrived.emit) if self.polite else self.arrived.emit(); return True
    def front(self, app):
        """An app's window has come to the front. Not every app takes its notifications back, so this counts as having read them."""
        self.gone_where(lambda m: any(k in app.lower() for k in m["kind"]))
    def launch(self, entry):
        if re.fullmatch(r"[\w.\-]+", entry) and shutil.which("kstart"): spawn("kstart", "--application", entry)
    @Slot("QVariantMap")
    def go(self, message):
        """Opens the chat: Plasma is asked to press the notification's own action, as a click on it would, and the app answers by showing that chat.
        Then the app is started, which brings it back from the tray, and KWin puts its window in front, because on Wayland it may not take the focus itself. Discord's notifications say nothing of where they came from,
        so its app is looked for by name. The message is then off the list."""
        m = self.mine(message) or message
        kinds = [str(k) for k in m.get("kind") or []]; entry = str(m.get("entry") or "")
        entry = entry if entry and desktop_file(entry) else next((e for k in kinds for e in APPS.get(k, ()) if desktop_file(e)), "")
        nid, act, names = m.get("nid"), str(m.get("act") or ""), kinds + [entry]
        up = lambda *_: (self.launch(entry), self.bring(names))
        if nid and act: self.press(int(nid), act, up)
        else: up()
        self.gone_where(lambda x: x is m)
    def press(self, nid, act, then):
        try: self.bus.get_object("org.freedesktop.Notifications", "/org/freedesktop/Notifications", introspect=False).get_dbus_method("InvokeAction", "org.kde.NotificationManager")(dbus.UInt32(nid), act, reply_handler=then, error_handler=then)
        except dbus.DBusException: then()
    def bring(self, names, tries=0):
        """Has KWin put the app's window in front, through a small script of its own (bring.js) that's there for a few seconds, in case the window is still opening."""
        names = sorted({n.lower() for n in names if re.fullmatch(r"[\w.\-]+", n)})
        if not names: return
        f, self.brought = core.STATE / "bring.js", getattr(self, "brought", 0) + 1; n = self.brought
        try: f.parent.mkdir(parents=True, exist_ok=True, mode=0o700); f.write_text((Path(__file__).parent / "bring.js").read_text().replace("@NAMES@", json.dumps(names)).replace("@UNTIL@", str(int(time.time() * 1000) + 8000)))
        except OSError: return
        def loaded(i):
            if i is not None and i >= 0: scripting(self.bus, "start"); QTimer.singleShot(8000, lambda: n == self.brought and scripting(self.bus, "unloadScript", BRING))
            elif tries < 3: QTimer.singleShot(300, lambda: n == self.brought and self.bring(names, tries + 1))  # the last one takes a moment to go
        scripting(self.bus, "unloadScript", BRING, then=lambda *_: scripting(self.bus, "loadScript", str(f), BRING, then=loaded))

BRING = "cc-notch-bring"
def scripting(bus, what, *a, then=lambda *a: None):
    """Asks KWin's scripting; then() gets the answer, or None."""
    try: bus.get_object("org.kde.KWin", "/Scripting", introspect=False).get_dbus_method(what, "org.kde.kwin.Scripting")(*a, reply_handler=then, error_handler=lambda e: then(None))
    except dbus.DBusException: then(None)

APPS = {"discord": ("discord", "com.discordapp.Discord", "vesktop", "dev.vencord.Vesktop", "discord-canary", "com.discordapp.DiscordCanary", "discord-ptb", "webcord", "io.github.spacingbat3.webcord")}
def desktop_file(entry):
    """Whether an app of that name is installed, as a .desktop file where Plasma looks: the system's, the user's and Flatpak's."""
    if not re.fullmatch(r"[\w.\-]+", entry): return False
    data = [os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    data += [str(Path.home() / ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    return any((Path(d) / "applications" / f"{entry}.desktop").is_file() for d in data if d)

class Mail(MailBase):
    def announce(self): politely(self.conf, self.arrived.emit)
    def launch(self, mid):
        def go(r):
            app = r.strip().removesuffix(".desktop") if isinstance(r, str) else ""
            if app and shutil.which("kstart"): spawn("kstart", "--application", app)
        self.work.run(lambda: out("xdg-mime", "query", "default", "x-scheme-handler/mailto"), go)

def sounds(dump):
    """The speakers, microphones and playing apps in what pw-dump says. An app with several streams is one entry, with all their ids."""
    nodes, clients, chosen, r = [], {}, {}, {"outputs": [], "inputs": [], "players": []}
    for o in dump:
        if o.get("type") == "PipeWire:Interface:Node": i = o.get("info") or {}; nodes.append((str(o["id"]), i.get("props") or {}, i.get("state"), ((i.get("params") or {}).get("Props") or [{}])[0]))
        elif o.get("type") == "PipeWire:Interface:Client": clients[o["id"]] = (o.get("info") or {}).get("props") or {}
        elif (o.get("props") or {}).get("metadata.name") == "default": chosen.update({m["key"]: (m["value"] if isinstance(m["value"], dict) else {}).get("name") for m in o.get("metadata") or [] if m.get("key")})
    for i, p, state, now in nodes:
        kind, name = p.get("media.class"), p.get("node.name")
        for k, key, d in (("Audio/Sink", "outputs", "sink"), ("Audio/Source", "inputs", "source")):
            if kind == k or kind == k + "/Virtual": r[key].append({"id": i, "name": str(p.get("node.description") or p.get("node.nick") or name), "on": name == chosen.get(f"default.audio.{d}")})
        if kind != "Stream/Output/Audio" or state != "running": continue
        app, program = str(p.get("application.name") or ""), str(p.get("application.process.binary") or clients.get(p.get("client.id"), {}).get("application.process.binary") or "").rsplit("/", 1)[-1]
        if program and (not app or app.startswith(("WEBRTC", "ALSA plug-in", "PipeWire ALSA")) or (app == "Chromium" and "chrom" not in program.lower())): app = program  # what the sound library is called, not the app
        app = app or str(p.get("node.description") or name); app = app[:1].upper() + app[1:]
        volume = round(max(now.get("channelVolumes") or [1.0]) ** (1 / 3), 2); had = next((a for a in r["players"] if a["name"] == app), None)
        if had: had["id"] += "," + i; had["muted"] = had["muted"] and bool(now.get("mute")); had["volume"] = max(had["volume"], volume)
        else: r["players"].append({"id": i, "name": app, "volume": volume, "muted": bool(now.get("mute"))})
    return r

class Tools(ToolsBase):
    BRIGHTNESS_NOTE = "Plasma isn't offering brightness control for this screen."
    LIGHT = "org.kde.Solid.PowerManagement.Actions.BrightnessControl"
    def __init__(self, work): super().__init__(work); self.bus, self.maxb = dbus.SessionBus(), 0
    def klip(self): return dbus.Interface(self.bus.get_object("org.kde.klipper", "/klipper", introspect=False), "org.kde.klipper.klipper")
    def readClips(self):
        def ok(v): self.fresh(v)
        try: self.klip().getClipboardHistoryMenu(reply_handler=ok, error_handler=lambda e: ok([]))
        except dbus.DBusException: ok([])
    def writeClip(self, text): self.gone.discard(text); self.klip().setClipboardContents(text, reply_handler=lambda *a: self.readClips(), error_handler=lambda e: None)
    FORGETS = True
    def emptyClip(self):
        try: self.klip().clearClipboardContents(reply_handler=lambda *a: None, error_handler=lambda e: None)
        except dbus.DBusException: pass
    def look(self):
        r = {}
        try: v = out("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"); r["vol"], r["mut"] = float(v.split()[1]), "MUTED" in v
        except Exception: pass
        try: r.update(sounds(json.loads(out("pw-dump"))))
        except Exception: pass  # no PipeWire tools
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
    def each(self, pid, *a): self.work.run(lambda: [out("wpctl", a[0], i, *a[1:]) for i in pid.split(",")], lambda r: self.pending or self.loadControls())
    def sendPlayer(self, pid, v): self.each(pid, "set-volume", f"{v:.2f}")
    def mutePlayer(self, pid, on): self.each(pid, "set-mute", "1" if on else "0")
    def useDevice(self, output, did): self.then("wpctl", "set-default", did)
    def flipWifi(self): self.then("nmcli", "radio", "wifi", "off" if self._wifi == "enabled" else "on")
    def openWifi(self): spawn("kcmshell6", "kcm_networkmanagement")

class Fullscreen(dbus.service.Object):
    """Which screens have a fullscreen window in front, and which app is. Wayland doesn't tell, so a small script inside KWin does."""
    KWIN, NAME = "org.kde.KWin", "cc-notch"
    def __init__(self):
        self.bus, self.shapes, self.tries, self.front = dbus.SessionBus(), [], 0, lambda app: None; super().__init__(self.bus, "/Fullscreen")
        self.bus.watch_name_owner(self.KWIN, lambda owner: self.load() if owner else self.told(None))  # now, and again if KWin restarts
    def ask(self, what, *a, then=lambda *a: None): scripting(self.bus, what, *a, then=then)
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
    def told(self, full):
        for s in self.shapes: s.told(full)
    @dbus.service.method("cc.notch.Fullscreen", in_signature="s", out_signature="")
    def app(self, name):
        self.front(str(name))  # first, so the messages hear of it whatever the notches do
        for s in self.shapes: s.saw(str(name))

class Shape(QObject):
    """Only the visible notch takes the mouse; the rest of the window lets clicks through."""
    changed = Signal()
    screens = Property("QVariantList", lambda s: [x.name() for x in QGuiApplication.screens()], notify=changed)
    def __init__(self, conf, only=None, watch=None):  # only: the one screen this one stays on, when there's a notch on every screen
        super().__init__(); self.conf, self.win, self.only, app = conf, None, only, QGuiApplication.instance(); self.full, self._desk, self.calling = None, True, lambda: False
        if watch: self.watch = watch; self.full, self._desk = watch.shapes[0].full, watch.shapes[0]._desk
        else: self.watch = Fullscreen(); app.aboutToQuit.connect(self.watch.unload)
        self.watch.shapes.append(self)
        for s in (app.screenAdded, app.screenRemoved): s.connect(lambda _: (self.changed.emit(), self.arrange()))
    def attach(self, win): self.win = win; win.screenChanged.connect(lambda _: self.changed.emit()); self.changed.emit()
    def told(self, full): self.full = full; self.changed.emit()
    # Above Plasma's panel means above everything, so it has to step down for fullscreen apps, and until KWin has said there are none
    clear = Property(bool, lambda s: s.full is not None and s.win is not None and s.win.screen().name() not in s.full, notify=changed)
    inFull = Property(bool, lambda s: s.full is not None and s.win is not None and s.win.screen().name() in s.full, notify=changed)  # a fullscreen app in front here
    desk = Property(bool, lambda s: s._desk, notify=changed)  # nothing but the desktop in front
    def where(self): return next((s for s in QGuiApplication.screens() if s.name() == self.only), None) if self.only else pick_screen(QGuiApplication.instance(), self.conf)
    def name(self): s = self.where(); return s.name() if s else ""
    def another(self, screen): return Shape(self.conf, screen, self.watch)  # for a notch on that screen too
    def leave(self): self in self.watch.shapes and self.watch.shapes.remove(self)
    def saw(self, app):
        if self._desk != (not app): self._desk = not app; self.changed.emit()
    def follow(self): pass  # Main.qml sees calls itself
    @Slot(bool)
    def type(self, on):  # Main.qml has asked for the keyboard by now
        if on and self.win: self.win.requestActivate()
    def arrange(self):
        """Moves to the chosen screen. Wayland fixes a panel's screen when it appears, so it has to appear again."""
        s = self.where()
        if self.win and s and self.win.screen() != s: self.win.hide(); put_on(self.win, s); self.win.show()
    @Slot(int, int, int, int)
    def set(self, x, y, w, h):
        if self.win: self.win.setMask(QRegion(QRect(x, y, w, h)))

class Widgets(dbus.service.Object):
    """What Plasma's widgets ask. Read answers once there's something other than what the widget has, so nothing is ever sent out to whoever listens."""
    NAME, PATIENCE = "com.circuitcamel.ccnotch", 15000  # less than the 25 seconds after which the asker gives up
    def __init__(self, desk):
        self.desk, self.asking = desk, {}; self.bus = dbus.SessionBus(); self.name = dbus.service.BusName(self.NAME, self.bus); super().__init__(self.name, "/Widgets")
        desk.waiting = lambda kind: bool(self.asking.get(kind)); desk.told.connect(self.tell)
    def said(self, kind):
        """What a widget is told, with which version of its drawing to load (see build() in plasmoids.py)."""
        if self.build is None:
            try: import plasmoids; self.build = plasmoids.build()
            except OSError: self.build = ""
        return self.desk.text(kind, build=self.build) if self.build else self.desk.text(kind)
    build = None
    @dbus.service.method(NAME + ".Widgets", in_signature="ss", out_signature="s", async_callbacks=("ok", "bad"))
    def Read(self, kind, seen, ok, bad):
        text = self.said(str(kind)); asking = self.asking.setdefault(str(kind), [])
        if json.loads(text).get("v") != str(seen) or len(asking) > 50: return ok(text)
        asking.append(ok); QTimer.singleShot(self.PATIENCE, lambda: ok in asking and (asking.remove(ok), ok(self.said(str(kind)))))
    def tell(self, kind):
        asking = self.asking.get(kind, []); all_ = asking[:]; asking.clear(); text = self.said(kind) if all_ else ""
        for ok in all_: ok(text)
    @dbus.service.method(NAME + ".Widgets", in_signature="sss", out_signature="")
    def Do(self, kind, what, arg): self.desk.do(str(kind), str(what), str(arg))

def explore():
    """Plasma's own list of widgets, to drag one from."""
    try: dbus.SessionBus().get_object("org.kde.plasmashell", "/PlasmaShell", introspect=False).toggleWidgetExplorer(dbus_interface="org.kde.PlasmaShell", **IGNORE)
    except dbus.DBusException: pass  # Plasma isn't running

# ---- PC: night light, the way Plasma's own switch does it. Each blocks, so pc.PC runs them on the worker
NIGHT = [("/org/kde/KWin/NightLight", "org.kde.KWin.NightLight"), ("/ColorCorrect", "org.kde.kwin.ColorCorrect")]  # Plasma 6, and 5
night_bus, night_cookie = None, None  # a connection of its own, which holds the pause for as long as the notch runs
def kwin(key, value=None):
    if value is None: return out("kreadconfig6", "--file", "kwinrc", "--group", "NightColor", "--key", key).strip()
    subprocess.run(["kwriteconfig6", "--file", "kwinrc", "--group", "NightColor", "--key", key, value], check=True, timeout=6)
def night_light():
    """KWin's Night Light on D-Bus, and what it says about itself."""
    global night_bus
    if night_bus is None: night_bus = dbus.SessionBus(private=True)
    for path, face in NIGHT:
        try:
            o = night_bus.get_object("org.kde.KWin", path, introspect=False); p = o.GetAll(face, dbus_interface="org.freedesktop.DBus.Properties", timeout=3)
            return dbus.Interface(o, face), {k: bool(p.get(k, False)) for k in ("available", "enabled", "running", "inhibited")}
        except dbus.DBusException: continue
    return None, None
def night(on=None, before=None):
    """On is whether the screen is warm now. Off pauses Night Light, as the switch in Plasma's tray does, and the pause ends with the notch.
    On resumes it, and only if Night Light isn't set up to be on now does it turn it on all the time in Plasma's settings, which off puts back (before)."""
    global night_cookie
    light, now = night_light()
    if light is None or not now["available"]: return None
    if on is None: return now["running"] and not now["inhibited"]
    if on:
        if night_cookie is not None: light.uninhibit(dbus.UInt32(night_cookie), timeout=3); night_cookie = None
        if not night_light()[1]["running"] and shutil.which("kwriteconfig6"):
            kwin("Active", "true"); kwin("Mode", "Constant"); reconfigure()
        return True
    if before and shutil.which("kwriteconfig6") and (before.get("Active"), before.get("Mode")) != (kwin("Active"), kwin("Mode")):
        kwin("Active", before.get("Active") or "false"); kwin("Mode", before.get("Mode") or "Automatic"); reconfigure()
    if night_light()[1]["running"] and night_cookie is None: night_cookie = int(light.inhibit(timeout=3))
    return False
def reconfigure(): subprocess.run(["dbus-send", "--session", "--type=method_call", "--dest=org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"], timeout=6); time.sleep(.3)
def night_before(): return {"Active": kwin("Active"), "Mode": kwin("Mode")} if shutil.which("kreadconfig6") else {}

def build(work, conf):
    messages, shape = Messages(conf["message_apps"]), Shape(conf); shape.watch.front = messages.front
    return {"Music": Music(work, conf["lyrics"]), "Messages": messages, "Mail": Mail(work, conf), "Tools": Tools(work), "Shape": shape, "Sound": Sound()}
