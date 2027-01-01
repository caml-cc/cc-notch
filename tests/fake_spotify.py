"""A pretend Spotify for plat_mac.Music, ten times faster than life. For a while after every skip it gives bad answers while it keeps on playing, as the real one does."""
import random, re, threading, time

class Spotify:
    def __init__(self, seed, settle=.15):
        self.rnd, self.settle, self.lock = random.Random(seed), settle, threading.Lock()
        self.playing, self.track, self.base, self.at, self.upset, self.inside, self.most = True, 1, 5.0, time.monotonic(), 0, 0, 0
    def position(self): return self.base + (time.monotonic() - self.at if self.playing else 0)
    def move(self, to): self.base, self.at = to, time.monotonic()
    def run(self, text):
        """What osascript would do with this text."""
        with self.lock: self.inside += 1; self.most = max(self.most, self.inside)
        try: time.sleep(self.rnd.uniform(.005, .03)); return self.answer(text)
        finally:
            with self.lock: self.inside -= 1
    def answer(self, text):
        now = time.monotonic()
        if m := re.search(r"set player position to ([\d.]+)", text): self.move(float(m[1])); self.upset = now + self.settle; return ""
        if "next track" in text or "previous track" in text: self.track += 1 if "next" in text else -1; self.move(0); self.upset = now + self.settle; return ""
        if "playpause" in text: self.move(self.position()); self.playing = not self.playing; return ""
        state = "playing" if self.playing else "paused"
        if now < self.upset:
            how = self.rnd.randrange(5)
            if how == 0: raise OSError("busy")
            if how == 1: return "stopped\n"
            state = ("stopped", "paused", "playing")[how - 2]
        return f"{state}\nSong {self.track}\nArtist\n300000\n{self.position():.3f}\n\n"
