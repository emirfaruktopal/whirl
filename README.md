![whirl banner](assets/whirl-banner-2160x720.png)

# whirl

A radial file converter and action wheel for KDE Plasma.

`whirl` opens a wheel next to the cursor when you tap **Shift**, **Ctrl** or **Alt** on its own while files are selected or being dragged in Dolphin. It converts between 40+ formats, edits images, PDFs, video and audio, and moves files around, using local tools (`ImageMagick`, `FFmpeg`, `LibreOffice`, `Pandoc`, `Poppler`). No file ever leaves your computer. It is written in Python with `PySide6`, and talks to KWin and Dolphin over D-Bus so it works on Wayland. The interface is in Turkish.

## Installation

`whirl` targets KDE Plasma 6 with Dolphin, on Arch Linux and CachyOS.

### Dependencies

```sh
sudo pacman -S --needed pyside6 wl-clipboard imagemagick ffmpeg librsvg ghostscript poppler libnotify
```

Optional, for documents, slides, spreadsheets, Markdown and EPUB:

```sh
sudo pacman -S --needed libreoffice-fresh pandoc-cli
```

### From source

```sh
git clone https://github.com/emirfaruktopal/whirl.git
cd whirl
./install.sh
whirl
```

Installs for the current user to `~/.local/share/whirl`, with a `~/.local/bin/whirl` launcher, a menu entry and an autostart entry. `whirl` then starts at login and stays in the system tray.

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

Removes the installed files, the autostart entry and the three KWin shortcuts. Settings in `~/.config/whirl` are left in place.

## Wheels

- **Convert (Shift):** Turns the selection into another format. Only formats every selected file can reach are shown; a format whose tool is missing appears grey with the package to install.
- **Tools (Ctrl):** Edits that depend on the selection. Images: compress, half size, rotate 90°, combine into one PDF. PDF: compress, split into pages, merge (two or more). Video: compress, remove audio, grab a frame, rotate 90°. Audio: compress to MP3, normalize loudness, strip tags.
- **Actions (Alt):** Send to a phone through KDE Connect, put on the shelf (a small window that stays on top and lets you drag files out later), copy or move to a folder, copy the path, open Konsole in the folder, zip.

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
whirl                     # Start in the tray and register the Shift, Ctrl and Alt shortcuts
whirl --open FILE...      # Open the convert wheel for these files in the middle of the screen
whirl --version           # Print the version
./install.sh              # Install for the current user
./install.sh --uninstall  # Remove the installation
```

## Keybindings

| Key / Action | Description |
| :--- | :--- |
| `Shift` (tap alone) | Open the Convert wheel |
| `Ctrl` (tap alone) | Open the Tools wheel |
| `Alt` (tap alone) | Open the Actions wheel |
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

The theme can also be changed from the tray menu (`Tema`). The accent colour is sea green `#14806F`; everything else follows the Plasma colour scheme.

## How It Works

On Wayland an application cannot read the global keyboard or another application's selection, so `whirl`:

- loads a **KWin script** (`whirl/kwin/whirl.js`) that registers lone Shift, Ctrl and Alt with `kglobalaccel`. When one is tapped and Dolphin is the active window, KWin sends the key, the window and the cursor position to `whirl` over D-Bus;
- runs Dolphin's **Copy** action over D-Bus, reads the selected files from the clipboard with `wl-clipboard`, and puts the previous clipboard back. The copy may still appear in Plasma's clipboard history (Klipper);
- draws the wheel in a transparent full-screen window on the screen that holds the cursor.

Files on the Plasma desktop itself are not supported yet, only files in Dolphin.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, test commands, and pull request guidelines, and follow our [Code of Conduct](CODE_OF_CONDUCT.md).

## License

* Source code: [MIT License](LICENSE)
* Documentation and visual assets (`README.md`, `assets/`): [Creative Commons Attribution 4.0 International (CC-BY-4.0)](LICENSE-CC-BY-4.0)
