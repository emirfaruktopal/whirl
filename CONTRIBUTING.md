# Contributing to whirl

Thank you for considering contributing to `whirl`. All contributors and maintainers are expected to abide by our [Code of Conduct](CODE_OF_CONDUCT.md).

## Development Setup

1. Any Linux desktop works. The lone Shift/Ctrl/Alt keys and Dolphin selection reading need KDE Plasma 6; on other desktops test with `whirl --wheel convert` and copied files.
2. Install the runtime dependencies (Arch Linux / CachyOS shown; see the README table for other distributions):
   ```sh
   sudo pacman -S --needed pyside6 wl-clipboard imagemagick ffmpeg librsvg ghostscript poppler libnotify
   ```
3. *(Optional)* Install LibreOffice and Pandoc to work on document, slide and spreadsheet conversions:
   ```sh
   sudo pacman -S --needed libreoffice-fresh pandoc-cli
   ```
4. Clone your fork and create a virtual environment that can see the system PySide6 (the pip build of PySide6 cannot load the KDE platform theme):
   ```sh
   git clone https://github.com/<your-username>/whirl.git
   cd whirl
   python -m venv --system-site-packages .venv
   .venv/bin/pip install pytest
   ```

## Project Layout

* `whirl/app.py` — Entry point, single instance over D-Bus, tray icon, and wiring of the wheels to conversions and actions.
* `whirl/kwin/whirl.js` and `whirl/kwin.py` — KWin script that registers lone Shift, Ctrl and Alt, and the D-Bus service it calls.
* `whirl/selection.py` — Reads copied files from the clipboard (any file manager) and the Dolphin selection through its Copy action.
* `whirl/x11keys.py` — Lone Shift/Ctrl/Alt taps on X11 (RECORD), and Ctrl+C into the file manager (XTEST).
* `whirl/distro.py` — Package names and install commands per distribution.
* `whirl/usersetup.py` — Per-user desktop setup (lone-key bindings, GNOME extension), run by `install.sh` and at Whirl's first start after an install or update.
* `packaging/` — Distribution packages: `packaging/build.sh deb|rpm|arch OUTDIR` on the matching distribution. Pushing a tag `vX.Y.Z` that matches `whirl/__init__.py` runs `.github/workflows/release.yml`, which builds them and attaches them to a GitHub release.
* `whirl/formats.py` — Format catalogue, magic-byte detection and output verification.
* `whirl/engines/` — One class per external tool (ImageMagick, FFmpeg, librsvg, Poppler, LibreOffice, Pandoc, bsdtar, and pure-Python subtitles and tables).
* `whirl/tools.py` — Ctrl wheel tools and Alt wheel actions.
* `whirl/convert.py` — Runs one conversion or tool safely: temp file, cancel, progress, verification, no-overwrite publishing.
* `whirl/helpers.py` — Multi-step conversions run as a child process so they can be cancelled.
* `whirl/ui/` — The wheel, its full-screen overlay, the job queue and progress window, and the shelf.
* `whirl/i18n.py` and `whirl/locale/` — Interface language: write texts in English inside `_("…")` (or `say "…"` in `install.sh`) and add the translation to every `whirl/locale/*.json`; a test checks that each catalog has every text with the same `{placeholders}`.

## Running and Testing

Run the application from the checkout:

```sh
.venv/bin/python -m whirl
```

Open the wheel without a shortcut:

```sh
.venv/bin/python -m whirl --open photo.png
```

Before opening a pull request, make sure the test suite passes:

```sh
.venv/bin/python -m pytest
```

Desktop tests open real Dolphin windows, so they only run on request:

```sh
WHIRL_DESKTOP_TESTS=1 .venv/bin/python -m pytest tests/test_desktop.py
```

If you touch formats, engines or tools, also run the conversion matrix. It tries every conversion and tool the wheels offer on real sample files:

```sh
.venv/bin/python tests/matrix.py
```

## Adding a Converter

1. Subclass `Engine` in `whirl/engines/` and declare its `conversions`, `binaries` and Arch `package`.
2. Add an instance to `ENGINES` in `whirl/engines/__init__.py`; earlier engines win when several can do the same conversion.
3. Add a test that converts a real file and checks the output, then run the conversion matrix.

## Reporting Bugs

Please open a GitHub issue with:

* Distribution, Plasma version and session type (Wayland or X11)
* `whirl --version` output
* The file type and the wheel slice you chose
* The notification text, and the output of `whirl` started from a terminal
* Clear steps to reproduce the issue and expected vs. actual behavior

## Suggesting Features

Open an issue describing the feature, which wheel it belongs to (Convert, Tools or Actions), and which external tool it would need.

## Submitting Pull Requests

1. Fork the repository and create a focused branch from `main`.
2. Keep changes minimal, well-scoped, and free of unrelated refactoring.
3. Never weaken the file safety rules: originals are read only, existing files are never overwritten, and failed jobs leave nothing behind.
4. Add tests covering new behavior or bug fixes, and verify `.venv/bin/python -m pytest` passes.
5. Open a pull request explaining the problem, your changes, and what you tested.

## Licensing

By contributing, you agree that your source code contributions will be licensed under the [MIT License](LICENSE), and your documentation or visual asset contributions will be licensed under [CC-BY-4.0](LICENSE-CC-BY-4.0).
