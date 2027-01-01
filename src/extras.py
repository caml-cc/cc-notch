"""What the small desktop widgets keep: habits, countdowns, water, a note, a reading list, and the place for the weather. Saved in desk.json, mode 600.
The weather (open-meteo.com) and book covers (openlibrary.org) are the only requests, and only once a place or a book has been given."""
import datetime, json, math, random, re, sys, time, urllib.parse, uuid
from pathlib import Path
from PySide6.QtCore import QFileSystemWatcher, QObject, QStandardPaths, QTimer, QUrl, Signal
import core

KINDS = ("clock", "habits", "photos", "countdown", "water", "moon", "notes", "reading")
NEW_MOON, MONTH = 947182440.0, 29.530588853  # a new moon (2000-01-06 18:14 UTC), and the days from one to the next
PHASES = ["New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon", "Waning gibbous", "Last quarter", "Waning crescent"]
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
# What the weather codes (WMO) mean, and the icon for each
SKY = [((0,), "Clear", "weather-clear"), ((1, 2), "Partly cloudy", "weather-few-clouds"), ((3,), "Cloudy", "weather-overcast"), ((45, 48), "Fog", "weather-fog"),
       ((51, 53, 55, 56, 57), "Drizzle", "weather-showers"), ((61, 63, 65, 66, 67, 80, 81, 82), "Rain", "weather-showers"), ((71, 73, 75, 77, 85, 86), "Snow", "weather-snow"), ((95, 96, 99), "Thunder", "weather-storm")]

def file(): return core.STATE / "desk.json"
def fetch(url): return core.http_json(url)
def moon(day):
    """The moon on the evening of that day, so it's the same all day."""
    t = datetime.datetime(day.year, day.month, day.day, 21, tzinfo=datetime.timezone.utc).timestamp(); part = (t - NEW_MOON) / 86400 % MONTH / MONTH
    return {"part": round(part, 3), "lit": round((1 - math.cos(2 * math.pi * part)) / 2 * 100), "name": PHASES[int(part * 8 + .5) % 8], "full": round((.5 - part) % 1 * MONTH)}
def sky(code, day=True):
    words, icon = next(((w, i) for codes, w, i in SKY if code in codes), ("", "weather-overcast"))
    return words, "weather-clear-night" if icon == "weather-clear" and not day else icon
def when(text, day):
    """A countdown's date from what was typed: 2027-03-01, 1/3, 1 March, March 1, or "in 30 days". The year after, if that day has been this year."""
    text = text.strip().lower()
    if m := re.fullmatch(r"in (\d{1,4}) days?", text): return day + datetime.timedelta(int(m[1]))
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text):
        try: return datetime.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError: return None
    months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    m = re.fullmatch(r"(\d{1,2})[/. ]+(\d{1,2}|[a-z]+)\.?", text) or re.fullmatch(r"([a-z]+)\.? +(\d{1,2})", text)
    if not m: return None
    a, b = m[1], m[2]
    if a.isdigit() and b.isdigit(): d, mo = int(a), int(b)
    else:
        name, d = (b, int(a)) if a.isdigit() else (a, int(b)); mo = next((i + 1 for i, n in enumerate(months) if name.startswith(n)), 0)
    try: got = datetime.date(day.year, mo, d)
    except ValueError: return None
    return got if got >= day else got.replace(year=day.year + 1) if not (mo == 2 and d == 29) else None
def split(text):
    """"Trip 1 March" into the name and the date's words: the longest ending that reads as a date."""
    words = text.split()
    for i in range(1, len(words)):
        if when(" ".join(words[i:]), datetime.date.today()): return " ".join(words[:i]), " ".join(words[i:])
    return text, ""

class Things(QObject):
    changed = Signal(str)  # which widget has something new
    def __init__(self, work, conf):
        super().__init__(); self.work, self.conf, self.d, self.weather, self.day, self.hour = work, conf, {}, None, datetime.date.today(), time.localtime().tm_hour
        self.load(); self.eye = QFileSystemWatcher(self); self.watch(); self.eye.fileChanged.connect(self.reread); self.eye.directoryChanged.connect(self.reread)  # `cc-notch weather` and the like write here too
        self.tick = QTimer(self, interval=30000); self.tick.timeout.connect(self.turn); self.tick.start()
        self.sky = QTimer(self, interval=30 * 60000); self.sky.timeout.connect(self.ask); self.sky.start(); self.ask()
    def watch(self):
        f = file(); f.parent.mkdir(parents=True, exist_ok=True, mode=0o700); self.eye.addPath(str(f.parent))
        if f.exists(): self.eye.addPath(str(f))
    def load(self):
        raw = core.read_json(file(), {}); raw = raw if isinstance(raw, dict) else {}
        lists = lambda k, need: [i for i in raw.get(k) or [] if isinstance(i, dict) and all(isinstance(i.get(n), str) for n in need)] if isinstance(raw.get(k), list) else []
        water = raw.get("water") if isinstance(raw.get("water"), dict) else {}
        place = raw.get("place") if isinstance(raw.get("place"), dict) and all(isinstance(raw["place"].get(k), (int, float)) for k in ("lat", "lon")) else None
        self.d = {"habits": [{**h, "days": [x for x in h.get("days", []) if isinstance(x, str)][-400:]} for h in lists("habits", ("id", "name"))], "countdown": lists("countdown", ("id", "name", "date")),
                  "water": {"day": str(water.get("day", "")), "glasses": int(water.get("glasses", 0)) if str(water.get("glasses", "0")).isdigit() else 0},
                  "notes": raw.get("notes") if isinstance(raw.get("notes"), str) else "", "reading": lists("reading", ("id", "title")), "place": place}
    def reread(self, _=None):
        old = json.dumps(self.d, sort_keys=True); place = self.d.get("place"); self.load(); self.watch()
        if json.dumps(self.d, sort_keys=True) != old:
            for k in KINDS: self.changed.emit(k)
            if self.d.get("place") != place: self.weather = None; self.ask()
    def save(self, *kinds):
        core.write_private(file(), self.d); self.watch()
        for k in kinds: self.changed.emit(k)
    def turn(self):
        """A new day, or a new hour for the photos."""
        day, hour = datetime.date.today(), time.localtime().tm_hour
        if day != self.day:
            self.day = day
            for k in ("clock", "habits", "countdown", "water", "moon"): self.changed.emit(k)
        if hour != self.hour: self.hour = hour; self.changed.emit("photos")

    # ---- weather
    def ask(self):
        p = self.d.get("place")
        if not p or not self.conf["weather"]: return
        units = "&temperature_unit=fahrenheit" if self.fahrenheit() else ""
        url = f"https://api.open-meteo.com/v1/forecast?latitude={p['lat']:.3f}&longitude={p['lon']:.3f}&current=temperature_2m,weather_code,is_day&daily=temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=1{units}"
        self.work.run(lambda: fetch(url), self.heard)
    def fahrenheit(self):
        u = self.conf["weather_units"]
        return u == "f" or u == "auto" and imperial()
    def heard(self, r):
        try: now, daily = r["current"], r["daily"]; words, icon = sky(int(now["weather_code"]), bool(now.get("is_day", 1)))
        except (TypeError, KeyError, ValueError): return  # offline, or the answer was odd: keep what's showing
        self.weather = {"temp": round(now["temperature_2m"]), "high": round(daily["temperature_2m_max"][0]), "low": round(daily["temperature_2m_min"][0]), "words": words, "icon": icon, "unit": "°F" if self.fahrenheit() else "°C"}
        self.changed.emit("clock")

    # ---- what each widget shows. Nothing here changes by itself but at a new day, or hour for the photos
    def look(self, kind):
        today, d = self.day, self.d
        if kind == "clock":
            p = d.get("place"); return {"place": p.get("name", "") if p else "", "weather": self.weather if p and self.conf["weather"] else None, "hours": self.conf["clock_hours"]}
        if kind == "habits":
            days = [(today - datetime.timedelta(n)).isoformat() for n in range(6, -1, -1)]
            return {"days": days, "items": [{"id": h["id"], "name": h["name"], "hearts": [x in h["days"] for x in days], "streak": self.streak(h["days"])} for h in d["habits"]]}
        if kind == "photos":
            folder = self.folder(); found = sorted(f for f in folder.iterdir() if f.suffix.lower() in PICTURES)[:500] if folder.is_dir() else []
            pick = random.Random(f"{today}-{self.hour}").sample(found, min(3, len(found)))  # others each hour
            return {"folder": str(folder).replace(str(Path.home()), "~", 1), "items": [QUrl.fromLocalFile(str(f)).toString() for f in pick]}
        if kind == "countdown":
            left = [{**c, "days": (datetime.date.fromisoformat(c["date"]) - today).days} for c in d["countdown"] if re.fullmatch(r"\d{4}-\d\d-\d\d", c["date"])]
            return {"items": sorted([c for c in left if c["days"] >= 0], key=lambda c: c["days"])}
        if kind == "water": return {"glasses": d["water"]["glasses"] if d["water"]["day"] == today.isoformat() else 0, "goal": self.conf["water_goal"]}
        if kind == "moon": return moon(today)
        if kind == "notes": return {"text": d["notes"]}
        if kind == "reading": return {"items": d["reading"]}
        return {}
    def streak(self, days):
        have, n, day = set(days), 0, self.day
        if day.isoformat() not in have: day -= datetime.timedelta(1)  # today can still be done
        while day.isoformat() in have: n += 1; day -= datetime.timedelta(1)
        return n
    def folder(self): return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation) or Path.home() / "Pictures") / "cc-notch"

    # ---- the buttons. These can come from outside the notch (see Desk.do), so each takes only its own kind of text, never a path or an address
    def do(self, kind, what, arg):
        if kind == "clock" and what == "check": return self.ask()
        if kind == "photos":
            if what == "open": f = self.folder(); f.mkdir(parents=True, exist_ok=True); core.launch(str(f))
            elif what == "next": self.hour = (self.hour + 1) % 1000; self.changed.emit("photos")
            return
        self.load(); book = change(self.d, kind, what, arg, self.day)
        if book is not None: self.save(kind)
        if book: self.cover(book["id"], book["title"])
    def cover(self, id, title):
        """Finds the book's cover and author by its title."""
        if not self.conf["book_covers"]: return
        url = "https://openlibrary.org/search.json?" + urllib.parse.urlencode({"title": title, "limit": 1, "fields": "title,author_name,cover_i"})
        def found(r):
            try: doc = r["docs"][0]
            except (TypeError, KeyError, IndexError): return
            self.load()
            for b in self.d["reading"]:
                if b["id"] == id:
                    b["author"] = str((doc.get("author_name") or [""])[0])[:80]
                    if isinstance(doc.get("cover_i"), int): b["cover"] = f"https://covers.openlibrary.org/b/id/{doc['cover_i']}-M.jpg"
            self.save("reading")
        self.work.run(lambda: fetch(url), found)

def change(d, kind, what, arg, day):
    """One change to what's kept, the same from a widget and from the terminal. None if nothing changed, or else the book to find a cover for, if any."""
    today, text = day.isoformat(), re.sub(r"\s+", " ", arg).strip()[:120]
    if kind == "habits":
        if what == "add" and text and len(d["habits"]) < 12: d["habits"].append({"id": uuid.uuid4().hex, "name": text, "days": []}); return {}
        if what == "toggle":
            for h in d["habits"]:
                if h["id"] == arg: h["days"] = [x for x in h["days"] if x != today] if today in h["days"] else h["days"] + [today]; return {}
        if what == "remove" and any(h["id"] == arg for h in d["habits"]): d["habits"] = [h for h in d["habits"] if h["id"] != arg]; return {}
    elif kind == "countdown":
        if what == "add":
            name, words = split(text); got = when(words, day) if words else None
            if name and got and len(d["countdown"]) < 20: d["countdown"].append({"id": uuid.uuid4().hex, "name": name, "date": got.isoformat()}); return {}
        if what == "remove" and any(c["id"] == arg for c in d["countdown"]): d["countdown"] = [c for c in d["countdown"] if c["id"] != arg]; return {}
    elif kind == "water" and what in ("add", "less"):
        n = d["water"]["glasses"] if d["water"]["day"] == today else 0; d["water"] = {"day": today, "glasses": max(0, min(40, n + (1 if what == "add" else -1)))}; return {}
    elif kind == "notes":
        if what == "set": d["notes"] = arg[:4000]; return {}
        if what == "add" and text: d["notes"] = (d["notes"].rstrip("\n") + "\n" + text).lstrip("\n")[:4000]; return {}
    elif kind == "reading":
        if what == "add" and text and len(d["reading"]) < 30: book = {"id": uuid.uuid4().hex, "title": text, "author": "", "cover": ""}; d["reading"].append(book); return book
        if what == "remove" and any(b["id"] == arg for b in d["reading"]): d["reading"] = [b for b in d["reading"] if b["id"] != arg]; return {}
        if what == "first": d["reading"] = [b for b in d["reading"] if b["id"] == arg] + [b for b in d["reading"] if b["id"] != arg]; return {}
    return None

def add(kind, words):
    """`cc-notch habit Stretch`, `countdown Trip 1 March`, `book <title>`, `note <text>`: for macOS's own widgets, which can't be typed into."""
    kind = {"habit": "habits", "book": "reading", "note": "notes"}.get(kind, kind); t = Things.__new__(Things); t.load()
    got = change(t.d, kind, "add", " ".join(words), datetime.date.today())
    if got is None: sys.exit("Use: cc-notch countdown <name> <date>, such as: cc-notch countdown Trip 1 March" if kind == "countdown" else "Nothing to add.")
    core.write_private(file(), t.d); print("Added.")

def imperial():
    from PySide6.QtCore import QLocale
    return QLocale().measurementSystem() == QLocale.MeasurementSystem.ImperialUSSystem

def set_place(words):
    """`cc-notch weather <place>`: finds it and keeps it. `cc-notch weather off` forgets it."""
    d = core.read_json(file(), {}); d = d if isinstance(d, dict) else {}
    if words == ["off"]: d.pop("place", None); core.write_private(file(), d); return print("The weather is off. Nothing is asked any more.")
    name = " ".join(words).strip()
    try: r = fetch("https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": name, "count": 1}))["results"][0]
    except (OSError, KeyError, IndexError, TypeError, ValueError): sys.exit(f"Couldn't find {name}. Try the name of a town, in English.")
    d["place"] = {"name": r.get("name", name), "lat": float(r["latitude"]), "lon": float(r["longitude"])}; core.write_private(file(), d)
    print(f"The weather is for {', '.join(x for x in (r.get('name'), r.get('admin1'), r.get('country')) if x)}. It comes from open-meteo.com; 'cc-notch weather off' stops it.")
