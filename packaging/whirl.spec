Name:           whirl
Version:        @VERSION@
Release:        1%{?dist}
Summary:        Convert, edit and move files from a radial wheel
License:        MIT
URL:            https://github.com/emirfaruktopal/whirl
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz
BuildArch:      noarch
# stage.sh byte-compiles the modules.
BuildRequires:  python3
%if 0%{?suse_version}
# Owns the icon directories; openSUSE refuses a package that leaves them unowned.
BuildRequires:  hicolor-icon-theme
# rpmlint validates the desktop entry with it; fdupes links the files installed twice.
BuildRequires:  desktop-file-utils
BuildRequires:  fdupes
%endif

Requires:       python3 >= 3.11
Requires:       python3dist(pyside6)
Requires:       python3dist(python-xlib)
Requires:       ghostscript
Requires:       wl-clipboard
%if 0%{?suse_version}
Requires:       glib2-tools
Requires:       /usr/bin/notify-send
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
Recommends:     libreoffice
%if 0%{?suse_version}
Recommends:     pandoc-cli
%else
Recommends:     pandoc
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
%if 0%{?suse_version}
%fdupes %{buildroot}%{_datadir}
%endif

%files
%license LICENSE
%doc README.md
%{_bindir}/whirl
%{_datadir}/whirl
%{_datadir}/applications/whirl.desktop
%{_datadir}/icons/hicolor/scalable/apps/whirl.svg
%dir %{_datadir}/gnome-shell
%dir %{_datadir}/gnome-shell/extensions
%{_datadir}/gnome-shell/extensions/whirl@emirfaruktopal.github.io
%config(noreplace) %{_sysconfdir}/xdg/autostart/whirl.desktop

%changelog
