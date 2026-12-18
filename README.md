![whirl banner](assets/whirl-banner-2160x720.png)

# whirl

A radial file converter and action wheel for Linux desktops.

`whirl` opens a wheel of formats, tools and actions for the files you pick in any file manager. It converts between 40+ formats, edits images, PDFs, video and audio, and moves files around, using local tools (`ImageMagick`, `FFmpeg`, `LibreOffice`, `Pandoc`, `Poppler`). No file ever leaves your computer. It is written in Python with `PySide6`, works on Wayland and X11, and needs no special permissions. The interface is in Turkish.

## Desktop Support

| Desktop | Open the wheel | Files come from |
| :--- | :--- | :--- |
| KDE Plasma 6 | Tap **Shift**, **Ctrl** or **Alt** alone over a file manager or the desktop | Dolphin: the selection. Other file managers: files copied with `Ctrl+C` |
| XFCE, Cinnamon, MATE and other X11 sessions | Tap **Shift**, **Ctrl** or **Alt** alone over a file manager or the desktop (needs `python-xlib`) | The selection: `whirl` presses `Ctrl+C` for you, reads the files and puts the clipboard back |
| Sway, Hyprland | Tap **Shift**, **Ctrl** or **Alt** alone over a file manager | Dolphin: the selection. Other file managers: files copied with `Ctrl+C` |
| GNOME | Tap **Shift** alone over a file manager or the desktop; choose Tools or Actions in the bar above the wheel | Files copied with `Ctrl+C` |
| Other Wayland sessions (COSMIC, …) | A keyboard shortcut you assign to `whirl --wheel convert` (and `tools`, `actions`) | Files copied with `Ctrl+C` in any file manager |
| Everywhere | Right-click a file → Open With → Whirl, or click the tray icon | The file you opened, or files dragged onto the wheel |

`./install.sh` detects the desktop and sets this up itself; nothing else needs configuring. When the wheel opens without files, it shows "Buraya bırakın" (drop here): drag files onto it from any file manager. Wayland desktops do not let applications watch the keyboard, so each desktop is hooked up through its own means (see How It Works); `whirl` deliberately does not read `/dev/input`, which would need permission to see every keystroke.

## Installation

### Dependencies

Only `PySide6` is required. Every other tool is optional: a missing one greys out its slices and names the package to install. `./install.sh` prints the install command for your distribution.

| Purpose | Arch / CachyOS | Debian / Ubuntu | Fedora | openSUSE |
| :--- | :--- | :--- | :--- | :--- |
| Required | `pyside6` | `pip install --user PySide6-Essentials` | `python3-pyside6` | `python3-pyside6` |
| Images | `imagemagick librsvg` | `imagemagick librsvg2-bin` | `ImageMagick librsvg2-tools` | `ImageMagick rsvg-convert` |
| Video and audio | `ffmpeg` | `ffmpeg` | `ffmpeg` (RPM Fusion) | `ffmpeg` |
| PDF | `poppler ghostscript` | `poppler-utils ghostscript` | `poppler-utils ghostscript` | `poppler-tools ghostscript` |
| Documents, slides, sheets | `libreoffice-fresh pandoc-cli` | `libreoffice pandoc` | `libreoffice pandoc` | `libreoffice pandoc` |
| Archives | `libarchive` | `libarchive-tools` | `bsdtar` | `bsdtar` |
| Clipboard, notifications | `wl-clipboard libnotify` | `wl-clipboard libnotify-bin` | `wl-clipboard libnotify` | `wl-clipboard libnotify-tools` |
| Lone keys on X11 | `python-xlib` | `python3-xlib` | `python3-xlib` | `python3-python-xlib` |

On Fedora, the `ffmpeg-free` package lacks the H.264 encoder used for MP4; install `ffmpeg` from RPM Fusion. `wl-clipboard` is optional too: without it, on X11, or on a compositor that refuses clipboard access to background apps (GNOME), `whirl` reads copied files through Qt once the wheel has focus.

### From source

```sh
git clone https://github.com/emirfaruktopal/whirl.git
cd whirl
./install.sh
whirl
```

Installs for the current user to `~/.local/share/whirl`, with a `~/.local/bin/whirl` launcher, a menu entry ("Open With" for every supported format) and an autostart entry. `whirl` then starts at login and stays in the system tray when the desktop has one.

### What the installer changes per desktop

- **Sway:** writes `~/.config/sway/whirl.conf` (starts `whirl`, binds the three keys, and floats the wheel over the other windows) and adds one `include` line to `~/.config/sway/config`. Run `swaymsg reload` or log in again.
- **Hyprland:** writes `~/.config/hypr/whirl.lua` and adds one `pcall(dofile, …)` line to `hyprland.lua` (Hyprland 0.57 and later), or `whirl.conf` and one `source` line to `hyprland.conf` (older versions). Run `hyprctl reload`.
- **GNOME:** installs a small Shell extension and enables it. Log out and back in once. It takes over GNOME's "locate pointer" key (sets it to Shift), because that is the only lone-key detection GNOME offers; uninstalling hands it back.

`./install.sh --uninstall` removes all of these.

### Setting the shortcuts on other desktops

Where no lone-key hook exists, add custom shortcuts in your desktop's keyboard settings that run these commands; any free combination works, for example `Super+Shift+C`, `Super+Shift+T`, `Super+Shift+A`:

```sh
whirl --wheel convert
whirl --wheel tools
whirl --wheel actions
```

- **GNOME** (for Tools and Actions): Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts.
- **Cinnamon / MATE / XFCE / Budgie** without `python-xlib`: Keyboard settings → Shortcuts → Add custom shortcut.

Then copy files in your file manager (`Ctrl+C`) and press the shortcut. On Wayland the wheel opens in the middle of the screen; on X11 it opens at the cursor.

### Updating

```sh
git pull
./install.sh
```

Restart `whirl` from the tray menu (`Çık`, then launch it again) to load the new version.

### Uninstalling

```sh
./install.sh --uninstall
```

Removes the installed files, the autostart entry, the three KWin shortcuts, the Sway/Hyprland lines and the GNOME extension (custom shortcuts you added yourself stay until you remove them). Settings in `~/.config/whirl` are left in place.

## Wheels

- **Convert (Shift):** Turns the selection into another format. Only formats every selected file can reach are shown; a format whose tool is missing appears grey with the package to install.
- **Tools (Ctrl):** Edits that depend on the selection. Images: compress, half size, rotate 90°, combine into one PDF. PDF: compress, split into pages, merge (two or more). Video: compress, remove audio, grab a frame, rotate 90°. Audio: compress to MP3, normalize loudness, strip tags.
- **Actions (Alt):** Send to a phone through KDE Connect, put on the shelf (a small window that lets you drag files out later; kept above other windows on KDE), copy or move to a folder, copy the path, open a terminal in the folder (`$TERMINAL`, or the first installed of Konsole, GNOME Terminal, Ptyxis, Console, XFCE Terminal, MATE Terminal, Tilix, LXTerminal, kitty, Alacritty, foot, WezTerm, xterm), zip.

Tapping another of the three keys while the wheel is open switches wheels, also in the middle of a drag. Tapping the same key again closes it.

## Formats

| Type | Formats | Notes |
| :--- | :--- | :--- |
| Images | JPG, PNG, WebP, HEIC, TIFF, AVIF, BMP, GIF, ICO | Also to PDF. SVG as input only |
| Audio | MP3, M4A, WAV, FLAC, OGG, Opus, AIFF, WMA, AAC | |
| Video | MP4, MOV, MKV, WebM, AVI, WMV, GIF | Audio export to MP3 |
| PDF | to DOCX, PPTX, JPG, PNG, EPUB, TXT, MD | Images: every page at 300 DPI, in a new folder |
| Documents | DOCX, Markdown, TXT, EPUB, HTML | Pages, RTF and DOC as input only |
| Slides | PPTX to PDF, JPG, PNG | PPT as input only. PDF to PPTX |
| Spreadsheets | XLSX, ODS, CSV, TSV | Also to PDF. XLS as input only |
| Subtitles | SRT, VTT | Also to TXT |
| Archives | ZIP, TAR, TAR.GZ | RAR as input only |

PDF to DOCX and PPTX go through LibreOffice's PDF import: the layout is kept, but text often arrives as positioned boxes rather than editable paragraphs. PDF to Markdown and EPUB carry the text only. No Linux tool writes Pages files or turns PDF into XLSX, so those are not offered. RAR and Pages input have not yet been tested with real files.

## Features

- **Drag and drop:** Tap a key while dragging a file, then drop it on a slice. A drop always counts as a copy, so the original stays where it is. Resting the drag on the "more" slice turns the page.
- **Progress in the wheel:** The chosen slice fills from the centre outward with the real progress, and the centre shows the percentage. A check mark means done; a red slice means the job failed. Esc hides the wheel and the job carries on with a progress window and cancel buttons.
- **File safety:** Originals are only read. Outputs are published with `os.link`, so the kernel refuses to overwrite an existing file and `photo (1).webp` is used instead. Every output is checked against the requested format by its magic bytes before it appears, and a failed or cancelled job leaves no partial file.
- **Batch jobs:** Several files convert in parallel. One failing file does not stop the others.
- **Undo:** The finish notification offers Open, Show in folder and Undo. Undo moves the output to the trash, and only if it is unchanged since `whirl` created it.
- **Missing tools:** A grey slice names the package that would enable it; clicking it shows the install command.

## CLI Usage

```sh
whirl                     # Start in the tray (on KDE, also register the Shift, Ctrl and Alt shortcuts)
whirl --wheel MODE        # Open a wheel (convert, tools, actions) with the files copied to the clipboard
whirl --open FILE...      # Open the convert wheel for these files in the middle of the screen
whirl --version           # Print the version
./install.sh              # Install for the current user
./install.sh --uninstall  # Remove the installation
```

## Keybindings

| Key / Action | Description |
| :--- | :--- |
| `Shift` (tap alone, KDE) | Open the Convert wheel |
| `Ctrl` (tap alone, KDE) | Open the Tools wheel |
| `Alt` (tap alone, KDE) | Open the Actions wheel |
| Your own shortcuts (other desktops) | `whirl --wheel convert`, `tools`, `actions` |
| Left Click | Choose the slice under the cursor; click a name in the bar above the wheel to switch wheels |
| Arrows, `Tab` / `Shift+Tab` | Move between slices |
| `Enter`, `Space` | Choose the highlighted slice |
| `1`–`9` | Choose a slice directly |
| `Esc`, Right Click, click on the centre or outside | Close the wheel (during a job, hide it) |

A key pressed together with another key (`Shift+A`, `Ctrl+C`) or with a mouse button (`Ctrl+click`, `Alt+drag`) does not open a wheel. The shortcuts can be changed in System Settings → Shortcuts → KWin, under "Whirl".

## Configuration

Settings are saved to `~/.config/whirl/whirl.conf`:

```ini
[General]
theme=system # system | light | dark
```

The theme can also be changed from the tray menu (`Tema`). The accent colour is sea green `#14806F`; everything else follows the desktop's colour scheme.

## How It Works

On Wayland an application cannot read the global keyboard or another application's selection, so `whirl` uses only what each desktop offers to every application:

- **Files:** every file manager puts copied files on the clipboard as `text/uri-list` or `x-special/gnome-copied-files`; `whirl` reads them with `wl-paste` on Wayland and with Qt on X11. Drag and drop and "Open With" work the same way in every toolkit. Dolphin is the one file manager whose selection can be read directly: `whirl` runs its Copy action over D-Bus and puts the previous clipboard back (the copy may still appear in Plasma's clipboard history).
- **Keys:** on KDE Plasma, a **KWin script** (`whirl/kwin/whirl.js`) registers lone Shift, Ctrl and Alt with `kglobalaccel`; when one is tapped over a file manager, KWin sends the key, the window and the cursor position over D-Bus. On X11, `whirl/x11keys.py` watches the keyboard with the RECORD extension and presses `Ctrl+C` in the file manager with XTEST. On Sway and Hyprland, the compositor's own release bindings (`bindsym --release Shift_L`, `hl.bind("Shift_L", …, { release = true })`) fire only on a lone tap and call `whirl` over D-Bus with `gdbus`; `whirl` then asks `swaymsg` or `hyprctl` which window is in front. On GNOME, a Shell extension (`whirl/gnome/`) uses Mutter's lone-key detection for "locate pointer", which allows one key. Elsewhere, the desktop's own shortcut runs `whirl --wheel`, which reaches the running instance over the D-Bus session bus.
- **Drawing:** the wheel is a transparent full-screen window on the screen that holds the cursor.

On the Plasma desktop, the keys work too: copy desktop icons with `Ctrl+C` first, or drag an icon and tap the key, or drop it onto the empty wheel; the desktop's selection itself cannot be read. On KDE Plasma Wayland, these were tested: the lone keys with Dolphin, `whirl --wheel` with copied files, the drop prompt and "Open With". On XFCE (X11), the key listener was tested, and the copy-and-restore step with a simulated file manager; a full tap in Thunar was not. Sway 1.12 and Hyprland 0.57 were tested in a nested session with Dolphin: the lone keys (Ctrl only on Hyprland), Shift+A and Ctrl+C not opening a wheel, and dragging a file onto the wheel; on Sway, Shift+click also opens a wheel, and the wheel opens in the middle of the screen because Sway does not report the cursor position. Hyprland's older `hyprland.conf` lines, the GNOME extension, Cinnamon, and the Debian, Fedora and openSUSE package names have not been tested yet.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, test commands, and pull request guidelines, and follow our [Code of Conduct](CODE_OF_CONDUCT.md).

## License

* Source code: [MIT License](LICENSE)
* Documentation and visual assets (`README.md`, `assets/`): [Creative Commons Attribution 4.0 International (CC-BY-4.0)](LICENSE-CC-BY-4.0)
