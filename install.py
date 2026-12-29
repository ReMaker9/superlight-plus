#!/usr/bin/python3
# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Install Superlight Plus for the current desktop user."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

SOURCE = Path(__file__).resolve().parent
DESKTOP_ID = "de.local.SuperlightPlus.desktop"
APP_FILES = ("i18n.py", "monitor.py", "hardware.py", "gpu.py", "sampling.py",
             "charts.py", "performance.py", "style.css", "LICENSE")


def copy_app(destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        target = destination / name
        shutil.copyfile(SOURCE / name, target)
        target.chmod(0o755 if name == "monitor.py" else 0o644)


def desktop_entry(command, icon="utilities-system-monitor"):
    return f"""[Desktop Entry]
Type=Application
Name=System Monitor Plus
Name[de]=Systemüberwachung Plus
GenericName=Task Manager
GenericName[de]=Taskmanager
Comment=Task manager for monitoring drives, CPU, GPU, memory and network activity
Comment[de]=Taskmanager für Laufwerke, CPU, GPU, RAM und Netzwerk
Exec={command}
Icon={icon}
Terminal=false
StartupWMClass=de.local.SuperlightPlus
StartupNotify=true
Categories=System;Monitor;
Keywords=Taskmanager;Task Manager;Task-Manager;System Monitor;Hardware;SSD;HDD;Drive;CPU;GPU;Superlight;
Keywords[de]=Taskmanager;Task Manager;Task-Manager;Systemmonitor;Hardware;SSD;HDD;Festplatte;Auslastung;CPU;GPU;Superlight;
"""


def install_launcher(destination, launcher):
    start = destination / "launch"
    shutil.copyfile(SOURCE / "packaging/user-launcher", start)
    start.chmod(0o755)
    launcher.parent.mkdir(parents=True, exist_ok=True)
    has_superlight = Path("/usr/lib/python3/dist-packages/superlight").is_dir()
    desktop = desktop_entry(f'"{start}"',
                            "superlight" if has_superlight else "utilities-system-monitor")
    launcher.write_text(desktop, encoding="utf-8")
    if shutil.which("desktop-file-validate"):
        subprocess.run(["desktop-file-validate", launcher], check=True, timeout=5)
    print(launcher)


def install():
    dependencies = "python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 python3-psutil"
    try:
        from i18n import tr
    except ImportError:
        sys.exit("apt install " + dependencies)

    if os.geteuid() == 0:
        sys.exit(tr("Run this installer as your desktop user without sudo."))

    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    destination = data / "superlight-plus"
    launcher = data / "applications" / DESKTOP_ID
    try:
        check = subprocess.run(["/usr/bin/python3", "-EsB", "-c",
                                "import cairo, gi, psutil; gi.require_version('Gtk', '3.0'); "
                                "gi.require_foreign('cairo'); from gi.repository import Gtk"],
                               stderr=subprocess.DEVNULL, timeout=10)
        if check.returncode:
            sys.exit(tr("Installation failed") + " · apt install " + dependencies)
        copy_app(destination)
        shutil.copyfile(SOURCE / "THIRD_PARTY.md", destination / "THIRD_PARTY.md")
        install_launcher(destination, launcher)
    except (OSError, subprocess.SubprocessError) as error:
        sys.exit(f"{tr('Installation failed')} · {error}")


if __name__ == "__main__":
    install()
