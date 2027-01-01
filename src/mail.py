"""New mail over IMAP. Only ever looks: messages aren't marked read, moved or changed, and nothing is stored on disk."""
import email, email.policy, email.utils, getpass, imaplib, re, ssl, sys, time, urllib.parse
from datetime import datetime
from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
import core

HOSTS = {"gmail.com": "imap.gmail.com", "googlemail.com": "imap.gmail.com", "icloud.com": "imap.mail.me.com", "me.com": "imap.mail.me.com", "mac.com": "imap.mail.me.com",
         "yahoo.com": "imap.mail.yahoo.com", "fastmail.com": "imap.fastmail.com", "aol.com": "imap.aol.com", "gmx.com": "imap.gmx.com", "zoho.com": "imap.zoho.com"}
MICROSOFT = ("outlook.com", "hotmail.com", "live.com", "msn.com")
SHOWN = 20
SOON = 300  # seconds after new mail in which it looks more often

class Refused(Exception): """The server turned the sign-in down."""

def accounts():
    """The saved sign-ins. The file used to hold just the one."""
    d = core.read_json(core.CONF / "mail.json", {}); d = d if isinstance(d, dict) else {}; d = d.get("accounts", [d]); found = []
    for a in d if isinstance(d, list) else []:
        if isinstance(a, dict) and all(isinstance(a.get(k), str) and a[k] for k in ("address", "host", "password")) and a["address"] not in [f["address"] for f in found]: found.append(a)
    return found
def others(address): return [a for a in accounts() if a["address"].lower() != address.lower()]
def save(all_): core.write_private(core.CONF / "mail.json", {"accounts": all_})

def remove(address=""):
    """Forgets one account on this computer. Nothing changes at the mail service."""
    have = [a["address"] for a in accounts()]
    if not have: sys.exit("No mail account is set up.")
    if not address: print("Accounts: " + ", ".join(have)); address = input("Which one to remove: ").strip()
    left = others(address)
    if len(left) == len(have): sys.exit("That account isn't set up here. Nothing was changed.")
    save(left); print("Removed. You can delete its app password in the account's security settings too.")

def setup():
    have = [a["address"] for a in accounts()]
    if have: print("Already set up: " + ", ".join(have) + "\nThis adds another. Enter one of these again to change its password.\n")
    print("Mail is read over IMAP. Most services (Gmail, iCloud, Yahoo, Fastmail) want an app password here,")
    print("not your normal one; make it in the account's security settings. For Gmail: https://myaccount.google.com/apppasswords\n")
    user = input("Email address: ").strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+", user): sys.exit("That does not look like an email address.")
    domain = user.rsplit("@", 1)[1].lower()
    if domain in MICROSOFT: sys.exit("Microsoft no longer lets apps sign in to Outlook.com mail with a password, so this can't be used with it.")
    guess = HOSTS.get(domain, "")
    host = input(f"IMAP server{f' [{guess}]' if guess else ', e.g. imap.example.com'}: ").strip() or guess
    if not re.fullmatch(r"[\w.\-]+(:\d+)?", host): sys.exit("That does not look like a server name.")
    password = getpass.getpass("App password (hidden): ").strip()
    if not password: sys.exit("No password entered.")
    if host == "imap.gmail.com": password = password.replace(" ", "")  # Google shows it in groups of four
    creds = {"address": user, "host": host, "password": password}
    print("Checking...")
    try: check(creds)
    except Refused: sys.exit("The server refused that address and password. Nothing was saved.")
    except Exception as e: sys.exit(f"Could not read mail from {host} ({type(e).__name__}). Nothing was saved.")
    save(others(user) + [creds])
    print("\nIt works. Saved, readable only by you. The notch picks it up within a few seconds.")

def connect(host):
    name, _, port = host.partition(":")
    return imaplib.IMAP4_SSL(name, int(port or 993), ssl_context=ssl.create_default_context(), timeout=20)  # without a context, imaplib would accept any certificate

def check(creds, shown=SHOWN, primary=False):
    """Runs on a worker thread. Returns the newest unread messages in the inbox, how many there are, the last number given out, and the mailbox's id."""
    box = connect(creds["host"])
    try:
        try: box.login(creds["address"], creds["password"])
        except imaplib.IMAP4.abort: raise
        except imaplib.IMAP4.error: raise Refused from None  # the server's own words can include the address
        ok, count = box.select("INBOX", readonly=True)
        if ok != "OK": raise OSError("no inbox")
        total = int(count[0] or 0); box_id = (box.response("UIDVALIDITY")[1] or [b""])[0]
        last = (box.response("UIDNEXT")[1] or [None])[0]  # so a mail that's marked unread again isn't taken for a new one
        if last: last = int(last) - 1
        else: m = re.search(rb"\bUID (\d+)", b" ".join(r for r in box.fetch(str(total), "(UID)")[1] if isinstance(r, bytes))) if total else None; last = int(m[1]) if m else 0
        unread = sorted(int(n) for n in (box.search(None, "UNSEEN", *(("X-GM-RAW", '"category:primary"') if primary and creds["host"] == "imap.gmail.com" else ()))[1][0] or b"").split())
        rows = box.fetch(",".join(map(str, unread[-shown:])), "(UID FLAGS INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID)])")[1] if unread else []
        return {"items": [m for m in parse(rows) if m["new"]], "unread": len(unread), "last": last, "box": box_id}
    finally:
        try: box.logout()
        except (OSError, imaplib.IMAP4.error): pass

def parse(rows):
    """Newest first. The parts about a message can come before or after its headers, depending on the server."""
    found = []
    for i, r in enumerate(rows):
        if not isinstance(r, tuple): continue
        after = rows[i + 1] if i + 1 < len(rows) and isinstance(rows[i + 1], bytes) else b""
        about = r[0] + after; uid = re.search(rb"\bUID (\d+)", about)
        if not uid: continue
        head = email.message_from_bytes(r[1], policy=email.policy.default)
        def text(name):
            try: return re.sub(r"\s+", " ", str(head[name] or "")).strip()
            except Exception: return ""  # a header too mangled for Python to read
        name, addr = email.utils.parseaddr(text("From")); when = imaplib.Internaldate2tuple(about)
        found.append({"uid": int(uid[1]), "title": name or addr or "Unknown sender", "text": text("Subject") or "(no subject)", "id": text("Message-ID").strip("<>"),
                      "new": rb"\Seen" not in about, "at": time.mktime(when) if when else 0.0, "time": stamp(time.mktime(when)) if when else ""})
    return sorted(found, key=lambda m: -m["uid"])

def stamp(t):
    d = datetime.fromtimestamp(t); return d.strftime("%H:%M") if d.date() == datetime.now().date() else f"{d.day} {d:%b}"

class Account:
    """One inbox, and how far it has been read. Lives on the interface thread; only check() runs elsewhere."""
    def __init__(self, creds): self.creds, self.address, self.status, self.items, self.unread, self.fresh, self.busy = creds, creds["address"], "checking", [], 0, set(), False; self.top, self.box, self.due, self.looked, self.came = None, None, 0.0, 0.0, -1e9
    def take(self, r):
        """Keeps what check() found and returns what has arrived since the last time."""
        if r["box"] != self.box: self.box, self.top = r["box"], None; self.fresh = set()  # the server renumbered everything
        new = [m for m in r["items"] if self.top is not None and m["uid"] > self.top]
        self.top = max([self.top or 0, r["last"]] + [m["uid"] for m in r["items"]])
        self.status, self.items, self.unread = "ready", [{**m, "account": self.address} for m in r["items"]], r["unread"]; still = {m["uid"] for m in r["items"]}
        self.fresh = (self.fresh | {m["uid"] for m in new}) & still  # what has been read somewhere else is no longer news
        if new: self.came = time.monotonic()
        return new

class MailBase(QObject):
    """The unread mail of every account together. Systems fill in launch() and, where there's a Do Not Disturb to respect, announce()."""
    changed = Signal(); arrived = Signal()
    def __init__(self, work, conf):
        super().__init__(); self.work, self.conf, self.all, self._news = work, conf, [], []
        self.timer = QTimer(self, interval=5000); self.timer.timeout.connect(self.tick); self.timer.start(); QTimer.singleShot(0, self.tick)
    accounts = Property("QVariantList", lambda s: [{"address": a.address, "status": a.status, "unread": a.unread, "busy": a.busy} for a in s.all], notify=changed)
    status = Property(str, lambda s: next((w for w in ("refused", "offline", "checking") if any(a.status == w for a in s.all)), "ready" if s.all else "setup"), notify=changed)  # the worst of them
    trouble = Property(str, lambda s: next((a.address for w in ("refused", "offline") for a in s.all if a.status == w), ""), notify=changed)  # whose that is
    busy = Property(bool, lambda s: any(a.busy for a in s.all), notify=changed)
    unread = Property(int, lambda s: sum(a.unread for a in s.all), notify=changed)
    fresh = Property(int, lambda s: sum(len(a.fresh) for a in s.all), notify=changed)  # arrived since the tab was last looked at
    def named(self, items): return [{**m, "app": m["account"] if len(self.all) > 1 else ""} for m in sorted(items, key=lambda m: (-m["at"], -m["uid"]))]  # with one account there's no need to say which
    items = Property("QVariantList", lambda s: s.named(m for a in s.all for m in a.items), notify=changed)
    news = Property("QVariantList", lambda s: s.named(s._news), notify=changed)  # what arrived() is about

    def tick(self):
        if "mail" in self.conf["hidden_tabs"]: return
        saved = accounts()
        if saved != [a.creds for a in self.all]:  # signed in or out of one; the others carry on
            self.all = [next((a for a in self.all if a.creds == c), None) or Account(c) for c in saved]; self.changed.emit()
        for a in self.all:  # after a refusal, wait to be asked: repeated bad sign-ins can lock an account
            if a.status != "refused" and time.monotonic() >= a.due: self.look(a)
    @Slot()
    def checkNow(self):
        self.tick(); fine = [a for a in self.all if a.status != "refused"]
        for a in fine or self.all: self.look(a)
    @Slot(str)
    def retry(self, address):
        for a in self.all:
            if a.address == address: self.look(a)
    def look(self, a):
        if a.busy: return
        a.busy = True; self.changed.emit()
        def done(r):
            a.busy = False; a.looked = time.monotonic(); a.due = a.looked + self.conf["mail_minutes"] * 60; new = []
            if a not in self.all: return
            if isinstance(r, Refused): a.status = "refused"
            elif isinstance(r, Exception): a.status = "offline"
            else: new = a.take(r)
            if self.conf["mail_eager"] and a.fresh and time.monotonic() - a.came < SOON: a.due = min(a.due, a.looked + 30)  # likely to be read about now, and then the icon should go
            if new: self._news = [{**m, "account": a.address} for m in new]
            self.changed.emit()
            if new: self.announce()
        shown, primary = self.conf["mail_shown"], self.conf["gmail_primary"]; self.work.run(lambda: check(a.creds, shown, primary), done)
    @Slot()
    def read(self):
        """The tab is being looked at. What has been read elsewhere since should go, so it looks again."""
        if any(a.fresh for a in self.all):
            for a in self.all: a.fresh = set()
            self.changed.emit()
        for a in self.all:
            if time.monotonic() - a.looked > 20: a.due = 0.0
        self.tick()
    @Slot(str, str)
    def open(self, address, mid):
        a = next((a for a in self.all if a.address == address), None)
        if not a: return
        a.due = min(a.due, time.monotonic() + 15)  # by then it has been read
        if a.creds["host"] == "imap.gmail.com":  # Gmail can be sent straight to the message
            QDesktopServices.openUrl(QUrl("https://mail.google.com/mail/?" + urllib.parse.urlencode({"authuser": address}) + "#search/" + urllib.parse.quote(f"rfc822msgid:{mid}", safe="")))
        else: self.launch(mid)
    def announce(self): self.arrived.emit()
    def launch(self, mid): pass
