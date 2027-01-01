"""Just enough Windows for plat_win: a few window calls, and the media and notification parts of winrt."""
import ctypes, sys
from datetime import timedelta
from types import ModuleType, SimpleNamespace as N

calls = {}  # by name; anything else answers 0
class Call:
    restype = argtypes = None
    def __init__(self, name): self.name = name
    def __call__(self, *a): return calls.get(self.name, lambda *a: 0)(*a)
class Dll:
    def __init__(self, name): self.made = {}
    def __getattr__(self, name): return self.made.setdefault(name, Call(name))
ctypes.WinDLL = Dll

async def soon(x): return x
class Session:
    source_app_user_model_id = "Player"
    def __init__(self, title="Night Drive", status=4, at=10, stamp=None): self.title, self.status, self.at, self.stamp, self.asked = title, status, at, stamp, []
    def get_playback_info(self): return N(playback_status=self.status)
    def try_get_media_properties_async(self): return soon(N(title=self.title, artist="Example Artist", album_artist="", thumbnail=None))
    def get_timeline_properties(self): return N(start_time=timedelta(0), end_time=timedelta(seconds=200), position=timedelta(seconds=self.at), last_updated_time=self.stamp)
    def try_toggle_play_pause_async(self): self.asked.append("toggle"); return soon(True)
    def try_skip_next_async(self): self.asked.append("next"); return soon(True)
    def try_skip_previous_async(self): self.asked.append("previous"); return soon(True)
    def try_change_playback_position_async(self, ticks): self.asked.append(ticks); return soon(True)
class Manager:
    sessions, current = [], None
    @classmethod
    def request_async(cls): return soon(cls())
    def get_sessions(self): return self.sessions
    def get_current_session(self): return self.current
class Listener:
    allowed, toasts = 1, []
    def request_access_async(self): return soon(self.allowed)
    def get_notifications_async(self, kinds): return soon(list(self.toasts))
Listener.current = Listener()
def toast(i, app, *texts): return N(id=i, app_info=N(display_info=N(display_name=app), app_user_model_id=f"{app}.App"), notification=N(visual=N(get_binding=lambda kind: N(get_text_elements=lambda: [N(text=t) for t in texts]))))

def module(name, **has):
    m = ModuleType(name); m.__dict__.update(has); m.__path__ = []; sys.modules[name] = m
for n in ("winrt", "winrt.windows", "winrt.windows.media", "winrt.windows.ui"): module(n)
module("winrt.runtime", ApartmentType=N(MULTI_THREADED=1), init_apartment=lambda kind: None)
module("winrt.windows.media.control", GlobalSystemMediaTransportControlsSessionManager=Manager)
module("winrt.windows.ui.notifications", KnownNotificationBindings=N(toast_generic="ToastGeneric"), NotificationKinds=N(TOAST=1))
module("winrt.windows.ui.notifications.management", UserNotificationListener=Listener, UserNotificationListenerAccessStatus=N(ALLOWED=1))
