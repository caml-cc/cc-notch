"""Calendars: the files, a made-up server, and above all that nothing but reading ever reaches it."""
import base64, io, json, threading, time, unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from test_core import Base, core, until
import caldav, ical

def at(*a): return datetime(*a).timestamp()
def utc(*a): return datetime(*a, tzinfo=timezone.utc).timestamp()
def ics(*events, zones=""): return "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n" + zones + "".join("BEGIN:VEVENT\r\n" + "\r\n".join(e) + "\r\nEND:VEVENT\r\n" for e in events) + "END:VCALENDAR\r\n"
OUTLOOK = "BEGIN:VTIMEZONE\r\nTZID:Made up Standard Time\r\nBEGIN:STANDARD\r\nDTSTART:16010101T030000\r\nTZOFFSETFROM:+0200\r\nTZOFFSETTO:+0100\r\nRRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10\r\nEND:STANDARD\r\nBEGIN:DAYLIGHT\r\nDTSTART:16010101T020000\r\nTZOFFSETFROM:+0100\r\nTZOFFSETTO:+0200\r\nRRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=3\r\nEND:DAYLIGHT\r\nEND:VTIMEZONE\r\n"

class FileTest(unittest.TestCase):
    def days(self, text, low=(2027, 1, 1), high=(2027, 2, 1)): return [datetime.fromtimestamp(e["start"]).strftime("%m-%d %H:%M") for e in ical.events(text, at(*low), at(*high))]
    def test_words(self):
        e, = ical.events(ics(["UID:1", "DTSTART:20270105T090000Z", "DURATION:PT1H30M", "SUMMARY:Lunch\\, with a very lo", " ng name\\nand more", 'LOCATION;X-A="a:b;c":Room 2', "BEGIN:VALARM", "SUMMARY:not this", "DURATION:PT5M", "END:VALARM"]), at(2027, 1, 1), at(2027, 2, 1))
        self.assertEqual((e["title"], e["place"], e["start"], e["end"] - e["start"], e["whole"]), ("Lunch, with a very long name\nand more", "Room 2", utc(2027, 1, 5, 9), 5400, False))
    def test_repeating(self):
        self.assertEqual(self.days(ics(["UID:1", "DTSTART:20200106T090000", "RRULE:FREQ=WEEKLY;BYDAY=MO", "EXDATE:20270111T090000", "RDATE:20270130T100000"])), ["01-04 09:00", "01-18 09:00", "01-25 09:00", "01-30 10:00"])
        self.assertEqual(self.days(ics(["UID:1", "DTSTART:20261230T090000", "RRULE:FREQ=DAILY;COUNT=4"])), ["01-01 09:00", "01-02 09:00"]); self.assertEqual(self.days(ics(["UID:1", "DTSTART:20261230T090000", "RRULE:FREQ=DAILY;UNTIL=20270101"])), ["01-01 09:00"])
        self.assertEqual(self.days(ics(["UID:1", "DTSTART:20260129T090000", "RRULE:FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1"])), ["01-29 09:00"]); self.assertEqual(self.days(ics(["UID:1", "DTSTART:20260131T090000", "RRULE:FREQ=MONTHLY"]), high=(2027, 4, 1)), ["01-31 09:00", "03-31 09:00"])
        self.assertEqual(self.days(ics(["UID:1", "DTSTART:20240229T090000", "RRULE:FREQ=YEARLY"]), high=(2028, 12, 1)), ["02-29 09:00"]); t = time.monotonic(); self.assertEqual(self.days(ics(["UID:1", "DTSTART:20200101T090000", "RRULE:FREQ=MONTHLY;BYMONTH=2;BYMONTHDAY=30"])), []); self.assertLess(time.monotonic() - t, 2)
    def test_one_turn_moved_or_cancelled(self):
        text = ics(["UID:1", "DTSTART:20270104T090000", "RRULE:FREQ=DAILY;COUNT=4", "SUMMARY:S"], ["UID:1", "RECURRENCE-ID:20270105T090000", "DTSTART:20270105T150000", "SUMMARY:S later"], ["UID:1", "RECURRENCE-ID:20270106T090000", "DTSTART:20270106T090000", "STATUS:CANCELLED"])
        self.assertEqual(self.days(text), ["01-04 09:00", "01-05 15:00", "01-07 09:00"])
    def test_time_zones(self):
        for name, zones in (("Europe/Berlin", ""), ("Made up Standard Time", OUTLOOK)):  # nine on the wall, before and after summer time starts
            with self.subTest(name): self.assertEqual([e["start"] for e in ical.events(ics(["UID:1", f"DTSTART;TZID={name}:20270327T090000", "RRULE:FREQ=DAILY;COUNT=2"], zones=zones), utc(2027, 3, 1), utc(2027, 4, 1))], [utc(2027, 3, 27, 8), utc(2027, 3, 28, 7)])
        with mock.patch.object(ical, "ZoneInfo", side_effect=KeyError): self.assertEqual(ical.events(ics(["UID:1", "DTSTART;TZID=Made up Standard Time:20270701T090000"], zones=OUTLOOK), utc(2027, 7, 1), utc(2027, 7, 2))[0]["start"], utc(2027, 7, 1, 7))
    def test_whole_days_and_ones_already_going(self):
        e, = ical.events(ics(["UID:1", "DTSTART;VALUE=DATE:20270104", "DTEND;VALUE=DATE:20270107", "SUMMARY:Trip"]), at(2027, 1, 6), at(2027, 1, 20)); self.assertEqual((e["whole"], e["start"], e["end"]), (True, at(2027, 1, 4), at(2027, 1, 7))); self.assertEqual(self.days(ics(["UID:1", "DTSTART;VALUE=DATE:20270104"]), low=(2027, 1, 5)), [])
    def test_bad_ones_dont_cost_the_others(self):
        self.assertEqual(self.days(ics(["UID:0"], ["UID:1", "DTSTART:nonsense"], ["UID:2", "DTSTART:20270105T090000", "RRULE:FREQ=WEEKLY;INTERVAL=x"], ["UID:3", "DTSTART:20270106T090000"])), ["01-06 09:00"]); self.assertEqual(ical.events("garbage\r\nEND:VEVENT", 0, 1e10), [])

class Server:
    """Just enough CalDAV. Keeps every request, and says no to all that isn't reading."""
    def __init__(self):
        self.asked, self.sent, self.refuse, self.digest, self.tag, self.move, self.home, self.feed = [], [], False, False, "1", "", "/cal/me/", ""; s = self
        day = datetime.now() + timedelta(1); self.text = ics(["UID:a", f"DTSTART:{day:%Y%m%d}T100000", f"DTEND:{day:%Y%m%d}T110000", "SUMMARY:Dentist", "LOCATION:12 Example Street"])
        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def say(self, code, text="", **head):
                b = text.encode(); self.send_response(code); [self.send_header(k.replace("_", "-"), v) for k, v in head.items()]; self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            def multi(self, *rows): self.say(207, '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:s="http://calendarserver.org/ns/" xmlns:a="http://apple.com/ns/ical/">' + "".join(f"<d:response><d:href>{h}</d:href><d:propstat><d:prop>{p}</d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>" for h, p in rows) + "</d:multistatus>")
            def handle_any(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode(); who = self.headers.get("Authorization", ""); s.asked.append((self.command, self.path)); s.sent.append(who)
                if self.command == "GET" and s.feed: return self.say(200, s.feed)
                if s.digest and not who.startswith("Digest"): return self.say(401, WWW_Authenticate='Digest realm="r", nonce="n", qop="auth", algorithm=MD5')
                if s.refuse or not s.digest and who != "Basic " + base64.b64encode(b"me:made-up").decode(): return self.say(401, WWW_Authenticate='Digest realm="r", nonce="n2", qop="auth"' if s.digest else 'Basic realm="r"')
                if self.command == "PROPFIND" and self.path == "/.well-known/caldav": return self.say(301, Location=s.move or "/dav/")
                if self.command == "PROPFIND" and self.path == "/dav/": return self.multi(("/dav/", "<d:current-user-principal><d:href>/me/</d:href></d:current-user-principal>"))
                if self.command == "PROPFIND" and self.path == "/me/": return self.multi(("/me/", f"<c:calendar-home-set><d:href>{s.home}</d:href></c:calendar-home-set>"))
                if self.command == "PROPFIND" and self.path == "/cal/me/": return self.multi(("/cal/me/", "<d:resourcetype><d:collection/></d:resourcetype>"),
                    ("/cal/me/home/", f"<d:resourcetype><d:collection/><c:calendar/></d:resourcetype><d:displayname>Home</d:displayname><a:calendar-color>#30D158FF</a:calendar-color><s:getctag>{s.tag}</s:getctag>"),
                    ("/cal/me/tasks/", '<d:resourcetype><c:calendar/></d:resourcetype><c:supported-calendar-component-set><c:comp name="VTODO"/></c:supported-calendar-component-set>'))
                if self.command == "REPORT" and self.path == "/cal/me/home/" and "calendar-query" in body: return self.multi(("/cal/me/home/a.ics", f"<c:calendar-data>{s.text}</c:calendar-data>"))
                self.say(404 if self.command in ("PROPFIND", "GET") else 403)
            def __getattr__(self, n):
                if n.startswith("do_"): return self.handle_any
                raise AttributeError(n)
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H); self.url = f"http://127.0.0.1:{self.http.server_port}"; threading.Thread(target=self.http.serve_forever, daemon=True).start()
    def stop(self): self.http.shutdown(); self.http.server_close()

class CalendarTest(Base):
    def setUp(self): super().setUp(); self.kept = []; self.s = Server(); self.addCleanup(self.s.stop); self.creds = {"name": "me@x", "url": self.s.url, "user": "me", "password": "made-up", "feed": False}
    def agenda(self):
        core.write_private(core.CONF / "calendar.json", {"accounts": [self.creds]}); self.conf = core.Config(); a = caldav.Agenda(core.Worker(), self.conf); self.kept.append(a); self.addCleanup(a.timer.stop); a.tick(); self.wait(a); return a
    def wait(self, a): until(lambda: a.all and not a.busy and a.status != "checking")
    def test_never_writes(self):
        r = caldav.Reader(self.creds)
        for m in ("PUT", "POST", "DELETE", "PROPPATCH", "MKCALENDAR", "MKCOL", "MOVE", "COPY", "LOCK", "ACL", "PATCH", "put"):
            with self.subTest(m), self.assertRaises(PermissionError): r.ask(m, self.s.url + "/cal/me/home/a.ics", "x")
        self.assertEqual(self.s.asked, []); self.creds["home"] = caldav.find(self.creds); a = self.agenda(); a.checkNow(); self.wait(a); self.assertEqual({m for m, _ in self.s.asked}, {"PROPFIND", "REPORT"}); self.assertEqual(caldav.READS, ("PROPFIND", "REPORT", "GET"))
        code = Path(caldav.__file__).read_text(); self.assertEqual((code.count("build_opener("), code.count("urllib.request.Request("), code.count("urlopen(")), (1, 1, 0))  # no other way out
    def test_finds_and_shows(self):
        a = self.agenda(); self.assertEqual((a.status, [(c["name"], c["colour"], c["on"]) for c in a.calendars]), ("ready", [("Home", "#30D158", True)])); i, = a.items; self.assertEqual((i["day"], i["when"], i["title"], i["place"], i["now"]), ("Tomorrow", "10:00 – 11:00", "Dentist", "12 Example Street", False))
        n = sum(m == "REPORT" for m, _ in self.s.asked); a.checkNow(); self.wait(a); self.assertEqual(sum(m == "REPORT" for m, _ in self.s.asked), n)  # nothing has changed there
        self.s.tag, self.s.text = "2", self.s.text.replace("Dentist", "Moved"); a.checkNow(); self.wait(a); self.assertEqual(a.items[0]["title"], "Moved"); self.conf.set("clock_hours", "12"); self.assertEqual(a.items[0]["when"], "10:00 AM – 11:00 AM")
        self.conf.set("hidden_calendars", [a.calendars[0]["id"]]); self.assertEqual((a.items, a.calendars[0]["on"]), ([], False)); self.assertNotIn("made-up", json.dumps([a.items, a.calendars, a.accounts]))
    def test_digest(self): self.s.digest = True; self.assertEqual(len(caldav.check(self.creds, {}, *caldav.window(14))["events"]), 1); self.assertFalse([w for w in self.s.sent if w.startswith("Digest") and "made-up" in w])
    def test_refused_waits_to_be_asked(self):
        for digest in (False, True):
            self.s.refuse, self.s.digest = True, digest; self.s.asked.clear(); a = self.agenda(); self.assertEqual(a.status, "refused"); n = len(self.s.asked); self.assertLessEqual(n, 2); a.all[0].due = 0; a.tick(); self.assertFalse(a.busy); self.assertEqual(len(self.s.asked), n)
        self.s.refuse = self.s.digest = False; a.retry("me@x"); self.wait(a); self.assertEqual(a.status, "ready")
    def test_offline_keeps_what_it_had(self): a = self.agenda(); a.all[0].creds["home"] = "http://127.0.0.1:1/"; self.creds["url"] = "http://127.0.0.1:1"; a.checkNow(); self.wait(a); self.assertEqual((a.status, len(a.items)), ("offline", 1))
    def test_password_stays_with_its_server(self):
        other = Server(); self.addCleanup(other.stop); self.s.move = other.url + "/dav/"
        with self.assertRaises(caldav.Odd): caldav.find(self.creds)
        self.s.move, self.s.home = "", other.url + "/cal/me/"
        with self.assertRaises(caldav.Odd): caldav.check(self.creds, {}, 0, 1)
        self.assertEqual(other.asked, []); r = caldav.Reader({"url": "https://caldav.icloud.com"}).trusted
        for url, ok in (("https://p01-caldav.icloud.com/1/", True), ("http://caldav.icloud.com/", False), ("https://evil.com/", False), ("https://eviltrusted-icloud.com/", False), ("https://icloud.com.evil.com/", False), ("file:///etc/passwd", False)): self.assertEqual(r(url), ok, url)
        self.assertFalse(caldav.Reader({"url": "https://example.com"}).trusted("https://other.com/")); self.assertFalse(caldav.Reader({"url": "https://10.0.0.5"}).trusted("https://9.0.0.5/"))
    def test_link(self):
        self.s.feed = self.s.text; self.creds.update(feed=True, user="", password="", url=self.s.url + "/private/basic.ics"); a = self.agenda(); self.assertEqual((a.status, a.items[0]["title"], {m for m, _ in self.s.asked}, set(self.s.sent)), ("ready", "Dentist", {"GET"}, {""}))
    def test_reminds_once(self):
        a = self.agenda(); a.timer.stop(); told = []; a.arrived.connect(lambda: told.append(a.news[0]["text"])); now = time.time(); a.all[0].events = [{"uid": u, "start": now + s, "end": now + s + 60, "whole": w, "title": u, "place": "Here", "calendar": "x"} for u, s, w in (("soon", 590, False), ("later", 3000, False), ("gone", -30, False), ("day", 300, True))]
        a.remind(); a.remind(); self.assertEqual(told, ["In 10 minutes · Here"]); self.conf.set("peek_private", True); self.conf.set("calendar_remind", 60); a.remind(); self.assertEqual((told[1:], a.news[0]["title"]), (["In 50 minutes"], "Coming up")); self.conf.set("calendar_remind", 0); a.told.clear(); a.remind(); self.assertEqual(len(told), 2)
    def test_setup_and_remove(self):
        said = iter([self.s.url, "me"]); out = io.StringIO()
        with mock.patch("builtins.input", lambda *a: next(said)), mock.patch("getpass.getpass", lambda *a: "made-up"), mock.patch("sys.stdout", out), mock.patch.object(caldav, "local", lambda h: True): caldav.setup()
        self.assertIn("It works: Home", out.getvalue()); self.assertNotIn("made-up", out.getvalue()); f = core.CONF / "calendar.json"; self.assertEqual((f.stat().st_mode & 0o777, caldav.accounts()[0]["home"]), (0o600, self.s.url + "/cal/me/"))
        with mock.patch("sys.stdout", io.StringIO()): caldav.remove("me@127.0.0.1")
        self.assertEqual(caldav.accounts(), [])
        for typed in (["you@gmail.com"], ["ftp://x"], ["http://example.com", "n"]):
            said = iter(typed)
            with mock.patch("builtins.input", lambda *a: next(said)), mock.patch("sys.stdout", io.StringIO()), self.assertRaises(SystemExit): caldav.setup()

if __name__ == "__main__": unittest.main()
