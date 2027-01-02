// Runs inside KWin for a few seconds after a message is clicked, and puts that app's window in front. On Wayland an app may not take the
// focus for itself when the click wasn't on it, but KWin may give it. plat_linux.Messages.bring() loads it; nothing leaves here.
// @NAMES@ is filled in with the app's names, in lowercase; @UNTIL@ with the time, in ms, after which it does nothing, should it be left loaded.
var names = @NAMES@, until = @UNTIL@;
function ours(w) {
    var n = ((w.resourceClass || "") + " " + (w.desktopFileName || "")).toLowerCase();
    return w.normalWindow && !(w.skipTaskbar && w.skipPager && w.skipSwitcher) && names.some(function (k) { return n.indexOf(k) >= 0; });
}
function bring(w) {
    if (Date.now() > until || !w || !ours(w)) return false;
    if (w.minimized) w.minimized = false;
    workspace.activeWindow = w; return true;
}
for (var all = workspace.stackingOrder, i = all.length - 1; i >= 0; i--) if (bring(all[i])) break; // the one on top, if it's open already
workspace.windowAdded.connect(bring); // or when it opens: hidden in the tray, it has no window until it shows again
