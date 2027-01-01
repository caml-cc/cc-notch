"""Reads calendar files (RFC 5545): which events there are in a stretch of time, with the repeating ones worked out."""
import calendar, re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

DAYS = {d: i for i, d in enumerate(("MO", "TU", "WE", "TH", "FR", "SA", "SU"))}
MOST = 20000  # turns of one rule, so that a strange one can't keep it busy forever

def lines(text):
    """(name, parameters, value) of each line, with the folded ones put back together."""
    for l in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        m = re.match(r'([\w-]+)((?:;[\w-]+=(?:"[^"]*"|[^";:]*)(?:,(?:"[^"]*"|[^";:,]*))*)*):(.*)$', l)
        if m: yield m[1].upper(), {k.upper(): v.strip('"') for k, v in re.findall(r';([\w-]+)=("[^"]*"|[^;]*)', m[2])}, m[3]

def parts(text):
    """The events and the time zones, each as {name: [(parameters, value)]}. What's nested in an event, such as an alarm, is left out."""
    events, zones, stack = [], {}, []
    for name, params, value in lines(text):
        if name == "BEGIN": stack.append((value.upper(), {}, []))
        elif name == "END":
            if not stack: continue
            kind, has, inside = stack.pop()
            if kind == "VEVENT": events.append(has)
            elif kind in ("STANDARD", "DAYLIGHT") and stack: stack[-1][2].append(has)
            elif kind == "VTIMEZONE" and "TZID" in has: zones[has["TZID"][0][1]] = Zone(inside)
        elif stack: stack[-1][1].setdefault(name, []).append((params, value))
    return events, zones

def plain(s): return re.sub(r"\\(.)", lambda m: "\n" if m[1] in "nN" else m[1], s).strip()
def naive(s):
    """A date, or a date and time without a zone."""
    m = re.match(r"(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)?)?", s)
    if not m: raise ValueError(s)
    return datetime(*map(int, m.groups("0")[:5]), min(59, int(m[6] or 0))) if m[4] else date(*map(int, m.groups()[:3]))
def span(s):
    m = re.fullmatch(r"([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", s.strip())
    if not m: return timedelta(0)
    w, d, h, n, c = (int(x or 0) for x in m.groups()[1:]); return timedelta(weeks=w, days=d, hours=h, minutes=n, seconds=c) * (-1 if m[1] == "-" else 1)

class Zone:
    """A time zone the file describes itself, for names nobody else knows (Outlook's) and for Windows, which has no list of them."""
    def __init__(self, turns):
        self.turns, self.years = [], {}
        for t in turns:
            m = re.fullmatch(r"([+-])(\d\d)(\d\d)(\d\d)?", t["TZOFFSETTO"][0][1]) if "TZOFFSETTO" in t and "DTSTART" in t else None
            if m: self.turns.append((naive(t["DTSTART"][0][1]), (1 if m[1] == "+" else -1) * timedelta(hours=int(m[2]), minutes=int(m[3]), seconds=int(m[4] or 0)), t))
    def offset(self, at):
        if at.year not in self.years:
            low, high = datetime(max(1, at.year - 1), 1, 1), datetime(min(9999, at.year + 1), 1, 1); all_ = []
            for start, by, t in self.turns:
                all_ += [(start, by)] + [(naive(v), by) for _, vs in t.get("RDATE", []) for v in vs.split(",") if "T" in v]
                for _, r in t.get("RRULE", []):
                    until = rule(r).get("UNTIL", ""); all_ += [(x, by) for x in repeat(start, rule(r), low, high) if not until or x <= datetime.combine(naive(until), datetime.max.time())]
            self.years[at.year] = sorted(all_)
        past = [by for start, by in self.years[at.year] if start <= at]
        return past[-1] if past else self.years[at.year][0][1] if self.years[at.year] else timedelta(0)

def moment(at, params, value, zones):
    """Seconds since 1970. A time without a zone, or a whole day, goes by this computer's own."""
    if not isinstance(at, datetime): return datetime(at.year, at.month, at.day).timestamp()
    if value.endswith("Z"): return at.replace(tzinfo=timezone.utc).timestamp()
    name = params.get("TZID", "")
    if not name: return at.timestamp()
    try: return at.replace(tzinfo=ZoneInfo(name)).timestamp()
    except Exception: pass  # not a name this system knows
    z = zones.get(name); return (at - z.offset(at)).replace(tzinfo=timezone.utc).timestamp() if z and z.turns else at.timestamp()

def rule(s): return dict(p.upper().split("=", 1) for p in s.split(";") if "=" in p)

def repeat(start, r, low, high):
    """The times a rule gives, from `start` and up to `high`. Ones before `low` may be left out. Goes by the clock on the wall."""
    freq, step = r.get("FREQ"), max(1, int(r.get("INTERVAL", 1))); nums = lambda k: [int(x) for x in r[k].split(",")] if r.get(k) else []
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") or "BYWEEKNO" in r: yield start; return  # seldom used; better once than wrong
    days = [(int(m[1] or 0), DAYS[m[2]]) for m in re.finditer(r"([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)", r.get("BYDAY", ""))]; months, dates, yeardays, place = nums("BYMONTH"), nums("BYMONTHDAY"), nums("BYYEARDAY"), nums("BYSETPOS")
    count = int(r["COUNT"]) if r.get("COUNT") else None; first = start.date()
    def nth(a):
        """The days of these weekdays from a list of days: all of them, or only the 2nd or the last."""
        found = []
        for which, d in days:
            same = [x for x in a if x.weekday() == d]
            if not which: found += same
            elif abs(which) <= len(same): found.append(same[which - 1 if which > 0 else which])
        return found
    def dated(x): return x.day in dates or x.day - calendar.monthrange(x.year, x.month)[1] - 1 in dates
    def pick(a): return [x for x in (nth(a) if days else a) if not dates or dated(x)]
    def month(y, m):
        all_ = [date(y, m, d + 1) for d in range(calendar.monthrange(y, m)[1])]; return pick(all_) if days or dates else [x for x in all_ if x.day == first.day]
    monday = first - timedelta((first.weekday() - DAYS.get(r.get("WKST", "MO"), 0)) % 7)
    def turn(k):
        if freq == "DAILY":
            x = first + timedelta(k); return [x] if (not months or x.month in months) and (not dates or dated(x)) and (not days or x.weekday() in [d for _, d in days]) else []
        if freq == "WEEKLY":
            week = [monday + timedelta(7 * k + i) for i in range(7)]; want = [d for _, d in days] or [first.weekday()]; return [x for x in week if x.weekday() in want and (not months or x.month in months)]
        if freq == "MONTHLY":
            y, m = divmod(first.year * 12 + first.month - 1 + k, 12); return month(y, m + 1) if not months or m + 1 in months else []
        y = first.year + k
        if yeardays: n = 366 if calendar.isleap(y) else 365; return [date(y, 1, 1) + timedelta((d if d > 0 else n + d + 1) - 1) for d in yeardays if 0 < (d if d > 0 else n + d + 1) <= n]
        if months: return [x for m in months for x in month(y, m)]
        return pick([date(y, 1, 1) + timedelta(i) for i in range(366 if calendar.isleap(y) else 365)]) if days or dates else month(y, first.month)
    k = given = 0
    if count is None and low > start:  # straight to where it gets interesting
        gone = (low.date() - first).days; k = max(0, {"DAILY": gone, "WEEKLY": gone // 7, "MONTHLY": gone // 31, "YEARLY": gone // 366}[freq] - 1) // step * step
    for _ in range(MOST):
        try: found = sorted(set(turn(k)))
        except (ValueError, OverflowError): return  # past the year 9999
        if place: found = sorted({found[p - 1 if p > 0 else p] for p in place if p and abs(p) <= len(found)})
        for x in found:
            at = datetime.combine(x, start.time())
            if at < start: continue
            if at > high or count is not None and given >= count: return
            given += 1; yield at
        k += step
        # an empty stretch, such as the 30th of February, has nothing to compare, so look at the calendar
        if {"DAILY": 1, "WEEKLY": 7, "MONTHLY": 28, "YEARLY": 365}[freq] * (k - 1) > (high - datetime.combine(first, datetime.min.time())).days + 7: return

def events(text, low, high):
    """Everything that's on between two moments (in seconds since 1970), whole or in part."""
    found, moved = [], set(); all_, zones = parts(text)
    def times(e, name): return [(naive(v), p, v) for p, vs in e.get(name, []) for v in (x.split("/")[0] for x in vs.split(",")) if v]
    one = lambda e, name: plain(e[name][0][1]) if name in e else ""
    for e in all_:  # one turn of a repeating event that was changed is an event of its own, and takes the place of the turn it was
        try: moved |= {(one(e, "UID"), moment(*t, zones)) for t in times(e, "RECURRENCE-ID")}
        except ValueError: pass
    for e in all_:
        try:
            (start, params, value) = times(e, "DTSTART")[0]; whole = not isinstance(start, datetime); begin = datetime.combine(start, datetime.min.time()) if whole else start
            if one(e, "STATUS").upper() == "CANCELLED": continue
            if "DTEND" in e: last = times(e, "DTEND")[0]; long = last[0] - start if whole and not isinstance(last[0], datetime) else timedelta(seconds=max(0, moment(*last, zones) - moment(start, params, value, zones)))
            elif "DURATION" in e: long = span(e["DURATION"][0][1])
            else: long = timedelta(1 if whole else 0)
            when = lambda at: moment(at.date() if whole else at, params, value, zones)
            turns = {when(begin): begin}
            if "RRULE" in e and "RECURRENCE-ID" not in e:
                r = rule(e["RRULE"][0][1]); near = datetime.fromtimestamp(low) - long - timedelta(2); until = r.get("UNTIL"); stop = float("inf")
                if until: u = naive(until); stop = moment(u, params, until, zones) if isinstance(u, datetime) else when(datetime.combine(u, datetime.min.time())) + (0 if whole else 86399)
                turns = {t: at for at in repeat(begin, r, near, datetime.fromtimestamp(high) + timedelta(2)) if (t := when(at)) <= stop}
            for t, p, v in times(e, "RDATE"): turns[moment(t, p, v, zones)] = t if isinstance(t, datetime) else datetime.combine(t, datetime.min.time())
            for x in times(e, "EXDATE"): turns.pop(moment(*x, zones), None)
            if "RECURRENCE-ID" not in e: turns = {t: at for t, at in turns.items() if (one(e, "UID"), t) not in moved}
            for t, at in turns.items():
                end = when(at + long) if whole else t + long.total_seconds()  # whole days by the calendar, because of summer time
                if t < high and (end > low or end == t >= low): found.append({"uid": one(e, "UID"), "start": t, "end": end, "whole": whole, "title": one(e, "SUMMARY") or "(no title)", "place": one(e, "LOCATION")})
        except (ValueError, KeyError, IndexError, OverflowError, OSError): continue  # one that can't be read shouldn't cost the others
    return sorted(found, key=lambda e: (e["start"], e["title"]))
