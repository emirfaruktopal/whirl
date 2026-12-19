// Whirl KWin script. KWin sees every key and the real cursor, which a Wayland app
// cannot; it catches a lone Shift, Ctrl or Alt tap and tells Whirl which, where, and
// over which window.
// kglobalacceld fires a modifier-only shortcut on release when no other key came
// in between, so typing capitals (Shift+A) never triggers it.

function send(mode) {
    var w = workspace.activeWindow;
    var s = workspace.activeScreen;
    var c = workspace.cursorPos;
    callDBus("org.whirl.Whirl", "/Whirl", "org.whirl.Whirl", "Wheel", mode,
             w ? String(w.resourceClass) : "", w ? w.pid : 0,
             c.x - s.geometry.x, c.y - s.geometry.y, s.name);
}

var FILE_MANAGERS = /dolphin|nautilus|thunar|nemo|caja|pcmanfm|krusader|doublecmd|spacefm|peony|elementary\.files|dde-file-manager|org\.kde\.index|konqueror/i;

// Shift: convert, Ctrl: tools, Alt: actions. Ctrl+click or Alt+drag stay as they are:
// a pointer press between key press and release cancels a modifier-only shortcut.
[["whirl-open", "convert", "Shift"],
 ["whirl-tools", "tools", "Control"],
 ["whirl-actions", "actions", "Alt"]].forEach(function (s) {
    registerShortcut(s[0], "Whirl: " + s[1] + " wheel for the selected files", s[2], function () {
        var w = workspace.activeWindow;
        if (!w) return;
        var cls = String(w.resourceClass);
        // Only over file managers and the desktop, so the keys stay harmless everywhere
        // else. Dolphin's selection is read directly; elsewhere files come from the
        // clipboard, or are dragged onto the wheel.
        if (FILE_MANAGERS.test(cls) || w.desktopWindow || cls === "whirl") send(s[1]);
    });
});

// Give the wheel keyboard focus when it appears (focus stealing prevention would
// otherwise keep it on Dolphin, and Esc/arrow keys would not reach it). Keep the
// shelf above other windows: a Wayland client cannot ask for that itself.
workspace.windowAdded.connect(function (w) {
    if (String(w.resourceClass) !== "whirl") return;
    if (w.caption === "Whirl wheel") workspace.activeWindow = w;
    if (w.caption === "Whirl shelf") w.keepAbove = true;
});
