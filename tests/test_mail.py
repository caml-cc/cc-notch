"""Mail against a made-up mailbox, and the settings file. No network."""
import imaplib, json, unittest
from test_core import Base, core, until
import mail

def row(n, uid, who, subject, seen=False, late=False):
    flags = b"FLAGS (\\Seen)" if seen else b"FLAGS ()"; when = b'INTERNALDATE "01-Jan-2024 10:00:00 +0000"'
    head = f"From: {who}\r\nSubject: {subject}\r\nMessage-ID: <{uid}@example.com>\r\n\r\n".encode()
    return [(b"%d (UID %d %s BODY[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID)] {%d}" % (n, uid, b"" if late else flags + b" " + when, len(head)), head), b" " + flags + b" " + when + b")" if late else b")"]

class FakeBox:
    def __init__(self): self.rows, self.refuse, self.down, self.calls, self.valid, self.next = [], False, False, [], b"7", True
    def login(self, user, password):
        self.calls.append("login")
        if self.down: raise OSError("no route")
        if self.refuse: raise imaplib.IMAP4.error(f"bad password for {user}")
    def select(self, name, readonly=False): assert readonly; return "OK", [str(len(self.rows)).encode()]
    def response(self, code): return code, [self.valid if code == "UIDVALIDITY" else str(1 + max([int(r[0][0].split(b"UID ")[1].split()[0]) for r in self.rows] or [0])).encode() if self.next else None]
    def search(self, charset, what): return "OK", [b" ".join(str(n + 1).encode() for n, r in enumerate(self.rows) if b"Seen" not in r[0][0] + r[1])]
    def fetch(self, which, parts): assert "BODY.PEEK" in parts or parts == "(UID)"; some = [self.rows[int(n) - 1] for n in which.split(",")]; return "OK", [x for r in some for x in r] if "BODY" in parts else [b"1 (" + some[0][0][0].split(b"(", 1)[1].split(b"BODY")[0] + b")"]
    def logout(self): pass

class MailTest(Base):
    def setUp(self):
        super().setUp(); self.fake = FakeBox(); self.addCleanup(setattr, mail, "connect", mail.connect); self.second = FakeBox(); mail.connect = lambda host: self.second if "second" in host else self.fake
        self.conf = core.Config(); self.m = mail.MailBase(core.Worker(), self.conf); self.addCleanup(self.m.timer.stop); self.peeks = []; self.m.arrived.connect(lambda: self.peeks.append(1))
    def sign_in(self): core.write_private(core.CONF / "mail.json", {"address": "me@example.com", "host": "imap.example.com", "password": "p"})
    def check(self): n = len(self.fake.calls); self.m.checkNow(); until(lambda: len(self.fake.calls) > n and not self.m.busy)
    def test_only_mail_that_arrives_later_is_announced(self):
        self.m.tick(); self.assertEqual(self.m.status, "setup"); self.sign_in()
        self.fake.rows = [row(1, 5, "Noor <noor@example.com>", "Old", seen=True), row(2, 6, "sami@example.com", "=?utf-8?q?Caf=C3=A9?=", late=True)]
        self.check(); self.assertEqual((self.m.status, self.m.unread, self.m.fresh, self.peeks), ("ready", 1, 0, []))
        self.assertEqual([(i["title"], i["text"], i["new"]) for i in self.m.items], [("sami@example.com", "Café", True)])
        self.fake.rows.append(row(3, 9, "Noor <noor@example.com>", "New")); self.check(); self.assertEqual((self.m.fresh, self.peeks, self.m.items[0]["id"]), (1, [1], "9@example.com"))
        self.check(); self.assertEqual(self.peeks, [1]); self.m.read(); self.assertEqual(self.m.fresh, 0)
        self.fake.valid = b"8"; self.fake.rows = [row(1, 50, "a@example.com", "Renumbered")]; self.check(); self.assertEqual(self.peeks, [1])
    def test_a_refused_sign_in_is_not_repeated(self):
        self.sign_in(); self.fake.refuse = True; self.check(); self.assertEqual(self.m.status, "refused"); n = len(self.fake.calls)
        self.m.all[0].due = 0; self.m.tick(); self.assertFalse(self.m.busy); self.assertEqual(len(self.fake.calls), n)
    def test_offline_then_back(self):
        self.sign_in(); self.fake.down = True; self.check(); self.assertEqual(self.m.status, "offline"); self.fake.down = False; self.check(); self.assertEqual(self.m.status, "ready")
    def test_read_mail_goes_and_marking_unread_is_not_news(self):
        for known in (True, False):
            with self.subTest(uidnext=known):
                self.fake.next = known; self.fake.valid += b"1"; self.sign_in(); self.fake.rows = [row(1, 5, "a@example.com", "One", seen=True), row(2, 6, "b@example.com", "Two", seen=True)]; self.check(); self.assertEqual((self.m.items, self.m.unread), ([], 0))
                self.fake.rows[1] = row(2, 6, "b@example.com", "Two"); self.check(); self.assertEqual(([i["text"] for i in self.m.items], self.m.fresh, self.peeks), (["Two"], 0, []))
    def test_icon_goes_when_read_elsewhere(self):
        self.sign_in(); self.fake.rows = [row(1, 5, "a@example.com", "Old and unread")]; self.check(); self.fake.rows.append(row(2, 6, "b@example.com", "New")); self.check(); self.assertEqual(self.m.fresh, 1)
        self.assertLess(self.m.all[0].due - self.m.all[0].looked, 31); self.fake.rows[1] = row(2, 6, "b@example.com", "New", seen=True); self.check(); self.assertEqual((self.m.fresh, self.m.unread), (0, 1)); self.assertGreater(self.m.all[0].due - self.m.all[0].looked, 60)
    def test_two_accounts(self):
        one, two = ({"address": a, "host": h, "password": "p"} for a, h in (("me@example.com", "imap.example.com"), ("me@second.example", "imap.second.example")))
        core.write_private(core.CONF / "mail.json", one); self.assertEqual(mail.accounts(), [one])  # as it was saved before
        self.fake.rows = [row(1, 5, "Noor <n@example.com>", "First")]; self.check(); self.assertEqual([i["app"] for i in self.m.items], [""]); mine = self.m.all[0]
        self.second.rows = [row(1, 90, "Sami <s@example.com>", "Second")]; mail.save(mail.others(two["address"]) + [two]); self.m.tick(); until(lambda: len(self.m.items) == 2 and not self.m.busy)
        self.assertIs(self.m.all[0], mine); self.assertEqual((self.m.unread, {i["app"] for i in self.m.items}, self.peeks), (2, {"me@example.com", "me@second.example"}, []))
        self.second.rows.append(row(2, 91, "Sami <s@example.com>", "Third")); self.check(); until(lambda: not self.m.busy); self.assertEqual((self.peeks, [(n["text"], n["app"]) for n in self.m.news], self.m.fresh), ([1], [("Third", "me@second.example")], 1))
        self.second.refuse = True; self.check(); until(lambda: not self.m.busy); self.assertEqual((self.m.status, self.m.trouble, len(self.m.items)), ("refused", "me@second.example", 3)); n = len(self.second.calls)
        self.check(); until(lambda: not self.m.busy); self.m.read(); until(lambda: not self.m.busy); self.assertEqual(len(self.second.calls), n)  # checking the other one leaves it alone
        self.second.refuse = False; self.m.retry("me@second.example"); until(lambda: not self.m.busy); self.assertEqual(self.m.status, "ready")
        mail.remove("ME@second.example"); self.m.tick(); until(lambda: not self.m.busy); self.assertEqual((mail.accounts(), len(self.m.items)), ([one], 1)); self.assertEqual((core.CONF / "mail.json").stat().st_mode & 0o777, 0o600)
        with self.assertRaises(SystemExit): mail.remove("nobody@example.com")
    def test_hidden_tab_stops_checking(self):
        self.sign_in(); self.conf.set("hidden_tabs", ["mail"]); self.m.tick(); self.assertEqual(self.fake.calls, [])

class ConfigTest(Base):
    def test_bad_values_fall_back_and_changes_are_saved(self):
        f = core.CONF / "config.json"; core.write_private(f, {"edge": "sideways", "peek_seconds": "5", "position": 20.0, "mine": 1})
        c = core.Config(); self.assertEqual((c["edge"], c["peek_seconds"], c["position"]), ("top", 5, 20)); told = []; c.edited.connect(told.append)
        c.set("edge", "bottom"); c.set("edge", "bottom"); c.set("position", 900); c.toggleIn("hidden_tabs", "shelf"); self.assertEqual(told, ["edge", "hidden_tabs"])
        c = core.Config(); self.assertEqual((c["edge"], c["position"], c["hidden_tabs"]), ("bottom", 20, ["shelf"])); self.assertEqual(json.loads(f.read_text())["mine"], 1)
    def test_a_file_with_a_typo_is_kept(self):
        f = core.CONF / "config.json"; f.parent.mkdir(parents=True); f.write_text('{"lyrics": false,}'); core.Config().set("edge", "bottom")
        self.assertEqual(f.with_suffix(".broken.json").read_text(), '{"lyrics": false,}'); self.assertEqual(core.Config()["edge"], "bottom")
    def test_settings_from_before_the_rename_move_over(self):
        home = core.CONF.parent; core.CONF, core.STATE = home / ".config/caml/cc-notch", home / "state/cc-notch"
        core.write_private(home / ".config/lintel/discord.json", {"client_id": "1"}); core.write_private(home / "state/lintel/shelf.json", [])
        core.move_old_settings(); core.move_old_settings(); self.assertEqual(core.read_json(core.CONF / "discord.json", {}), {"client_id": "1"}); self.assertTrue((core.STATE / "shelf.json").exists()); self.assertFalse((home / ".config/lintel").exists())

if __name__ == "__main__": unittest.main()
