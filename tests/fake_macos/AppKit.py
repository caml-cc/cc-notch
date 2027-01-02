"""Just enough of AppKit to run plat_mac.py's logic on other systems. Shaped like a MacBook Air with a camera housing."""
from types import SimpleNamespace as N
NSApplicationActivationPolicyAccessory = 1; NSMainMenuWindowLevel = 24; NSPasteboardTypeString = "public.utf8-plain-text"
NSWindowCollectionBehaviorCanJoinAllSpaces, NSWindowCollectionBehaviorStationary, NSWindowCollectionBehaviorIgnoresCycle, NSWindowCollectionBehaviorFullScreenAuxiliary = 1, 16, 64, 256
NSWindowStyleMaskNonactivatingPanel, NSWindowStyleMaskTitled = 128, 1
def rect(x, y, w, h): return N(origin=N(x=x, y=y), size=N(width=w, height=h))
class Screen:
    def frame(s): return rect(0, 0, 1470, 956)
    def safeAreaInsets(s): return N(top=32)
    def auxiliaryTopLeftArea(s): return rect(0, 924, 645, 32)
    def auxiliaryTopRightArea(s): return rect(825, 924, 645, 32)
    def localizedName(s): return "Built-in"
class NSScreen: screens = staticmethod(lambda: [Screen()])
class NSEvent:
    buttons = 0; pressedMouseButtons = classmethod(lambda c: c.buttons)
    at = (0, 0); mouseLocation = classmethod(lambda c: N(x=c.at[0], y=c.at[1]))
class NSRunningApplication:
    open_apps = set(); runningApplicationsWithBundleIdentifier_ = classmethod(lambda c, b: [1] if b in c.open_apps else [])
class NSWorkspace:
    front = None  # a pretend app: N(bundleIdentifier=..., processIdentifier=...)
    @classmethod
    def sharedWorkspace(c): return N(frontmostApplication=lambda: c.front)
class Board:
    def __init__(s): s.n, s.text, s.kinds = 0, None, []
    def put(s, text, *kinds): s.n += 1; s.text, s.kinds = text, [NSPasteboardTypeString, *kinds]
    def changeCount(s): return s.n
    def types(s): return s.kinds
    def stringForType_(s, t): return s.text
    def clearContents(s): s.n += 1; s.text, s.kinds = None, []
    def setString_forType_(s, text, t): s.put(text)
class NSPasteboard: board = Board(); generalPasteboard = classmethod(lambda c: c.board)
class App: active = False; setActivationPolicy_ = lambda s, p: None; isActive = lambda s: s.active
class NSCursor:
    shape = "text"; arrowCursor = classmethod(lambda c: c())
    def set(s): NSCursor.shape = "arrow"
class NSApplication: sharedApplication = staticmethod(App)
class Window:
    def __init__(s): s.f, s.ignore = rect(5, 5, 680, 492), None
    def styleMask(s): return 0
    def frame(s): return s.f
    def setFrame_display_(s, f, d): s.f = f
    def setIgnoresMouseEvents_(s, v): s.ignore = v
    def __getattr__(s, name): return lambda *a: None
class NSPanel(Window):
    did = []
    @classmethod
    def alloc(c): return c()
    def initWithContentRect_styleMask_backing_defer_(s, *a): return s
    def makeKeyWindow(s): s.did.append("take")
    def orderOut_(s, x): s.did.append("leave")
