# ET-2920

**English | [Türkçe](README.tr.md)**

A desktop control panel for Epson ET-2920 devices: print, scan, copy, check ink levels and run maintenance tasks from one light, modern PyQt6 window on Linux.

![Platform: Linux](https://img.shields.io/badge/platform-Linux-informational)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Qt: PyQt6](https://img.shields.io/badge/Qt-PyQt6-41cd52)
![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)

> **Disclaimer.** ET-2920 is an **unofficial, independent community project**. It has no affiliation with, and is not approved, endorsed or sponsored by, Seiko Epson Corporation. "Epson" and "EcoTank" are trademarks of Seiko Epson Corporation; they are used here only to describe the compatible device. This project does not use any Epson logo, proprietary design or Epson software; it talks to the printer through standard CUPS, SANE and SNMP.

<!-- Screenshots to be added: place the PNG files under docs/screenshots/ -->
![Print page](docs/screenshots/print.png)

## Table of contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Architecture](#architecture)
- [Contributing](#contributing)
- [Troubleshooting](#troubleshooting)
- [Releases and CI](#releases-and-ci)
- [Changelog](#changelog)
- [FAQ](#faq)
- [License](#license)
- [Disclaimer](#disclaimer)

## Features

- **Print** – drag and drop (or pick) a PDF, PNG/JPEG, TXT, ODT or DOCX file; choose printer, copies, paper size (A4, A5, A3, Letter, Legal), orientation, print quality (75–2400 DPI presets, mapped to CUPS draft/normal/best) and duplex. Printing goes through CUPS (`pycups`).
- **Scan** – multi-page scanning through SANE (`scanimage`, works with `sane-airscan`/eSCL network scanners). Choose resolution (75–1200 DPI), colour mode (colour, grayscale, black & white), page size and a start delay. Per page you can crop, rotate, adjust image settings, and reorder pages (including duplex interleave helpers). Save as multi-page **PDF**, **PNG** or **JPEG**.
- **Copy** – a guided scan → print flow with printer, copies and quality selection.
- **Maintenance** – print a nozzle-check page, start a head-cleaning cycle (uses ink), and print an alignment page.
- **Ink levels** – read over SNMP (Printer-MIB) and shown in a dialog, with a warning dot in the status bar. The printer IP is discovered via `avahi-browse` (mDNS) with a fallback to the CUPS device URI.
- **Command palette** – press `Ctrl+K` to jump to any page or run common actions.
- **Toast notifications** and animated, shadcn-style light theme.
- **Language** – Turkish / English (TR | EN) selector; the app restarts to apply the change.

> The interface was originally written in Turkish; the TR/EN language option is being rolled out in the current development version.

## Screenshots

<!-- Screenshots to be added -->

| Print | Scan |
|---|---|
| ![Print](docs/screenshots/print.png) | ![Scan](docs/screenshots/scan.png) |
| **Copy** | **Maintenance** |
| ![Copy](docs/screenshots/copy.png) | ![Maintenance](docs/screenshots/maintenance.png) |

![Command palette](docs/screenshots/palette.png)

## Requirements

**Python packages**

| Package | Used for |
|---|---|
| PyQt6 | the whole UI (required, the app does not start without it) |
| Pillow | scan preview, crop/brightness, saving PDF/PNG/JPEG, copy |
| pycups | print queues, printing, head-cleaning test page |
| python-sane | start-up check for scanning support (if missing, a setup screen is shown) |

**System tools** (called as subprocesses)

| Tool | Used for |
|---|---|
| `scanimage` (SANE) | finding the scanner and scanning |
| `snmpwalk` (net-snmp) | ink levels |
| `avahi-browse` (Avahi) | discovering the printer IP |
| `lp` (CUPS client) | nozzle-check and alignment pages |
| CUPS server (`cupsd`) | print queues (local or remote) |
| `sane-airscan` (recommended) | eSCL/WSD network scanner driver |

The maintenance test pages use `/usr/share/cups/data/testprint`, shipped by `libcupsfilters` (Arch/Fedora) or `cups-filters` / `libcupsfilters2-common` (Debian/Ubuntu).

**Install dependencies**

```sh
# Arch / CachyOS / Manjaro
sudo pacman -S python python-pyqt6 python-pillow python-pycups python-sane \
    sane net-snmp avahi cups libcupsfilters sane-airscan
```

```sh
# Debian / Ubuntu
sudo apt install python3 python3-pyqt6 python3-pil python3-cups python3-sane \
    sane-utils snmp avahi-utils cups cups-client cups-filters sane-airscan
```

```sh
# Fedora
sudo dnf install python3 python3-pyqt6 python3-pillow python3-cups python3-sane \
    sane-backends net-snmp-utils avahi-tools cups cups-client libcupsfilters sane-airscan
```

The full mapping (including verification notes) is in [packaging/common/DEPENDENCIES.md](packaging/common/DEPENDENCIES.md).

## Installation

Release artifacts are named after the app (`et-2920`). Download the one for your system from the project's Releases page.

### Run from source

```sh
git clone <repository-url>
cd <repository-directory>
python main.py
```

### AppImage

```sh
chmod +x et-2920-1.0.1-x86_64.AppImage
./et-2920-1.0.1-x86_64.AppImage
```

### Debian / Ubuntu (`.deb`)

```sh
sudo apt install ./et-2920_1.0.1-1_all.deb
```

### Fedora / openSUSE (`.rpm`)

```sh
sudo dnf install ./et-2920-1.0.1-1.noarch.rpm
```

### Arch Linux (AUR / local package)

```sh
sudo pacman -U et-2920-1.0.1-1-any.pkg.tar.zst
```

An AUR `PKGBUILD` lives in [packaging/aur/](packaging/aur/).

### Flatpak

```sh
flatpak install --user io.github.ilkerbesken.Et2920.flatpak
flatpak run io.github.ilkerbesken.Et2920
```

> Flatpak caveat: the maintenance test pages read `/usr/share/cups/data/testprint`, which is not available inside the Flatpak runtime, so nozzle check / alignment may not work there. See [packaging/common/DEPENDENCIES.md](packaging/common/DEPENDENCIES.md).

### Building the packages yourself

```sh
./packaging/build-all.sh                  # source archive + all formats + consistency check
./packaging/build-all.sh --only deb,rpm   # only selected formats
```

Artifacts are written to `packaging/dist/`. A format whose build tools are missing is skipped. Details per format: [packaging/README.md](packaging/README.md).

## Usage

**First run.** Turn the printer on and put it on the same network as your computer, then start the app. The status bar shows the detected printer and connection state. If `python-sane` is missing, a setup screen offers to install it or to continue without scanning.

**Finding the printer.** The app lists CUPS queues and prefers one whose name contains "epson" or "ET". For ink levels it finds the IP with `avahi-browse -rp _ipp._tcp` and falls back to the CUPS `device-uri`, then queries it with `snmpwalk -v1 -c public`.

**Pages**

1. **Print** – drop a file on the drop zone (or click it), pick options, press *Print*.
2. **Scan** – set resolution/colour/page size, press *Scan new page*; repeat or *Add page*; edit pages; *Save all* as PDF/PNG/JPEG.
3. **Copy** – choose printer, copies and quality, then *Start copying* (scan, then print).
4. **Maintenance** – nozzle-check page, head cleaning (consumes ink), alignment page.
5. **Ink** – the *Ink* button in the status bar opens the ink-level dialog.

**Keyboard shortcuts**

| Shortcut | Action |
|---|---|
| `Ctrl+K` | open the command palette (go to a page, choose a file to print, refresh printers, run maintenance actions) |

**Language.** Pick TR or EN in the language option; the application restarts to apply it.

## Architecture

```
.
├── main.py                 # the entire application (single file, PyQt6)
├── CLAUDE.md               # project conventions
├── packaging/              # AppImage, deb, rpm, AUR, Flatpak build scripts
│   ├── build-all.sh
│   ├── common/             # metadata.env, launcher, desktop/metainfo, icons, LICENSE
│   ├── appimage/ deb/ rpm/ aur/ flatpak/
│   └── dist/               # build output
├── .github/workflows/      # build.yml, release.yml, aur-publish.yml
└── docs/screenshots/       # screenshots (to be added)
```

Main classes in `main.py`:

| Area | Classes |
|---|---|
| Window and shell | `MainWindow`, `SidebarNav`, `StatusBar`, `StatusDot`, `SetupScreen` |
| Pages | `PrintPage`, `ScanPage`, `CopyPage`, `MaintenancePage` |
| Scan editing | `PageThumb`, `PageEditDialog`, `CropOverlay` |
| Ink | `InkLevelWidget` |
| Background work | `PrintWorker`, `ScanWorker`, `MaintenanceWorker`, `InstallWorker` (all `QThread`) |
| Design system | colour/radius/motion tokens at the top of the file; `Button`, `Switch`, `RoundCheckBox`, `StyledComboBox`, `CounterWidget`, `DropZone`, `AnimatedNumber`, `ShimmerBar`, `Toast`, `CommandPalette` |

The design system is a zinc-neutral light theme with accent colours per page (print, scan, copy, maintenance) and eased animations.

## Contributing

1. Fork and clone the repository.
2. Install the [requirements](#requirements) and run `python main.py`.
3. Keep changes focused and follow the style of the surrounding code (single file, token-based colours, no hard-coded colours outside the token block).
4. Before committing, check the syntax:

   ```sh
   python -c "import ast; ast.parse(open('main.py').read())"
   ```

5. If you touch packaging, run `./packaging/common/check-consistency.sh`.
6. Open a pull request describing the change and, for UI work, include a screenshot.

Naming note: user-facing names, packages and artifacts use `et-2920`; the manufacturer's name only appears in this README.

## Troubleshooting

- **"CUPS not found" / no printers listed** – install and start CUPS (`sudo systemctl enable --now cups`) and add the printer (`http://localhost:631`). Ensure `python-pycups` is installed.
- **"Scanner not found"** – the printer must be on and on the same network. Check `scanimage -L`. Install `sane-airscan` for eSCL network scanning; make sure `scanimage` is installed.
- **Ink levels show "unknown" or "?"** – install `snmpwalk` and `avahi-browse`, check that the printer answers SNMP v1 (community `public`): `snmpwalk -v1 -c public <printer-ip> 1.3.6.1.2.1.43.11.1.1.9`.
- **Setup screen about python-sane** – install `python-sane` / `python3-sane` for your distribution. The in-app installer only supports Arch (`pkexec pacman`, fallback `paru`).
- **Nozzle check / alignment fails** – make sure `lp` is installed and `/usr/share/cups/data/testprint` exists (see [Requirements](#requirements)).
- **Printing fails** – run `lpstat -p -d` and check the queue is enabled and not paused.

## Releases and CI

Pushing a tag `vX.Y.Z` that matches `VERSION` in [packaging/common/metadata.env](packaging/common/metadata.env) triggers `.github/workflows/release.yml`, which builds all packages and attaches them to a GitHub Release. `build.yml` builds the packages on every push and pull request; `aur-publish.yml` publishes the AUR package.

## Changelog

### 1.0.1 (2026-11-30)

- New light interface
- Command palette (Ctrl+K)
- Toast notifications and animated counters
- Turkish / English language option
- Dropdown fixes
- Package and application identifiers renamed to `et-2920` / `io.github.ilkerbesken.Et2920`

### 1.0.0 (2026-11-28)

- First packaged release

## FAQ

**Does it work with other printers?** It is designed for Epson ET-2920 devices. Other CUPS/SANE printers may partly work, but this is untested.

**Does it need Epson's drivers or software?** No. It uses CUPS, SANE and SNMP only.

**Does it run on Windows or macOS?** No, it targets Linux.

**Why is the app a single file?** It keeps packaging simple; see [Architecture](#architecture).

## License

The packaging directory ships the GNU General Public License v3 text ([packaging/common/LICENSE](packaging/common/LICENSE)) and the package metadata declares `GPL-3.0-or-later`. A top-level `LICENSE` file has not been added to the repository yet. <!-- License: TBD — confirm and add LICENSE at the repo root. -->

## Disclaimer

ET-2920 is an unofficial, independent community project. It is not affiliated with, authorized, endorsed or sponsored by Seiko Epson Corporation. Epson and EcoTank are trademarks of Seiko Epson Corporation, used here only to identify the compatible device. No Epson logo, proprietary design or software is included. Use at your own risk; maintenance functions such as head cleaning consume ink.
