# Systemüberwachung Plus für Linux Mint

[English](README.md) · **Deutsch** · [GPL-3.0-or-later](#lizenz) · [Drittsoftware](THIRD_PARTY.md)

Sieh auf einen Blick, welches Laufwerk gerade beschäftigt ist, wie viele Daten es liest und schreibt und wie stark die einzelnen CPU-Kerne ausgelastet sind. Systemüberwachung Plus erweitert [Superlight](https://github.com/xapp-project/superlight), die Systemüberwachung von Linux Mint, um eine Live-Ansicht.

![Übersicht mit sechs Laufwerken, eigenen Aktivitätsdiagrammen und getrennten Lese- und Schreibraten.](docs/screenshots/drives.png)

Die Screenshots zeigen Beispieldaten. Leistungsansicht und Starter übernehmen automatisch die Sprache von Linux Mint. Sie unterstützen Deutsch und Englisch. Für andere Sprachen ist Englisch die Voreinstellung. Nach einem Sprachwechsel in Mint meldest du dich ab und wieder an und öffnest das Programm erneut.

## Installation unter Linux Mint Cinnamon

1. Lade unter **[GitHub Releases](https://github.com/ReMaker9/superlight-plus/releases/latest)** die Datei `superlight-plus_…_all.deb` aus **Assets** herunter.
2. Öffne die Datei per Doppelklick, wähle **Paket installieren** und bestätige die Passwortabfrage.
3. Suche im Mint-Menü nach **taskmanager** und öffne **Systemüberwachung Plus**.

Das Paket installiert Plus für alle Benutzer. Mint prüft die benötigten Python- und GTK-Pakete und kann fehlende Abhängigkeiten über die Paketquellen beziehen. Git und zusätzliche GPU-Werkzeuge sind für die Installation optional. Getestet unter **Linux Mint 27 Cinnamon mit Superlight 1.0.11 und einer GeForce RTX 4070**.

**Wechsel von einer älteren Installation mit `install.py`** · Beende Plus und führe im bisherigen Projektordner einmal die [Aktualisierung der persönlichen Installation](#aktualisieren-oder-entfernen) aus. So verwendet der persönliche Starter nach der Paketinstallation die systemweite Version. Alternativ kannst du die unten genannte persönliche `.desktop`-Datei aus dem Anwendungsordner verschieben.

Der ursprüngliche Superlight-Starter bleibt erhalten. Ohne Superlight öffnet Plus die Leistungsansicht als eigenes Fenster. Mit Superlight übernimmt Plus die Ansichten für Anwendungen, Prozesse, Datenträger und klassische Diagramme. Die Einstellungen von Superlight werden eingelesen. Änderungen daran gelten nur für die laufende Plus-Sitzung.

<details>
<summary>Optional im eigenen Benutzerkonto installieren oder das Paket selbst bauen</summary>

Für die persönliche Installation brauchst du Git, das System-Python ab 3.10, `python3-gi`, `python3-gi-cairo`, `python3-cairo`, `gir1.2-gtk-3.0` und `python3-psutil`. Führe die Befehle ohne sudo aus.

```sh
git clone https://github.com/ReMaker9/superlight-plus.git
cd superlight-plus
./install.py
```

Mit `./monitor.py` kannst du Plus direkt aus dem Projektordner starten. Für den Paketbau brauchst du Python 3, `dpkg-dev` und `desktop-file-utils`. Führe `./build-deb.py` im Projektordner aus. Das Paket und die SHA-256-Prüfsumme liegen danach in `dist/`.

</details>

## Die Leistungsansicht

Wähle unter **Leistung** ein Gerät in der Seitenleiste aus. Die Diagramme zeigen die letzten 60 Sekunden und bewegen sich flüssig zwischen den Messpunkten. Die Hardware wird etwa einmal pro Sekunde abgefragt. Wenn du das Fenster minimierst oder den Reiter wechselst, pausiert die Animation. Für die ersten Raten braucht die Anwendung zwei Messpunkte. Bewege den Mauszeiger über ein großes Diagramm, um frühere Werte abzulesen.

### Aktive Zeit und Datendurchsatz

Klicke unter **Laufwerke** auf einen Datenträger. Im Beispiel war `nvme1n1` im letzten Messintervall zu **57 %** aktiv. Das Laufwerk las **214 MB/s** und schrieb **129 MB/s**. Die **64 %** unten geben an, wie viel Platz auf dem eingebundenen Dateisystem belegt ist.

![NVMe-Laufwerk mit Diagrammen für aktive Zeit und Datendurchsatz, 0,72 ms mittlerer Antwortzeit und 720 GB freiem Speicher unter /home.](docs/screenshots/disk.png)

<details>
<summary>So liest du die Laufwerkswerte</summary>

- **Aktive Zeit** gibt an, welchen Anteil des Messintervalls Linux das Laufwerk als beschäftigt erfasst hat. Die Anzeige ist auf 100 % begrenzt. Ein NVMe-Laufwerk kann Anfragen parallel bearbeiten. Aus der aktiven Zeit allein lässt sich daher keine maximale Übertragungsrate ableiten.
- **Lesen und Schreiben** beruhen auf getrennten Bytezählern von psutil. In die Summe geht jedes Laufwerk einmal ein. Partitionen und die von Superlight ausgefilterten virtuellen Geräte bleiben außen vor.
- **Antwortzeit** ist die mittlere Dauer abgeschlossener Lese- und Schreibvorgänge. **IOPS** gibt die Anzahl dieser Vorgänge pro Sekunde an.
- **Speicherplatz** wird alle 15 Sekunden für direkt zuordenbare, eingehängte Dateisysteme aktualisiert. Bei verschlüsselten oder über mehrere Laufwerke verteilten Volumes kann die Zuordnung fehlen.

</details>

### CPU-Kerne und Threads

Wähle **CPU**, um die Auslastung aller logischen Prozessoren zu sehen. Oben steht der erste Thread jedes Kerns in Türkis. Darunter hat jeder weitere Thread eine eigene blaue Karte mit Prozentwert und 60-Sekunden-Verlauf. Die Nummer zeigt die Zuordnung an. **HT 1** gehört zu **Kern 1**. Die Linux-CPU-Nummer steht daneben. Die Zuordnung stammt aus `thread_siblings_list`. Auf anderen Prozessoren heißt der zweite Bereich **SMT**.

![CPU-Ansicht mit 32 % Gesamtauslastung und 16 einzelnen Diagrammen für acht Kerne. CPU 0 und CPU 8 teilen sich den ersten Kern.](docs/screenshots/cpu.png)

### Grafikkarten gleichzeitig überwachen

Ab zwei erkannten GPUs öffnet **Grafikkarten → Alle** die gemeinsame Übersicht. Violett zeigt die GPU-Aktivität, Blau die Belegung des Grafikspeichers. Über **Details** oder **GPU 0**, **GPU 1** usw. öffnest du die Einzelansicht. Treiber und Geräteadresse helfen, auch zwei baugleiche Karten auseinanderzuhalten.

![Drei Karten gleichzeitig mit getrennten Diagrammen für NVIDIA, AMD und Intel. Die Intel-Aktivität ist geschätzt.](docs/screenshots/gpus.png)

Die Einzelansicht zeigt zwei 60-Sekunden-Verläufe sowie Temperatur, Leistungsaufnahme, GPU-Takt, Speichertakt und Lüfterdrehzahlen, soweit verfügbar. **0 U/min** ist ein Messwert. **—** bedeutet, dass der Wert gerade fehlt. Bei integrierter Grafik kann ein eigener VRAM-Zähler fehlen.

![GPU-Detailansicht mit Auslastung, 5,7 GiB belegtem Grafikspeicher und zwei Lüfterdrehzahlen.](docs/screenshots/gpu.png)

| Grafiktreiber | Automatisch genutzte Messquellen |
| --- | --- |
| NVIDIA | [`nvidia-smi`](https://docs.nvidia.com/deploy/nvidia-smi/index.html) pro PCI-Adresse. Falls verfügbar liefert `nvidia-settings` die Drehzahlen einzelner Lüfter. Ein Lüfter-Sollwert in Prozent ist separat gekennzeichnet. |
| AMD Radeon und APUs | Der [AMDGPU-Treiber](https://docs.kernel.org/gpu/amdgpu/thermal.html) liefert Messwerte über sysfs und hwmon. Bei einer APU kann die Leistung auch den CPU-Anteil enthalten. |
| Intel UHD, Iris Xe und Arc | Plus prüft `i915` und `xe` sowie optional [`xpu-smi`](https://github.com/intel/xpumanager/blob/main/doc/smi_user_guide.md). Fehlt ein direkter Auslastungswert, kennzeichnet **≈** eine Schätzung aus der Änderung der RC6- oder GT-Ruhezeit. Die GPU kann auch ohne Rechenlast wach sein. |
| Weitere DRM-Geräte | Plus verwendet lesbare Linux-Zähler und hwmon-Sensoren. Manche Treiber melden nur das Gerät. |

### Wenn Messwerte fehlen

Die Leistungsansicht benötigt keine Root-Rechte und ändert weder Treiber- noch Lüftereinstellungen. Meldet eine Karte den Ruhezustand, überspringt Plus ihre Sensorabfrage. Geräte werden etwa alle fünf Sekunden neu gesucht. Bei fehlendem `lsblk` nutzt Plus die verfügbaren Laufwerksdaten aus sysfs.

Die Messquellen laufen getrennt. Bei blockierten Zugriffen veröffentlicht Plus die übrigen Ergebnisse und startet für dieselbe laufende Abfrage keine weiteren Aufträge. Externe Messprogramme haben Zeit- und Ausgabelimits. **Teilweise** weist auf ausgefallene Messquellen hin. Fahre mit der Maus darüber, um die Bereiche zu sehen.

AMD, Intel, mehrere Karten, Gerätewechsel und Zugriffsfehler wurden mit simulierten Geräten und Testdaten geprüft. Die Screenshots zeigen ebenfalls Beispieldaten.

<details>
<summary>Netzwerkverkehr je Schnittstelle</summary>

Wähle unter **Netzwerk** eine Schnittstelle aus. Blau zeigt den Empfang, Rosa den Versand. Die Verbindungsgeschwindigkeit steht in Mbit/s, die Übertragungsraten in Byte pro Sekunde. Die Gesamtmengen stammen aus den sysfs-Zählern der Schnittstelle.

![Netzwerkdiagramm für enp3s0 mit 28,5 MB/s beim Empfang und 5,2 MB/s beim Versand.](docs/screenshots/net.png)

</details>

<details>
<summary>Arbeitsspeicher und Swap</summary>

Wähle **RAM**, um die Belegung von Arbeitsspeicher und Auslagerungsspeicher in getrennten Diagrammen zu vergleichen. Superlight oder psutil liefern Speicherwerte und CPU-Zeiten. Der Takt stammt von psutil, die Temperatur von verfügbaren CPU-Sensoren.

![Speicheransicht mit 17,3 GiB belegtem Arbeitsspeicher und 0,5 GiB belegtem Swap.](docs/screenshots/memory.png)

</details>

## Aktualisieren oder entfernen

**DEB-Paket** · Beende Plus und öffne die neuere `.deb`-Datei per Doppelklick. Zum Entfernen deinstallierst du `superlight-plus` über die Paketverwaltung. Eine vorhandene persönliche Installation bleibt erhalten.

**Persönliche Installation** · Führe für ein Update im Projektordner diese Befehle aus.

```sh
git pull --ff-only
./install.py
```

Zum Entfernen der persönlichen Kopie löschst du den folgenden Ordner und den Starter. Falls `XDG_DATA_HOME` gesetzt ist, verwende diesen Pfad anstelle von `~/.local/share`.

- `~/.local/share/superlight-plus/`
- `~/.local/share/applications/de.local.SuperlightPlus.desktop`

Die Tests startest du mit `/usr/bin/python3 -B -m unittest -v`. Bei installiertem Superlight lädt Plus interne Python-Module von Superlight. Bei Änderungen dieser Schnittstellen kann eine Anpassung von `monitor.py` nötig sein.

## Lizenz

**Systemüberwachung Plus © 2026 IT-Service Herzog**<br>
**Superlight © 2026 Superlight** · [Quellprojekt und Urheberrechtshinweis](https://github.com/xapp-project/superlight/blob/1.0.11/debian/copyright)

Du darfst Systemüberwachung Plus unter der [GNU General Public License](LICENSE) in Version 3 oder nach deiner Wahl jeder späteren Version nutzen, verändern und weitergeben (**GPL-3.0-or-later**). Das gilt für den Projektcode, die Tests, die Dokumentation und die eigenen Beiträge zu den Screenshots. Die Software wird ohne Gewährleistung bereitgestellt, soweit gesetzlich zulässig.

Plus ist eine unabhängige Erweiterung. Am 27. Dezember 2026 kamen die Leistungsansicht, die Hardwaremessung und die Navigation zur Oberfläche des installierten Superlight-Pakets hinzu. Am 29. Dezember 2026 folgten eigene Lizenzhinweise und ein Info-Dialog. Die [Hinweise zu Drittsoftware](THIRD_PARTY.md) nennen die Herkunft des Symbols und die Lizenzen der Systempakete und externen Werkzeuge.
