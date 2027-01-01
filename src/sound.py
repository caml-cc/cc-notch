"""What's playing right now, as four bar heights. The sound is measured and forgotten: nothing is kept, saved or sent."""
import array, cmath, math, threading
from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from core import prop

RATE, N = 8000, 256  # 16-bit mono, which is plenty for four bars; 31 looks a second
EDGES = (1, 5, 16, 45, 122)  # bass, low, middle, high: 31 to 3800 Hz
RANGE, QUIET = 24, -50  # decibels: what a bar spans, and below which it isn't worth showing

class Bands:
    """Heights from 0 to 1. Each bar is measured against its own recent loudest, so quiet music moves them too."""
    HANN = [.5 - .5 * math.cos(2 * math.pi * i / N) for i in range(N)]
    ORDER = [int(f"{i:0{N.bit_length() - 1}b}"[::-1], 2) for i in range(N)]
    TURN = [cmath.exp(-2j * math.pi * i / N) for i in range(N // 2)]
    def __init__(self): self.top, self.now = [QUIET] * 4, [0.0] * 4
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
            db = 10 * math.log10(sum(abs(v) ** 2 for v in s[EDGES[i]:EDGES[i + 1]]) / (32768 * N / 4) ** 2 + 1e-12)
            self.top[i] = max(QUIET, db, self.top[i] - .08)
            self.now[i] = max(0.0, min(1.0, 1 - (self.top[i] - db) / RANGE), self.now[i] - .14)  # up at once, down gently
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
            if src: src.close()
            self.came.emit(turn, None)
    def take(self, turn, levels):
        if turn != self.turn: return
        if levels is None:  # it ended by itself: try again if it had been working, for example after headphones were plugged in
            worked = self._hearing; self.stop()
            if worked and self.want: self.again.start()
            return
        if not self._hearing and any(levels): self._hearing = True; self.changed.emit()
        if self._hearing: self.levels.emit(levels)
