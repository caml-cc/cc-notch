"""Links, against a pretend cc-store that answers the way the real one does."""
import os, unittest
from pathlib import Path
from test_core import Base, core, until
import store

FAKE = """#!/bin/sh
c="$HOME/.config/caml/cc-store/config.toml"
[ -f "$c" ] || { mkdir -p "$(dirname "$c")"; printf 'url = ""\\nkey = ""\\nextract = false\\n' > "$c"; echo "Error: no config file was found" >&2; exit 1; }
echo "$@" >> "$HOME/ran"
if [ "$1" = delete ]; then
  [ -f "$HOME/off" ] && { echo "Error: delete request failed" >&2; exit 1; }
  [ "$3" = old ] && { echo "Error: delete failed (404 Not Found): Not Found" >&2; exit 1; }
  echo "deleted $3"; exit 0
fi
case "$3" in
  *slow*) exec sleep 20;;
  *locked*) echo "Error: upload failed (401 Unauthorized): unauthorized" >&2; exit 1;;
  *away*) echo "Error: upload request failed" >&2; exit 1;;
esac
echo "files.example/$(basename "$3" | cut -c1-3)"
"""
class StoreTest(Base):
    def setUp(self):
        super().setUp(); self.home = Path(self.dir.name) / "home"; self.bin = self.home / ".local/bin"; self.bin.mkdir(parents=True)
        old = {k: os.environ.get(k) for k in ("HOME", "PATH")}; self.addCleanup(lambda: os.environ.update({k: v for k, v in old.items() if v})); os.environ.update(HOME=str(self.home), PATH="/usr/bin:/bin")
        real = store.shutil.which; self.addCleanup(setattr, store.shutil, "which", real); store.shutil.which = lambda c, path: real(c, path=str(self.bin))  # not one that's really on this computer
        self.copied, self.said, self.dropped = [], [], []
    def start(self, config='url = "https://files.example"\nkey = "k"\n', installed=True):
        if installed: (self.bin / "cc-store").write_text(FAKE); (self.bin / "cc-store").chmod(0o755)
        if config is not None: store.settings().parent.mkdir(parents=True, exist_ok=True); store.settings().write_text(config)
        self.s = store.Store(core.Worker(), self.copied.append, self.dropped.append); self.s.finished.connect(lambda a, b: self.said.append((a, b))); return self.s
    def ran(self): f = self.home / "ran"; return f.read_text().splitlines() if f.exists() else []
    def test_links_are_copied(self):
        s = self.start(); s.send(["file:///tmp/one%20two.pdf", "file:///tmp/abc", "https://example.com/x"]); until(lambda: not s.busy)
        self.assertEqual(self.ran(), ["upload -- /tmp/one two.pdf", "upload -- /tmp/abc"]); self.assertEqual(self.copied[-1], "https://files.example/one\nhttps://files.example/abc"); self.assertEqual(self.said, [("Link copied", "one two.pdf"), ("2 links copied", "abc")])
    def test_without_cc_store_it_asks_for_it(self):
        s = self.start(installed=False); self.assertEqual((s.status, s.note), ("missing", "")); s.send(["file:///tmp/a"]); self.assertEqual((s.note, s.busy, s.jobs), (store.MISSING, False, {}))
        (self.bin / "cc-store").write_text(FAKE); (self.bin / "cc-store").chmod(0o755); s.check(); self.assertEqual((s.status, s.note), ("ready", ""))
    def test_empty_settings(self):
        opened = []; real = store.launch; self.addCleanup(setattr, store, "launch", real); store.launch = lambda target, text=False: opened.append(target)
        s = self.start(None); s.send(["file:///tmp/a"]); self.assertEqual((s.status, s.note, self.ran()), ("setup", store.EMPTY, [])); s.setUp(); until(lambda: opened); self.assertEqual(opened, [str(store.settings())]); s.check(); self.assertEqual(s.status, "setup")  # cc-store wrote it, but it's empty
    def test_trouble_is_explained(self):
        s = self.start(); s.send(["file:///tmp/locked"]); until(lambda: not s.busy); self.assertIn("key", s.note); s.send(["file:///tmp/away"]); until(lambda: not s.busy); self.assertIn("reach", s.note); self.assertEqual((self.copied, s.jobs["file:///tmp/away"]), ([], "failed"))
    def test_deleting(self):
        a, old, no = "file:///tmp/abc", "file:///tmp/old", "file:///tmp/never"; s = self.start(); s.send([a, old]); until(lambda: not s.busy); s.send([a]); until(lambda: not s.busy)
        s = self.start(); self.assertEqual(s.linked, {a: ["abc", "abc"], old: ["old"]}); self.assertEqual((core.STATE / "links.json").stat().st_mode & 0o777, 0o600)  # known after a restart
        s.remove(no); self.assertEqual(self.dropped, [no]); self.assertFalse([r for r in self.ran() if r.startswith("delete")])  # no link, so only the shelf
        (self.home / "off").touch(); s.remove(a); until(lambda: s.note); self.assertIn("still works", s.note); self.assertEqual((self.dropped, s.linked[a]), ([no], ["abc", "abc"])); (self.home / "off").unlink()
        s.remove(a); until(lambda: a in self.dropped); s.remove(old); until(lambda: old in self.dropped); self.assertEqual((s.linked, s.jobs, s.note), ({}, {}, "")); self.assertEqual(self.ran()[-2:], ["delete -- abc", "delete -- old"])
    def test_stopping(self):
        s = self.start(); s.send(["file:///tmp/slow", "file:///tmp/next"]); until(lambda: s.proc); s.stop(); until(lambda: not s.busy); self.assertEqual((s.jobs, self.copied, self.said, len(self.ran()) < 2), ({}, [], [], True))

if __name__ == "__main__": unittest.main()
