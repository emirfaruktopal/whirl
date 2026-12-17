<p align="center">
  <img src="whirl/whirl.svg" width="112" alt="Whirl logo">
</p>

<h1 align="center">Whirl</h1>

<p align="center">
  Convert, edit and move files from a radial wheel in Dolphin.<br>
  Select or drag a file, tap a modifier key, pick a slice.
</p>

---

Whirl is a small desktop tool for KDE Plasma. Tap **Shift**, **Ctrl** or **Alt** on its own
while files are selected (or being dragged) in Dolphin, and a wheel opens next to the cursor:

| Key | Wheel | What it does |
|---|---|---|
| **Shift** | Convert | Turns the files into another format |
| **Ctrl** | Tools | Compress, resize, rotate, merge or split PDFs, mute video… |
| **Alt** | Actions | Send to phone, put on a shelf, copy, move, copy path, open terminal, zip |

Results are saved next to the originals. Everything runs locally and no file ever leaves the
computer, except through "send to phone", which uses KDE Connect to reach your own device.

**Status:** 0.2.0. Requires KDE Plasma 6 and Dolphin. The interface is in Turkish.

## Using it

1. Select one or more files in Dolphin.
2. Tap Shift, Ctrl or Alt on its own. A key combined with another key (Shift+A, Ctrl+C) or with a
   mouse press (Ctrl+click, Alt+drag) does not open the wheel, so normal use is unaffected.
3. Pick a slice:
   - click it,
   - move with the arrow keys or Tab and press Enter, or
   - press 1–9.
4. To close the wheel, press Esc, click the centre or outside the wheel, or tap the same key again.

While the wheel is open, tapping another of the three keys switches wheels. The bar above the wheel
shows which key opens which wheel, and its entries can be clicked.

**Drag and drop.** Start dragging a file in Dolphin, tap a key, and drop the file on a slice.
Dropping on the centre or outside the wheel does nothing. A drop always counts as a copy, so the
original stays where it is. Resting the dragged file on the "more" slice turns to the next page.

**Progress.** After you choose a slice, the wheel stays open: the slice fills from the centre
outward as the work progresses and the centre shows the percentage. When the work is done, the
centre shows a check mark and the wheel closes; on failure the slice turns red. During a long job,
Esc or a click hides the wheel; the work continues in the background and a progress window with
cancel buttons appears.

When the job finishes, a notification offers **Open**, **Show in folder** and **Undo**. Undo moves
the output to the trash, and only if it has not been changed since Whirl created it.

A grey slice means a tool is missing ("ffmpeg gerekli" means FFmpeg is required); clicking it
shows the command that installs it. If there are more than eight choices, a "more" slice turns the
page.

## Formats

| Type | Formats | Notes |
|---|---|---|
| Images | JPG, PNG, WebP, HEIC, TIFF, AVIF, BMP, GIF, ICO | Also to PDF. SVG as input only |
| Audio | MP3, M4A, WAV, FLAC, OGG, Opus, AIFF, WMA, AAC | |
| Video | MP4, MOV, MKV, WebM, AVI, WMV, GIF | Audio export to MP3 |
| PDF | to DOCX, PPTX, JPG, PNG, EPUB, TXT, MD | Images: every page at 300 DPI, in a new folder |
| Documents | DOCX, Markdown, TXT, EPUB, HTML | Pages, RTF and DOC as input only |
| Slides | PPTX to PDF, JPG, PNG | PPT as input only. PDF to PPTX |
| Spreadsheets | XLSX, ODS, CSV, TSV | Also to PDF. XLS as input only |
| Subtitles | SRT, VTT | Also to TXT |
| Archives | ZIP, TAR, TAR.GZ | RAR as input only |

A few conversions have limits:

- PDF to DOCX and PDF to PPTX use LibreOffice's PDF import. The layout is kept, but text often
  arrives as positioned boxes rather than editable paragraphs.
- PDF to Markdown and PDF to EPUB carry the text only.
- There is no Linux tool for writing Pages files or for PDF to XLSX, so Whirl does not offer them.
- RAR and Pages input have not been tested with real files yet.

## Tools and actions

The **Ctrl** wheel depends on what is selected:

| Selection | Tools |
|---|---|
| Images | Compress, Half size, Rotate 90°, Combine into one PDF |
| PDF | Compress, Split into pages, Merge (two or more PDFs) |
| Video | Compress, Remove audio, Grab a frame, Rotate 90° |
| Audio | Compress to MP3, Normalize loudness, Strip tags |

A tool writes a new file with a suffix, such as `photo (küçük).jpg`, and never touches the original.

The **Alt** wheel works on files (not folders yet):

- **Send to phone** shares the files to a paired device through KDE Connect.
- **Shelf** is a small window that stays above other windows. Drag files out of it when you need
  them; dragging out always copies. Press Delete to take a file off the shelf.
- **Copy** and **Move** ask for a folder and never overwrite an existing file. Move removes the
  source only after the copy is complete.
- **Copy path** puts the file paths on the clipboard.
- **Terminal** opens Konsole in the file's folder.
- **Zip** packs the selection into one archive.

## Safety

- The original file is only read, never modified.
- An existing file is never overwritten: Whirl writes `name (1).webp` instead. This is enforced by
  the kernel, because outputs are published with `os.link`, which refuses an existing name.
- Every output is checked against the requested format before it appears. A failed or cancelled
  job leaves no partial file behind.
- One failing file does not stop the others.

## How it works

On Wayland, an application cannot listen to the keyboard globally or read another application's
selection. Whirl works around this:

- A **KWin script** (`whirl/kwin/whirl.js`) registers lone Shift, Ctrl and Alt as global shortcuts.
  When one of them is tapped, KWin tells Whirl over D-Bus which window is active and where the
  cursor is. If the active window is not Dolphin, nothing happens. The keys can be changed in
  System Settings → Shortcuts → KWin, under "Whirl".
- Whirl runs Dolphin's **Copy** action over D-Bus and reads the selected files from the clipboard
  (`wl-clipboard`), then immediately puts back what was on the clipboard before. This copy may
  still show up in Plasma's clipboard history (Klipper).
- The wheel is drawn in a transparent full-screen window on the screen that holds the cursor.

Files on the Plasma desktop itself are not supported yet, only files in Dolphin.

## Installation (CachyOS / Arch Linux, KDE Plasma 6)

Required packages:

```bash
sudo pacman -S --needed pyside6 wl-clipboard imagemagick ffmpeg librsvg ghostscript poppler libnotify
```

Optional, for documents, slides, spreadsheets, Markdown and EPUB:

```bash
sudo pacman -S --needed libreoffice-fresh pandoc-cli
```

Install for the current user:

```bash
./install.sh
```

Start it:

```bash
whirl
```

Whirl then starts automatically when you log in and stays in the system tray, where you can choose
the theme (system, light or dark). To remove it:

```bash
./install.sh --uninstall
```

## Development

```bash
python -m venv --system-site-packages .venv && .venv/bin/pip install pytest
```

```bash
.venv/bin/python -m pytest
```

Desktop tests open real Dolphin windows, so they only run on request:

```bash
WHIRL_DESKTOP_TESTS=1 .venv/bin/python -m pytest tests/test_desktop.py
```

The conversion matrix runs every conversion and tool the wheels offer on real sample files:

```bash
.venv/bin/python tests/matrix.py
```

To open the wheel without a shortcut, run `python -m whirl --open photo.png`.

To add a converter, subclass `Engine` in `whirl/engines/`, add an instance to `ENGINES` in
`whirl/engines/__init__.py`, and add a test that converts a real file.

## License

[MIT](LICENSE)
