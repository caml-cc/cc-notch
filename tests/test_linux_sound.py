"""What's read from PipeWire's own description. Made-up devices and apps."""
import ast, unittest
from pathlib import Path

# plat_linux needs D-Bus, and this one function doesn't
code = ast.parse((Path(__file__).resolve().parent.parent / "src/plat_linux.py").read_text()); space = {}
exec(compile(ast.Module([n for n in code.body if isinstance(n, ast.FunctionDef) and n.name == "sounds"], []), "plat_linux", "exec"), space); sounds = space["sounds"]

def node(i, kind, state="running", volume=1.0, mute=False, **p): return {"id": i, "type": "PipeWire:Interface:Node", "info": {"state": state, "props": {"media.class": kind, **{k.replace("_", "."): v for k, v in p.items()}}, "params": {"Props": [{"channelVolumes": [volume, volume], "mute": mute}, {}]}}}
OUT = "Stream/Output/Audio"
class SoundsTest(unittest.TestCase):
    def test_devices(self):
        r = sounds([node(1, "Audio/Sink", node_name="a", node_description="Speakers"), node(2, "Audio/Sink", node_name="b", node_description="Headphones"), node(3, "Audio/Source", node_name="m", node_description="Mic"), node(4, "Video/Source", node_name="cam"),
            {"id": 9, "type": "PipeWire:Interface:Metadata", "props": {"metadata.name": "default"}, "metadata": [{"key": "default.audio.sink", "value": {"name": "b"}}, {"key": "default.audio.source", "value": {"name": "m"}}]}])
        self.assertEqual([(d["id"], d["name"], d["on"]) for d in r["outputs"] + r["inputs"]], [("1", "Speakers", False), ("2", "Headphones", True), ("3", "Mic", True)])
    def test_apps(self):
        r = sounds([node(1, OUT, application_name="spotify", volume=.125), node(2, OUT, application_name="Firefox", mute=True), node(3, OUT, application_name="Firefox", volume=.008), node(4, OUT, "idle", application_name="Paused"), node(5, "Stream/Input/Audio", application_name="Recorder"),
            node(6, OUT, application_name="WEBRTC VoiceEngine", application_process_binary="Discord"), node(7, OUT, application_name="Chromium", application_process_binary="/opt/x/slack"), node(8, OUT, application_name="Chromium", application_process_binary="chromium"), node(9, OUT, client_id=90),
            {"id": 90, "type": "PipeWire:Interface:Client", "info": {"props": {"application.process.binary": "mpv"}}}])
        self.assertEqual([(p["id"], p["name"], p["volume"], p["muted"]) for p in r["players"]], [("1", "Spotify", .5, False), ("2,3", "Firefox", 1.0, False), ("6", "Discord", 1.0, False), ("7", "Slack", 1.0, False), ("8", "Chromium", 1.0, False), ("9", "Mpv", 1.0, False)])
    def test_nothing(self): self.assertEqual(sounds([]), {"outputs": [], "inputs": [], "players": []}); self.assertEqual(sounds([{"id": 1, "type": "PipeWire:Interface:Node", "info": None}])["players"], [])

if __name__ == "__main__": unittest.main()
