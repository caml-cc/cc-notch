"""Night light in the controls tab. The systems do the work (night() in plat_*.py); this keeps what was there before in before.json, so turning it off, or uninstalling, puts it back."""
from PySide6.QtCore import Property, QObject, Signal, Slot
import core

class PC(QObject):
    changed = Signal()
    def __init__(self, work, system):
        super().__init__(); self.work, self.system = work, system; self._night = None; self.busy = False
        kept = core.read_json(core.STATE / "before.json", {}); self.kept = kept if isinstance(kept, dict) else {}
        self.refresh()
    def got(self, r):
        self.busy = False
        if not isinstance(r, Exception): self._night = r
        self.changed.emit()
    nightLight = Property(bool, lambda s: bool(s._night), notify=changed); hasNight = Property(bool, lambda s: s._night is not None, notify=changed)  # None where the system can't
    @Slot()
    def refresh(self):
        """How it is now, which Plasma's own switch may have changed since."""
        if hasattr(self.system, "night") and not self.busy: self.work.run(lambda: self.system.night(None, self.kept.get("night")), lambda r: self.busy or self.got(r))
    @Slot()
    def toggleNight(self):
        if self.busy or self._night is None: return  # not read yet, or the system has none
        self.busy = True; on = not self._night; get = getattr(self.system, "night_before", None)
        def go():
            if on and get and "night" not in self.kept: self.kept["night"] = get(); core.write_private(core.STATE / "before.json", self.kept)  # to put back
            r = self.system.night(on, self.kept.get("night"))
            if not on: self.kept.pop("night", None); core.write_private(core.STATE / "before.json", self.kept)
            elif self.system.__name__ == "plat_mac": self.kept["night"] = True; core.write_private(core.STATE / "before.json", self.kept)
            return r
        self.work.run(go, self.got)
