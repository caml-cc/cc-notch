"""Calendars over CalDAV, or from a private iCal link. Only ever reads: Reader.ask() is the one way out, and it refuses every request that could change something. Nothing but the sign-in is stored on disk."""
import base64, getpass, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
import core, ical

HOSTS = {"icloud.com": "https://caldav.icloud.com", "me.com": "https://caldav.icloud.com", "mac.com": "https://caldav.icloud.com", "fastmail.com": "https://caldav.fastmail.com", "yahoo.com": "https://caldav.calendar.yahoo.com"}
READS = ("PROPFIND", "REPORT", "GET")  # never add one that writes: PUT, POST, DELETE, PROPPATCH, MKCALENDAR, MOVE, COPY, LOCK, ACL
D, C, A, S = "{DAV:}", "{urn:ietf:params:xml:ns:caldav}", "{http://apple.com/ns/ical/}", "{http://calendarserver.org/ns/}"
NS = 'xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:a="http://apple.com/ns/ical/" xmlns:s="http://calendarserver.org/ns/"'
LIMIT = 30_000_000
COLOURS = ("#0a84ff", "#30d158", "#ff9f0a", "#bf5af2", "#ff375f", "#64d2ff")

class Refused(Exception): """The server turned the sign-in down."""

def accounts():
    d = core.read_json(core.CONF / "calendar.json", {}); d = d.get("accounts") if isinstance(d, dict) else None
    return [a for a in d if isinstance(a, dict) and all(isinstance(a.get(k), str) for k in ("name", "url", "user", "password")) and a["url"]] if isinstance(d, list) else []
def save(all_): core.write_private(core.CONF / "calendar.json", {"accounts": all_})

def remove(name=""):
    """Forgets one account on this computer. Nothing changes on the server."""
    have = [a["name"] for a in accounts()]
    if not have: sys.exit("No calendar is set up.")
    if not name: print("Calendars: " + ", ".join(have)); name = input("Which one to remove: ").strip()
    left = [a for a in accounts() if a["name"].lower() != name.lower()]
    if len(left) == len(have): sys.exit("That one isn't set up here. Nothing was changed.")
    save(left); print("Removed here. Nothing was changed on the server.")

def setup():
    have = accounts()
    if have: print("Already set up: " + ", ".join(a["name"] for a in have) + "\nThis adds another. Enter the same name again to change one.\n")
    print("Calendars are only read, never changed.\n")
    print("Enter your calendar server's address (Nextcloud, Radicale, Baikal and so on), or an iCloud, Fastmail or Yahoo")
    print("address, or a private iCal link. Google only offers the link: in Google Calendar on the web, open the calendar's")
    print("settings and copy \"Secret address in iCal format\". Anyone who has that link can read the calendar.\n")
    said = input("Server, email address or link: ").strip(); user = ""
    if re.fullmatch(r"[^@\s/]+@[^@\s/]+", said):
        user = said; domain = said.rsplit("@", 1)[1].lower()
        if domain in ("gmail.com", "googlemail.com"): sys.exit("Google doesn't let apps sign in to calendars with a password. Use the secret iCal link instead, as described above.")
        said = HOSTS.get(domain) or input("Calendar server, e.g. https://cloud.example.com: ").strip()
    shared = said.lower().startswith("webcal"); url = re.sub(r"^webcals?://", "https://", said); url = url if "://" in url else "https://" + url
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username: sys.exit("That does not look like an address.")
    if u.scheme == "http" and not local(u.hostname) and input("This address isn't encrypted, so others on the network could read the password and the events. Go on? [y/N] ").strip().lower() != "y": sys.exit("Nothing was saved.")
    feed = shared or u.path.lower().endswith(".ics") or "ical" in u.path.lower()
    if feed: name = input("A name for this calendar: ").strip() or u.hostname; password = ""
    else:
        user = input(f"User name{f' [{user}]' if user else ''}: ").strip() or user; password = getpass.getpass("Password, or app password if the service has them (hidden): ").strip()
        if not user or not password: sys.exit("Both a user name and a password are needed.")
        name = user if "@" in user else f"{user}@{u.hostname}"
    a = {"name": name, "url": url, "user": user, "password": password, "feed": feed}
    print("Checking...")
    try:
        if not feed: a["home"] = find(a)
        got = check(a, {}, *window(14))
    except Refused: sys.exit("The server refused that user name and password. Nothing was saved.")
    except Exception as e: sys.exit(f"Could not read calendars from {u.hostname} ({e if isinstance(e, Odd) else type(e).__name__}). Nothing was saved.")
    save([x for x in have if x["name"].lower() != name.lower()] + [a])
    print(f"\nIt works: {', '.join(c['name'] for c in got['calendars']) or 'no calendars there yet'}.\nSaved, readable only by you. The notch picks it up within a few seconds.")

class Odd(OSError): """Something the server said that makes no sense here. The words are ours, so they can be shown."""
def local(host): return host in ("localhost", "127.0.0.1", "::1")

class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None  # Reader follows them itself: urllib would turn these requests into GET and send the password along anywhere

class Digest(urllib.request.HTTPDigestAuthHandler):
    def http_error_auth_reqed(self, *a): return None if self.retried else super().http_error_auth_reqed(*a)  # once; it would try a wrong password six times, which can lock the account

class Reader:
    def __init__(self, creds): self.creds = creds; self.first = urllib.parse.urlsplit(creds["url"])
    def trusted(self, url):
        """Whether the password may go there: the same server, or a neighbour of it (iCloud sends everyone to one of its own)."""
        u, f = urllib.parse.urlsplit(url), self.first
        if u.scheme not in ("http", "https") or f.scheme == "https" and u.scheme != "https": return False
        near = f.hostname.split(".", 1)[-1]; return (u.hostname, u.port) == (f.hostname, f.port) or u.scheme == "https" and u.hostname == f.hostname or u.scheme == "https" and near.count(".") >= 1 and not re.fullmatch(r"[\d.]+|.*:.*", f.hostname) and (u.hostname or "").endswith("." + near)
    def ask(self, method, url, body=None, depth=0):
        """The only place anything is sent from. Returns (where it ended up, what it said)."""
        if method not in READS: raise PermissionError("calendars are only read")
        for _ in range(6):
            if not self.creds.get("feed") and not self.trusted(url): raise Odd("it points to another server")
            r = urllib.request.Request(url, method=method, data=body.encode() if body else None, headers={"User-Agent": core.AGENT, "Accept": "*/*"})
            if method != "GET": r.add_header("Depth", str(depth)); r.add_header("Content-Type", "application/xml; charset=utf-8")
            handlers = [Stay(), urllib.request.HTTPSHandler(context=ssl.create_default_context())]
            if self.creds["user"]:
                r.add_header("Authorization", "Basic " + base64.b64encode(f"{self.creds['user']}:{self.creds['password']}".encode()).decode())
                keys = urllib.request.HTTPPasswordMgrWithDefaultRealm(); keys.add_password(None, url, self.creds["user"], self.creds["password"]); handlers.append(Digest(keys))  # Baikal asks for it this way
            try:
                with urllib.request.build_opener(*handlers).open(r, timeout=25) as got: said = got.read(LIMIT + 1)
                if len(said) > LIMIT: raise Odd("the calendar is too big")
                return url, said
            except urllib.error.HTTPError as e:
                with e:
                    if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                        to = urllib.parse.urljoin(url, e.headers["Location"])
                        if urllib.parse.urlsplit(to).scheme not in ("http", "https") or url.startswith("https:") and not to.startswith("https:"): raise Odd("it points to another server") from None
                        url = to; continue
                    if e.code == 401: raise Refused from None
                    raise
            except ValueError as e: raise Odd("it asks for the password in a way this doesn't know") from None
        raise Odd("it keeps sending this somewhere else")
    def look(self, method, url, body, depth=0):
        """[(address, {property: element})] from an answer in XML."""
        url, said = self.ask(method, url, '<?xml version="1.0" encoding="utf-8"?>' + body, depth)
        if b"<!DOCTYPE" in said[:2000] or b"<!ENTITY" in said: raise Odd("the answer isn't a calendar's")  # never part of CalDAV, and a way to make a parser choke
        try: root = ET.fromstring(said)
        except ET.ParseError: raise Odd("there's no calendar server at that address") from None
        found = []
        for r in root.iter(D + "response"):
            ok = [p for s in r.iter(D + "propstat") if " 200" in (s.findtext(D + "status") or " 200") for p in s.iterfind(D + "prop")]
            found.append((urllib.parse.urljoin(url, (r.findtext(D + "href") or "").strip()), {e.tag: e for p in ok for e in p}))
        return found

def find(creds):
    """Where the user's calendars are (RFC 6764 and 4791), from no more than the server's address."""
    reader = Reader(creds); origin = urllib.parse.urljoin(creds["url"], "/"); trouble = None
    def href(props, name): e = props.get(name); return (e.findtext(D + "href") or "").strip() if e is not None else ""
    want = f'<d:propfind {NS}><d:prop><d:resourcetype/><d:current-user-principal/><c:calendar-home-set/></d:prop></d:propfind>'
    for url in dict.fromkeys((creds["url"], urllib.parse.urljoin(origin, "/.well-known/caldav"), origin)):
        try:
            for _ in range(3):
                got = reader.look("PROPFIND", url, want)
                if not got: break
                at, props = got[0]; kind = props.get(D + "resourcetype")
                if kind is not None and kind.find(C + "calendar") is not None: return at  # the address of one calendar
                if home := href(props, C + "calendar-home-set"): return urllib.parse.urljoin(at, home)
                who = href(props, D + "current-user-principal"); who = urllib.parse.urljoin(at, who) if who else ""
                if not who or who == url: break
                url = who
        except Refused: raise
        except OSError as e: trouble = e
    raise trouble if trouble and not isinstance(trouble, urllib.error.HTTPError) else Odd("there's no calendar server at that address")

def window(days):
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0); return today.timestamp(), (today + timedelta(days)).timestamp()

def check(creds, kept, low, high):
    """Runs on a worker thread. `kept` has what each calendar said last time, and is only asked about again when the server says it has changed."""
    reader = Reader(creds)
    if creds.get("feed"):
        _, said = reader.ask("GET", creds["url"]); text = said.decode("utf-8", "replace")
        if "BEGIN:VCALENDAR" not in text[:1000]: raise Odd("that isn't a calendar")
        m = re.search(r"^X-APPLE-CALENDAR-COLOR:(#[0-9A-Fa-f]{6})", text, re.M); return {"calendars": [{"id": creds["name"], "name": creds["name"], "colour": m[1] if m else ""}], "events": [{**e, "calendar": creds["name"]} for e in ical.events(text, low, high)], "kept": {}}
    want = f'<d:propfind {NS}><d:prop><d:resourcetype/><d:displayname/><a:calendar-color/><c:supported-calendar-component-set/><s:getctag/></d:prop></d:propfind>'
    utc = lambda t: time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(t))
    query = f'<c:calendar-query {NS}><d:prop><c:calendar-data/></d:prop><c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT"><c:time-range start="{utc(low)}" end="{utc(high)}"/></c:comp-filter></c:comp-filter></c:filter></c:calendar-query>'
    found, events, now = [], [], {}
    for url, props in reader.look("PROPFIND", creds.get("home") or find(creds), want, 1):
        kind, holds = props.get(D + "resourcetype"), props.get(C + "supported-calendar-component-set")
        if kind is None or kind.find(C + "calendar") is None or holds is not None and len(holds) and "VEVENT" not in [c.get("name", "").upper() for c in holds]: continue  # a to-do list, an inbox
        words = lambda tag: (props[tag].text or "").strip() if tag in props else ""
        colour = re.match(r"#[0-9A-Fa-f]{6}", words(A + "calendar-color")); tag = (words(S + "getctag"), low, high)
        if not tag[0] or kept.get(url, ("",))[0] != tag: texts = [p[C + "calendar-data"].text or "" for _, p in reader.look("REPORT", url, query, 1) if C + "calendar-data" in p]
        else: texts = kept[url][1]
        now[url] = (tag, texts); found.append({"id": url, "name": words(D + "displayname") or urllib.parse.unquote(url.rstrip("/").rsplit("/", 1)[-1]), "colour": colour[0] if colour else ""})
        for t in texts: events += [{**e, "calendar": url} for e in ical.events(t, low, high)]
    return {"calendars": found, "events": events, "kept": now}

class Account:
    """One sign-in, and what it last said. Lives on the interface thread; only check() runs elsewhere."""
    def __init__(self, creds): self.creds, self.name, self.status, self.busy, self.due, self.calendars, self.events, self.kept, self.again = creds, creds["name"], "checking", False, 0.0, [], [], {}, False

class Agenda(QObject):
    """What's coming up in every calendar together. `announce` shows a reminder, unless there's a Do Not Disturb to respect."""
    changed = Signal(); arrived = Signal()
    def __init__(self, work, conf, announce=None):
        super().__init__(); self.work, self.conf, self.announce = work, conf, announce or (lambda show: show()); self.all, self._items, self._news, self.told = [], [], [], {}
        self.timer = QTimer(self, interval=5000); self.timer.timeout.connect(self.tick); self.timer.start(); QTimer.singleShot(0, self.tick); conf.edited.connect(self.edited)
    items = core.prop("QVariantList", "_items", changed); news = core.prop("QVariantList", "_news", changed)
    accounts = Property("QVariantList", lambda s: [{"name": a.name, "status": a.status, "busy": a.busy, "count": len(a.calendars)} for a in s.all], notify=changed)
    status = Property(str, lambda s: next((w for w in ("refused", "offline", "checking") if any(a.status == w for a in s.all)), "ready" if s.all else "setup"), notify=changed)
    trouble = Property(str, lambda s: next((a.name for w in ("refused", "offline") for a in s.all if a.status == w), ""), notify=changed)
    busy = Property(bool, lambda s: any(a.busy for a in s.all), notify=changed)
    def coloured(self):
        """Each with a colour: its own, or one that isn't taken."""
        all_ = [{**c, "account": a.name} for a in self.all for c in a.calendars]; spare = [c for c in COLOURS if c not in [x["colour"].lower() for x in all_]] or COLOURS; n = iter(range(len(all_)))
        return [{**c, "colour": c["colour"] or spare[next(n) % len(spare)]} for c in all_]
    calendars = Property("QVariantList", lambda s: [{**c, "on": c["id"] not in s.conf["hidden_calendars"]} for c in s.coloured()], notify=changed)

    def edited(self, key):
        if key in ("calendar_days", "hidden_tabs"): self.checkNow()
        if key in ("hidden_calendars", "clock_hours"): self.show(); self.changed.emit()  # the switches, also when no event was shown or hidden
    def tick(self):
        if "calendar" in self.conf["hidden_tabs"]: return
        saved = accounts()
        if saved != [a.creds for a in self.all]: self.all = [next((a for a in self.all if a.creds == c), None) or Account(c) for c in saved]; self.show()
        today = window(1)[0]
        for a in self.all:  # as with mail, a refused sign-in waits to be asked
            if a.status != "refused" and (time.monotonic() >= a.due or a.again != today and a.status == "ready"): self.look(a)
        self.show(); self.remind()
    @Slot()
    def checkNow(self):
        for a in [a for a in self.all if a.status != "refused"] or self.all: a.due = 0.0; self.look(a)
    @Slot(str)
    def retry(self, name):
        for a in self.all:
            if a.name == name: self.look(a)
    def look(self, a):
        if a.busy or "calendar" in self.conf["hidden_tabs"]: return
        a.busy = True; low, high = window(self.conf["calendar_days"]); self.changed.emit()
        def done(r):
            a.busy = False; a.due = time.monotonic() + self.conf["calendar_minutes"] * 60
            if a not in self.all: return
            if isinstance(r, Refused): a.status = "refused"
            elif isinstance(r, Exception): a.status = "offline"  # what was there stays
            else: a.status, a.calendars, a.events, a.kept, a.again = "ready", r["calendars"], r["events"], r["kept"], low
            self.changed.emit(); self.show(); self.remind()
        kept = dict(a.kept); self.work.run(lambda: check(a.creds, kept, low, high), done)

    def coming(self):
        hidden = self.conf["hidden_calendars"]; now = time.time(); return sorted((e for a in self.all for e in a.events if e["calendar"] not in hidden and (e["end"] > now or e["start"] >= now)), key=lambda e: (max(e["start"], window(1)[0]), not e["whole"], e["start"], e["title"]))
    def days(self):
        """The days that have something, as 2027-01-02, for the dots under the widget's month."""
        out = set()
        for e in self.coming()[:300]:
            a, b = datetime.fromtimestamp(e["start"]).date(), datetime.fromtimestamp(max(e["start"], e["end"] - (1 if e["whole"] else 0))).date()
            while a <= b and len(out) < 100: out.add(a.isoformat()); a += timedelta(1)
        return sorted(out)
    def clock(self, t): d = datetime.fromtimestamp(t); return d.strftime("%I:%M %p").lstrip("0") if self.conf["clock_hours"] == "12" else d.strftime("%H:%M")
    def show(self):
        today = datetime.now().date(); colours = {c["id"]: c["colour"] for c in self.coloured()}; items, last = [], None
        for e in self.coming()[:100]:
            a, b = datetime.fromtimestamp(e["start"]), datetime.fromtimestamp(e["end"]); day = max(a.date(), today); gone = (day - today).days
            name = "Today" if not gone else "Tomorrow" if gone == 1 else f"{day:%A}, {day.day} {day:%b}"
            if e["whole"]: b -= timedelta(seconds=1); when = "All day" if b.date() <= a.date() else f"Until {b:%a} {b.day} {b:%b}"
            elif a.date() < today: when = f"Until {self.clock(e['end'])}" if b.date() == today else f"Until {b:%a} {self.clock(e['end'])}"
            else: when = self.clock(e["start"]) + (f" – {self.clock(e['end'])}" if e["end"] > e["start"] else "")
            items.append({"day": name if name != last else "", "when": when, "title": e["title"], "place": re.sub(r"\s+", " ", e["place"]), "colour": colours.get(e["calendar"], COLOURS[0]), "now": not e["whole"] and e["start"] <= time.time(), "start": e["start"], "end": e["end"], "whole": e["whole"]}); last = name
        if items != self._items: self._items = items; self.changed.emit()
    def remind(self):
        ahead, now = self.conf["calendar_remind"] * 60, time.time(); self.told = {k: t for k, t in self.told.items() if t > now - 3600}
        if not ahead: return
        for e in self.coming():
            key = (e["uid"], e["start"]); left = e["start"] - now
            if e["whole"] or key in self.told or not 0 < left <= ahead: continue
            self.told[key] = e["start"]; n = max(1, round(left / 60)); self._news = [{"app": "Calendar", "title": "Coming up" if self.conf["peek_private"] else e["title"], "text": f"In {n} minute{'s' * (n > 1)}" + (f" · {' '.join(e['place'].split())}" if e["place"] and not self.conf["peek_private"] else "")}]
            self.changed.emit(); self.announce(self.arrived.emit); break  # the next one on the next round
