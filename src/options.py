"""Every setting under Settings > Advanced, in the order shown. The menu, the limits and the reset buttons are all made from this.
Kinds: flip (on or off), slide (a number), pick (a few choices), step (many choices, one at a time), hue (a colour, saved into another setting), order (the tabs)."""
import sys

HERE = {"darwin": "mac", "win32": "windows"}.get(sys.platform, "linux"); MAC = HERE == "mac"
def flip(key, default, label, note="", **k): return {"key": key, "kind": "flip", "default": default, "label": label, "note": note, **k}
def slide(key, default, label, low, high, by=1, unit="", note="", **k): return {"key": key, "kind": "slide", "default": default, "label": label, "low": low, "high": high, "by": by, "unit": unit, "note": note, **k}
def pick(key, default, label, options, note="", **k): return {"key": key, "kind": "pick", "default": default, "label": label, "options": options, "note": note, **k}
def step(key, default, label, options, note="", **k): return {**pick(key, default, label, options, note, **k), "kind": "step"}

TABS = [["Call", "call"], ["Music", "music"], ["Focus", "focus"], ["To-do", "todo"], ["Messages", "messages"], ["Mail", "mail"], ["Calendar", "calendar"], ["Clipboard", "clipboard"], ["Shelf", "shelf"], ["Controls", "controls"], ["Tools", "tools"]]
FONTS = [["Default", ""]] + [[f, f] for f in {"mac": ("Helvetica Neue", "Avenir Next", "Futura", "Georgia", "Menlo"), "windows": ("Segoe UI", "Bahnschrift", "Calibri", "Georgia", "Consolas"), "linux": ("Inter", "Noto Sans", "Noto Serif", "Adwaita Sans", "Hack")}[HERE]]
CHIMES = [[n, n if n != "Default" else ""] for n in {"mac": ("Default", "Ping", "Hero", "Submarine", "Blow", "Funk", "Purr", "Tink"), "windows": ("Default", "chord", "ding", "notify", "tada", "Alarm01", "Alarm05", "Ring03"), "linux": ("Default", "bell", "message", "alarm-clock-elapsed", "service-login", "dialog-information")}[HERE]]

# only: the systems it's for. pill: only for a notch that isn't around a camera housing; wrap: only for one that is.
GROUPS = [
    ("Size", [
        slide("open_width", 580, "Width when open", 560, 640, 5, "px"),
        slide("list_height", 230, "Longest list", 150, 350, 10, "px", "How tall the open notch may get before a list scrolls"),
        slide("closed_width", 150, "Least width closed", 60, 400, 5, "px", pill=True),
        slide("closed_height", 34, "Height when closed", 24, 50, 1, "px", pill=True),
        slide("peek_width", 470, "Width of drop-downs", 380, 600, 5, "px"),
        slide("text_limit", 340, "Longest song text", 100, 480, 10, "px", pill=True),
        slide("wing_text", 130, "Longest song text", 60, 150, 5, "px", wrap=True),
        slide("corner_open", 30, "Corners when open", 6, 44, 1, "px"),
        slide("corner_closed", 13, "Corners when closed", 0, 25, 1, "px"),
        slide("flare", 14, "Flare into the edge", 0, 24, 1, "px", "The curve where the notch meets the edge of the screen"),
    ]),
    ("Colour", [
        {"key": "accent", "kind": "hue", "default": "", "label": "Accent, any colour", "note": "", "shared": True},
        pick("glow_from", "tabs", "Light in the corner", [["Each tab's", "tabs"], ["Accent", "accent"]]),
        flip("glow_cover", True, "Light from the cover", "On the music tab, the light takes the album cover's colour"),
        slide("glow", 100, "Strength of the light", 0, 150, 5, "%"),
        slide("solid", 100, "How solid it is", 40, 100, 5, "%", "Less lets the screen behind show through", pill=True),
        slide("contrast", 100, "Rows and buttons", 50, 250, 10, "%", "How much they stand out from the black"),
        pick("bars_colour", "white", "Sound bars", [["White", "white"], ["Cover", "cover"], ["Accent", "accent"]]),
        step("font", "", "Font", FONTS, "config.json takes the name of any installed font", free=True),
    ]),
    ("Motion", [
        slide("motion", 100, "Length of animations", 0, 250, 10, "%", "0 turns them off; more is slower"),
        pick("curve", "smooth", "Opening and closing", [["Smooth", "smooth"], ["Soft", "soft"], ["Springy", "springy"]]),
        pick("bars_mood", "normal", "Sound bars", [["Calm", "calm"], ["Normal", "normal"], ["Lively", "lively"]], "When they follow the sound"),
    ]),
    ("Opening", [
        pick("open_on", "hover", "Opens on", [["Hover", "hover"], ["Click", "click"]]),
        slide("open_delay", 110, "Wait before opening", 0, 2000, 10, "ms", "When it opens on hover", shared=True),
        slide("close_delay", 380, "Wait before closing", 0, 4000, 20, "ms", shared=True),
        step("start_tab", "", "Opens with", [["The last tab", ""]] + TABS),
        flip("call_first", True, "Calls come first", "Goes to the call tab when you join one"),
        {"key": "tab_order", "kind": "order", "default": [], "label": "Order of the tabs", "note": "Press a tab, then move it with the arrows"},
    ]),
    ("Closed", [
        flip("hide_idle", False, "Hide when nothing's on", "Leaves a thin line at the edge to hover over", pill=True),
        flip("tuck_apps", False, "Tuck away over apps", "Only a thin line while an app is in front, except in a call. The desktop brings it back", pill=True),
        pick("song_text", "auto", "Song", [["Auto", "auto"], ["Title", "title"], ["+ Artist", "both"], ["None", "none"]], "Auto shows " + ("no title" if MAC else "the title") + ". For lyrics, see Look"),
        flip("show_cover", True, "Album cover"),
        flip("show_bars", True, "Sound bars"),
        flip("message_icon", True, "Icon for new messages", only=("linux", "windows")),
        flip("mail_icon", True, "Icon for new mail"),
        flip("call_faces", True, "Who's in the call", "Their pictures, with a ring around whoever speaks"),
        slide("call_faces_most", 4, "Pictures at most", 1, 6 if MAC else 10, 1, "", "The rest become a number"),
        flip("call_name", True, "Name of the call"),
        flip("focus_time", True, "Time left to focus", "Off leaves only the ring"),
        pick("clock_hours", "auto", "Clock", [["Auto", "auto"], ["24 h", "24"], ["12 h", "12"]], pill=True),
        flip("clock_seconds", False, "Seconds", pill=True),
        flip("clock_date", False, "Day and date", pill=True),
    ]),
    ("Music", [
        slide("lyric_shift", 250, "Lyrics come early by", -3000, 3000, 50, "ms", "More if they're behind the singing, less if they're ahead"),
        slide("lyric_size", 17, "Size of lyrics", 13, 20, 1, "px"),
        flip("lyric_next", True, "Show the line after"),
    ]),
    ("Alerts", [
        slide("peek_seconds", 5, "Stay down for", 1, 60, 1, "s", shared=True),
        flip("peek_private", False, "Keep the words private", "Messages and mail say only who they're from, and events only when"),
        flip("respect_dnd", True, "Respect Do Not Disturb", "Messages, mail and events don't drop down while it's on", only=("linux",)),
        flip("focus_peek", True, "Drop down when focus ends"),
        step("focus_chime", "", "Sound when focus ends", CHIMES, "Plays as you choose"),
        flip("link_peek", True, "Drop down for links", "When a link is copied or an upload fails"),
    ]),
    ("Content", [
        slide("focus_minutes", 25, "Focus for", 1, 180, 1, "min", shared=True),
        flip("focus_sprints", False, "Short sprints", "For ADHD: short bursts with a break after each, over and over, until you stop it"),
        slide("sprint_minutes", 10, "Sprints last", 3, 30, 1, "min"),
        slide("sprint_break", 3, "Breaks between them", 1, 15, 1, "min"),
        step("focus_choices", "15 25 45 60", "Focus buttons", [[c.replace(" ", ", "), c] for c in ("15 25 45 60", "5 10 15 20", "10 20 30 40", "25 50 75 90", "30 60 90 120")]),
        slide("mail_minutes", 2, "Check mail every", 1, 60, 1, "min", shared=True),
        slide("mail_shown", 20, "Mail per account", 5, 50, 5, "", "The newest unread ones"),
        flip("mail_eager", True, "Check more after new mail", "Every 30 seconds for five minutes, so the icon goes once it's read"),
        flip("gmail_primary", False, "Gmail: only Primary", "Leaves out Promotions, Social, Updates and Forums"),
        slide("calendar_days", 14, "Calendar looks ahead", 1, 90, 1, "days"),
        slide("calendar_minutes", 15, "Check calendars every", 5, 120, 5, "min", shared=True),
        slide("message_keep", 30, "Messages kept", 5, 100, 5, only=("linux", "windows")),
        slide("message_lines", 3, "Lines per message", 1, 10, 1, only=("linux", "windows")),
        slide("clip_keep", 24, "Clipboard entries", 5, 100, 1, "", "Up to what Klipper itself keeps" if HERE == "linux" else ""),
        slide("shots_keep", 5, "Screenshots kept", 1, 30, 1, "", "On the shelf. Older ones only leave it, the files stay"),
        flip("shelf_pictures", True, "Show pictures on the shelf", "Off shows an icon instead"),
    ]),
    ("Widgets", [
        flip("weather", True, "Weather on the clock", "For the place set with: cc-notch weather <town>. From open-meteo.com"),
        pick("weather_units", "auto", "Temperature", [["Auto", "auto"], ["°C", "c"], ["°F", "f"]]),
        slide("water_goal", 8, "Glasses of water a day", 2, 16, 1),
        flip("book_covers", True, "Find book covers", "Looks up the title at openlibrary.org when you add a book"),
    ]),
]
ROWS = [r for _, rows in GROUPS for r in rows]

def fits(r):
    """A test for whether a value can be used for this setting."""
    if r["kind"] == "slide": return lambda v: r["low"] <= v <= r["high"]
    if r["kind"] == "order": return lambda v: all(isinstance(x, str) for x in v)
    if r["kind"] in ("pick", "step") and not r.get("free"): return lambda v: v in [o[1] for o in r["options"]]
    return lambda v: True
# those marked shared are also on the other pages, and core.py has their defaults and limits
DEFAULTS = {r["key"]: r["default"] for r in ROWS if not r.get("shared")}
ALLOWED = {r["key"]: fits(r) for r in ROWS if not r.get("shared")}
def menu(): return [{"name": n, "rows": [r for r in rows if HERE in r.get("only", (HERE,))]} for n, rows in GROUPS]
