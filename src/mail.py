"""New mail over IMAP. Only ever looks: messages aren't marked read, moved or changed, and nothing is stored on disk."""
import email, email.policy, email.utils, getpass, imaplib, re, ssl, sys, time, urllib.parse
from datetime import datetime
from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
import core
from core import prop

HOSTS = {"gmail.com": "imap.gmail.com", "googlemail.com": "imap.gmail.com", "icloud.com": "imap.mail.me.com", "me.com": "imap.mail.me.com", "mac.com": "imap.mail.me.com",
         "yahoo.com": "imap.mail.yahoo.com", "fastmail.com": "imap.fastmail.com", "aol.com": "imap.aol.com", "gmx.com": "imap.gmx.com", "zoho.com": "imap.zoho.com"}
MICROSOFT = ("outlook.com", "hotmail.com", "live.com", "msn.com")
SHOWN = 20

class Refused(Exception): """The server turned the sign-in down."""

def setup():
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
    core.write_private(core.CONF / "mail.json", creds)
    print("\nIt works. Saved, readable only by you. The notch picks it up within a few seconds.")

def connect(host):
    name, _, port = host.partition(":")
    return imaplib.IMAP4_SSL(name, int(port or 993), ssl_context=ssl.create_default_context(), timeout=20)  # without a context, imaplib would accept any certificate

def check(creds):
    """Runs on a worker thread. Returns the newest messages, how many are unread, and the mailbox's id."""
    box = connect(creds["host"])
    try:
        try: box.login(creds["address"], creds["password"])
        except imaplib.IMAP4.abort: raise
        except imaplib.IMAP4.error: raise Refused from None  # the server's own words can include the address
        ok, count = box.select("INBOX", readonly=True)
        if ok != "OK": raise OSError("no inbox")
        total = int(count[0] or 0); box_id = (box.response("UIDVALIDITY")[1] or [b""])[0]
        unread = len((box.search(None, "UNSEEN")[1][0] or b"").split())
        rows = box.fetch(f"{max(1, total - SHOWN + 1)}:{total}", "(UID FLAGS INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID)])")[1] if total else []
        return {"items": parse(rows), "unread": unread, "box": box_id}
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
                      "new": rb"\Seen" not in about, "time": stamp(time.mktime(when)) if when else ""})
    return sorted(found, key=lambda m: -m["uid"])

def stamp(t):
    d = datetime.fromtimestamp(t); return d.strftime("%H:%M") if d.date() == datetime.now().date() else f"{d.day} {d:%b}"

class MailBase(QObject):
    """What the notch shows. Systems fill in launch() and, where there's a Do Not Disturb to respect, announce()."""
    changed = Signal(); arrived = Signal()
    def __init__(self, work, conf):
        super().__init__(); self.work, self.conf = work, conf
        self._status, self._address, self._items, self._unread, self._fresh, self._busy = "setup", "", [], 0, 0, False
        self.creds, self.top, self.box, self.due = {}, None, None, 0.0
        self.timer = QTimer(self, interval=5000); self.timer.timeout.connect(self.tick); self.timer.start(); QTimer.singleShot(0, self.tick)
    status = prop(str, "_status", changed)      # setup, checking, ready, refused, offline
    address = prop(str, "_address", changed); busy = prop(bool, "_busy", changed)
    items = prop("QVariantList", "_items", changed)
    unread = prop(int, "_unread", changed)      # in the inbox
    fresh = prop(int, "_fresh", changed)        # arrived since the tab was last looked at

    def tick(self):
        if "mail" in self.conf["hidden_tabs"]: return
        creds = core.read_json(core.CONF / "mail.json", {})
        if not isinstance(creds, dict) or not all(isinstance(creds.get(k), str) and creds[k] for k in ("address", "host", "password")): creds = {}
        if creds != self.creds:  # signed in, out, or to another account
            self.creds, self.top, self.box, self.due = creds, None, None, 0.0
            self._status, self._address, self._items, self._unread, self._fresh = "checking" if creds else "setup", creds.get("address", ""), [], 0, 0; self.changed.emit()
        # after a refusal, wait to be asked: repeated bad sign-ins can lock an account
        if creds and not self._busy and self._status != "refused" and time.monotonic() >= self.due: self.look()
    @Slot()
    def checkNow(self):
        self.tick()
        if self.creds and not self._busy: self.look()
    def look(self):
        creds = self.creds; self._busy = True; self.changed.emit()
        def done(r):
            self._busy = False; self.due = time.monotonic() + self.conf["mail_minutes"] * 60
            if creds != self.creds: self.due = 0.0
            elif isinstance(r, Refused): self._status = "refused"
            elif isinstance(r, Exception): self._status = "offline"
            else: self.take(r)
            self.changed.emit()
        self.work.run(lambda: check(creds), done)
    def take(self, r):
        if r["box"] != self.box: self.box, self.top = r["box"], None  # the server renumbered everything
        new = [m for m in r["items"] if m["new"] and self.top is not None and m["uid"] > self.top]
        self.top = max([self.top or 0] + [m["uid"] for m in r["items"]])
        self._status, self._items, self._unread = "ready", r["items"], r["unread"]
        self._fresh = min(self._fresh + len(new), self._unread)
        if new: self.changed.emit(); self.announce()
    @Slot()
    def read(self):
        if self._fresh: self._fresh = 0; self.changed.emit()
    @Slot(str)
    def open(self, mid):
        if self.creds.get("host") == "imap.gmail.com":  # Gmail can be sent straight to the message
            QDesktopServices.openUrl(QUrl("https://mail.google.com/mail/?" + urllib.parse.urlencode({"authuser": self._address}) + "#search/" + urllib.parse.quote(f"rfc822msgid:{mid}", safe="")))
        else: self.launch(mid)
    def announce(self): self.arrived.emit()
    def launch(self, mid): pass
