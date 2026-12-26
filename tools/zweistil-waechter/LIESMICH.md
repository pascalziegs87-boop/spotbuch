# Zweistil-Wächter

Prüft alle 15 Minuten, ob die Zweistil-Dienste laufen, und sagt bei einer Störung, woran es liegt und was zu tun ist.

| Bereich | Was geprüft wird |
|---|---|
| App-Sync | Docker, Container `zweistil-sync`, Antwort des Servers, gesperrter Ordner, lesbare App-Daten, Zertifikat, Tailscale |
| Push | Container `zweistil-ntfy` und `zweistil-notify`, letztes Lebenszeichen |
| Backups | jede Hyper-Backup-Aufgabe: letztes Ergebnis und Alter der letzten erfolgreichen Sicherung (Grenze 8 Tage), Time-Machine-Backups der Macs auf dem NAS (3 Tage) |
| NAS | Speicherplatz, Festplattenverbund |
| Mac mini | Lebenszeichen, n8n und seine Abläufe, lokale KI, PDF-Hilfsdienst, n8n-Backup, App-Backup in iCloud, freier Speicher, Kalender-Abgleich |

Selbst repariert er nur eins: Er startet die drei Zweistil-Container neu, höchstens 3 Mal in 24 Stunden je Container. Er löscht nichts, entsperrt keinen Ordner und ändert keine Einstellungen.

## Einrichten auf dem NAS
1. File Station → `docker` → neuer Ordner **zweistil-waechter** → `nas/waechter.sh` hochladen.
2. Systemsteuerung → Aufgabenplaner → Erstellen → Geplante Aufgabe → Benutzerdefiniertes Skript.
3. Allgemein: Name **Zweistil-Wächter**, Benutzer **root**.
4. Zeitplan: täglich, erste Ausführung 00:00, am selben Tag alle **15 Minuten** wiederholen, letzte Ausführung 23:45.
5. Aufgabeneinstellungen: „Ausführungsdetails per E-Mail senden“ und „nur wenn das Skript abnormal beendet wird“ anhaken. Skript:
   ```
   sh /volume1/docker/zweistil-waechter/waechter.sh
   ```
6. Speichern, Aufgabe markieren, **Ausführen**. Danach liegt im Ordner `bericht.txt`.

Der Ordner `docker` darf nur für Administratoren beschreibbar sein, weil das Skript als root läuft.

## Einrichten auf dem Mac mini
1. `mac/installieren.command` ausführen. Der LaunchAgent `de.zweistil.waechter` läuft dann alle 15 Minuten, liest nur und repariert nichts.
2. Den Sync-Token einmal selbst im Terminal eingeben, er liegt danach nur im Schlüsselbund:
   ```
   security add-generic-password -U -s zweistil-waechter -a sync-token -w
   ```
Berichte: `~/Library/Application Support/Zweistil-Waechter`. Entfernen: `installieren.command --entfernen`.

## Grenze
Der Push läuft über das NAS. Ist das NAS ganz aus oder ohne Internet, kommt keine Meldung.

## Wo man etwas sieht
- **Push** an Pascal über ntfy, wenn eine Störung zwei Läufe hintereinander besteht, danach einmal am Tag und bei Entwarnung. Zwischen 22 und 7 Uhr wartet er bis zum Morgen. Geht der Push nicht, schickt DSM eine Mail.
- `bericht.txt`: aktueller Stand. `protokoll.txt`: Verlauf. `letzter-fehler-<container>.txt`: letzte Zeilen des Containers, Token geschwärzt.
- Datensatz `ki/waechter` auf dem Sync-Server, dieselben Ergebnisse als JSON.

Pause für Reparaturen, zum Beispiel bei Wartung: leere Datei `pause` in den Ordner legen.

Test ohne NAS: `python3 tests/waechter.py`
