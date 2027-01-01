"""A stand-in for Discord's local socket: one call, three people, and it obeys mute, deafen and leave."""
import json, os, socket, struct, threading

class FakeDiscord:
    def __init__(self, path):
        self.path, self.log, self.conns = path, [], []
        self.voice, self.in_call, self.accept_token, self.extra, self.more = {"mute": False, "deaf": False}, True, True, {}, {}  # extra: fields its documentation doesn't have
        self.sock = socket.socket(socket.AF_UNIX); self.sock.bind(path); self.sock.listen()
        threading.Thread(target=self.loop, daemon=True).start()
    def loop(self):
        while True:
            try: c = self.sock.accept()[0]
            except OSError: return
            self.conns.append(c); threading.Thread(target=self.serve, args=(c,), daemon=True).start()
    def close(self):
        self.sock.close(); os.unlink(self.path)
        for c in self.conns: c.close()
    def person(self, uid, name, mute=False): return {"nick": name, "user": {"id": uid, "username": name, "avatar": None}, "voice_state": {"self_mute": mute, "mute": False, "self_deaf": False, "deaf": False}}
    def channel(self): return {"id": "900", "name": "Late night", "voice_states": [self.person("111", "circuit", self.voice["mute"]), self.person("222", "Noor"), self.person("333", "Sami", True)], **self.extra} if self.in_call else None
    def event(self, evt, data):
        for c in self.conns: self.send(c, {"cmd": "DISPATCH", "evt": evt, "data": data})
    def send(self, c, obj):
        b = json.dumps(obj).encode()
        try: c.sendall(struct.pack("<II", 1, len(b)) + b)
        except OSError: pass
    def serve(self, c):
        f = c.makefile("rb")
        while True:
            try: head = f.read(8)
            except OSError: return
            if len(head) < 8: return
            op, n = struct.unpack("<II", head); m = json.loads(f.read(n))
            if op == 0: self.send(c, {"cmd": "DISPATCH", "evt": "READY", "data": {"v": 1}}); continue
            k, a, evt, data = m["cmd"], m["args"], None, {}
            self.log.append((k, m.get("evt"), a))
            if k == "AUTHORIZE": data = {"code": "abc"}
            elif k == "AUTHENTICATE" and not self.accept_token: evt, data = "ERROR", {"code": 4009, "message": "Invalid token"}
            elif k == "GET_VOICE_SETTINGS": data = self.voice
            elif k == "SET_VOICE_SETTINGS": self.voice.update(a); data = self.voice
            elif k == "GET_SELECTED_VOICE_CHANNEL": data = self.channel()
            elif k == "GET_CHANNEL": data = {**self.channel(), **self.more}
            elif "CHANNEL_INFO" in k or "START_TIME" in str(m.get("evt")): evt, data = "ERROR", {"code": 4002, "message": "Invalid"}
            elif k == "SELECT_VOICE_CHANNEL": self.in_call = False; data = None
            self.send(c, {"cmd": k, "nonce": m["nonce"], "evt": evt, "data": data})
