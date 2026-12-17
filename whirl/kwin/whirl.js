// Whirl KWin script. KWin sees every key and the real cursor, which a Wayland app
// cannot; it catches a lone Shift tap and tells Whirl where, and over which window.
// kglobalacceld fires a modifier-only shortcut on release when no other key came
// in between, so typing capitals (Shift+A) never triggers it.

function send(method) {
    var w = workspace.activeWindow;
    var s = workspace.activeScreen;
    var c = workspace.cursorPos;
    callDBus("org.whirl.Whirl", "/Whirl", "org.whirl.Whirl", method,
             w ? String(w.resourceClass) : "", w ? w.pid : 0,
             c.x - s.geometry.x, c.y - s.geometry.y, s.name);
}

registerShortcut("whirl-open", "Whirl: open the wheel for the selected files", "Shift", function () {
    var w = workspace.activeWindow;
    if (!w) return;
    var cls = String(w.resourceClass);
    // Only where Whirl can read a selection, so Shift stays harmless everywhere else.
    if (/dolphin/i.test(cls) || cls === "whirl") send("Shift");
});

// Give the wheel keyboard focus when it appears (focus stealing prevention would
// otherwise keep it on Dolphin, and Esc/arrow keys would not reach it).
workspace.windowAdded.connect(function (w) {
    if (String(w.resourceClass) === "whirl" && w.caption === "Whirl wheel") workspace.activeWindow = w;
});
