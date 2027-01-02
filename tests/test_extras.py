"""The small desktop widgets: habits, countdowns, water, photos, the moon and the weather, and setting them up."""
import datetime, json, os, unittest
from test_core import Base, core, until
import extras

class ExtrasTest(Base):
    def things(self, **conf):
        c = core.Config()
        for k, v in conf.items(): c.set(k, v)
        t = extras.Things(core.Worker(), c); t.sky.stop(); t.tick.stop(); self.told = []; t.changed.connect(self.told.append); return t
    def test_the_moon(self):
        self.assertEqual(extras.moon(datetime.date(2024, 1, 25))["name"], "Full moon"); self.assertEqual(extras.moon(datetime.date(2024, 1, 11))["name"], "New moon")
        q = extras.moon(datetime.date(2024, 1, 18)); self.assertEqual(q["name"], "First quarter"); self.assertAlmostEqual(q["lit"], 50, delta=15); self.assertEqual(q["full"], 7)
    def test_dates_typed_for_a_countdown(self):
        day = datetime.date(2027, 5, 10); w = lambda t: extras.when(t, day)
        self.assertEqual([w(x) for x in ("2027-03-01", "1/3", "1 March", "march 1", "Mar. 1", "in 30 days", "20 may")], [datetime.date(2027, 3, 1), datetime.date(2028, 3, 1), datetime.date(2028, 3, 1), datetime.date(2028, 3, 1), datetime.date(2028, 3, 1), datetime.date(2027, 6, 9), datetime.date(2027, 5, 20)])
        self.assertEqual([w(x) for x in ("31/2", "tomorrowish", "2027-13-01", "")], [None] * 4)
        self.assertEqual(extras.split("Trip to the coast 1 March"), ("Trip to the coast", "1 March")); self.assertEqual(extras.split("Exam in 12 days"), ("Exam", "in 12 days")); self.assertEqual(extras.split("Nothing"), ("Nothing", ""))
    def test_habits_water_and_countdowns(self):
        t = self.things(); t.do("habits", "add", "  Stretch \n every   day "); h = t.look("habits"); self.assertEqual((h["items"][0]["name"], h["items"][0]["hearts"], len(h["days"])), ("Stretch every day", [False] * 7, 7))
        i = h["items"][0]["id"]; t.do("habits", "toggle", i); self.assertEqual(t.look("habits")["items"][0]["hearts"][-1], True)
        t.d["habits"][0]["days"] += [(t.day - datetime.timedelta(n)).isoformat() for n in (1, 2, 4)]; self.assertEqual(t.streak(t.d["habits"][0]["days"]), 3)
        t.do("habits", "toggle", i); self.assertEqual(t.look("habits")["items"][0]["streak"], 0)  # the file had been read again, without the days added by hand
        t.do("water", "add", ""); t.do("water", "add", ""); t.do("water", "less", ""); self.assertEqual(t.look("water"), {"glasses": 1, "goal": 8}); t.day += datetime.timedelta(1); self.assertEqual(t.look("water")["glasses"], 0)  # a new day
        t.do("water", "less", ""); self.assertEqual(t.look("water")["glasses"], 0); t.day = datetime.date.today()
        t.do("countdown", "add", "Trip in 30 days"); t.do("countdown", "add", "Exam in 2 days"); t.do("countdown", "add", "No date here")
        self.assertEqual([(c["name"], c["days"]) for c in t.look("countdown")["items"]], [("Exam", 2), ("Trip", 30)]); t.do("countdown", "remove", t.look("countdown")["items"][0]["id"]); self.assertEqual(len(t.look("countdown")["items"]), 1)
        f = extras.file(); self.assertEqual(f.stat().st_mode & 0o777, 0o600) if os.name != "nt" else None; self.assertEqual(self.http, [])  # nothing went out
        self.assertIn("water", self.told); t.do("habits", "remove", i); self.assertEqual(t.look("habits")["items"], [])
    def test_from_the_terminal(self):
        t = self.things(); extras.add("habit", ["Stretch"]); extras.add("countdown", ["Trip", "in", "3", "days"])
        until(lambda: t.look("countdown")["items"]); self.assertEqual((t.look("habits")["items"][0]["name"], t.look("countdown")["items"][0]["days"]), ("Stretch", 3))
        with self.assertRaises(SystemExit): extras.add("countdown", ["no", "date"])
    def test_from_the_settings(self):
        t = self.things(); self.assertTrue(t.addCountdown("  Trip  ", "in 10 days")); self.assertFalse(t.addCountdown("Trip", "someday")); self.assertFalse(t.addCountdown("", "1 March"))
        self.assertEqual([(c["name"], c["days"]) for c in t.shown("countdown")["items"]], [("Trip", 10)])
        self.reply = {"results": [{"name": "Example Town", "country": "Nowhere", "latitude": 1.5, "longitude": 2.5}]}; t.findPlace("example"); until(lambda: t.place == "Example Town, Nowhere")
        self.reply = {}; t.findPlace("atlantis"); until(lambda: "Couldn't find" in t.placeNote); self.assertEqual(t.place, "Example Town, Nowhere"); t.forgetPlace(); self.assertEqual(t.place, "")
    def test_written_by_someone_else(self):
        t = self.things(); core.write_private(extras.file(), {"habits": [{"id": 1, "name": "x"}, "junk"], "water": {"glasses": "lots"}, "countdown": [{"id": "a", "name": "Trip", "date": "2999-01-01"}]}); until(lambda: t.look("countdown")["items"])
        self.assertEqual((t.look("habits")["items"], t.look("water")["glasses"]), ([], 0)); self.assertIn("countdown", self.told)
    def test_photos_come_from_their_own_folder(self):
        t = self.things(); here = core.STATE / "prints"; t.folder = lambda: here; self.assertEqual(t.look("photos")["items"], [])
        here.mkdir(parents=True); [(here / n).write_bytes(b"x") for n in ("a.png", "b.JPG", "c.webp", "d.txt", "e.jpg")]; got = t.look("photos")["items"]; self.assertEqual(len(got), 3); self.assertTrue(all(g.startswith("file:") and not g.endswith(".txt") for g in got))
        self.assertEqual(got, t.look("photos")["items"]); seen = {tuple(t.look("photos")["items"]) for t.hour in range(20)}; self.assertGreater(len(seen), 1)  # the same all hour, others the next
        opened = []; real = core.launch; self.addCleanup(setattr, core, "launch", real); core.launch = lambda *a: opened.append(a); t.do("photos", "open", "/etc"); self.assertEqual(opened, [(str(here),)])  # its own folder, whatever it's told
    def test_the_weather(self):
        t = self.things(); t.ask(); self.assertEqual(self.http, []); self.assertIsNone(t.look("clock")["weather"])  # no place, no request
        self.reply = {"current": {"temperature_2m": 6.6, "weather_code": 2, "is_day": 0}, "daily": {"temperature_2m_max": [9.2], "temperature_2m_min": [1.4]}}; core.write_private(extras.file(), {"place": {"name": "Example Town", "lat": 51.5, "lon": -.12}}); t.reread()
        until(lambda: t.look("clock")["weather"]); w = t.look("clock"); self.assertEqual((w["place"], w["weather"]["temp"], w["weather"]["icon"], w["weather"]["high"]), ("Example Town", 7, "weather-few-clouds", 9)); self.assertIn("latitude=51.500&longitude=-0.120", self.http[-1][0])
        t.conf.set("weather_units", "f"); t.ask(); until(lambda: "fahrenheit" in self.http[-1][0]); self.reply = {"error": True}; t.ask(); until(lambda: len(self.http) >= 3); self.assertEqual(t.look("clock")["weather"]["temp"], 7)  # a bad answer keeps the last
        self.assertEqual(extras.sky(0, False), ("Clear", "weather-clear-night")); self.assertEqual(extras.sky(95)[1], "weather-storm"); t.conf.set("weather", False); self.assertIsNone(t.look("clock")["weather"])
    def test_weather_place_from_the_terminal(self):
        self.reply = {"results": [{"name": "Example Town", "admin1": "Somewhere", "country": "Nowhere", "latitude": 1.5, "longitude": 2.5}]}; extras.set_place(["example", "town"]); self.assertEqual(core.read_json(extras.file(), {})["place"], {"name": "Example Town, Nowhere", "lat": 1.5, "lon": 2.5})
        extras.set_place(["off"]); self.assertNotIn("place", core.read_json(extras.file(), {})); self.reply = {}
        with self.assertRaises(SystemExit): extras.set_place(["atlantis"])

if __name__ == "__main__": unittest.main()
