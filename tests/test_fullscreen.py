"""The script that runs inside KWin, against a pretend workspace."""
import unittest
from pathlib import Path
import test_core
from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QJSEngine

KWIN = """
var said = [], fronts = [];
function callDBus(bus, path, face, method, what) { if (method === "app") fronts.push(what); else said.push(bus + " " + method + " " + what.split("\\n").join("+")); }
function signal() { var f = []; var s = function () { var a = arguments; f.forEach(function (g) { g.apply(null, a); }); }; s.connect = function (g) { f.push(g); }; return s; }
function win(screen, full, desks, normal) { return { resourceClass: "telegram", desktopFileName: "org.telegram.desktop", normalWindow: normal !== false, output: { name: screen }, fullScreen: full, minimized: false, onAllDesktops: false, desktops: desks || [1], fullScreenChanged: signal(), minimizedChanged: signal(), outputChanged: signal(), desktopsChanged: signal() }; }
var film = win("DP-1", false), editor = win("DP-1", false), other = win("HDMI-A-1", true, [2]), panel = win("DP-1", false, [1], false), edge = win("DP-1", false);
edge.skipTaskbar = edge.skipPager = edge.skipSwitcher = true;
var workspace = { currentDesktop: 1, stackingOrder: [editor, film, other, panel, edge], windowAdded: signal(), windowRemoved: signal(), windowActivated: signal(), currentDesktopChanged: signal() };
"""
class ScriptTest(unittest.TestCase):
    def test_what_it_says(self):
        app = QCoreApplication.instance() or QCoreApplication([]); e = QJSEngine()
        def run(code): r = e.evaluate(code); self.assertFalse(r.isError(), r.toString()); return r
        def said(code): run("said = []"); run(code); return run("said").toVariant()
        run(KWIN); self.assertEqual(said((Path(__file__).resolve().parent.parent / "src/fullscreen.js").read_text().replace("@BUS@", ":1.5")), [":1.5 set "])
        self.assertEqual(said("film.fullScreen = true; film.fullScreenChanged()"), [":1.5 set DP-1"])
        self.assertEqual(said("workspace.windowActivated(film)"), [])  # nothing new
        run("workspace.windowActivated(edge); workspace.windowActivated(null); workspace.windowActivated({ desktopWindow: true })"); self.assertEqual(run('fronts').toVariant(), ["telegram org.telegram.desktop", "", ""])  # the notch itself isn't an app, the desktop is none
        self.assertEqual(said("workspace.stackingOrder = [film, editor, other, panel, edge]; workspace.windowActivated(editor)"), [":1.5 set "])
        self.assertEqual(said("workspace.currentDesktop = 2; workspace.currentDesktopChanged()"), [":1.5 set HDMI-A-1"])
        self.assertEqual(said("workspace.windowRemoved(other)"), [":1.5 set "])
        self.assertEqual(said("workspace.stackingOrder = [win('DP-1', true, [2]), other]; workspace.windowAdded(workspace.stackingOrder[0])"), [":1.5 set DP-1+HDMI-A-1"])

if __name__ == "__main__": unittest.main()
