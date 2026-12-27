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
    "Usage per core": "Auslastung pro Kern",
    "Cores and logical processors": "Kerne und logische Prozessoren",
    "Core {number}": "Kern {number}",
    "Memory": "Arbeitsspeicher",
    "Used": "Belegt",
    "Total": "Gesamt",
    "Swap space": "Auslagerungsspeicher",
    "The graphics driver is not reporting GPU usage.": "Der Grafiktreiber liefert aktuell keine Auslastung.",
    "Power": "Leistungsaufnahme",
    "GPU usage": "GPU-Auslastung",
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
