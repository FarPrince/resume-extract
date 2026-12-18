Name:           resume-copier
Version:        2.5.0
Release:        1%{?dist}
Summary:        Spreadsheet-style click-to-copy resume fields for job applications
License:        GPL-3.0-or-later
BuildArch:      noarch

# Keep real file mtimes. Clamping them to SOURCE_DATE_EPOCH gave every release the same
# timestamps, so Qt's QML cache kept serving the previous release's compiled UI.
%global clamp_mtime_to_source_date_epoch 0
%global source_date_epoch_from_changelog 0

Requires:       python3
Requires:       python3-pyside6
Requires:       qt6-qtdeclarative
Requires:       kf6-kirigami

%description
Resume Copier parses a resume (and an optional references sheet) into a
keyboard-driven spreadsheet in a native Material 3 Expressive window.
Move with the arrow keys, press Enter to copy the highlighted cell, and
search with Ctrl+F. Cells can be edited, added, or removed, and the resume
can be re-extracted without losing manual edits.

%prep
# No source tarball: built with --define "srcdir ..." and "packagingdir ..."
# pointing at the checked-out project tree.

%install
rm -rf "%{buildroot}"
mkdir -p "%{buildroot}/usr/lib/resume-copier/qml"
mkdir -p "%{buildroot}/usr/bin"
mkdir -p "%{buildroot}/usr/share/applications"
mkdir -p "%{buildroot}/usr/share/icons/hicolor"

for f in main.py controller.py palette.py sheet.py store.py parser.py taxonomy.py cli.py; do
    install -m 644 "%{srcdir}/$f" "%{buildroot}/usr/lib/resume-copier/$f"
done
for f in "%{srcdir}"/qml/*; do
    install -m 644 "$f" "%{buildroot}/usr/lib/resume-copier/qml/$(basename "$f")"
done

install -m 755 "%{packagingdir}/resume-copier-launcher" "%{buildroot}/usr/bin/resume-copier"
install -m 755 "%{packagingdir}/resume-copier-update" "%{buildroot}/usr/bin/resume-copier-update"
install -m 644 "%{packagingdir}/io.github.farprince.ResumeCopier.desktop" "%{buildroot}/usr/share/applications/io.github.farprince.ResumeCopier.desktop"
install -D -m 644 "%{packagingdir}/icons/hicolor/scalable/apps/io.github.farprince.ResumeCopier.svg" "%{buildroot}/usr/share/icons/hicolor/scalable/apps/io.github.farprince.ResumeCopier.svg"

%files
/usr/lib/resume-copier
/usr/bin/resume-copier
/usr/bin/resume-copier-update
/usr/share/applications/io.github.farprince.ResumeCopier.desktop
/usr/share/icons/hicolor/scalable/apps/io.github.farprince.ResumeCopier.svg

%changelog
* Mon Dec 14 2026 FarPrince <noreply@localhost> - 2.5.0-1
- Read the new resume layout: bold bullets such as "GPA: 4.0" are no longer taken as sections, "Skills & Interests" and "Extracurricular Activities" are recognised, and wrapped project titles are kept whole with their dates.
- Look for the documents in Applications/Docs, falling back to the old location, including for existing data.
- Keep data.json and its backup readable by the owner only; cap the size read from a .docx; reject a malformed data.json.
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.4.1-1
- Cell outlines follow the rounded corners of each card instead of running straight past them.
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.4.0-1
- Material colors are generated from the KDE accent color and follow it live (accent-from-wallpaper included).
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.3.0-1
- Scroll with KDE's own wheel handler (Kirigami) so wheel and touchpad follow the desktop settings; drop the app's speed slider.
- New app id io.github.farprince.ResumeCopier so the taskbar loads the accent-colored icon instead of a cached copy of the old one.
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.2.0-2
- Fix upgrades showing the previous release's UI: disable the QML disk cache and stop clamping file mtimes.
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.2.0-1
- Resume-page icon that follows the KDE accent color; faster scrolling with touchpad momentum and a speed setting.
- In-app instructions for updating from new documents with Claude; resume-copier-update command.
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.1.0-2
- Tear down the QML engine before the controller on quit (fixes null-property errors at exit).
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.1.0-1
- Card grid layout, search/grid focus modes, system-style scrolling, new icon set, update CLI.
* Sun Oct 25 2026 FarPrince <noreply@localhost> - 2.0.0-1
- Rewrite as a native Qt Quick app (Material 3 Expressive) with a keyboard-driven spreadsheet UI.
* Tue Sep 01 2026 FarPrince <noreply@localhost> - 1.0.0-1
- Initial packaging (GTK/WebKit).
