Name:           whirl
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Convert, edit and move files from a radial wheel
License:        MIT
URL:            https://github.com/emirfaruktopal/whirl
Source0:        whirl-%{version}.tar.gz
BuildArch:      noarch

Requires:       python3 >= 3.11
Requires:       python3dist(pyside6)
Requires:       python3dist(python-xlib)
Requires:       ghostscript
Requires:       wl-clipboard
%if 0%{?suse_version}
Requires:       glib2-tools
Requires:       libnotify-tools
Requires:       ImageMagick
Requires:       /usr/bin/ffmpeg
Requires:       poppler-tools
Requires:       rsvg-convert
Requires:       bsdtar
%else
Requires:       glib2
Requires:       libnotify
Requires:       ImageMagick
# ffmpeg-free or RPM Fusion's ffmpeg, which has the H.264 encoder MP4 needs.
Requires:       /usr/bin/ffmpeg
Requires:       poppler-utils
Requires:       librsvg2-tools
Requires:       bsdtar
%endif
Suggests:       libreoffice
%if 0%{?suse_version}
Suggests:       pandoc-cli
%else
Suggests:       pandoc
%endif

%description
Select files in any file manager, tap Shift, Ctrl or Alt, and pick a format, tool
or action from the wheel. Everything runs locally with ImageMagick, FFmpeg,
Poppler, LibreOffice and Pandoc; files never leave the computer.

%prep
%autosetup

%build

%install
packaging/stage.sh %{buildroot}

%files
%license LICENSE
%doc README.md
%{_bindir}/whirl
%{_datadir}/whirl
%{_datadir}/applications/whirl.desktop
%{_datadir}/icons/hicolor/scalable/apps/whirl.svg
%{_datadir}/gnome-shell/extensions/whirl@emirfaruktopal.github.io
%config(noreplace) %{_sysconfdir}/xdg/autostart/whirl.desktop
