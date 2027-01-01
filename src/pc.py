"""Looking after the computer: night light, turbo for games and screen recording, in the controls tab. The systems do the work (night(), turbo(), record() in plat_*.py); this keeps what was there before in before.json, so turning off, or uninstalling, puts it back."""
from PySide6.QtCore import Property, QObject, Signal, Slot
import core

class PC(QObject):
    changed = Signal()
    def __init__(self, work, system):
        super().__init__(); self.work, self.system = work, system; self._night = self._turbo = None; self.busy = set()
        self.kept = core.read_json(core.STATE / "before.json", {}) if isinstance(core.read_json(core.STATE / "before.json", {}), dict) else {}
        for what in ("night", "turbo"):
            if hasattr(system, what): self.work.run(lambda w=what: getattr(system, w)(None, self.kept.get(w)), lambda r, w=what: self.got(w, r))
    def got(self, what, r):
        self.busy.discard(what)
        if not isinstance(r, Exception): setattr(self, "_" + what, r)
        self.changed.emit()
    # None where the system can't; Windows' night light opens its settings, so it's never shown as on
    nightLight = Property(bool, lambda s: bool(s._night), notify=changed); hasNight = Property(bool, lambda s: s._night is not None, notify=changed)
    turbo = Property(bool, lambda s: bool(s._turbo), notify=changed); hasTurbo = Property(bool, lambda s: s._turbo is not None, notify=changed)
    canRecord = Property(bool, lambda s: hasattr(s.system, "record"), constant=True)
    def flip(self, what):
        if what in self.busy or not hasattr(self.system, what): return
        self.busy.add(what); on = not getattr(self, "_" + what); get = getattr(self.system, what + "_before", None)
        def go():
            if on and get: self.kept[what] = get(); core.write_private(core.STATE / "before.json", self.kept)  # to put back
            r = getattr(self.system, what)(on, self.kept.get(what))
            if not on: self.kept.pop(what, None); core.write_private(core.STATE / "before.json", self.kept)
            elif what == "night" and self.system.__name__ == "plat_mac": self.kept[what] = True; core.write_private(core.STATE / "before.json", self.kept)
            return r
        self.work.run(go, lambda r: self.got(what, r))
    @Slot()
    def toggleNight(self): self.flip("night")
    @Slot()
    def toggleTurbo(self): self.flip("turbo")
    @Slot()
    def record(self): self.work.run(self.system.record, lambda r: None)
