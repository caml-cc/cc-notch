"""What's playing right now, as four bar heights. The sound is measured and forgotten: nothing is kept, saved or sent."""
import array, cmath, math, threading
from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from core import prop

RATE, N = 8000, 256  # 16-bit mono, which is plenty for four bars; 31 looks a second
EDGES = (1, 5, 16, 45, 122)  # bass, low, middle, high: 31 to 3800 Hz
SPAN, QUIET = 10, -50  # decibels: the least a bar spans, so steady sound doesn't make it shake, and below which there's nothing to show

class Bands:
    """Heights from 0 to 1. Each bar spans its own recent quietest to loudest, so quiet music moves them too.
    Single looks at music jump about by several decibels, so they're averaged a little and the bars ease towards them; without that they vibrate."""
    MOODS = {"calm": (.3, .1), "normal": (.6, .2), "lively": (.9, .45)}  # how much of the way a bar goes at each look: up, down
    mood = "normal"
    HANN = [.5 - .5 * math.cos(2 * math.pi * i / N) for i in range(N)]
    ORDER = [int(f"{i:0{N.bit_length() - 1}b}"[::-1], 2) for i in range(N)]
    TURN = [cmath.exp(-2j * math.pi * i / N) for i in range(N // 2)]
    def __init__(self): self.power, self.low, self.high, self.now = [0.0] * 4, [None] * 4, [None] * 4, [0.0] * 4
    def spectrum(self, x):  # a plain FFT: half a percent of a core, and saves everyone installing numpy
        a, half = [x[i] * self.HANN[i] for i in self.ORDER], 1
        while half < N:
            turns = self.TURN[::N // (2 * half)]
            for i in range(0, N, 2 * half):
                for j, t in enumerate(turns, i): u, v = a[j], a[j + half] * t; a[j], a[j + half] = u + v, u - v
            half *= 2
        return a
    def feed(self, samples):
        s = self.spectrum(samples)
        for i in range(4):
            self.power[i] += (sum(abs(v) ** 2 for v in s[EDGES[i]:EDGES[i + 1]]) / (32768 * N / 4) ** 2 - self.power[i]) * .5
            db, to = 10 * math.log10(self.power[i] + 1e-12), 0.0
            if db > QUIET:
                low, high = (db, db) if self.low[i] is None else (self.low[i], self.high[i])
                self.low[i], self.high[i] = low, high = min(db, low + .02 * (db - low)), max(db, high - .02 * (high - db))
                to = (db - (low + high) / 2) / max(SPAN, high - low) + .5
            self.now[i] += (to - self.now[i]) * self.MOODS[self.mood][to <= self.now[i]]  # up quickly, down gently
        return list(self.now)

class SoundBase(QObject):
    """Listens only while the bars are on screen. Systems implement source(): an object with read(n) and close(), or None."""
    levels = Signal("QVariantList"); changed = Signal()
    came = Signal(int, object)  # from the listening thread: bar heights, or None at the end
    available = Property(bool, lambda s: s.can(), constant=True)
    def __init__(self):
        super().__init__(); self.want, self.turn, self.src, self._hearing = False, 0, None, False; self.came.connect(self.take)
        self.rest = QTimer(self, singleShot=True, interval=4000); self.rest.timeout.connect(self.stop)  # so a quick look at the notch doesn't restart it
        self.again = QTimer(self, singleShot=True, interval=3000); self.again.timeout.connect(lambda: self.want and self.start())
    hearing = prop(bool, "_hearing", changed)  # false until something is heard, for example without permission
    def can(self): return True
    def source(self): return None
    @Slot(bool)
    def listen(self, on):
        self.want = on
        if not on: self.again.stop(); self.rest.start()
        else:
            self.rest.stop()
            if not self.turn % 2: self.start()
    # turn is odd while listening, and every start and stop moves it on, so an old thread knows it's done
    def start(self): self.turn += 1 + self.turn % 2; threading.Thread(target=self.run, args=(self.turn,), daemon=True).start()
    def stop(self):
        self.turn += self.turn % 2; src, self.src = self.src, None
        if src: src.close()
        if self._hearing: self._hearing = False; self.changed.emit()
    def run(self, turn):
        src = None
        try:
            src = self.source(); bands = Bands(); self.src = src if turn == self.turn else None
            while src and turn == self.turn and len(b := src.read(2 * N)) == 2 * N:
                self.came.emit(turn, bands.feed(array.array("h", b)))
        except (OSError, ValueError): pass
        finally:
            if src: src.close(); getattr(src, "free", lambda: None)()
            self.came.emit(turn, None)
    def take(self, turn, levels):
        if turn != self.turn: return
        if levels is None:  # it ended by itself: try again if it had been working, for example after headphones were plugged in
            worked = self._hearing; self.stop()
            if worked and self.want: self.again.start()
            return
        if not self._hearing and any(levels): self._hearing = True; self.changed.emit()
        if self._hearing: self.levels.emit(levels)
