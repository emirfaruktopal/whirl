// GNOME Shell sees every key but does not let extensions watch them. Mutter's own
// lone-modifier detection ("locate pointer", one key only) does the work: it is set
// to Shift and its ripple is replaced by a call to Whirl.

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// Keep in step with FILE_MANAGERS in whirl/selection.py.
const FILE_MANAGERS = /dolphin|nautilus|thunar|nemo|caja|pcmanfm|krusader|doublecmd|spacefm|peony|elementary\.files|dde-file-manager|konqueror|xfdesktop|whirl/i;

export default class WhirlExtension extends Extension {
    enable() {
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._mutter = new Gio.Settings({schema_id: 'org.gnome.mutter'});
        this._interface.set_boolean('locate-pointer', true);
        this._mutter.set_string('locate-pointer-key', 'Shift_L');

        this._show = Main.locatePointer.show;
        Main.locatePointer.show = () => this._tap();

        // Focus stealing prevention would keep the keys on the file manager.
        this._created = global.display.connect('window-created', (_display, window) => {
            if (window.get_wm_class() !== 'whirl')
                return;
            // Titles carry the application name: "Whirl wheel — Whirl".
            const title = window.get_title() ?? '';
            if (title.startsWith('Whirl wheel'))
                Main.activateWindow(window);
            else if (title.startsWith('Whirl rafı'))
                window.make_above();
        });
    }

    disable() {
        global.display.disconnect(this._created);
        Main.locatePointer.show = this._show;
        this._interface.reset('locate-pointer');
        this._mutter.reset('locate-pointer-key');
        this._interface = this._mutter = this._show = null;
    }

    _tap() {
        const window = global.display.focus_window;
        const cls = window?.get_wm_class() ?? '';
        if (!FILE_MANAGERS.test(cls) && window?.get_window_type() !== Meta.WindowType.DESKTOP)
            return;
        const [x, y] = global.get_pointer();
        // Global coordinates with no screen name: Whirl finds the screen itself.
        Gio.DBus.session.call('org.whirl.Whirl', '/Whirl', 'org.whirl.Whirl', 'Wheel',
            new GLib.Variant('(ssiiis)', ['convert', cls, window?.get_pid() ?? 0, x, y, '']),
            null, Gio.DBusCallFlags.NONE, -1, null, null);
    }
}
