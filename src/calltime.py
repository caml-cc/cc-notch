"""cc-notch discord-time: looks for a call's start time in what Discord's app tells the notch, also where its documentation lists none.
It only asks questions, never opens the approval window, and prints the names of fields, not what's in them, except numbers and dates that could be a time."""
import re, sys, time
from datetime import datetime
from PySide6.QtCore import QCoreApplication, QTimer
import core

ASK = ["GET_SELECTED_VOICE_CHANNEL", "GET_CHANNEL", "GET_GUILD", "GET_CHANNELS", "REQUEST_CHANNEL_INFO", "GET_CHANNEL_INFO"]  # the last two are guesses from what bots can ask
HEAR = ["VOICE_CHANNEL_START_TIME_UPDATE", "VOICE_CHANNEL_STATUS_UPDATE", "CHANNEL_INFO", "VOICE_CONNECTION_STATUS", "VOICE_STATE_UPDATE"]

def moment(v):
    """The time a value could stand for, or None. IDs are longer numbers in quotes, so they never match."""
    if isinstance(v, str) and re.match(r"20\d\d-\d\d-\d\dT\d\d:\d\d", v):
        try: return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
        except ValueError: return None
    if isinstance(v, str) and re.fullmatch(r"\d{10}|\d{13}", v): v = int(v)
    if isinstance(v, bool) or not isinstance(v, (int, float)): return None
    v = v / 1000 if v > 1e11 else v
    return v if 1.4e9 < v < time.time() + 86400 else None
def fields(d, at=""):
    """Every field, as "a.b[].c: type", each once."""
    if isinstance(d, dict):
        for k, v in d.items(): yield from fields(v, f"{at}.{re.sub(r'[0-9]{5,}', '<id>', str(k))}".lstrip("."))
    elif isinstance(d, list):
        for v in d: yield from fields(v, at + "[]")
        if not d: yield f"{at}: empty list"
    else:
        t = moment(d); yield f"{at}: {type(d).__name__}" + (f"   <-- could be a time: {datetime.fromtimestamp(t):%Y-%m-%d %H:%M:%S}, {max(0, time.time() - t) / 60:.0f} min ago" if t else "")

class Look(core.Discord):
    def __init__(self, paths, say, over): super().__init__(None, paths); self.say, self.over, self.place = say, over, None
    def dial(self):
        if not self.creds().get("client_id"): self.over("Discord isn't set up here. Run cc-notch discord-setup first.")
        elif not self.paths(): self.over("Discord isn't running.")
        else: super().dial()
    def gone(self): self.over("Discord closed the connection. " + self._error)
    def authenticate(self):
        t = self.creds().get("access_token")
        if not t: self.refresh()
        else: self.cmd("AUTHENTICATE", {"access_token": t}, lambda d, err: self.refresh() if err else self.ready())
    def refresh(self): self.over("The sign-in isn't valid right now. Open the notch's phone tab, connect, and run this again.")  # only the notch itself renews it
    def ready(self): self.cmd("GET_SELECTED_VOICE_CHANNEL", cb=self.start)
    def start(self, d, err):
        if err or not d.get("id"): self.over("You aren't in a call. Join one and run this again."); return
        self.place = {"channel_id": str(d["id"]), **({"guild_id": str(d["guild_id"])} if d.get("guild_id") else {})}; self.show(ASK[0], d, False)
        for c in ASK[1:]: self.cmd(c, {**self.place, "fields": ["status", "voice_start_time"]} if "INFO" in c else self.place, lambda d, err, c=c: self.show(c, d, err))
        for e in HEAR: self.cmd("SUBSCRIBE", self.place, lambda d, err, e=e: self.show("SUBSCRIBE " + e, d if err else {}, err), evt=e)
    def show(self, name, d, err):
        self.say(f"\n{name}: " + (f"refused (code {d.get('code')})" if err else "ok"))
        if not err: [self.say("  " + f) for f in dict.fromkeys(fields(d))]
    def handle(self, m):
        if m.get("cmd") == "DISPATCH" and m.get("evt") != "READY": self.say(f"\nheard {m.get('evt')}"); [self.say("  " + f) for f in dict.fromkeys(fields(m.get("data")))]
        else: super().handle(m)

def main(paths, wait=8000):
    app = QCoreApplication.instance() or QCoreApplication(sys.argv[:1]); ended = []
    def over(why=""):
        if not ended: ended.append(why); app.quit()
    look = Look(paths, lambda s: print(s, flush=True), over); print("Asking Discord, for a few seconds...")
    QTimer.singleShot(wait, lambda: over("" if look.place else "Discord didn't answer. Try again in a moment.")); app.exec() if not ended else None; look.retry.stop(); look.blockSignals(True); look.sock.blockSignals(True); look.sock.abort()
    if ended[0]: sys.exit(ended[0])
    print("\nDone. No names, messages or sign-ins are in this, so it can be shared.")
