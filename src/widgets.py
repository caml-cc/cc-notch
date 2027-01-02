"""The widgets on the desktop. What they show and what their buttons do is the same everywhere; on KDE they are Plasma's own, elsewhere the notch draws them in windows."""
import hashlib, json, time
from PySide6.QtCore import Property, QObject, QPoint, QTimer, Signal, Slot
from PySide6.QtGui import QCursor, QGuiApplication
from plasmoids import KINDS
import extras

GAP = 20
SIZES = {"small": (170, 170), "medium": (364, 170), "large": (364, 382)}  # macOS's own, used everywhere
FAMILY = {"cover": "small", "countdown": "small", "song": "large", "photos": "large", "todo": "large", "messages": "large", "mail": "large", "habits": "large"}  # the rest are medium; `family` in Card.qml says the same
SAME = {"cover": "music", "song": "music"}  # widgets that show the same as another, drawn differently
LIGHTS = {"music": "#5b5b66", "call": "#5754d4", "focus": "#b3472b", "todo": "#2c8a57", "messages": "#1f8f5a", "mail": "#2563cc", "calendar": "#a83a5b",  # `shade` in Notch.qml, and `lights` in Look.swift
          "clock": "#2f6690", "habits": "#b8325a", "photos": "#8a5a2b", "countdown": "#6b45b0", "water": "#1b7fb5", "moon": "#3b3f73"}  # and these only there
THEME = ("accent", "font", "glow_from", "glow_cover", "glow", "contrast", "solid", "corner_open")  # settings of the notch that the widgets follow
def size(kind): return SIZES[FAMILY.get(kind, "medium")]

class Desk(QObject):
    changed = Signal(); told = Signal(str); themed = Signal()  # told: this one has something new to show. themed: all of them look different
    def __init__(self, conf, parts, system):
        super().__init__(); self.conf, self.parts = conf, parts; self.native = bool(getattr(system, "native", lambda: False)()); self.settle_, self.more = None if self.native else getattr(system, "settle", None), getattr(system, "explore", None)
        self.said, self.zero, self.dirty, self.waiting = {}, 0.0, set(), lambda kind: False  # waiting: somebody outside is asking about this one
        self.timer = QTimer(self, singleShot=True, interval=40); self.timer.timeout.connect(self.flush)
        for kind, part, *signals in (("music", "Music", "changed", "lyricChanged"), ("cover", "Music", "changed", "lyricChanged"), ("song", "Music", "changed", "lyricChanged"), ("call", "Discord", "changed"), ("focus", "Focus", "changed"), ("todo", "Tasks", "changed"), ("messages", "Messages", "changed"), ("mail", "Mail", "changed"), ("calendar", "Calendar", "changed")):
            for s in signals: getattr(parts[part], s).connect(lambda k=kind: self.mark(k))
        if "Things" in parts: parts["Things"].changed.connect(self.mark)
        self.calm = QTimer(self, singleShot=True, interval=1500); self.calm.timeout.connect(self.restyle); conf.edited.connect(self.edited)
        app = QGuiApplication.instance()
        for s in (app.screenAdded, app.screenRemoved, app.primaryScreenChanged): s.connect(lambda _: QTimer.singleShot(500, self.changed.emit))
    gallery = Property(bool, lambda s: s.native, constant=True)  # in macOS's own list
    drawn = Property(bool, lambda s: bool(s.settle_), constant=True)  # by the notch itself, not by Plasma
    kinds = Property("QVariantList", lambda s: [{"key": k, "name": n, "icon": i} for k, (n, _, i) in KINDS.items() if k != "messages" or s.parts["Messages"].available], constant=True)
    shown = Property("QVariantList", lambda s: [k for k in KINDS if k in s.conf["widgets"]] if s.settle_ else [], notify=changed)

    def edited(self, key):
        if key == "widgets": self.changed.emit()
        if key in THEME and self.native: self.calm.start()  # macOS draws them only so many times a day, so not at every step of a slider
        elif key in (*THEME, "hidden_tabs", "focus_minutes", "focus_choices"): self.restyle()
        elif key in ("weather", "weather_units", "clock_hours"): self.mark("clock"); key == "clock_hours" or "Things" in self.parts and self.parts["Things"].ask()
        elif key == "water_goal": self.mark("water")
    def restyle(self):
        self.themed.emit()
        for k in KINDS: self.mark(k)
    def theme(self, kind):
        """The notch's own look, as set up there. An empty light or accent is the system's accent, which only the widget knows."""
        kind = SAME.get(kind, kind); c, tint = self.conf, self.parts["Music"].tint if kind == "music" and self.conf["glow_cover"] else ""
        light = tint or (c["accent"] if c["glow_from"] == "accent" else "#555560" if kind == "call" and not self.parts["Discord"].inCall else LIGHTS[kind])
        return {"accent": c["accent"], "font": c["font"], "light": light, "glow": c["glow"], "contrast": c["contrast"], "solid": c["solid"], "corner": c["corner_open"]}
    def mark(self, kind):
        if kind in self.shown or self.waiting(kind): self.dirty.add(kind); self.timer.isActive() or self.timer.start()
    def flush(self):
        kinds, self.dirty = self.dirty, set()
        for k in kinds:
            if (t := self.text(k)) != self.said.get(k): self.said[k] = t; self.told.emit(k)

    def look(self, kind):
        """Everything this widget shows. Nothing in it changes by itself, such as the seconds: the widget counts those."""
        p = self.parts; d = self.theme(kind); kind = SAME.get(kind, kind)
        if kind == "music":
            m = p["Music"]; zero = time.time() - m.now()
            if abs(zero - self.zero) > .7: self.zero = zero
            d |= {"title": m.title, "artist": m.artist, "art": m.art, "playing": m.playing, "length": round(m.length), "line": m.line, "sung": bool(m.line or m.after), **({"zero": round(self.zero * 1000)} if m.playing else {"at": round(m.now())})}
        elif kind == "call":
            c = p["Discord"]; d |= {"status": c.status, "inCall": c.inCall, "channel": c.channel, "mute": c.mute, "deaf": c.deaf, "people": c.people}
        elif kind == "focus":
            f = p["Focus"]; d |= {"running": f.running, "started": f.started, "length": f.length, "choices": [int(n) for n in self.conf["focus_choices"].split()], **({"until": round(f.ends * 1000)} if f.running else {"left": f.left})}
        elif kind == "todo": d |= {"items": p["Tasks"].items, "done": p["Tasks"].done}
        elif kind == "messages": d |= {"items": [{k: m.get(k, "") for k in ("app", "title", "text", "time", "entry", "new", "id")} for m in p["Messages"].items[:20]]}
        elif kind == "mail":
            m = p["Mail"]; d |= {"off": "mail" in self.conf["hidden_tabs"], "status": m.status, "unread": m.unread, "items": [{k: i.get(k, "") for k in ("app", "title", "text", "time", "account", "id")} for i in m.items[:20]]}
        elif kind == "calendar": d |= {"off": "calendar" in self.conf["hidden_tabs"], "status": p["Calendar"].status, "items": p["Calendar"].items[:40], "dots": p["Calendar"].days(), "today": time.strftime("%Y-%m-%d")}
        elif kind in extras.KINDS and "Things" in p: d |= p["Things"].look(kind)
        return d
    @Slot(str, result=str)
    def text(self, kind, **extra):
        """The same as JSON, with a `v` that's different whenever anything else is."""
        if kind not in KINDS: return "{}"
        d = {**self.look(kind), **extra}; d["v"] = hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]; return json.dumps(d)

    @Slot(str, str, str)
    def do(self, kind, what, arg=""):
        """A button on a widget. On KDE this comes from outside the notch, so only what's listed here can be done."""
        p = self.parts; number = float(arg) if arg.replace(".", "", 1).isdecimal() else None; kind = SAME.get(kind, kind)
        if kind == "music":
            if what in ("toggle", "next", "previous"): getattr(p["Music"], what)()
            elif what == "seek" and number is not None: p["Music"].seek(min(number, p["Music"].length))
        elif kind == "call":
            if what == "mute": p["Discord"].toggleMute()
            elif what == "deafen": p["Discord"].toggleDeaf()
            elif what == "leave": p["Discord"].leave()
        elif kind == "focus":
            if what in ("toggle", "reset"): getattr(p["Focus"], what)()
            elif what == "pick" and number is not None and not p["Focus"].started: p["Focus"].pick(int(min(600, max(1, number))))
        elif kind == "todo":
            if what in ("add", "toggle", "remove"): getattr(p["Tasks"], what)(arg)
            elif what == "clear": p["Tasks"].clearDone()
        elif kind == "messages":
            if what == "open" and (m := p["Messages"].mine({"id": arg})): p["Messages"].go(m)
            elif what == "clear": p["Messages"].clear()
        elif kind == "calendar":
            if what == "check": p["Calendar"].checkNow()
        elif kind in extras.KINDS and "Things" in p: p["Things"].do(kind, what, arg)
        elif kind == "mail":
            if what == "check": p["Mail"].checkNow()
            elif what == "open":
                for m in p["Mail"].items:
                    if m["id"] == arg: p["Mail"].open(m["account"], arg); break

    # The rest is for where the notch draws them itself
    @Slot(str)
    def toggle(self, kind):
        now = dict(self.conf["widgets"])
        if kind in now: del now[kind]
        elif kind in KINDS: now[kind] = []  # no place of its own until it's dragged somewhere
        self.conf.set("widgets", now)
    @Slot(str, int, int)
    def place(self, kind, x, y):
        if kind in self.conf["widgets"]: self.conf.set("widgets", {**self.conf["widgets"], kind: [x, y]})
    @Slot(str, result="QVariantMap")
    def spot(self, kind):
        """Where it goes: where it was left if that's still on a screen, or else in a column on the right."""
        at = self.conf["widgets"].get(kind) or []; (w, h), col = size(kind), SIZES["large"][0]; areas = [s.availableGeometry() for s in QGuiApplication.screens()]
        if at and any(a.left() - w / 2 <= at[0] <= a.right() - w / 2 and a.top() <= at[1] <= a.bottom() - 40 for a in areas): return {"x": at[0], "y": at[1], "w": w, "h": h}
        main = QGuiApplication.primaryScreen(); a = main.availableGeometry() if main else None; right, y = (a.right() - GAP, a.top() + GAP + 30) if a else (col, 0)
        for k in self.shown:  # in columns as wide as the widest, each one against the right of its column
            if self.conf["widgets"].get(k) and k != kind: continue
            if a and y + size(k)[1] > a.bottom() and y > a.top() + GAP + 30: right, y = right - col - GAP, a.top() + GAP + 30
            if k == kind: break
            y += size(k)[1] + GAP
        x = right - w
        return {"x": x, "y": y, "w": w, "h": h}
    @Slot(result=QPoint)
    def pointer(self): return QCursor.pos()
    @Slot(QObject)
    def settle(self, window): self.settle_ and self.settle_(window)
    @Slot()
    def add(self): self.more and self.more()
