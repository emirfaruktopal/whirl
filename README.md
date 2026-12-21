![whirl banner](assets/whirl-banner-2160x720.png)

# whirl

A radial file converter and action wheel for Linux desktops.

`whirl` opens a wheel of formats, tools and actions for the files you pick in any file manager. It converts between 40+ formats, edits images, PDFs, video and audio, and moves files around, using local tools (`ImageMagick`, `FFmpeg`, `LibreOffice`, `Pandoc`, `Poppler`). No file ever leaves your computer. It is written in Python with `PySide6`, works on Wayland and X11, and needs no special permissions. The interface follows the desktop's language.

https://github.com/user-attachments/assets/83e7a68c-d3e5-4eb9-8a30-a8afcdc45080

## Desktop Support

| Desktop | Open the wheel | Files come from |
| :--- | :--- | :--- |
| KDE Plasma 6 | Tap **Shift**, **Ctrl** or **Alt** alone over a file manager or the desktop | The selection |
| XFCE, Cinnamon, MATE and other X11 sessions | Tap **Shift**, **Ctrl** or **Alt** alone over a file manager or the desktop | The selection |
| Sway, Hyprland, labwc, Wayfire, COSMIC | Tap **Shift**, **Ctrl** or **Alt** alone over a file manager | The selection |
| GNOME | Tap **Shift** alone over a file manager or the desktop; then tap **Ctrl** or **Alt** to switch to Tools or Actions | The selection |
| niri, river and other Wayland sessions | A keyboard shortcut you assign to `whirl --wheel convert` (and `tools`, `actions`) | Files copied with `Ctrl+C` in any file manager |
| Everywhere | Right-click a file → Open With → Whirl, or Open the wheel in the settings panel | The file you opened, or files dragged onto the wheel |

`./install.sh` detects the desktop and the distribution, installs the missing packages with the distribution's package manager (it asks for your password) and sets this up itself; nothing else needs configuring. To read the selection, `whirl` presses `Ctrl+C` in the file manager for you, reads the files and puts the previous clipboard back. When the wheel opens without files, it shows "Buraya bırakın" (drop here): drag files onto it from any file manager. Wayland desktops do not let applications watch the keyboard, so each desktop is hooked up through its own means (see How It Works); `whirl` deliberately does not read `/dev/input`, which would need permission to see every keystroke.

## Installation

### Dependencies

Only `PySide6` is required. Every other tool is optional: a missing one greys out its slices and names the package to install. `./install.sh` installs them all with your distribution's package manager; without a terminal to ask for the password in, it prints the command instead.

| Purpose | Arch / CachyOS | Debian / Ubuntu | Fedora | openSUSE |
| :--- | :--- | :--- | :--- | :--- |
| Required | `pyside6` | `python3-pyside6.qtwidgets python3-pyside6.qtdbus` (Debian 13, Ubuntu 25.04 and later; older: `pip install --user PySide6-Essentials`) | `python3-pyside6` | `python313-pyside6` |
| Images | `imagemagick librsvg` | `imagemagick librsvg2-bin` | `ImageMagick librsvg2-tools` | `ImageMagick rsvg-convert` |
| Video and audio | `ffmpeg` | `ffmpeg` | `ffmpeg-free` | `ffmpeg` |
| PDF | `poppler ghostscript` | `poppler-utils ghostscript` | `poppler-utils ghostscript` | `poppler-tools ghostscript` |
| Documents, slides, sheets | `libreoffice-fresh pandoc-cli` | `libreoffice pandoc` | `libreoffice pandoc` | `libreoffice pandoc` |
| Archives | `libarchive` | `libarchive-tools` | `bsdtar` | `bsdtar` |
| Clipboard, notifications | `wl-clipboard libnotify` | `wl-clipboard libnotify-bin` | `wl-clipboard libnotify` | `wl-clipboard libnotify-tools` |
| Lone keys and copying on X11 | `python-xlib` | `python3-xlib` | `python3-xlib` | `python313-python-xlib` |
| D-Bus calls (`gdbus`) | `glib2` | `libglib2.0-bin` | `glib2` | `glib2-tools` |

On Fedora and openSUSE, the distribution's own FFmpeg lacks the H.264 encoder used for MP4; install `ffmpeg` from RPM Fusion (Fedora) or Packman (openSUSE). On openSUSE, the Python packages carry the interpreter's version (`python313-…` for Python 3.13). On Wayland (except GNOME), reading the selection needs `wl-clipboard`; X11 needs `python-xlib`.

### From a repository

Arch, openSUSE and Fedora can add Whirl's repository on the [Open Build Service](https://build.opensuse.org/project/show/home:emirfaruktopal); new versions then arrive with the system's own updates. Accept the repository's signing key when asked.

Arch, CachyOS, Manjaro:

```sh
curl -fsSL https://download.opensuse.org/repositories/home:/emirfaruktopal/Arch/x86_64/home_emirfaruktopal_Arch.key | sudo pacman-key --add -
sudo pacman-key --lsign-key 141E967A722DF5A832282DCABDA5425F9048C3F4
printf '\n[home_emirfaruktopal_Arch]\nServer = https://download.opensuse.org/repositories/home:/emirfaruktopal/Arch/$arch\n' | sudo tee -a /etc/pacman.conf
sudo pacman -Syu whirl
```

openSUSE Tumbleweed (on Leap 16.0, write `openSUSE_Leap_16.0` in place of `openSUSE_Tumbleweed`):

```sh
sudo zypper addrepo -f https://download.opensuse.org/repositories/home:/emirfaruktopal/openSUSE_Tumbleweed/home:emirfaruktopal.repo
sudo zypper install whirl
```

Fedora 44 and 45:

```sh
sudo curl -fsSLo /etc/yum.repos.d/whirl.repo https://download.opensuse.org/repositories/home:/emirfaruktopal/Fedora_$(rpm -E %fedora)/home:emirfaruktopal.repo
sudo dnf install whirl
```

Updates come with `sudo pacman -Syu`, `sudo zypper update` or `sudo dnf upgrade`. What the package installs, and the first start, are the same as for a downloaded package, below.

### From a package

Each [release](https://github.com/emirfaruktopal/whirl/releases) has packages that pull in the tools above. The commands below do not download anything:

1. Download the file for your distribution from the [latest release](https://github.com/emirfaruktopal/whirl/releases/latest) (under Assets).
2. Open a terminal in the folder it was saved to, usually `~/Downloads`.
3. Run the line for your distribution; the leading `./` makes it install that file:

```sh
sudo apt install ./whirl_*_all.deb                                     # Debian 13, Ubuntu 25.04 and later
sudo dnf install ./whirl-*.fc*.noarch.rpm                              # Fedora
sudo zypper install --allow-unsigned-rpm ./whirl-*.opensuse.noarch.rpm # openSUSE
sudo pacman -U ./whirl-*-any.pkg.tar.zst                               # Arch, CachyOS, Manjaro
```

LibreOffice and Pandoc come along with the `.deb` and `.rpm` packages as recommended packages; `apt install --no-install-recommends` (or `dnf --setopt=install_weak_deps=False`) leaves them out. On Arch they are optional dependencies, installed with `pacman -S --needed libreoffice-fresh pandoc-cli`. Without them their formats are greyed out. Ubuntu 24.04 has no PySide6 package; use the installer there.

There is no setup step. At the first login after installing (or the first start, from the menu), Whirl sets up the desktop the same way the installer does, below, and shows a notification of what it did. Sway, Hyprland, labwc and Wayfire do not run the system's autostart entries, so there start Whirl once from the menu; it starts by itself at later logins.

Before removing the package, run `whirl --remove-setup` to take those lines out of your configs again.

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
- **labwc:** adds three marked `<keybind … onRelease="yes">` lines to `~/.config/labwc/rc.xml` (starting from `/etc/xdg/labwc/rc.xml` when you have none) and `whirl &` to `~/.config/labwc/autostart`. Run `labwc --reconfigure`.
- **Wayfire:** adds three `<shift>`/`<ctrl>`/`<alt>` modifier bindings to the `[command]` section and `whirl` to `[autostart]` in `wayfire.ini`. Wayfire reloads it by itself.
- **COSMIC:** adds three modifier-only shortcuts to `~/.config/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom`, next to your own. COSMIC reloads it by itself.

  These three have no include directive, so the lines go into your own file; every one names `org.whirl.Whirl` (or `whirl_`), and uninstalling removes exactly those. Wayfire and COSMIC bind the modifier, not the left key, so the right Shift, Ctrl and Alt open the wheels too.
- **GNOME:** installs a small Shell extension and enables it. Log out and back in once. It takes over GNOME's "locate pointer" key (sets it to Shift), because that is the only lone-key detection GNOME offers; uninstalling hands it back.

`./install.sh --uninstall` removes all of these.

### Setting the shortcuts on other desktops

Where no lone-key hook exists, add custom shortcuts in your desktop's keyboard settings that run these commands; any free combination works, for example `Super+Shift+C`, `Super+Shift+T`, `Super+Shift+A`:

```sh
whirl --wheel convert
whirl --wheel tools
whirl --wheel actions
```

- **niri:** `binds { Mod+Shift+C { spawn "whirl" "--wheel" "convert"; } }` in `~/.config/niri/config.kdl` (niri 26.04 cannot bind a lone tap yet).
- **river 0.5:** in the window manager you run with river, which holds the key bindings.
- **Cinnamon / MATE / XFCE / Budgie** without `python-xlib`: Keyboard settings → Shortcuts → Add custom shortcut.

Then copy files in your file manager (`Ctrl+C`) and press the shortcut. On Wayland the wheel opens in the middle of the screen; on X11 it opens at the cursor.

### Updating

```sh
git pull
./install.sh
```

Restart `whirl` (Quit in the tray menu or the settings panel, then launch it again) to load the new version.

### Uninstalling

```sh
./install.sh --uninstall
```

Removes the installed files, the autostart entry, the three KWin shortcuts, the Sway, Hyprland, labwc, Wayfire and COSMIC lines and the GNOME extension (custom shortcuts you added yourself stay until you remove them). Settings in `~/.config/whirl` are left in place.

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
whirl                     # Start in the tray and hook up the Shift, Ctrl and Alt keys
whirl --wheel MODE        # Open a wheel (convert, tools, actions) with the files copied to the clipboard
whirl --open FILE...      # Open the convert wheel for these files in the middle of the screen
whirl --version           # Print the version
./install.sh              # Install for the current user
./install.sh --uninstall  # Remove the installation
```

## Keybindings

| Key / Action | Description |
| :--- | :--- |
| `Shift` (tap alone) | Open the Convert wheel |
| `Ctrl` (tap alone) | Open the Tools wheel (GNOME: switch to it while a wheel is open) |
| `Alt` (tap alone) | Open the Actions wheel (GNOME: switch to it while a wheel is open) |
| Your own shortcuts (other desktops) | `whirl --wheel convert`, `tools`, `actions` |
| Left Click | Choose the slice under the cursor; click a name in the bar above the wheel to switch wheels |
| Arrows, `Tab` / `Shift+Tab` | Move between slices |
| `Enter`, `Space` | Choose the highlighted slice |
| `1`–`9` | Choose a slice directly |
| `Esc`, Right Click, click on the centre or outside | Close the wheel (during a job, hide it) |

A key pressed together with another key (`Shift+A`, `Ctrl+C`) or with a mouse button (`Ctrl+click`, `Alt+drag`) does not open a wheel; on Sway, `Shift+click` does. On KDE, the shortcuts can be changed in System Settings → Shortcuts → KWin, under "Whirl".

## Configuration

Clicking the tray icon, or starting Whirl from the application menu while it runs, opens the settings panel: language, theme and starting at login, plus buttons to open an empty wheel and to quit. Settings are saved to `~/.config/whirl/whirl.conf`:

```ini
[General]
theme=system # system | light | dark
language=    # empty: the desktop's language; or a code such as de, ja, zh_CN
```

Starting at login is the `~/.config/autostart/whirl.desktop` entry; turning it off in the panel marks it `Hidden=true`. The accent colour is sea green `#14806F`; everything else follows the desktop's colour scheme.

### Language

The interface, the notifications, the names of the files tools create ("photo (small).png") and the installer's messages follow the desktop's language, read from `LANGUAGE`, `LC_ALL`, `LC_MESSAGES` and `LANG`: English, Turkish, German, French, Spanish, Italian, Portuguese, Russian, Ukrainian, Polish, Dutch, Czech, Swedish, Danish, Norwegian, Finnish, Hungarian, Romanian, Greek, Indonesian, Japanese, Chinese (Simplified and Traditional) and Korean. Any other language shows English. To pick one yourself, choose it in the settings panel and press Restart.

The English text is the key; each language is a `whirl/locale/<code>.json` file mapping it to a translation. Only the Turkish one was written by a native speaker; corrections are welcome.

## How It Works

On Wayland an application cannot read the global keyboard or another application's selection, so `whirl` uses only what each desktop offers to every application:

- **Files:** every file manager copies its selection on `Ctrl+C`, as `text/uri-list` or `x-special/gnome-copied-files`. `whirl` presses `Ctrl+C` in the file manager, reads the files and puts the previous clipboard back (the copy may still appear in a clipboard history). It presses the keys with XTEST on X11, with KWin's `org_kde_kwin_fake_input` on KDE Plasma, and with `zwp_virtual_keyboard_v1` on Sway, Hyprland, labwc, Wayfire and COSMIC (`whirl/wayland.py` speaks these Wayland protocols directly), and reads the clipboard with `wl-paste` on Wayland and with Qt on X11. On GNOME, the Shell extension presses the keys and reads the clipboard itself. Dolphin gets its Copy action over D-Bus instead of keys. Drag and drop and "Open With" work the same way in every toolkit.
- **Keys:** on KDE Plasma, a **KWin script** (`whirl/kwin/whirl.js`) registers lone Shift, Ctrl and Alt with `kglobalaccel`; when one is tapped over a file manager, KWin sends the key, the window and the cursor position over D-Bus. On X11, `whirl/x11keys.py` watches the keyboard with the RECORD extension and presses `Ctrl+C` in the file manager with XTEST. On Sway and Hyprland, the compositor's own release bindings (`bindsym --release Shift_L`, `hl.bind("Shift_L", …, { release = true })`) fire only on a lone tap and call `whirl` over D-Bus with `gdbus`; `whirl` then asks `swaymsg` or `hyprctl` which window is in front. labwc (`onRelease="yes"`), Wayfire (modifier bindings) and COSMIC (modifier-only shortcuts) do the same from their own configs; there `whirl` finds the window in front through `wlr-foreign-toplevel-management`, or COSMIC's `zcosmic_toplevel_info_v1`. On GNOME, a Shell extension (`whirl/gnome/`) uses Mutter's lone-key detection for "locate pointer", which allows one key; once the wheel is open it has the keyboard, so it catches lone Ctrl and Alt itself. Elsewhere, the desktop's own shortcut runs `whirl --wheel`, which reaches the running instance over the D-Bus session bus.
- **Drawing:** the wheel is a transparent full-screen window on the screen that holds the cursor.

On the Plasma desktop, the keys work too: `whirl` presses `Ctrl+C` there as well (not tested yet), or drag an icon and tap the key, or drop it onto the empty wheel.

Tested so far:

- **KDE Plasma 6 (Wayland):** the lone keys with Dolphin, `whirl --wheel` with copied files, the drop prompt and "Open With" in a real session; in a nested KWin 6.8 with Nemo, a lone Shift made Nemo copy through `org_kde_kwin_fake_input`, the wheel opened with both selected files and the clipboard got its old content back.
- **Sway 1.12** (headless, Nemo): lone Shift, Ctrl and Alt typed through a virtual keyboard opened the three wheels with the selection, and the clipboard was put back. Earlier, by hand with Dolphin: Shift+A and Ctrl+C do not open a wheel, and dragging a file onto the wheel works; Shift+click does open a wheel, and the wheel opens in the middle of the screen because Sway does not report the cursor position.
- **Hyprland 0.57** (nested, Nemo): the automatic copy, with the tap sent over D-Bus, because Hyprland did not run its bindings for the test's virtual keyboard; the lone keys themselves were tested by hand with Dolphin.
- **labwc 0.20, Wayfire 0.11** (headless) **and COSMIC 1.12** (`cosmic-comp` nested), each with Nemo and the config lines `./install.sh` writes: lone Shift, Ctrl and Alt through a virtual keyboard opened the three wheels with both selected files, and the clipboard was put back. `./install.sh` and `--uninstall` on copies of existing configs left them byte for byte as before.
- **XFCE** (xfwm4 and Thunar on X11): a lone Shift opened the wheel with Thunar's selection.
- **GNOME Shell 51** (headless, in a container): the extension loads, a lone Shift reaches it over Nautilus and it calls `whirl`; the copy itself could not be checked there, because the test's injected keys did not reach Nautilus.
- **`./install.sh`** in Debian 13, Fedora 45 and openSUSE Tumbleweed containers: it installed PySide6 and every tool, and `whirl` imports.

Not tested yet: switching wheels with Ctrl and Alt in a real GNOME session (only in a unit test), COSMIC with tiling turned on, a real labwc session started from `/etc/xdg/labwc/rc.xml`, Cinnamon and MATE, Thunar on Wayland, Hyprland's older `hyprland.conf` lines, and Ubuntu 24.04, which has no PySide6 package.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, test commands, and pull request guidelines, and follow our [Code of Conduct](CODE_OF_CONDUCT.md).

## License

* Source code: [MIT License](LICENSE)
* Documentation and visual assets (`README.md`, `assets/`): [Creative Commons Attribution 4.0 International (CC-BY-4.0)](LICENSE-CC-BY-4.0)
