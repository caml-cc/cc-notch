"""The bars' sound: measuring it, and listening only while it's wanted."""
import array, math, queue, random, sys, unittest
from test_core import Base, core, until
import sound

def tone(hz, loud, n=sound.N): return array.array("h", (int(loud * math.sin(2 * math.pi * hz * i / sound.RATE)) for i in range(n)))

class Tap:
    """Stands in for the recorder."""
    def __init__(self): self.q, self.closed = queue.Queue(), False
    def read(self, n): return self.q.get()
    def close(self): self.closed = True; self.q.put(b"")
class Sound(sound.SoundBase):
    def __init__(self): super().__init__(); self.taps = []
    def source(self): self.taps.append(Tap()); return self.taps[-1]

class BandsTest(unittest.TestCase):
    def after(self, b, samples, times):
        for _ in range(times): v = b.feed(samples)
        return v
    def test_each_pitch_moves_its_own_bar(self):
        chord = [sum(x) for x in zip(*(tone(hz, 300) for hz in (80, 300, 900, 2500)))]
        for i, hz in enumerate((80, 300, 900, 2500)):
            b = sound.Bands(); self.after(b, chord, 40); v = self.after(b, [x + y for x, y in zip(chord, tone(hz, 9000))], 5); self.assertEqual(v.index(max(v)), i, (hz, v)); self.assertGreater(v[i], .85)
    def test_quiet_music_counts_and_silence_does_not(self):
        b = sound.Bands(); self.assertEqual(b.feed(tone(80, 0)), [0] * 4); self.after(b, tone(80, 9000), 30); self.after(b, tone(80, 300), 300)
        low = self.after(b, tone(80, 150), 9)[0]; self.assertGreater(self.after(b, tone(80, 600), 4)[0], low + .4); self.assertLess(max(self.after(b, tone(80, 0), 50)), .01)
    def test_bars_do_not_vibrate(self):
        rnd = random.Random(1); b = sound.Bands(); rows = [b.feed([rnd.gauss(0, 3000) for _ in range(sound.N)]) for _ in range(400)][90:]  # ten seconds of steady hiss
        for bar in zip(*rows):
            turns, way, end = 0, 0, bar[0]
            for v in bar:
                if (v - end) * way >= 0 and v != end: way, end = way or (1 if v > end else -1), v
                elif abs(v - end) > .08: turns, way, end = turns + 1, -way, v  # a pixel the other way
            self.assertLess(turns / 10, 5)

class ListeningTest(Base):
    def test_listens_only_while_wanted(self):
        s = Sound(); s.rest.setInterval(60); got = []; s.levels.connect(got.append); s.listen(False); s.listen(True); until(lambda: s.taps); t = s.taps[0]
        t.q.put(tone(80, 0).tobytes()); t.q.put(tone(80, 9000).tobytes()); until(lambda: got); self.assertTrue(s.hearing); self.assertEqual(len(got), 1)
        s.listen(False); s.listen(True); self.assertFalse(t.closed); self.assertEqual(len(s.taps), 1)  # a quick look changes nothing
        s.listen(False); until(lambda: t.closed); self.assertFalse(s.hearing); s.listen(True); until(lambda: len(s.taps) == 2); s.stop()
    def test_comes_back_only_if_it_had_worked(self):
        s = Sound(); s.again.setInterval(30); s.listen(True); until(lambda: s.taps); s.taps[0].q.put(tone(80, 9000).tobytes()); until(lambda: s.hearing); s.taps[0].q.put(b""); until(lambda: len(s.taps) == 2)
        s.taps[1].q.put(b""); until(lambda: not s.turn % 2); self.assertFalse(s.again.isActive())

if __name__ == "__main__": unittest.main()
