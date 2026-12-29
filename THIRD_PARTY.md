# Third-party notices · Hinweise zu Drittsoftware

## Superlight 1.0.11

**Copyright © 2026 Superlight** · **[GPL-3.0-or-later](https://github.com/xapp-project/superlight/blob/1.0.11/LICENSES/GPL-3.0-or-later.txt)**

[Source / Quellcode](https://github.com/xapp-project/superlight/tree/1.0.11) · [Copyright notice / Urheberrechtshinweis](https://github.com/xapp-project/superlight/blob/1.0.11/debian/copyright) · [Icon source / Symbol im SVG-Format](https://github.com/xapp-project/superlight/blob/1.0.11/data/superlight.svg)

**English.** System Monitor Plus is an independent extension of Superlight. Since 27 December 2026, Plus has provided its own performance view, hardware sampling, charts and navigation. When Superlight is available, Plus subclasses Superlight’s application and window classes and imports its views and helpers from the installed package. The installer leaves the system package unchanged.

The package launcher uses the theme icon `utilities-system-monitor`. The integrated header and personal launcher can request the installed `superlight` icon by name. The screenshots in `docs/screenshots/` and `docs/screenshots/en/` show that icon and system theme elements alongside the Plus interface. The screenshots use sample data. The original artwork remains subject to its own terms. Project and product names identify the software and hardware shown. This project is independent of Linux Mint, XApp and the hardware vendors.

**Deutsch.** Systemüberwachung Plus ist eine unabhängige Erweiterung von Superlight. Seit dem 27. Dezember 2026 ergänzt Plus eine eigene Leistungsansicht mit Hardwaremessung, Diagrammen und Navigation. Bei installiertem Superlight erweitert Plus die Anwendungs- und Fensterklassen von Superlight und lädt dessen Ansichten und Hilfsfunktionen aus dem installierten Paket. Der Installer lässt das Systempaket unverändert.

Der Paketstarter nutzt das Designsymbol `utilities-system-monitor`. Die integrierte Titelleiste und der persönliche Starter können das installierte Symbol `superlight` über seinen Namen anfordern. Die Screenshots in `docs/screenshots/` und `docs/screenshots/en/` zeigen dieses Symbol und Elemente des Systemdesigns zusammen mit der Plus-Oberfläche und Beispieldaten. Für fremde Grafiken gelten die jeweiligen Lizenzbedingungen. Projekt- und Produktnamen bezeichnen die gezeigte Software und Hardware. Das Projekt ist unabhängig von Linux Mint, XApp und den Hardwareherstellern.

## System packages · Systempakete

The table covers the main dependencies checked on Linux Mint 27. The repository and installer do not ship these packages, drivers or font files. Individual files may have additional notices. For the installed version, see `/usr/share/doc/<package>/copyright`.

Die Tabelle nennt die wichtigsten unter Linux Mint 27 geprüften Abhängigkeiten. Repository und Installer liefern diese Pakete, Treiber und Schriftdateien nicht mit. Für einzelne Dateien können weitere Hinweise gelten. Die Angaben zur installierten Version stehen unter `/usr/share/doc/<Paket>/copyright`.

| Component · Komponente | License summary · Lizenzüberblick | Mint package · Mint-Paket |
| --- | --- | --- |
| [Python 3](https://docs.python.org/3/license.html) | PSF License 2.0 and component notices | `python3.14` |
| PyGObject, GI Cairo bridge | LGPL-2.1-or-later | `python3-gi`, `python3-gi-cairo` |
| GTK 3, GDK, GLib, Pango | LGPL family, additional file-specific notices | `libgtk-3-0t64`, `libglib2.0-0t64`, `libpango-1.0-0` |
| [Pycairo](https://pycairo.readthedocs.io/en/latest/), [Cairo](https://www.cairographics.org/) | LGPL-2.1-only OR MPL-1.1 | `python3-cairo`, `libcairo2` |
| psutil | BSD-3-Clause | `python3-psutil` |
| XApp, Python XApp | LGPL-3.0-only, LGPL-2.0-or-later respectively | `libxapp1`, `python3-xapp` |
| UPower client library | GPL-2.0-or-later | `libupower-glib3` |
| setproctitle | BSD-3-Clause, additional file-specific notices | `python3-setproctitle` |
| XApp symbolic icons | LGPL-3.0-only with per-icon exceptions | `xapp-symbolic-icons` |
| Lato, Noto Sans | OFL-1.1 | `fonts-lato`, `fonts-noto-core` |
| `lsblk` | GPL-2.0-or-later for `misc-utils/lsblk.c` | `util-linux` |
| `desktop-file-validate` | GPL-2.0-or-later | `desktop-file-utils` |
| `nvidia-smi` | NVIDIA Driver License Agreement | `nvidia-utils-620` on the test system |
| [`nvidia-settings`](https://github.com/NVIDIA/nvidia-settings) | GPL-2.0-only with component-specific notices | `nvidia-settings` |
| [`xpu-smi`](https://github.com/intel/xpumanager) | [MIT](https://github.com/intel/xpumanager/blob/main/LICENSE) and [component notices](https://github.com/intel/xpumanager/tree/main/THIRD_PARTY_LICENSES) | optional Intel XPU-SMI |

Plus runs `lsblk`, `nvidia-smi`, `nvidia-settings` and `xpu-smi` as separate commands when available and applicable. The installer optionally calls `desktop-file-validate`. The project grants no rights to redistribute vendor binaries.

Plus ruft je nach Hardware und Verfügbarkeit `lsblk`, `nvidia-smi`, `nvidia-settings` und `xpu-smi` als separate Programme auf. Der Installer nutzt optional `desktop-file-validate`. Das Projekt erteilt keine Rechte zur Weitergabe von Hersteller-Binärdateien.
