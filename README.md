# LoxBerry Plugin: UniFi Presence Detection

[![LoxBerry](https://img.shields.io/badge/LoxBerry-v3%20%2F%20v4-blue.svg)](https://wiki.loxberry.de)
[![UniFi OS](https://img.shields.io/badge/UniFi-OS%20%26%20Classic-006fff.svg)](https://ui.com)
[![MQTT](https://img.shields.io/badge/MQTT-Gateway-green.svg)](https://wiki.loxberry.de)
[![Python](https://img.shields.io/badge/Python-3-yellow.svg)](https://python.org)

Das **UniFi Presence** Plugin für LoxBerry ermöglicht eine ultraschnelle, zuverlässige und akkuschonende Anwesenheitserkennung im Smart Home (z. B. Loxone Miniserver) basierend auf der WLAN-Verbindung von Smartphones, Smartwatches oder anderen WLAN-Geräten an einem **Ubiquiti UniFi Controller**.

---

## 🚀 Highlights & Features

- **⚡ Schnelle & zuverlässige Erkennung:**
  - **Sofort Online (1):** Sobald ein Gerät sich mit dem WLAN verbindet, wird der Status blitzschnell auf `Present` gesetzt.
  - **Entprelltes Offline (0):** Konfigurierbarer Abwesenheits-Timeout (z. B. 120s), um Fehlalarme durch den WLAN-Tiefschlaf (Power Save Mode) moderner Smartphones (iOS / Android) zu verhindern.
- **🌐 Volle UniFi-Kompatibilität:**
  - Unterstützt sowohl moderne **UniFi OS Konsolen** (UDM Pro, UDM SE, Cloud Key Gen2+, UDR) als auch **Classic Controller** / Software-Controller.
  - Automatische Erkennung des Controller-Typs.
- **🔍 Integrierte Gerätesuche (Discovery):**
  - Durchsucht das UniFi-Netzwerk nach bekannten und aktiven Geräten.
  - Filter nach *Online / Offline / Alle* und Live-Suche nach Name, IP oder MAC.
  - Geräte mit einem Klick zur Watchlist hinzufügen.
- **📊 Umfangreiche Gerätedaten via MQTT & Web-UI:**
  - Access Point Klarname (z. B. `[Büro] U6-Mesh`) und AP MAC-Adresse.
  - Signalstärke (RSSI in dBm) und Verbindungsqualität (*Experience* in %).
  - WLAN-Technologie (z. B. *WiFi 6*, *WiFi 5*), Kanal und Frequenz.
  - Geräte-Uptime, Hersteller/Vendor, SSID und formatiertes Datum (*Zuletzt gesehen*).
- **⚙️ Anpassbare Live-Statusanzeige:**
  - Anzeige aller überwachten Geräte mit Live-Aktualisierung.
  - Interaktives **"Spalten anpassen"** Menü – wähle genau die Spalten, die du sehen möchtest (wird im Browser gespeichert).
- **🔗 Nahtlose LoxBerry & Loxone Integration:**
  - Automatische Übernahme der MQTT-Zugangsdaten aus dem LoxBerry MQTT Gateway.
  - Einzelne MQTT-Topics pro Eigenschaft sowie kombiniertes JSON-Topic für flexible Weiterverarbeitung.

---

## 📋 Voraussetzungen

1. **LoxBerry** ab Version 3.0 (voll kompatibel mit LoxBerry 4 auf Raspberry Pi 5 / Debian Bookworm).
2. Installiertes und aktiviertes **LoxBerry MQTT Gateway** Plugin (Standard auf LoxBerry).
3. **UniFi Controller / UniFi OS Console** im lokalen Netzwerk erreichbar.

> [!TIP]
> **Empfehlung für UniFi:** Erstelle in der UniFi-Oberfläche (*Admins & Users*) einen separaten lokalen Benutzer (z. B. `loxberry` mit Rolle *View Only / Read Only*). Dies erhöht die Sicherheit und verhindert Konflikte mit persönlichen Accounts.

---

## 📦 Installation

1. Lade die neueste Release-ZIP-Datei (`unifi-presence-v1.0.0.zip`) herunter.
2. Öffne dein LoxBerry Webinterface und navigiere zu:
   `LoxBerry System -> Plugin-Verwaltung -> Plugin installieren`
3. Wähle die ZIP-Datei aus und starte die Installation.
4. Nach Abschluss der Installation erscheint das Plugin unter dem Menüpunkt **UniFi Presence**.

---

## ⚙️ Einrichtung & Konfiguration

### 1. UniFi Controller Verbindung einrichten (*Einstellungen*)
Navigiere im Plugin auf den Reiter **Einstellungen**:
* **Host / IP:** Die IP-Adresse deines UniFi Controllers (z. B. `192.168.0.1`).
* **Port:** Standard `443` (UniFi OS / UDM) oder `8443` (Classic Controller).
* **Benutzername & Passwort:** Die Zugangsdaten des UniFi-Benutzers.
* **Site:** Standardmäßig `default`.
* **Controller-Typ:** `Automatisch erkennen` (oder manuell festlegen).
* **Abwesenheits-Timeout:** Empfohlen `120` Sekunden (verhindert Fehlalarme bei WLAN-Standby).
* **MQTT:** Haken bei *MQTT aktivieren* setzen (die Broker-Zugangsdaten werden automatisch vom LoxBerry MQTT Gateway bezogen).

Klicke auf **Verbindung testen**, um die Verbindung zu prüfen, und anschließend auf **Einstellungen speichern**.

---

### 2. Zu überwachende Geräte festlegen (*Geräte*)
Navigiere zum Reiter **Geräte**:
* **Automatische Erkennung:**
  1. Klicke auf **Netzwerk scannen**.
  2. Alle im Controller bekannten Geräte werden aufgelistet.
  3. Setze ein Häkchen bei den gewünschten Smartphones/Geräten und klicke auf **Ausgewählte zur Watchlist hinzufügen**.
* **Manuelle Eingabe:**
  * Gib alternativ MAC-Adresse und einen Namen (Alias) direkt ein und klicke auf *Hinzufügen*.
* **Watchlist speichern:** Klicke unten auf **Watchlist speichern**.

---

### 3. Live-Status & Spaltenkonfiguration (*Status*)
Im Reiter **Status** siehst du alle überwachten Geräte in Echtzeit:
* **Grüner Punkt (● Present):** Gerät ist aktuell im WLAN eingeloggt.
* **Roter Punkt (○ Absent):** Gerät ist abwesend / WLAN deaktiviert.
* Über den Button **⚙ Spalten anpassen** oben rechts kannst du Spalten wie *Uptime*, *AP MAC*, *Technologie*, *Kanal* oder *Hersteller* flexibel ein- und ausblenden.

---

## 📡 MQTT-Topics & Datenstruktur

Das Plugin sendet Status-Updates automatisch an das konfigurierte Topic-Präfix (Standard: `unifi-presence/`):

### Übersicht der Topics

| MQTT-Topic | Typ / Beispiel | Beschreibung |
| :--- | :--- | :--- |
| `unifi-presence/status` | `online` / `offline` | Status des Plugin-Daemons (LWT) |
| `unifi-presence/controller` | `1` / `0` | UniFi Controller erreichbar (bei `0` sind die Werte veraltet) |
| `unifi-presence/anyone` | `1` / `0` | Mindestens ein überwachtes Gerät ist da |
| `unifi-presence/count` | `2` | Anzahl der anwesenden Geräte (Aliase) |
| `unifi-presence/<Gerätename>/presence` | `1` / `0` | **Anwesenheit (1 = da, 0 = abwesend)** |
| `unifi-presence/<Gerätename>/ap` | `AP-Wohnzimmer` | Klarname des verbundenen Access Points |
| `unifi-presence/<Gerätename>/ap_mac` | `aa:bb:cc:11:22:33` | MAC-Adresse des Access Points |
| `unifi-presence/<Gerätename>/ip` | `192.168.1.50` | Aktuelle IP-Adresse des Geräts |
| `unifi-presence/<Gerätename>/rssi` | `-52` | WLAN-Signalstärke in dBm |
| `unifi-presence/<Gerätename>/experience` | `99%` | UniFi Verbindungsqualität / Score |
| `unifi-presence/<Gerätename>/ssid` | `MeinHeimWLAN` | Verbundenes WLAN-Netzwerk (SSID) |
| `unifi-presence/<Gerätename>/uptime` | `26896` | Uptime am AP in Sekunden |
| `unifi-presence/<Gerätename>/uptime_formatted`| `7h 28m 16s` | Uptime in lesbarem Textformat |
| `unifi-presence/<Gerätename>/technology` | `WiFi 6 (802.11ax)`| WLAN-Standard / Protokoll |
| `unifi-presence/<Gerätename>/channel` | `56 (5 GHz)` | WLAN-Kanal & Frequenzband |
| `unifi-presence/<Gerätename>/vendor` | `Google, Inc.` | Hersteller (OUI) |
| `unifi-presence/<Gerätename>/last_seen` | `2026-08-25 12:00:00` | Datum & Uhrzeit des letzten Kontakts |
| `unifi-presence/<Gerätename>/last_seen_epoch`| `1724572800` | Unix-Timestamp des letzten Kontakts |
| `unifi-presence/<Gerätename>/json` | `{"presence": 1, ...}` | Vollständiges JSON-Objekt aller Werte |

---

## 🏠 Integration in Loxone

Dank des **LoxBerry MQTT Gateway** Plugins werden eingehende Werte automatisch als HTTP-Virtuelle Eingänge oder MQTT-Subscriptions im Miniserver bereitgestellt:

1. **Virtueller HTTP-Eingang in Loxone Config:**
   * Befehlserkennung / Bezeichnung: `unifi-presence_<Gerätename>_presence`
   * Wert: `1` (Anwesend) / `0` (Abwesend)
2. **Raum-Lokalisierung über Access Point:**
   * Über das Topic `unifi-presence_<Gerätename>_ap` kann in der Logik sogar ausgewertet werden, in welchem Raum (an welchem Access Point) sich eine Person gerade befindet!

---

## ❓ Häufige Fragen & Fehlerbehebung (FAQ)

### Das Gerät schaltet nach Verlassen des Hauses erst nach 2 Minuten auf "Absent" um – warum?
Das ist das gewollte **Entprellen (Debounce)**. Smartphones trennen im Standby häufig kurzzeitig die WLAN-Verbindung, um Strom zu sparen. Ohne den Timeout würde dein Loxone Miniserver bei jedem Standby-Zyklus fälschlicherweise eine "Abwesenheit" melden. Den Timeout kannst du unter *Einstellungen -> Abwesenheits-Timeout* nach Bedarf verkürzen (z. B. auf 60 Sekunden).

### Fehler: "HTTP 429: Too Many Requests / AUTHENTICATION_FAILED_LIMIT_REACHED"
Der UniFi Controller besitzt einen automatischen Schutz vor zu vielen Login-Versuchen. Wenn Zugangsdaten falsch eingegeben oder der Test-Button zu oft geklickt wurde, sperrt UniFi den Login für ca. 2–5 Minuten. Warte einfach kurz ab, bis die Sperre automatisch aufgehoben wird.

---

## 👤 Autor & Lizenz

* **Entwickler:** Andreas Viehböck ([itprofi.at](https://www.itprofi.at))
* **Email:** [andreas@itprofi.at](mailto:andreas@itprofi.at)
* **Lizenz:** Apache-2.0 Lizenz – frei zur privaten und kommerziellen Nutzung.
