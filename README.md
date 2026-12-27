# Systemüberwachung Plus

Systemüberwachung Plus erweitert die Systemüberwachung von Linux Mint um Live-Diagramme für Laufwerke, CPU-Kerne, GPU, RAM und Netzwerk. Die Startseite zeigt für jedes Laufwerk die aktive Zeit in Prozent sowie die Lese- und Schreibrate nebeneinander.

Die Anwendung nutzt die Seiten für Anwendungen, Prozesse, Datenträger und klassische Graphen aus dem installierten [Superlight](https://github.com/xapp-project/superlight). Das Systempaket bleibt unverändert. Die Einstellungen des Originals werden eingelesen. Änderungen daran gelten nur für die laufende Plus-Sitzung.

## Voraussetzungen

- Linux Mint mit Superlight, getestet mit Version 1.0.11
- System-Python 3 mit PyGObject, GTK 3, Cairo und psutil
- `lsblk` für Laufwerksinformationen und bei NVIDIA-Grafikkarten `nvidia-smi` für die Live-Werte

## Starten und installieren

```bash
git clone https://github.com/ReMaker9/superlight-plus.git
cd superlight-plus
./install.py
```

Danach im Mint-Menü **Systemüberwachung Plus** öffnen. Ein Klick auf ein Laufwerk zeigt dessen Details.

Im Projektordner startet `./monitor.py` die lokale Version auch ohne Installation. `./install.py` installiert oder aktualisiert die persönliche Kopie und den Mint-Menüeintrag. Beide Befehle ohne sudo ausführen. Für die Tests dient `/usr/bin/python3 -B -m unittest -v`.

Der Standardpfad ist `~/.local/share/superlight-plus`. Der Starter liegt unter `~/.local/share/applications/de.local.SuperlightPlus.desktop`. Ist XDG_DATA_HOME gesetzt, wird dieses Verzeichnis anstelle von `~/.local/share` verwendet. Zum Entfernen der Erweiterung genügen diese beiden Einträge.

## Messwerte

- Die Leistungsseite liest etwa einmal pro Sekunde. Nach dem Start benötigen Auslastung und Raten zwei Messpunkte. Die Graphen zeigen die letzten 60 Sekunden. Mit dem Mauszeiger über einem großen Diagramm lassen sich frühere Werte ablesen.
- Die aktive Zeit ist die Änderung der Linux-Laufwerkszeit in Millisekunden geteilt durch das verstrichene Zeitintervall. Die Anzeige ist auf 100 % begrenzt. Sie misst, wie lange Ein- und Ausgabe aktiv waren. Bei parallelen NVMe-Anfragen entspricht sie keinem Anteil der maximal möglichen Datenrate.
- Lesen und Schreiben stammen aus den getrennten Bytezählern von psutil. Es werden ganze Laufwerke ohne Partitionen und ohne die von Superlight ausgeschlossenen virtuellen Geräte gezählt. lsblk liefert die Modellinformationen. Die Antwortzeit ist der Mittelwert über abgeschlossene Lese- und Schreibvorgänge.
- Die Laufwerksdetails zeigen zusätzlich alle direkt zuordenbaren eingehängten Dateisysteme. Belegt und frei werden alle 15 Sekunden neu abgefragt. Für verschlüsselte oder zusammengesetzte Volumes kann die Zuordnung fehlen.
- CPU-Zeiten und Speicherwerte kommen aus Superlight. Linux ordnet über thread_siblings_list die logischen Prozessoren den physischen Kernen zu. psutil liefert Takt und Temperatur. Die Netzwerkkarten melden getrennte Empfangs- und Sendezähler über sysfs.
- Die GPU-Ansicht nutzt nvidia-smi oder die verfügbaren sysfs-Zähler. Fehlende Messwerte erscheinen als Strich. Auf der klassischen Superlight-Seite bleibt die ursprüngliche Treiberunterstützung erhalten.

Getestet mit Linux Mint 27 Cinnamon. Superlight ist eine Laufzeitabhängigkeit. Bei einer Änderung seiner internen Python-Schnittstellen kann eine Anpassung von monitor.py erforderlich werden.
