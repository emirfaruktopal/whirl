# PROJECT_CONTEXT.md

Handoff document for Whirl, kept under section 15 of `AGENTS.md`. It records verified facts. Anything not verified is marked **Unverified** or **Unknown**. For user-facing detail, read `README.md`; for contributor workflow, read `CONTRIBUTING.md`. This file does not repeat them.

Last updated: 2026-12-21. Current version: 0.4.11 (`whirl/__init__.py`, `pyproject.toml`).

## 1. What the project is

Whirl is a radial file converter and action wheel for Linux desktops. The user selects files in any file manager and taps Shift, Ctrl or Alt alone. A full-screen transparent window then shows a wheel:

- **Convert (Shift):** convert to another format, from about 40 formats.
- **Tools (Ctrl):** edits such as compressing, rotating, splitting PDFs or muting video.
- **Actions (Alt):** send through KDE Connect, put on the shelf, copy or move to a folder, copy the path, open a terminal, or zip.

**The problem it solves:** quick local conversions without opening an application or using an online converter. All work runs locally through existing command-line tools, and no file leaves the computer.

**Boundaries, as documented in `README.md`:**
- Whirl never reads `/dev/input`.
- It writes no Pages files and does not convert PDF to XLSX.
- RAR, Pages, PPT, XLS and DOC are input-only formats.
- Ubuntu 24.04 has no PySide6 package, so the distribution packages cannot be used there.

## 2. Technologies and architecture

| Item | Detail |
| --- | --- |
| Language and runtime | Python ≥ 3.11 |
| UI toolkit | PySide6 (Qt 6), via `PySide6-Essentials>=6.8` in `pyproject.toml`. Distribution packages use the system PySide6. |
| Python dependencies | No other required ones. `python-xlib` is optional and only used on X11. |
| External tools (optional) | ImageMagick, FFmpeg, librsvg (`rsvg-convert`), Poppler, Ghostscript, LibreOffice, Pandoc, bsdtar, wl-clipboard, libnotify, `gdbus`. A missing tool greys out its slices and names the package (`whirl/distro.py`). |
| Desktop integration | D-Bus service `org.whirl.Whirl` at `/Whirl`, with methods `Wheel`, `Files`, `Open` and `Settings`. Per-desktop integration is listed in the next table. |
| Development environment observed on 2026-12-21 | Python 3.14.10, PySide6 6.12.1 |

How each desktop is hooked up:

| Desktop | Lone-key detection | Reading the selection |
| --- | --- | --- |
| KDE Plasma 6 | KWin script `whirl/kwin/whirl.js` | Dolphin is read over D-Bus; elsewhere `org_kde_kwin_fake_input` presses Ctrl+C |
| X11 | RECORD and XTEST (`whirl/x11keys.py`) | XTEST presses Ctrl+C |
| Sway, Hyprland, labwc, Wayfire, COSMIC | The compositor's own release bindings, written by `whirl/usersetup.py` and `whirl/hooks.py` | `zwp_virtual_keyboard_v1` presses Ctrl+C; `whirl/wayland.py` speaks the Wayland wire protocol directly, with no dependency |
| GNOME | Shell extension `whirl/gnome/` using Mutter's locate-pointer key (Shift) | The extension presses Ctrl+C itself |

Data flow for one tap:
1. The desktop hook calls D-Bus `Wheel` (or `Files` on GNOME).
2. `app.py` reads the selection (`selection.py`). It presses Ctrl+C in the file manager, reads the copied files with `wl-paste` or Qt, and puts the previous clipboard back.
3. `ui/overlay.py` shows `ui/wheel.py`.
4. `registry.py` and `tools.py` decide which slices to offer.
5. `ui/jobs.py` runs `convert.convert()` in a thread pool.
6. `convert.py` writes to a temp file, verifies the magic bytes (`formats.py`) and publishes the output with no-overwrite semantics.

**Components** (one-line roles; module docstrings hold the details):
- `whirl/app.py`: entry point, single instance over D-Bus, tray icon, and the wiring between modules.
- `whirl/convert.py`: safe conversion runner, with cancel, progress and verification. `fileops.py` handles copy and move.
- `whirl/formats.py`: format catalogue and magic-byte detection.
- `whirl/registry.py`: the targets offered for a set of files.
- `whirl/engines/`: one class per tool. `ENGINES` priority order: Rsvg, ImageMagick, FFmpeg, Poppler, Subtitles, Tables, Pandoc, PdfToEpub, LibreOffice, LibreOfficeEpub, Archives.
- `whirl/helpers.py`: multi-step conversions, run as a child process so they can be cancelled.
- `whirl/tools.py`: the Ctrl tools and the Alt actions.
- `whirl/selection.py`, `wayland.py`, `x11keys.py`, `compositor.py`: reading the selection, detecting the focused window, and pressing keys.
- `whirl/usersetup.py`, `hooks.py`: per-user desktop setup and its removal. They run from `install.sh` and at Whirl's first start after any version change (the `setup` key in `~/.config/whirl/whirl.conf`).
- `whirl/kwin.py` and `whirl/kwin/whirl.js`: KDE integration. `whirl/gnome/`: the GNOME Shell extension.
- `whirl/i18n.py` and `whirl/locale/*.json`: interface translations. English text is the key; there are 23 catalogs.
- `whirl/ui/`: the wheel, the overlay, the job queue and progress window, the settings panel, and the shelf.

## 3. Folders and important files

| Path | Role |
| --- | --- |
| `whirl/` | Application package (see above) |
| `tests/` | pytest suite. `test_desktop.py` opens real Dolphin windows and runs only with `WHIRL_DESKTOP_TESTS=1`. `matrix.py` is a manual script that tries every conversion and tool on real samples. |
| `install.sh` | Per-user install from a checkout to `~/.local`. `--uninstall` removes it. Runs `pkill -f "python3 -m whirl"`. |
| `packaging/build.sh` | `deb`, `rpm` and `arch` build packages on the matching distribution. |
| `packaging/stage.sh` | Lays out installed files under DESTDIR; shared by all package formats. |
| `packaging/arch/PKGBUILD`, `packaging/whirl.spec`, `packaging/debian/control` | Package recipes. `@VERSION@` is filled in by `build.sh`. |
| `.github/workflows/release.yml` | On tag `v*`, runs two jobs (detailed below). |
| `.github/dependabot.yml` | Monthly Dependabot version-update PRs for the GitHub Actions in the workflow and the `pip` dependencies in `pyproject.toml`. For pip it uses `increase-if-necessary`, so lower bounds are raised only when a new release falls outside the range. |
| `data/` | Desktop entry and autostart entry. |
| `assets/` | README banner. |
| `README.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `LICENSE` (MIT), `LICENSE-CC-BY-4.0` (docs and assets) | Project documents. |
| `AGENTS.md` | Coding-agent rules. Untracked in Git as of 2026-12-21. |
| `web/` | Separate Git repository (`emirfaruktopal/whirlweb`), deployed by Vercel to https://whirlweb.vercel.app. Untracked here. |

The jobs in `release.yml`:
1. **`package`:** checks that the tag matches `__version__`, then builds deb (debian:13), rpm (fedora:latest, opensuse/tumbleweed) and arch (archlinux:base-devel) in containers.
2. **`release`:** creates the GitHub release with the four packages.

## 4. Developing, running, testing, releasing

**Develop and run:**
- Setup is in `CONTRIBUTING.md`: create a venv with `--system-site-packages` so the system PySide6 and the KDE theme load.
- Run from a checkout: `.venv/bin/python -m whirl`, or `.venv/bin/python -m whirl --open FILE`.

**Test:**
- Main suite: `.venv/bin/python -m pytest`. On 2026-12-21 the result was 121 passed and 2 skipped; the two skipped are the desktop tests.
- Desktop tests: `WHIRL_DESKTOP_TESTS=1 .venv/bin/python -m pytest tests/test_desktop.py`. Last run is **Unknown**.
- Conversion matrix: `.venv/bin/python tests/matrix.py`. Last run is **Unknown**.

**Release** (the procedure used for 0.4.1 to 0.4.11):
1. Bump `version` in `pyproject.toml` and `__version__` in `whirl/__init__.py`.
2. Commit as `chore: release X.Y.Z`.
3. Create the annotated tag `vX.Y.Z` and push `main` and the tag.
4. The workflow publishes the GitHub release.
5. Separately, the download commands in `web/index.html` are bumped by hand. The site's script also rewrites the deb, Fedora, openSUSE and Arch commands to the latest release at runtime.

**Distribution channels:**

| Channel | Status |
| --- | --- |
| GitHub Releases | `.deb`, Fedora `.rpm`, openSUSE `.rpm` (unsigned) and Arch `.pkg.tar.zst` |
| Distribution repositories (OBS, AUR, openSUSE Factory) | None. Dropped by the maintainer on 2026-12-21; see section 8. |

## 5. Implemented features and stages

Implemented and present in the code:
- Three wheels: Convert, Tools and Actions.
- About 40 formats (table in `README.md`).
- Drag-and-drop onto the wheel, with wheel switching mid-drag.
- Progress shown inside the wheel; batch jobs and cancel.
- Undo through the trash, only if the output is unchanged.
- File safety: originals are read only, outputs are published with `os.link` and never overwrite, magic bytes are verified, and failed jobs leave nothing behind. Since PR #4 there is a copy fallback when hard links are unsupported.
- Settings panel; 23 languages.
- Per-user setup that runs automatically after install or update.
- Distribution packages and automated releases.

Verified desktop coverage is listed in `README.md` under "Tested so far" and "Not tested yet". That list was written by the project author; its test runs are not reproducible from this repository.

Development stages, from the Git history:

| Date | Stage |
| --- | --- |
| 2026-12-17 | 0.1.0, KDE and Dolphin only |
| 2026-12-17 to 18 | Any file manager or desktop; X11, Sway, Hyprland and GNOME |
| 2026-12-19 | Automatic selection reading; labwc, Wayfire, COSMIC; i18n; settings panel; distribution packages; CI release; 0.4.0 |
| 2026-12-20 | GNOME fixes (issue #2); wheel hint layout; packaging dependencies; AUR and OBS tooling; five external PRs merged (#3 to #7) |
| 2026-12-21 | 0.4.7 and 0.4.8 published through GitHub and five OBS repositories |

Versions 0.2.x and 0.3.x have no tags or release commits. Whether they existed is **Unknown**.

## 6. In progress, planned, missing

There is no roadmap file in the repository. The items below come from maintainer conversations and are **not implemented**:

| Item | State |
| --- | --- |
| Fedora COPR | Not started. Needs a FAS account. |
| Ubuntu PPA | Not started. Needs a Launchpad account, a GPG key and a full `debian/` source package. Today the build only produces a binary `.deb`. |

Open untested areas are listed in `README.md` under "Not tested yet".

## 7. Known issues and technical constraints

- **KDE Plasma desktop, held icon:** pressing and holding a desktop icon without moving it, then tapping Shift, opens no wheel. After the pointer moves a few pixels (a real drag starts), it works. This was observed by the maintainer on 2026-12-21. The cause is believed to be that KWin does not fire modifier-only shortcuts while a mouse button is held; this is **Unverified** against the KWin source. Whirl cannot change it.
- **KDE Plasma desktop, selected icon:** with an icon selected (no drag), Shift did not open a wheel with the file, per a maintainer report on 2026-12-21. D-Bus monitoring showed the taps reach Whirl as window class `plasmashell`. The root cause was **not investigated**. `README.md` lists this path as "not tested yet".
- **GNOME:** a changed extension only loads after logging out and back in.
- **GNOME during a drag:** Wayland drag-and-drop withholds keys. The extension polls modifiers every 20 ms between dnd-enter and dnd-leave to catch Ctrl and Alt (commit 85774fe).
- **GNOME extension location:** GNOME prefers `~/.local/share` over `/usr/share`. `usersetup.py` removes a user copy when a system copy exists (commit a291a72).
- **Timing constants:** `COPY_TIMEOUT` is 0.6 s (`selection.py`, and 600 ms in the GNOME extension). `DRAG_WAIT_MS` is 600 (`ui/overlay.py`). With no files and no drag arriving, the overlay closes invisibly.
- **Fedora and openSUSE FFmpeg:** the distributions' own builds lack H.264, so MP4 needs RPM Fusion or Packman FFmpeg.
- **openSUSE GitHub rpm:** unsigned; it needs `--allow-unsigned-rpm`.
- **`whirl/app.py` `_x11_copy`:** catches every `Exception` from `x11keys.copy()` without logging it (from PR #6), so the reason a copy failed is lost.
- **Translations:** only the Turkish catalog was written by a native speaker (per `README.md`).

## 8. Technical decisions and reasons

Decisions recorded in commit messages and docs:
- **No `/dev/input`:** each desktop is hooked through its own sanctioned mechanism (README "How It Works"). Reading every keystroke would need extra permissions.
- **Read the selection with Ctrl+C:** every file manager supports it. The previous clipboard is restored. Dolphin uses its D-Bus Copy action instead (871ec22).
- **Clipboard writes:** KWin accepts a client's clipboard write only with a newer input serial, so Whirl does not write to the clipboard before the file manager copies (comment in `selection.py`).
- **No-overwrite publishing:** outputs are published with `os.link`, and the original file is never modified (README "File safety", CONTRIBUTING rule 3).
- **Setup at first start:** packages run per-user setup at the first start after any version change, so users do nothing manually. `whirl --remove-setup` undoes it (3f969bc).
- **LibreOffice and Pandoc:** declared as Recommends in deb and rpm so they install by default. Arch keeps them as optdepends (f37fb54).
- **GitHub releases only:** on 2026-12-21 the maintainer decided not to publish to distribution repositories. The OBS repositories (2026-12-20/21), the AUR recipe and the openSUSE Factory submission were removed; users download packages from GitHub releases or install from source. Do not reintroduce OBS, AUR or Factory publishing without the maintainer's decision. The spec still owns the GNOME extension directories, build-requires `hicolor-icon-theme`, and on openSUSE uses `%fdupes` and `desktop-file-utils` (9a1933d, e8feee5); these also keep rpmlint quiet for the GitHub rpm.
- **External PRs:** squash-merged one commit each. Conflicts with earlier PRs were resolved on the contributor's branch before merging (PRs #4, #5, #7).
- **Branch protection:** GitHub ruleset "Protect main" (id 30112194, active, no bypass actors) blocks deletion and force-push of the default branch. It does not require PRs or status checks, because changes are pushed directly to `main` and the only workflow runs on tags. Rewriting `main`'s history needs the ruleset disabled first (Settings → Rules → Rulesets).

## 9. History verifiable from Git

The full list is in `git log`. Tags `v0.4.0` to `v0.4.11` each have a GitHub release.

The tag `backup-v0.4.0-old` points to `330dd6f`, which is outside `main`. Maintainer records say the history was rewritten on 2026-12-19/20 to fix a commit e-mail address. The original content of that rewrite is **Unknown**.

| Date | Commits | Summary |
| --- | --- | --- |
| 2026-12-17 | e07d8c6 to 20625dc | 0.1.0; drop onto the wheel; progress in the wheel; Tools and Actions wheels and more formats; "every offered conversion and tool now works" (6fdd633); any file manager or desktop (152ed73); wheel over the Plasma desktop (330c5b9) |
| 2026-12-18 | 0afb921, 617bd9d, 6ac3138 | X11 lone keys; Sway, Hyprland and GNOME lone keys |
| 2026-12-19 | 871ec22 to a3e6c90 | Automatic selection reading; labwc, Wayfire, COSMIC; i18n; settings panel; packages; CI; 0.4.0; README demo video |
| 2026-12-20 | 9ce41cb, 85774fe | GNOME: Shell crash on clipboard restore, black backdrop, focus; Ctrl and Alt mid-drag; reliable selection (issue #2, closed) |
| 2026-12-20 | 89b5f74, 46a78e8 | The missing-tool hint moved from the slice to the hub ("Needs {packages}", in 23 catalogs) |
| 2026-12-20 | a291a72 | Remove a stale user copy of the GNOME extension |
| 2026-12-20 | f37fb54, 8368796, 01fd2d0 | Recommends for LibreOffice and Pandoc; AUR target; OBS job |
| 2026-12-20 | 3ac1355, 2cb952f, 4863020, c98b507, 51ab829 | PRs #3 to #7 by contributor m3lonxd. #3: plain `.gz` is no longer TAR.GZ (issue #1). #4: hardlink-less filesystems and `.tar.gz` names. #5: uppercase TSV, VTT metadata, `%` in PDF names, mixed-type errors. #6: labwc hook, gsettings parsing, Wayland state, X11 copy and action errors. #7: translated missing-tool errors. |
| 2026-12-20 to 21 | 1cdeed7 to fed131d | Releases 0.4.1 to 0.4.8 |
| 2026-12-21 | 9a1933d, a8a209c | OBS openSUSE and Fedora repositories; README "From a repository" |

## Development history

### 2026-12-21: Release 0.4.11
- **Change:** version 0.4.10 to 0.4.11 in `pyproject.toml` and `whirl/__init__.py`; tag `v0.4.11`.
- **Reason:** maintainer request.
- **Changes since 0.4.10:**
  - `actions/checkout@v7` (#10).
  - Dependabot's pip `increase-if-necessary` setting.
  - `main` branch ruleset notes.
  - There is no application code change.
- **Verification:** `.venv/bin/python -m pytest` before tagging gave 121 passed and 2 skipped (the desktop tests). This is the first release run with `actions/checkout@v7`. Its result is checked after the tag is pushed and is not recorded in this entry.

### 2026-12-21: Handle Dependabot PRs #10 to #12
- **Change:**
  - Merged #10 (03431d1): `actions/checkout@v7` in `release.yml`.
  - Closed #11 (`setuptools>=84.2.1`) and #12 (`PySide6-Essentials>=6.12.1`) with explanatory comments.
  - `.github/dependabot.yml` sets `versioning-strategy: increase-if-necessary` for pip.
- **Reason:**
  - The lower bounds are deliberate:
    - `setuptools>=77` is the first release that accepts the SPDX `license = "MIT"` string. Debian 13 has setuptools 78.1.1.
    - `PySide6-Essentials>=6.8` matches Debian 13's PySide6 6.8.2.
  - Raising them gains nothing and would push pip users off the distribution packages.
  - By default Dependabot would reopen such PRs every month.
- **Technical decisions:** for checkout v5 to v7, the release notes were reviewed. Node.js 24 is used, and credentials are now persisted to a separate file; the workflow does not push to git. v7 blocks fork-PR checkout on `pull_request_target`/`workflow_run`, which the workflow does not use.
- **Verification:**
  - The YAML parses.
  - The Debian versions were read from sources.debian.org on 2026-12-21.
  - `actions/checkout@v7` is **unverified until the next release run**.

### 2026-12-21: Protect main from deletion and force-push
- **Change:** created the GitHub ruleset "Protect main" (id 30112194) with the rules `deletion` and `non_fast_forward` on `~DEFAULT_BRANCH`. It has no bypass actors. This entry is the only repository file change.
- **Reason:** GitHub warned that `main` was unprotected, and the maintainer approved blocking deletion and force-push only.
- **Technical decisions:** PRs and status checks were deliberately not required (see section 8).
- **Verification:** `gh api repos/emirfaruktopal/whirl/rules/branches/main` returns `deletion,non_fast_forward`.

### 2026-12-21: Release 0.4.10
- **Change:** version 0.4.9 to 0.4.10 in `pyproject.toml` and `whirl/__init__.py`; tag `v0.4.10`.
- **Reason:** maintainer request.
- **Changes since 0.4.9:**
  - Distribution repositories were dropped (3b64fce): no OBS job and no `aur`/`obs` build targets.
  - The spec carries the openSUSE rpmlint fixes (e8feee5).
  - Dependabot was added (c716884).
  - `upload-artifact@v7` and `download-artifact@v8` (#8, #9).
  - There is no application code change.
- **Verification:** `.venv/bin/python -m pytest` before tagging gave 121 passed and 2 skipped (the desktop tests). This release is the first run of the release workflow with the new artifact actions and spec. Its result is checked after the tag is pushed and is not recorded in this entry.

### 2026-12-21: Merge Dependabot PRs #8 and #9
- **Change:**
  - `release.yml` now uses `actions/upload-artifact@v7` (#8, 5b9e1ea) and `actions/download-artifact@v8` (#9, f2aec36).
  - Both were squash-merged.
- **Reason:** the first Dependabot version-update PRs, approved by the maintainer.
- **Technical decisions:** the release notes were reviewed before merging.
  - Both actions now run on Node.js 24. The upload step runs inside glibc-based containers (Debian, Fedora, openSUSE and Arch), so this is expected to work.
  - Breaking changes that do not apply here:
    - `archive: false` is opt-in, and the workflow does not set it.
    - download-artifact v5 changed the output path of single-artifact downloads by ID. The release job downloads all artifacts, without a name and with `merge-multiple`.
  - Now enabled by default: download-artifact v8 fails on a digest mismatch.
- **Verification:** no CI ran, because the workflow runs only on `v*` tags. **Unverified until the next release.** If the next release fails at the upload or download step, these two PRs are the first suspects.
- **Remaining work:** check the next release run. `actions/checkout` is still at v4, and the latest is v7.0.1; Dependabot may open a PR for it.

### 2026-12-21: Turn on Dependabot
- **Change:**
  - On GitHub, Dependabot security updates were enabled. Dependabot alerts were already on.
  - New `.github/dependabot.yml` requests monthly version-update PRs for `github-actions` and `pip`.
- **Reason:** the maintainer asked for Dependabot's alerts, security PRs and version updates.
- **Impact:** Dependabot opens PRs, and the maintainer merges or closes them. It does not watch the system tools that distributions install (ImageMagick, FFmpeg, LibreOffice and others).
- **Verification:**
  - `gh api repos/emirfaruktopal/whirl/automated-security-fixes` returns `enabled: true`.
  - `vulnerability-alerts` returns 204.
  - 0 open alerts.
  - The YAML parses.
  - Not verified: the first Dependabot run, which starts only after the file is on `main`.

### 2026-12-21: Stop publishing to distribution repositories
- **Change:**
  - Withdrew OBS submit request 1407725 (`X11:Utilities`).
  - Deleted the OBS projects `home:emirfaruktopal` (Arch, Tumbleweed, Leap 16.0, Fedora 44 and 45 repositories) and `home:emirfaruktopal:factory`.
  - Deleted the GitHub secrets `OBS_USER` and `OBS_PASSWORD`.
  - In the repository:
    - Removed the `obs` job from `release.yml`.
    - Removed the `aur` and `obs` targets from `build.sh`.
    - Removed the PKGBUILD `Maintainer` line, `packaging/whirl.changes` and the spec's empty `%changelog`.
    - Removed README "From a repository".
  - On the site (`web/`, separate repository), the Fedora, openSUSE and Arch tabs again show only the GitHub release download commands, at 0.4.9.
- **Reason:** the maintainer decided that users should download Whirl from GitHub, as before, and not from distribution repositories.
- **Technical decisions:** the spec fixes from e8feee5 (full `Source0` URL, `%fdupes`, `/usr/bin/notify-send`, `desktop-file-utils`) were kept at the maintainer's choice, because they also apply to the GitHub rpm.
- **Impact:** anyone who added the OBS repository gets an error from `pacman -Syu`, `zypper refresh` or `dnf upgrade` until they remove it. This includes the maintainer's own machine (`[home_emirfaruktopal_Arch]` in `/etc/pacman.conf`). The deletion cannot be undone.
- **Verification:**
  - `osc ls` returns 404 for both projects.
  - `gh secret list` is empty.
  - Request 1407725 was revoked (`osc request revoke` returned `ok`).
  - `sh -n packaging/build.sh` passes.
  - The workflow parses as YAML.
  - `build.sh foo` prints the new usage and exits 2.
  - Tumbleweed container: the rpm builds. rpmlint gives 1 error, `no-changelogname-tag`; the GitHub rpm gave the same error before OBS work.
  - Fedora 45 container: the rpm builds.
  - Not run: Arch `makepkg` (only a comment line changed), pytest (no Python change), a release workflow run.
- **Remaining work:** none planned.

### 2026-12-21: Record the X11:Utilities submit request
- **Change:** sections 4 and 6 now name OBS submit request 1407725 and its state.
- **Reason:** the request was opened on 2026-12-21 with the maintainer's approval. It changed the project's status but no repository file.
- **Verification:** `osc request show 1407725` showed the request in state `new`, with the action `submit: home:emirfaruktopal:factory/whirl@1 -> X11:Utilities`.
- **Remaining work:** wait for the `X11:Utilities` review, then submit to `openSUSE:Factory`.

### 2026-12-21: Prepare the spec for openSUSE Factory
- **Change:**
  - `packaging/whirl.spec`: `Source0` is now the full GitHub archive URL. On openSUSE it build-requires `desktop-file-utils` and `fdupes`, runs `%fdupes` on `/usr/share`, and requires `/usr/bin/notify-send` instead of `libnotify-tools`. It ends with an empty `%changelog`.
  - New `packaging/whirl.changes`.
  - `packaging/build.sh obs` copies `whirl.changes`.
  - `.github/workflows/release.yml`: the openSUSE container installs `desktop-file-utils` and `fdupes`, because rpmbuild checks build dependencies.
- **Reason:** the Tumbleweed build on OBS reported 4 rpmlint errors: `no-changelogname-tag` twice, `invalid-desktopfile` and `explicit-lib-dependency`. It also reported 4 warnings: `files-duplicate` three times and `no-%check-section`. Factory reviewers would likely decline that.
- **Technical decisions:**
  - `invalid-desktopfile` could not be reproduced with `desktop-file-validate` on Arch or in a Tumbleweed container, and the OBS log gave no detail. Adding `desktop-file-utils` to the build root cleared it on OBS; the exact cause remains **Unverified**.
  - `%fdupes` runs only on openSUSE, where the macro exists.
  - The Factory staging package lives in a separate subproject so that the Arch PKGBUILD is not part of a Factory submission.
- **Affected areas:** `packaging/whirl.spec`, `packaging/whirl.changes`, `packaging/build.sh`, `.github/workflows/release.yml`. The OBS project `home:emirfaruktopal:factory` was created outside the repository.
- **Verification:**
  - Tumbleweed container, `packaging/build.sh rpm` with this tree: the build succeeded. rpmlint gave 1 error, `no-changelogname-tag`, which is expected because rpmbuild does not merge the `.changes` file.
  - Fedora 45 container: the rpm built.
  - OBS `home:emirfaruktopal:factory/whirl` Tumbleweed build: succeeded, rpmlint 0 errors and 1 warning.
  - Not run: the pytest suite (no Python file changed); a GitHub release run with the new workflow line; the main `home:emirfaruktopal/whirl` package with these files (it updates at the next tag).
- **Remaining work:**
  - Submit to `X11:Utilities` (done the same day: request 1407725), then to Factory. Both need approval.
  - Add a `whirl.changes` entry with each release.
  - Keep `home:emirfaruktopal:factory` in step with releases. It is updated by hand.

### 2026-12-21: Release 0.4.9
- **Change:** version 0.4.8 to 0.4.9 in `pyproject.toml` and `whirl/__init__.py`; tag `v0.4.9`.
- **Reason:** maintainer request. The only change since 0.4.8 is this file (commit 70428b7); there is no code change.
- **Verification:** `.venv/bin/python -m pytest` before tagging: 121 passed, 2 skipped (desktop tests). The release workflow and OBS builds are checked after the tag is pushed; their results are not recorded in this entry.

### 2026-12-21: Create PROJECT_CONTEXT.md

- **Change:** added this file. No other file was changed.
- **Reason:** `AGENTS.md` section 15 requires a persistent handoff document.
- **Sources:**
  - `AGENTS.md`, `README.md`, `CONTRIBUTING.md`, `pyproject.toml`
  - Module docstrings, `install.sh`, `packaging/`, `.github/workflows/release.yml`
  - `git log` and tags; GitHub issues, PRs and releases (`gh`)
  - Records from the maintainer's working session of 2026-12-20/21: the OBS setup, the Plasma desktop observations, and AUR registration being closed
- **Verification:** `.venv/bin/python -m pytest` gave 121 passed and 2 skipped (the desktop tests, not requested). The desktop tests and `tests/matrix.py` were not run.
- **Remaining work:** keep this file current with every change, per `AGENTS.md` §15.
