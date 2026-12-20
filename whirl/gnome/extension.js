// GNOME Shell sees every key but does not let extensions watch them. Mutter's own
// lone-modifier detection ("locate pointer", one key only) does the work: it is set
// to Shift and its ripple is replaced by a call to Whirl. Mutter lets no app read the
// clipboard without focus nor press keys, so the extension copies the selection itself.

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// Keep in step with FILE_MANAGERS in whirl/selection.py.
const FILE_MANAGERS = /dolphin|nautilus|thunar|nemo|caja|pcmanfm|krusader|doublecmd|spacefm|peony|elementary\.files|dde-file-manager|konqueror|xfdesktop|whirl/i;
// Every file manager puts copied files on the clipboard in one of these forms.
const FILE_TYPES = ['text/uri-list', 'x-special/gnome-copied-files', 'x-special/KDE-copied-files'];
const COPY_TIMEOUT = 600; // ms; nothing selected: no copy happens

export default class WhirlExtension extends Extension {
    enable() {
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._mutter = new Gio.Settings({schema_id: 'org.gnome.mutter'});
        this._interface.set_boolean('locate-pointer', true);
        this._mutter.set_string('locate-pointer-key', 'Shift_L');

        const backend = global.stage.context?.get_backend() ?? Clutter.get_default_backend();
        this._keyboard = backend.get_default_seat()
            .create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        this._show = Main.locatePointer.show;
        Main.locatePointer.show = () => this._tap();

        // A Wayland window has no class or title yet when it is created: wait until it is shown.
        this._created = global.display.connect('window-created', (_display, window) => {
            const shown = window.connect('shown', () => {
                window.disconnect(shown);
                if (window.get_wm_class() !== 'whirl')
                    return;
                // Titles carry the application name: "Whirl wheel — Whirl".
                const title = window.get_title() ?? '';
                if (title.startsWith('Whirl wheel')) {
                    this._seeThrough(window);
                    // Focus stealing prevention would keep the keys on the file manager.
                    Main.activateWindow(window);
                } else if (title.startsWith('Whirl shelf')) {
                    window.make_above();
                }
            });
        });
    }

    // Mutter backs a full-screen window that is not opaque with black, and while the window
    // is fully opaque it stops drawing the windows under it: hide the backdrop, keep it at 254.
    _seeThrough(window) {
        const actor = window.get_compositor_private();
        const hide = child => child.constructor === Clutter.Actor && child.hide();
        actor.get_children().forEach(hide);
        actor.connect('child-added', (_actor, child) => hide(child));
        actor.connect('notify::opacity', () => {
            if (actor.opacity === 255)
                actor.opacity = 254;
        });
        actor.opacity = Math.min(actor.opacity, 254);
    }

    disable() {
        global.display.disconnect(this._created);
        Main.locatePointer.show = this._show;
        this._interface.reset('locate-pointer');
        this._mutter.reset('locate-pointer-key');
        this._interface = this._mutter = this._show = this._keyboard = null;
    }

    _tap() {
        const window = global.display.focus_window;
        const cls = window?.get_wm_class() ?? '';
        if (!FILE_MANAGERS.test(cls) && window?.get_window_type() !== Meta.WindowType.DESKTOP)
            return;
        const [x, y] = global.get_pointer();
        this._copySelection(files => {
            // Global coordinates: Whirl finds the screen itself.
            Gio.DBus.session.call('org.whirl.Whirl', '/Whirl', 'org.whirl.Whirl', 'Files',
                new GLib.Variant('(sasii)', ['convert', files, x, y]),
                null, Gio.DBusCallFlags.NONE, -1, null, null);
        });
    }

    // Ctrl+C into the file manager, read the copied paths, then give the clipboard back
    // what it held before.
    _copySelection(done) {
        if (global.display.focus_window?.get_wm_class() === 'whirl')
            return done([]); // the wheel is open: the key only closes or switches it
        const clipboard = St.Clipboard.get_default();
        const type = St.ClipboardType.CLIPBOARD;
        const mime = clipboard.get_mimetypes(type).find(m => !m.startsWith('application/x-kde') && m !== 'SAVE_TARGETS');
        // The bytes handed to the callback are freed after it returns: keep a copy, or
        // restoring them later crashes the Shell.
        const save = callback => mime
            ? clipboard.get_content(type, mime, (_c, bytes) => callback(bytes ? new GLib.Bytes(bytes.get_data()) : null))
            : callback(null);
        save(saved => {
            const selection = global.display.get_selection();
            let timeout = 0;
            const changed = selection.connect('owner-changed', (_s, selectionType) => {
                if (selectionType === Meta.SelectionType.SELECTION_CLIPBOARD)
                    finish(true);
            });
            const finish = copied => {
                selection.disconnect(changed);
                if (timeout)
                    GLib.source_remove(timeout);
                timeout = 0;
                if (!copied)
                    return done([]);
                const restore = () => saved && clipboard.set_content(type, mime, saved);
                const fileType = FILE_TYPES.find(t => clipboard.get_mimetypes(type).includes(t));
                if (!fileType) {
                    restore();
                    return done([]);
                }
                clipboard.get_content(type, fileType, (_c, bytes) => {
                    const text = new TextDecoder().decode(bytes?.get_data() ?? new Uint8Array());
                    // gnome-copied-files starts with "copy" or "cut".
                    const files = text.split(/\r?\n/).filter(l => l.startsWith('file://'))
                        .map(uri => Gio.File.new_for_uri(uri).get_path()).filter(Boolean);
                    restore();
                    done(files);
                });
            };
            timeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, COPY_TIMEOUT, () => {
                timeout = 0;
                finish(false);
                return GLib.SOURCE_REMOVE;
            });
            const now = GLib.get_monotonic_time();
            this._keyboard.notify_keyval(now, Clutter.KEY_Control_L, Clutter.KeyState.PRESSED);
            this._keyboard.notify_keyval(now, Clutter.KEY_c, Clutter.KeyState.PRESSED);
            this._keyboard.notify_keyval(now, Clutter.KEY_c, Clutter.KeyState.RELEASED);
            this._keyboard.notify_keyval(now, Clutter.KEY_Control_L, Clutter.KeyState.RELEASED);
        });
    }
}
