// Runs inside KWin, which plat_linux.Fullscreen asks over D-Bus. Tells the notch which screens have a fullscreen window in front, and which app is in front (none for the desktop); nothing else about windows leaves here.
// @BUS@ is filled in with the notch's address.
var last = null;
// An app's window. Things drawn at the edge of the screen, like the notch itself, can count as normal too, but are left out of all three lists.
function app(w) { return w.normalWindow && !(w.skipTaskbar && w.skipPager && w.skipSwitcher); }
function here(w) { return !w.minimized && (w.onAllDesktops || w.desktops.indexOf(workspace.currentDesktop) >= 0); }
function tell(gone) {
    var top = {}, all = workspace.stackingOrder; // from the bottom up
    for (var i = 0; i < all.length; i++) { var w = all[i]; if (w !== gone && app(w) && w.output && here(w)) top[w.output.name] = w.fullScreen; }
    var now = Object.keys(top).filter(function (n) { return top[n]; }).sort().join("\n");
    if (now !== last) { last = now; callDBus("@BUS@", "/Fullscreen", "cc.notch.Fullscreen", "set", now); }
}
function again() { tell(null); }
function follow(w) { if (app(w)) [w.fullScreenChanged, w.minimizedChanged, w.outputChanged, w.desktopsChanged].forEach(function (s) { s.connect(again); }); }
workspace.stackingOrder.forEach(follow);
workspace.windowAdded.connect(function (w) { follow(w); again(); });
workspace.windowRemoved.connect(tell);
workspace.windowActivated.connect(again);
workspace.windowActivated.connect(function (w) { if (!w || app(w) || w.desktopWindow) callDBus("@BUS@", "/Fullscreen", "cc.notch.Fullscreen", "app", w && app(w) ? w.resourceClass + " " + w.desktopFileName : ""); });
workspace.currentDesktopChanged.connect(again);
again();
