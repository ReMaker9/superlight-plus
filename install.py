#!/usr/bin/python3
"""Install Superlight Plus for the current desktop user."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

if os.geteuid() == 0:
    sys.exit("Bitte ohne sudo im eigenen Benutzerkonto ausführen.")

source = Path(__file__).resolve().parent
data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
destination = data / "superlight-plus"
applications = data / "applications"
launcher = applications / "de.local.SuperlightPlus.desktop"
subprocess.run(["/usr/bin/python3", "-EsB", "-c",
                "import cairo, psutil; from superlight.application import SuperlightWindow"], check=True)
destination.mkdir(parents=True, exist_ok=True)
applications.mkdir(parents=True, exist_ok=True)
for name in ("monitor.py", "hardware.py", "charts.py", "performance.py", "style.css"):
    target = destination / name
    shutil.copyfile(source / name, target)
    target.chmod(0o755 if name == "monitor.py" else 0o644)

desktop = f"""[Desktop Entry]
Type=Application
Name=Systemüberwachung Plus
GenericName=Task Manager
GenericName[de]=Taskmanager
Comment=Task manager for monitoring drives, CPU, GPU, memory and network activity
Comment[de]=Taskmanager für Laufwerke, CPU, GPU, RAM und Netzwerk
Exec=/usr/bin/python3 -EsB "{destination / 'monitor.py'}"
Icon=superlight
Terminal=false
StartupWMClass=de.local.SuperlightPlus
StartupNotify=true
Categories=System;Monitor;
Keywords=Taskmanager;Task Manager;Task-Manager;System Monitor;Hardware;SSD;HDD;Drive;CPU;GPU;Superlight;
Keywords[de]=Taskmanager;Task Manager;Task-Manager;Systemmonitor;Hardware;SSD;HDD;Festplatte;Auslastung;CPU;GPU;Superlight;
"""
launcher.write_text(desktop, encoding="utf-8")
if shutil.which("desktop-file-validate"):
    subprocess.run(["desktop-file-validate", launcher], check=True)
print(launcher)
