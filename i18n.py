# SPDX-FileCopyrightText: 2026 IT-Service Herzog
# SPDX-License-Identifier: GPL-3.0-or-later

"""Use the same language preferences as GTK and the desktop launcher."""
from gi.repository import GLib


def choose_language(preferences):
    for name in preferences:
        language = name.split(".", 1)[0].split("@", 1)[0].split("_", 1)[0].lower()
        if language in ("de", "en"):
            return language
        if language in ("c", "posix"):
            break
    return "en"


GERMAN = {
    "System Monitor Plus": "Systemüberwachung Plus",
    "Independent extension of Superlight {version}": "Unabhängige Erweiterung von Superlight {version}",
    "Redistributable under GPL-3.0-or-later. No warranty where permitted by law.":
        "Weitergabe unter GPL-3.0-or-later erlaubt. Ohne Gewährleistung, soweit gesetzlich zulässig.",
    "Performance": "Leistung",
    "Classic": "Klassisch",
    "Run this installer as your desktop user without sudo.": "Bitte ohne sudo im eigenen Benutzerkonto ausführen.",
    "Collecting data …": "Messwerte werden erfasst …",
    "●  Measurement error": "●  Messfehler",
    "Measurement failed. Retrying …": "Messung fehlgeschlagen. Neuer Versuch läuft …",
    "{seconds} s ago": "vor {seconds} s",
    "Now": "Jetzt",
    "Usage": "Auslastung",
    "Avg. clock speed": "Takt Ø",
    "Temperature": "Temperatur",
    "Cores / Threads": "Kerne / Threads",
    "Overall usage": "Gesamtauslastung",
    "CPU cores": "CPU-Kerne",
    "Core {number}": "Kern {number}",
    "Memory": "Arbeitsspeicher",
    "Used": "Belegt",
    "Total": "Gesamt",
    "Swap space": "Auslagerungsspeicher",
    "The graphics driver is not reporting GPU usage.": "Der Grafiktreiber liefert aktuell keine Auslastung.",
    "Graphics cards": "Grafikkarten",
    "Details": "Details",
    "GPU clock": "GPU-Takt",
    "Memory clock": "Speichertakt",
    "Fans": "Lüfter",
    "Fan target": "Lüfter-Sollwert",
    "RPM": "U/min",
    "Suspended": "Ruhezustand",
    "Activity estimated from idle time": "Aktivität aus der Ruhezeit geschätzt",
    "●  Partial": "●  Teilweise",
    "Sensors": "Sensoren",
    "About": "Info",
    "Installation failed": "Installation fehlgeschlagen",
    "Power": "Leistungsaufnahme",
    "GPU usage": "GPU-Auslastung",
    "No separate GPU memory usage reported.": "Der Treiber meldet keine eigene Grafikspeicherbelegung.",
    "GPU memory": "Grafikspeicher",
    "Network": "Netzwerk",
    "Receive": "Empfangen",
    "Send": "Gesendet",
    "Link speed": "Verbindung",
    "Transfer rate": "Übertragungsrate",
    "Incoming": "Empfang",
    "Outgoing": "Versand",
    "Total received": "Empfangen gesamt",
    "Total sent": "Gesendet gesamt",
    "Connected": "Verbunden",
    "Disconnected": "Getrennt",
    "Active time": "Aktive Zeit",
    "Read": "Lesen",
    "Write": "Schreiben",
    "Avg. response time": "Antwortzeit Ø",
    "Throughput": "Datendurchsatz",
    "Disk space": "Speicherplatz",
    "No directly mounted partition found.": "Keine direkt eingebundene Partition gefunden.",
    "{size} used": "{size} belegt",
    "{size} free": "{size} frei",
    "Drives": "Laufwerke",
    "1 drive": "1 Datenträger",
    "{count} drives": "{count} Datenträger",
    "Last {seconds} seconds": "Letzte {seconds} Sekunden",
    "Total read": "Lesen gesamt",
    "Total write": "Schreiben gesamt",
    "I/O operations": "E/A-Vorgänge",
    "Drive": "Datenträger",
    "History": "Verlauf",
    "All {count}": "Alle {count}",
}

LANGUAGE = choose_language(GLib.get_language_names())


def tr(message):
    return GERMAN[message] if LANGUAGE == "de" else message
