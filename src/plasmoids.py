"""The widgets as Plasma knows them. `plasmoids.py install` and `plasmoids.py remove` are what install.sh runs; without Qt, so that removing always works."""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = {  # name, what it does, icon
    "music": ("Music", "What's playing, with the lyric and the buttons", "view-media-track"),
    "cover": ("Music Square", "What's playing, on its cover, with the buttons", "view-media-track"),
    "song": ("Music Big", "What's playing, with the lyric large", "view-media-track"),
    "call": ("Call", "Who is in your Discord call, mute and deafen", "call-start"),
    "focus": ("Focus", "The focus timer", "chronometer"),
    "todo": ("To-do", "Your to-do list", "view-task"),
    "messages": ("Messages", "Recent chat messages", "dialog-messages"),
    "calendar": ("Calendar", "What's coming up in your calendars", "view-calendar"),
    "mail": ("Mail", "Your unread mail", "mail-message"),
    "clock": ("Clock", "The time, the date and the weather", "weather-few-clouds"),
    "habits": ("Habits", "A heart for every day you did it", "emblem-favorite"),
    "photos": ("Photos", "Your own pictures, as little prints", "image-x-generic"),
    "countdown": ("Countdown", "Days until the trip, the exam or the birthday", "hourglass"),
    "water": ("Water", "Glasses of water today", "drop"),
    "moon": ("Moon", "Tonight's moon", "moon"),
}
RETIRED = ("notes", "reading", "board")  # widgets there used to be, taken out when installing
ID = "com.circuitcamel.ccnotch."
DRAWN = ("Card.qml", "DotClock.qml", "Glyph.qml")

def build():
    """A name for this version of the drawing. Plasma keeps a QML file it has loaded until it starts again, even after the file changes,
    so each version is also put in a folder of its own, v<build>, and main.qml loads from the one the notch names."""
    h = hashlib.sha256()
    for f in DRAWN: h.update((HERE / "ui" / f).read_bytes())
    return h.hexdigest()[:12]

def write(folder):
    """One folder for each widget, the way Plasma wants them."""
    made = []
    for kind, (name, about, icon) in KINDS.items():
        to = Path(folder) / (ID + kind); ui = to / "contents" / "ui"; ui.mkdir(parents=True)
        (ui / ("v" + build())).mkdir()
        for f in DRAWN: shutil.copy(HERE / "ui" / f, ui / f); shutil.copy(HERE / "ui" / f, ui / ("v" + build()) / f)
        (ui / "main.qml").write_text((HERE / "ui" / "plasma" / "main.qml").read_text("utf-8").replace("@KIND@", kind), "utf-8")
        (to / "metadata.json").write_text(json.dumps({"KPackageStructure": "Plasma/Applet", "X-Plasma-API-Minimum-Version": "6.0", "KPlugin": {
            "Id": ID + kind, "Name": f"cc-notch {name}", "Description": about, "Icon": icon, "Category": "Multimedia" if kind in ("music", "cover", "song") else "Online Services" if kind in ("call", "messages", "mail") else "Date and Time", "License": "GPL-3.0-or-later", "Version": "1.0." + str(int(build()[:7], 16))}}, indent=2), "utf-8")
        made.append(to)
    return made

def tool(*a): return subprocess.run(["kpackagetool6", "--type", "Plasma/Applet", *a], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
def home(): return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "plasma" / "plasmoids"

def install():
    """Returns whether Plasma is now running older ones, which it keeps until it starts again. Only main.qml counts: the card is loaded
    anew from its own folder."""
    if not shutil.which("kpackagetool6"): raise OSError("kpackagetool6 is missing")
    stale = False
    for kind in RETIRED:
        if (home() / (ID + kind)).is_dir(): tool("--remove", ID + kind) or shutil.rmtree(home() / (ID + kind), ignore_errors=True)
    with tempfile.TemporaryDirectory() as t:
        for made in write(t):
            there = home() / made.name; had = there.is_dir(); main = there / "contents/ui/main.qml"
            if had and same(made, there): continue
            kept = had and main.is_file() and main.read_bytes() == (made / "contents/ui/main.qml").read_bytes()
            if not tool("--upgrade" if had else "--install", str(made)): raise OSError(f"Plasma didn't take {made.name}")
            stale |= had and not kept
    return stale

def same(a, b):
    def all_(d): return {str(p.relative_to(d)): p.read_bytes() for p in d.rglob("*") if p.is_file()}
    return all_(a) == all_(b)

def remove():
    for kind in (*KINDS, *RETIRED):
        there = home() / (ID + kind)
        if there.is_dir() and not (shutil.which("kpackagetool6") and tool("--remove", ID + kind)): shutil.rmtree(there)

if __name__ == "__main__":
    if sys.argv[1:] == ["remove"]: remove()
    elif sys.argv[1:] == ["install"]:
        try:
            if install(): print("The desktop widgets were updated. Ones already on the desktop change after the next login; after that, updates show at once.")
        except OSError as e: print(f"The desktop widgets weren't installed: {e}. The notch works without them.")
    else: sys.exit("use: plasmoids.py install | remove")
