"""Windows 11. Plain Windows calls go through ctypes; media, notifications and Wi-Fi are newer and only reachable through winrt, which speaks in coroutines."""
import array, asyncio, base64, ctypes, os, re, subprocess, sys, threading, time, uuid
from ctypes import POINTER, byref, c_float, c_int, c_long, c_ubyte, c_uint, c_uint32, c_uint64, c_ulong, c_void_p, c_wchar_p, wintypes
from datetime import datetime, timezone
from PySide6.QtCore import Property, QObject, QRect, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QCursor, QGuiApplication
import core
from shiboken6 import isValid
from core import MessagesBase, MusicBase, ToolsBase, launch, out, prop, spawn
from mail import MailBase
from sound import RATE, SoundBase

UI = "windows"
user32, kernel32, ole32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.WinDLL("ole32")
def says(dll, name, result, *takes): f = getattr(dll, name); f.restype, f.argtypes = result, takes; return f
HWND = wintypes.HWND
getStyle = says(user32, "GetWindowLongPtrW", ctypes.c_ssize_t, HWND, c_int); setStyle = says(user32, "SetWindowLongPtrW", ctypes.c_ssize_t, HWND, c_int, ctypes.c_ssize_t)
setAlpha = says(user32, "SetLayeredWindowAttributes", wintypes.BOOL, HWND, wintypes.COLORREF, c_ubyte, wintypes.DWORD); setPos = says(user32, "SetWindowPos", wintypes.BOOL, HWND, HWND, c_int, c_int, c_int, c_int, c_uint)
nextWindow = says(user32, "GetWindow", HWND, HWND, c_uint); isVisible = says(user32, "IsWindowVisible", wintypes.BOOL, HWND); inFront = says(user32, "GetForegroundWindow", HWND); toFront = says(user32, "SetForegroundWindow", wintypes.BOOL, HWND); className = says(user32, "GetClassNameW", c_int, HWND, c_wchar_p, c_int)
windowRect = says(user32, "GetWindowRect", wintypes.BOOL, HWND, POINTER(wintypes.RECT)); monitorOf = says(user32, "MonitorFromWindow", c_void_p, HWND, wintypes.DWORD); monitorInfo = says(user32, "GetMonitorInfoW", wintypes.BOOL, c_void_p, c_void_p)
ownerOf = says(user32, "GetWindowThreadProcessId", wintypes.DWORD, HWND, POINTER(wintypes.DWORD)); openProcess = says(kernel32, "OpenProcess", wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
imageName = says(kernel32, "QueryFullProcessImageNameW", wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD, c_wchar_p, POINTER(wintypes.DWORD)); closeHandle = says(kernel32, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
createMutex = says(kernel32, "CreateMutexW", wintypes.HANDLE, c_void_p, wintypes.BOOL, c_wchar_p); lastError = says(kernel32, "GetLastError", wintypes.DWORD)
formatId = says(user32, "RegisterClipboardFormatW", c_uint, c_wchar_p); hasFormat = says(user32, "IsClipboardFormatAvailable", wintypes.BOOL, c_uint)

def prepare():
    if sys.stderr is None:  # started without a console, so there's nowhere to complain to
        log = core.STATE / "cc-notch.log"; log.parent.mkdir(parents=True, exist_ok=True); sys.stdout = sys.stderr = open(log, "w", encoding="utf-8", buffering=1)
def check(app):
    if app.platformName() not in ("windows", "offscreen"): return "cc-notch needs the Windows desktop."
    check.one = createMutex(None, False, "cc-notch")  # held until this ends
    return "cc-notch is already running." if lastError() == 183 else None
def pick_screen(app, conf): return next((s for s in app.screens() if s.name() == conf["screen"]), app.primaryScreen())
def chime(name=""):
    import winsound
    try: winsound.PlaySound(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Media", (name or "chimes") + ".wav"), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except RuntimeError: pass
def discord_paths():
    try: return sorted(n for n in os.listdir("\\\\.\\pipe\\") if re.fullmatch(r"discord-ipc-\d", n))
    except OSError: return []

class Runtime(QObject):
    """One thread for everything that goes through winrt. What a coroutine returns, or the error it ended with, comes back on the interface thread."""
    done = Signal(object, object)
    def __init__(self):
        super().__init__(); self.done.connect(lambda cb, r: cb(r)); self.loop = asyncio.new_event_loop(); threading.Thread(target=self.go, daemon=True).start()
    def go(self):
        try: from winrt.runtime import ApartmentType, init_apartment; init_apartment(ApartmentType.MULTI_THREADED)
        except (ImportError, OSError): pass  # each part finds out for itself
        self.loop.run_forever()
    def ask(self, coro, cb=lambda r: None):
        async def go():
            try: r = await asyncio.wait_for(coro, 8)
            except Exception as e: r = e
            self.done.emit(cb, r)
        asyncio.run_coroutine_threadsafe(go(), self.loop)
    def wait(self, coro): return asyncio.run_coroutine_threadsafe(asyncio.wait_for(coro, 5), self.loop).result(6)  # only from a worker thread

class Music(MusicBase):
    """Whatever shows up in Windows' own media controls: Spotify, browsers, Media Player and so on."""
    PLAYING = 4
    def __init__(self, rt, work, lyrics):
        super().__init__(work, lyrics); self.rt, self.manager, self.session, self.busy, self.last, self.cover, self.since = rt, None, None, False, None, ("", ""), 0.0
        self.eye = QTimer(self, interval=1000); self.eye.timeout.connect(self.look); self.eye.start(); QTimer.singleShot(0, self.look)
        self.soon = QTimer(self, singleShot=True, interval=150); self.soon.timeout.connect(self.look)
    def look(self):
        if not self.busy: self.busy = True; self.rt.ask(self.read(), self.got)
    async def read(self):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
        if not self.manager: self.manager = await Manager.request_async()
        all_ = list(self.manager.get_sessions()); now = self.manager.get_current_session()
        playing = [s for s in all_ if self.state(s) == self.PLAYING]; mine = self.session and self.session.source_app_user_model_id
        s = next((x for x in playing if x.source_app_user_model_id == mine), None) or (now if now and self.state(now) == self.PLAYING else None) or next(iter(playing), None) or now  # stays with one while it plays
        self.session = s
        if not s: return None
        p, t = await s.try_get_media_properties_async(), s.get_timeline_properties(); title = p.title or ""
        r = {"title": title, "artist": p.artist or p.album_artist or "", "playing": self.state(s) == self.PLAYING, "length": (t.end_time - t.start_time).total_seconds(), "at": t.position.total_seconds(), "stamp": t.last_updated_time}
        if title != self.cover[0]: self.since = time.monotonic()
        if title and (title != self.cover[0] or time.monotonic() - self.since < 5):  # the cover can turn up a little after the title
            art = await self.picture(p.thumbnail) if p.thumbnail else ""
            self.cover = (title, art or (self.cover[1] if title == self.cover[0] else ""))
        r["art"] = self.cover[1]; return r
    @staticmethod
    def state(s):
        try: return int(s.get_playback_info().playback_status)
        except (OSError, AttributeError): return 0
    async def picture(self, ref):
        from winrt.windows.storage.streams import Buffer, InputStreamOptions
        try:
            stream = await ref.open_read_async(); size = stream.size
            if not 0 < size < 8_000_000: return ""
            buf = Buffer(size); await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD); data = bytes(memoryview(buf))[:buf.length]
            return f"data:{'image/png' if data[:4] == bytes([137]) + b'PNG' else 'image/jpeg'};base64," + base64.b64encode(data).decode()
        except OSError: return ""  # the player has already put another there
    def got(self, r):
        self.busy = False
        if isinstance(r, Exception): self.manager = self.session = None; return self.update()
        if not r: self.last = None; return self.update()
        self.update(r["title"], r["artist"], r["art"], max(0.0, r["length"]), r["playing"])
        mark = (r["title"], r["at"], r["stamp"])  # players say where they are only now and then, with the time they said it
        if mark != self.last:
            self.last = mark; age = (datetime.now(timezone.utc) - r["stamp"]).total_seconds() if r["playing"] and r["stamp"].year > 2000 else 0
            self.moved(r["at"] + (age if 0 < age < 86400 else 0)); self.tick()
    def send(self, action, seconds=0.0):
        s = self.session
        if not s: return
        async def go(): await {"toggle": s.try_toggle_play_pause_async, "next": s.try_skip_next_async, "previous": s.try_skip_previous_async, "seek": lambda: s.try_change_playback_position_async(round(seconds * 10_000_000))}[action]()
        self.rt.ask(go(), lambda r: self.soon.start())

class Messages(MessagesBase):
    """Reads what's in the notification centre, if Windows lets it; otherwise the tab stays away. Nothing is stored on disk."""
    def __init__(self, rt, apps):
        super().__init__(); self.rt, self.known, self.busy, self.failed = rt, None, False, 0; self.listenFor(apps)
        self.eye = QTimer(self, interval=1500); self.eye.timeout.connect(self.look); self.eye.start(); QTimer.singleShot(0, self.look)
    def listenFor(self, apps): self.apps = [a.lower() for a in apps]
    def look(self):
        if not self.busy: self.busy = True; self.rt.ask(self.read(), self.got)
    async def read(self):
        from winrt.windows.ui.notifications import KnownNotificationBindings, NotificationKinds
        from winrt.windows.ui.notifications.management import UserNotificationListener, UserNotificationListenerAccessStatus as Access
        listener = UserNotificationListener.current
        if await listener.request_access_async() != Access.ALLOWED: raise PermissionError("notifications")
        found = []
        for n in await listener.get_notifications_async(NotificationKinds.TOAST):
            if self.known is not None and n.id in self.known: found.append((n.id, None)); continue
            try: app = n.app_info; name, aumid = app.display_info.display_name, app.app_user_model_id
            except (OSError, AttributeError): name = aumid = ""
            try: b = n.notification.visual.get_binding(KnownNotificationBindings.toast_generic); texts = [t.text for t in b.get_text_elements()] if b else []
            except (OSError, AttributeError): texts = []
            found.append((n.id, (name, aumid, texts)))
        return found
    def got(self, r):
        self.busy = False
        if isinstance(r, Exception):
            self.failed += 1
            if self.failed == 3: print("notifications can't be read:", type(r).__name__, file=sys.stderr); self.eye.setInterval(60000); self.AVAILABLE = False; self.changed.emit()
            return
        self.failed = 0; self.eye.setInterval(1500); first, self.known = self.known is None, {i for i, _ in r}
        if not self.AVAILABLE: self.AVAILABLE = True; self.changed.emit()
        if not first and sum([self.take(i, *about) for i, about in r if about]): self.arrived.emit()
        self.seen_where(lambda m: m["nid"] not in self.known)  # the app takes it back once it's read
    def take(self, nid, name, aumid, texts):
        site = next((n for h, n in (("web.whatsapp.com", "whatsapp"), ("web.telegram.org", "telegram")) if any(h in t for t in texts)), "")
        who = f"{name} {aumid} {site}".lower(); kind = next((a for a in self.apps if a in who), None)
        if not kind: return False
        texts = [t for t in texts if not re.fullmatch(r"\s*web\.(whatsapp\.com|telegram\.org)\s*", t)]
        self.add({"app": {"zapzap": "WhatsApp", "whatsapp": "WhatsApp"}.get(kind, kind.capitalize()), "title": texts[0] if texts else name, "text": "\n".join(texts[1:]).strip()[:600], "time": time.strftime("%H:%M"), "entry": aumid, "nid": nid, "kind": (kind,)}); return True
    def front(self, app): self.seen_where(lambda m: any(k in app.lower() for k in m["kind"]))  # as on Linux, opening the app counts as having read them
    def launch(self, entry):
        if re.fullmatch(r"[\w.\-!{}\\ ]+", entry): launch("shell:AppsFolder\\" + entry)

class Mail(MailBase):
    def launch(self, mid): self.work.run(self.program, lambda p: isinstance(p, str) and p and (launch(p) if p.startswith("shell:") else spawn(p)))
    @staticmethod
    def program():
        """The app that mail links open in, started without a new message."""
        import winreg
        def value(root, path, name=""):
            try:
                with winreg.OpenKey(root, path) as k: return winreg.QueryValueEx(k, name)[0]
            except OSError: return ""
        kind = value(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\mailto\UserChoice", "ProgId") or "mailto"
        store = value(winreg.HKEY_CLASSES_ROOT, kind + r"\Application", "AppUserModelID")
        if store: return "shell:AppsFolder\\" + store
        m = re.match(r'\s*(?:"([^"]+)"|(\S+))', os.path.expandvars(value(winreg.HKEY_CLASSES_ROOT, kind + r"\shell\open\command"))); return (m[1] or m[2]) if m else ""

class GUID(ctypes.Structure):
    _fields_ = [("b", c_ubyte * 16)]
    def __init__(self, text): super().__init__((c_ubyte * 16)(*uuid.UUID(text).bytes_le))
class Com:
    """An old-style COM object: a pointer to a table of functions, called by their place in it. A failed call raises OSError."""
    def __init__(self, p): self.p = p
    def __call__(self, place, *args, takes=()):
        table = ctypes.cast(ctypes.cast(self.p, POINTER(c_void_p))[0], POINTER(c_void_p)); return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *takes)(table[place])(self.p, *args)
    def get(self, place, *args, takes=()):
        p = c_void_p(); self(place, *args, byref(p), takes=(*takes, POINTER(c_void_p))); return Com(p)
    def __enter__(self): return self
    def __exit__(self, *e): ctypes.WINFUNCTYPE(c_ulong, c_void_p)(ctypes.cast(ctypes.cast(self.p, POINTER(c_void_p))[0], POINTER(c_void_p))[2])(self.p)  # Release
SESSIONS, SESSION, LEVEL, POLICY, MAKER = "77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F", "BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D", "87CE5498-68D6-44E5-9215-6DA47EF883D8", "F8679F50-850A-41CF-9C72-430F290290C8", "870AF99C-171D-4F9E-AF0D-E63DF40C2BC9"
VOLUME, CLIENT, CAPTURE = "5CDF2C82-841E-4546-9722-0CF74078229A", "1CB9AD4C-DBFA-4C32-B178-C2F568A703B2", "C8ADBD64-E71E-48A0-A4DE-185C395CD317"
def create(what, kind):
    ole32.CoInitializeEx(None, 0); p = c_void_p(); hr = says(ole32, "CoCreateInstance", c_long, c_void_p, c_void_p, wintypes.DWORD, c_void_p, c_void_p)(byref(GUID(what)), None, 23, byref(GUID(kind)), byref(p))
    if hr < 0: raise OSError(f"can't make {what}")
    return Com(p)
def sound_system(): return create("BCDE0395-E52F-467C-8E3D-C4579291692E", "A95664D2-9614-4F35-A746-DE8DB63617E6")
def words(thing, place):
    """A text that a COM object hands over, which has to be freed."""
    p = c_void_p(); thing(place, byref(p), takes=(c_void_p,)); r = ctypes.wstring_at(p) if p else ""; ole32.CoTaskMemFree(p); return r
def title(device):
    with device.get(4, 0, takes=(wintypes.DWORD,)) as store:
        key, v = ctypes.create_string_buffer(uuid.UUID("a45c254e-df1c-4efd-8020-67d146a850e0").bytes_le + (14).to_bytes(4, "little"), 20), (c_uint64 * 3)()  # the name shown in Settings; a PROPVARIANT
        store(5, key, byref(v), takes=(c_void_p, c_void_p)); r = ctypes.wstring_at(v[1]) if v[0] & 0xFFFF == 31 and v[1] else ""; ole32.PropVariantClear(byref(v)); return r
def every(devices, flow):
    """The speakers (0) or microphones (1) that are plugged in."""
    with devices.get(3, flow, 1, takes=(c_int, wintypes.DWORD)) as all_:
        n = c_uint(); all_(3, byref(n), takes=(c_void_p,))
        for i in range(n.value):
            with all_.get(4, i, takes=(c_uint,)) as d: yield d
def sessions(devices):
    """Every app that's playing right now: its process, and its own volume."""
    for d in every(devices, 0):
        with d.get(3, byref(GUID(SESSIONS)), 23, None, takes=(c_void_p, wintypes.DWORD, c_void_p)) as m, m.get(5) as found:
            n = c_int(); found(3, byref(n), takes=(c_void_p,))
            for i in range(n.value):
                with found.get(4, i, takes=(c_int,)) as s:
                    state, pid = c_int(), wintypes.DWORD(); s(3, byref(state), takes=(c_void_p,))
                    try:
                        with s.get(0, byref(GUID(SESSION)), takes=(c_void_p,)) as more: more(14, byref(pid), takes=(c_void_p,))
                        level = s.get(0, byref(GUID(LEVEL)), takes=(c_void_p,))
                    except OSError: continue  # this one doesn't say, or has just gone
                    with level:
                        if state.value == 1 and pid.value not in (0, os.getpid()): yield pid.value, level  # 0: Windows' own sounds
def program_path(pid):
    h = openProcess(0x1000, False, pid)
    if not h: return ""
    b, n = ctypes.create_unicode_buffer(600), wintypes.DWORD(600); ok = imageName(h, 0, b, byref(n)); closeHandle(h); return b.value if ok else ""
def app_name(path):
    """What a program calls itself, such as Google Chrome for chrome.exe."""
    v, plain = ctypes.WinDLL("version"), path.rsplit("\\", 1)[-1].removesuffix(".exe"); plain = plain[:1].upper() + plain[1:]
    size = says(v, "GetFileVersionInfoSizeW", wintypes.DWORD, c_wchar_p, c_void_p)(path, None); b = ctypes.create_string_buffer(size or 1); p, n = c_void_p(), c_uint()
    ask = says(v, "VerQueryValueW", wintypes.BOOL, c_void_p, c_wchar_p, c_void_p, c_void_p)
    if not size or not says(v, "GetFileVersionInfoW", wintypes.BOOL, c_wchar_p, wintypes.DWORD, wintypes.DWORD, c_void_p)(path, 0, size, b) or not ask(b, "\\VarFileInfo\\Translation", byref(p), byref(n)) or n.value < 4: return plain
    lang = ctypes.string_at(p, 4); lang = f"{int.from_bytes(lang[:2], 'little'):04x}{int.from_bytes(lang[2:], 'little'):04x}"
    return (ctypes.wstring_at(p).strip() if ask(b, f"\\StringFileInfo\\{lang}\\FileDescription", byref(p), byref(n)) and n.value else "") or plain

def speakers(what):
    """The default speakers, as an object of this kind."""
    with sound_system() as devices, devices.get(4, 0, 1, takes=(c_int, c_int)) as device: return device.get(3, byref(GUID(what)), 23, None, takes=(c_void_p, wintypes.DWORD, c_void_p))

class Tools(ToolsBase):
    BRIGHTNESS_NOTE = "Windows only offers brightness control for a laptop's own screen."
    LIGHT = "Get-CimInstance -Namespace root/WMI -ClassName "
    def __init__(self, rt, work):
        super().__init__(work); self.rt, self.setting, self.want, self.looked, self.names = rt, {}, {}, -1e9, {}; self.board = QGuiApplication.clipboard()
        self.secret = [formatId(n) for n in ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore")]; self.history = formatId("CanIncludeInClipboardHistory"); self.board.dataChanged.connect(self.watch)
    def watch(self):
        if any(hasFormat(f) for f in self.secret): return  # password managers set these
        d = self.board.mimeData()
        if hasFormat(self.history) and not any(bytes(d.data('application/x-qt-windows-mime;value="CanIncludeInClipboardHistory"') or b"")): return
        text = d.text() if d.hasText() and not d.hasUrls() else ""
        if text.strip(): text = text[:100000]; self._clips = ([text] + [c for c in self._clips if c != text])[:self.clip_keep]; self.clipsChanged.emit()
    def writeClip(self, text): self.board.setText(text)
    def look(self):
        r = {}
        try:
            with speakers(VOLUME) as v:
                level, mute = c_float(), c_int(); v(9, byref(level), takes=(c_void_p,)); v(15, byref(mute), takes=(c_void_p,)); r["vol"], r["mut"] = level.value, bool(mute.value)
        except OSError: pass
        try: r.update(self.sounds())
        except OSError: pass
        try: r["wifi"], r["ssid"] = self.rt.wait(self.radio())
        except Exception: pass  # no Wi-Fi here, or winrt is missing
        return r
    def sounds(self):
        r = {"outputs": [], "inputs": [], "players": []}
        with sound_system() as devices:
            for flow, key in ((0, "outputs"), (1, "inputs")):
                try:
                    with devices.get(4, flow, 1, takes=(c_int, c_int)) as d: used = words(d, 5)
                except OSError: used = ""  # none at all
                for d in every(devices, flow): i = words(d, 5); r[key].append({"id": i, "name": title(d) or "Unknown", "on": i == used})
            for pid, level in sessions(devices):
                path = program_path(pid); v, mute = c_float(), c_int(); level(4, byref(v), takes=(c_void_p,)); level(6, byref(mute), takes=(c_void_p,))
                if not path: continue
                if path not in self.names: self.names[path] = app_name(path)
                had = next((p for p in r["players"] if p["id"] == path), None)
                if had: had["volume"], had["muted"] = max(had["volume"], round(v.value, 2)), had["muted"] and bool(mute.value)
                else: r["players"].append({"id": path, "name": self.names[path], "volume": round(v.value, 2), "muted": bool(mute.value)})
        return r
    def eachOf(self, path, do):
        with sound_system() as devices:
            for pid, level in sessions(devices):
                if program_path(pid) == path: do(level)
    def sendPlayer(self, pid, v): self.latest(pid, v, lambda v: self.eachOf(pid, lambda level: level(3, v, None, takes=(c_float, c_void_p))))
    def mutePlayer(self, pid, on): self.work.run(lambda: self.eachOf(pid, lambda level: level(5, on, None, takes=(c_int, c_void_p))), lambda r: self.loadControls())
    def useDevice(self, output, did):
        def send():  # Windows has no official call for this; it's the one its own Settings uses
            with create(MAKER, POLICY) as p:
                for role in range(3): p(13, did, role, takes=(c_wchar_p, c_int))
        self.work.run(send, lambda r: self.loadControls())
    async def radio(self, flip=False):
        from winrt.windows.devices.radios import Radio, RadioKind, RadioState
        from winrt.windows.networking.connectivity import NetworkInformation
        wifi = next(r for r in await Radio.get_radios_async() if r.kind == RadioKind.WI_FI); on = wifi.state == RadioState.ON
        if flip: await Radio.request_access_async(); await wifi.set_state_async(RadioState.OFF if on else RadioState.ON); on = not on
        p = NetworkInformation.get_internet_connection_profile(); return "enabled" if on else "disabled", p.profile_name if on and p and p.is_wlan_connection_profile else ""
    def latest(self, what, value, send):
        """One at a time, always finishing on the newest value."""
        self.want[what] = value
        if self.setting.get(what): return
        self.setting[what] = True
        def done(r):
            self.setting[what] = False
            if self.want[what] != value: self.latest(what, self.want[what], send)
        self.work.run(lambda: send(value), done)
    def sendVolume(self, v):
        def send(v):
            with speakers(VOLUME) as s: s(7, v, None, takes=(c_float, c_void_p))
        self.latest("volume", v, send)
    def flipMute(self):
        on = not self._volMuted
        def send():
            with speakers(VOLUME) as s: s(14, on, None, takes=(c_int, c_void_p))
        self.work.run(send, lambda r: self.loadControls())
    def flipWifi(self): self.rt.ask(self.radio(True), lambda r: self.loadControls())
    def openWifi(self): launch("ms-settings:network-wifi")
    def shell(self, command): return out("powershell", "-NoProfile", "-NonInteractive", "-Command", command)
    def readBrightness(self):
        if time.monotonic() - self.looked < 30 or self.setting.get("light"): return  # starting PowerShell is slow, and this rarely changes by itself
        self.looked = time.monotonic()
        def got(r):
            if isinstance(r, int): self._bright = r / 100
            else: self._bright, self.looked = -1.0, float("inf")  # not a laptop
            self.changed.emit()
        self.work.run(lambda: int(self.shell(f"({self.LIGHT}WmiMonitorBrightness -ErrorAction Stop | Select-Object -First 1).CurrentBrightness")), got)
    def sendBrightness(self, v): self.latest("light", round(v * 100), lambda n: self.shell(f"{self.LIGHT}WmiMonitorBrightnessMethods | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=[uint32]0; Brightness=[byte]{n}}} | Out-Null"))

class Shape(QObject):
    """Places the window, and makes it ignore the mouse except over the visible notch."""
    changed = Signal(); hoverChanged = Signal()
    EX, LAYERED, THROUGH, NOACTIVATE = -20, 0x80000, 0x20, 0x8000000
    SHELL = {"#32769", "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "XamlExplorerHostIslandWindow", "Windows.UI.Core.CoreWindow", "ForegroundStaging", "MultitaskingViewFrame"}
    screens = Property("QVariantList", lambda s: [x.name() for x in QGuiApplication.screens()], notify=changed)
    hovered = prop(bool, "_hover", hoverChanged)
    inFull = prop(bool, "_full", changed); desk = prop(bool, "_desk", changed)  # a fullscreen app in front on this screen; nothing but the desktop in front
    DESKTOP = {"Progman", "WorkerW"}
    def over(self): return self.conf["over_fullscreen"] or self.conf["call_over_fullscreen"] and self.calling()
    def follow(self): self.qt and self.around()
    def __init__(self, conf, only=None):  # only: the one screen this one stays on, when there's a notch on every screen
        super().__init__(); self.only = only; self.conf, self.qt, self.hwnd, self.rect, self._hover, self.typing, self.before = conf, None, None, (0, 0, 0, 0), False, False, None
        self.front, self.last, self._full, self._desk, self.calling = lambda app: None, None, False, True, lambda: False; app = QGuiApplication.instance()
        for s in (app.screenAdded, app.screenRemoved, app.primaryScreenChanged): s.connect(lambda _: (self.changed.emit(), self.arrange()))
    def attach(self, win):
        self.qt, self.hwnd = win, int(win.winId()); self.dress(); self.arrange()
        self.eye = QTimer(self, interval=50); self.eye.setTimerType(Qt.TimerType.PreciseTimer); self.eye.timeout.connect(self.look); self.eye.start()
        self.slow = QTimer(self, interval=500); self.slow.timeout.connect(self.around); self.slow.start()
    def dress(self):  # Qt puts its own choices back whenever the window's flags change
        now = getStyle(self.hwnd, self.EX); setStyle(self.hwnd, self.EX, now & ~(self.THROUGH | self.NOACTIVATE) | self.LAYERED | (0 if self._hover or self.typing else self.THROUGH) | (0 if self.typing else self.NOACTIVATE))
        if not now & self.LAYERED: setAlpha(self.hwnd, 0, 255, 2)  # Qt normally did this, and without a graphics card doing it again would stop the see-through drawing
    def raise_(self): setPos(self.hwnd, -1, 0, 0, 0, 0, 0x13)  # topmost, without moving, sizing or taking the keyboard
    def arrange(self):
        if self.qt: self.place()
    def where(self): return next((s for s in QGuiApplication.screens() if s.name() == self.only), None) if self.only else pick_screen(QGuiApplication.instance(), self.conf)
    def name(self): s = self.where(); return s.name() if s else ""
    def another(self, screen): s = Shape(self.conf, screen); s.calling = self.calling; return s
    def leave(self): self.qt = None; [t.stop() for t in (getattr(self, "eye", None), getattr(self, "slow", None)) if t]
    def place(self):
        s = self.where()
        if not s: return
        g, w, h = s.geometry() if self.conf["over_panels"] else s.availableGeometry(), self.qt.width(), self.qt.height()
        x, y = g.x() + round((g.width() - w) * self.conf["position"] / 100), g.y() + (g.height() - h if self.conf["edge"] == "bottom" else 0)
        if (self.qt.x(), self.qt.y()) != (x, y): self.qt.setPosition(x, y)
        self.raise_()
    def look(self):
        p = QCursor.pos(); px, py = p.x() - self.qt.x(), p.y() - self.qt.y(); x, y, w, h = self.rect
        over = self.qt.isVisible() and x <= px < x + w and y - 1 <= py <= y + h
        near = x - 150 <= px <= x + w + 150 and y - 150 <= py <= y + h + 150  # look more often when it's about to matter
        if self.eye.interval() != (ms := 12 if near else 50): self.eye.setInterval(ms)
        if over != self._hover: self._hover = over; self.dress(); self.hoverChanged.emit()
    def around(self):
        """What's in front: a fullscreen app on this screen hides the notch, and a chat app means its messages are being read."""
        f = inFront(); name = ctypes.create_unicode_buffer(80); className(f, name, 80)
        filled = bool(f) and f != self.hwnd and name.value not in self.SHELL and self.fills(f); desk = not f or name.value in self.DESKTOP; full = filled and not self.over()
        if (filled, desk) != (self._full, self._desk) and f != self.hwnd: self._full, self._desk = filled, desk; self.changed.emit()
        if self.qt.isVisible() == full:
            self.qt.setVisible(not full)
            if not full: self.hwnd = int(self.qt.winId()); self.dress()
        if not full: self.place()  # the taskbar and other topmost windows can have gone over it
        if f != self.last:
            self.last = f
            if f and f != self.hwnd: self.front(self.program(f))
    def fills(self, f):
        class Info(ctypes.Structure): _fields_ = [("size", wintypes.DWORD), ("all", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
        m, i, r = monitorOf(f, 2), Info(), wintypes.RECT(); i.size = ctypes.sizeof(i)
        if m != monitorOf(self.hwnd, 2) or not monitorInfo(m, byref(i)) or not windowRect(f, byref(r)): return False
        return (r.left, r.top, r.right, r.bottom) == (i.all.left, i.all.top, i.all.right, i.all.bottom)
    @staticmethod
    def program(f):
        pid = wintypes.DWORD(); ownerOf(f, byref(pid)); return program_path(pid.value).rsplit("\\", 1)[-1]
    @Slot(bool)
    def type(self, on):
        """Takes the keyboard for a to-do, and gives it back to the app that had it."""
        if not self.qt: return
        if on: self.before = inFront()
        self.typing = on; self.qt.setFlag(Qt.WindowType.WindowDoesNotAcceptFocus, not on); self.dress(); self.raise_()
        if on: toFront(self.hwnd); self.qt.requestActivate()
        elif self.before and inFront() == self.hwnd: toFront(self.before)
    @Slot(int, int, int, int)
    def set(self, x, y, w, h): self.rect = (x, y, w, h)

class Loopback:
    """What the speakers are playing, in 8 kHz mono. It comes in the speakers' own format, and not at all while nothing plays."""
    def __init__(self):
        self.open, self.left = True, array.array("h"); self.client = speakers(CLIENT); p = c_void_p(); self.client(8, byref(p), takes=(c_void_p,)); f = ctypes.string_at(p, 18)
        kind, self.channels, rate, _, self.frame, bits, extra = (int.from_bytes(f[a:b], "little") for a, b in ((0, 2), (2, 4), (4, 8), (8, 12), (12, 14), (14, 16), (16, 18)))
        if kind == 0xFFFE: kind = int.from_bytes(ctypes.string_at(p.value + 24, 2), "little")
        self.code = {(3, 32): "f", (1, 16): "h", (1, 32): "i"}.get((kind, bits)); self.scale = {"f": 32767, "h": 1, "i": 1 / 65536}.get(self.code); self.step = rate / RATE
        try:
            if not self.code: raise OSError("unknown sound format")
            self.client(3, 0, 0x20000, 2_000_000, 0, p, None, takes=(c_int, wintypes.DWORD, ctypes.c_longlong, ctypes.c_longlong, c_void_p, c_void_p))  # shared, loopback, 200 ms
        finally: ole32.CoTaskMemFree(p)
        self.capture = self.client.get(14, byref(GUID(CAPTURE)), takes=(c_void_p,)); self.client(10); self.at, self.heard = 0.0, time.monotonic()
    def read(self, n):
        want = n // 2
        while self.open and len(self.left) < want:
            size = c_uint32(); self.capture(5, byref(size), takes=(c_void_p,))
            if size.value: self.take(); self.heard = time.monotonic()
            elif time.monotonic() - self.heard > .15: self.left.extend([0] * (RATE // 50)); time.sleep(.02)  # silence
            else: time.sleep(.01)
        if not self.open: return b""
        r, self.left = self.left[:want], self.left[want:]; return r.tobytes()
    def take(self):
        data, frames, flags = c_void_p(), c_uint32(), wintypes.DWORD(); self.capture(3, byref(data), byref(frames), byref(flags), None, None, takes=(c_void_p,) * 5); n = frames.value
        try: a = None if flags.value & 2 else array.array(self.code, ctypes.string_at(data, n * self.frame))  # 2: silent, whatever is in there
        finally: self.capture(4, n, takes=(c_uint32,))
        self.left.extend(self.thin(a, n))
    def thin(self, a, n):
        """One sample for every few, each the average of its stretch so high notes don't turn into low ones."""
        found, c = array.array("h"), self.channels
        while self.at + self.step <= n:
            i, j = int(self.at), int(self.at + self.step); self.at += self.step
            found.append(0 if a is None else max(-32768, min(32767, int(sum(a[i * c:j * c]) / ((j - i) * c) * self.scale))))
        self.at -= n
        if self.at < 0: self.at = 0.0  # the few frames that are left over at the end are dropped
        return found
    def close(self): self.open = False
    def free(self):
        for c in (self.capture, self.client): c.__exit__()

class Sound(SoundBase):
    def source(self): return Loopback()

class Widgets:
    """Keeps the widgets at the bottom. Show Desktop (Win+D) puts the desktop over everything, so then they go to the very top until an app is back in front."""
    DESKTOP = {"Progman", "WorkerW"}
    def __init__(self): self.all, self.last = [], None; self.timer = QTimer(interval=400); self.timer.timeout.connect(self.look)
    def add(self, win):
        if win not in self.all: self.all.append(win)
        h = int(win.winId())
        setStyle(h, Shape.EX, getStyle(h, Shape.EX) | (Shape.NOACTIVATE if win.flags() & Qt.WindowType.WindowDoesNotAcceptFocus else 0)); self.sink(h); self.timer.start()
    def sink(self, h, over=False): setPos(h, -1 if over else 1, 0, 0, 0, 0, 0x13)
    def look(self):
        self.all = [w for w in self.all if isValid(w)]  # a widget that's turned off takes its window with it
        name = ctypes.create_unicode_buffer(80); f = inFront(); className(f, name, 80); desktop = name.value in self.DESKTOP; shown = [int(w.winId()) for w in self.all if w.isVisible()]
        for h in shown:
            if desktop and not getStyle(h, Shape.EX) & 8 and self.under(h): self.sink(h, True)  # 8: topmost
            elif not desktop and f != self.last and f != h: self.sink(h)
        self.last = f
        if not shown: self.timer.stop()
    def under(self, h):
        """Whether the desktop itself is somewhere above this window."""
        name = ctypes.create_unicode_buffer(80)
        while h := nextWindow(h, 3):  # 3: the one above
            if className(h, name, 80) and name.value in self.DESKTOP and isVisible(h): return True
        return False
desk = None
# ---- PC: night light, turbo, screen recording
HIGH = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"  # Windows' own High performance plan
def night(on=None, before=None):
    """Windows keeps Night light in an undocumented blob, so this opens its page instead."""
    if on is not None: launch("ms-settings:nightlight")
    return False
def turbo(on=None, before=None):
    if on is None: return HIGH in out("powercfg", "/getactivescheme").lower()
    subprocess.run(["powercfg", "/setactive", HIGH if on else (before or "381b4222-f694-41f0-9685-ff5bb260df2e")], check=True, timeout=6, **core.QUIET); return on  # the other is Balanced
def turbo_before(): return (re.findall(r"[0-9a-f-]{36}", out("powercfg", "/getactivescheme").lower()) or [""])[0]
def record(): launch("ms-screenclip:?type=recording"); return True  # Snipping Tool, with its recording chosen

def settle(win):
    global desk
    desk = desk or Widgets(); desk.add(win)

def build(work, conf):
    rt = Runtime(); messages, shape = Messages(rt, conf["message_apps"]), Shape(conf); shape.front = messages.front
    return {"Music": Music(rt, work, conf["lyrics"]), "Messages": messages, "Mail": Mail(work, conf), "Tools": Tools(rt, work), "Shape": shape, "Sound": Sound()}
