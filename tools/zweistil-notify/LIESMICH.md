# Zweistil-Benachrichtiger (ntfy auf der NAS)

Zwei Container auf der Synology:

- **zweistil-ntfy**: eigener ntfy-Server, nur lokal auf Port 8090 und über Tailscale per HTTPS auf 8445 erreichbar.
- **zweistil-notify**: liest jede Minute die Einstellungen und Daten aus dem Sync (`ntf_cfg`, `ntf_items`), außerdem Papierkram über den Sync-Proxy und optional das Paar-Portal. Daraus verschickt er die Pushes.

Was wann gemeldet wird, stellt ihr **in der App** ein: Einstellungen → Benachrichtigungen. Hier auf der NAS muss nichts mehr angepasst werden.

## 1 · Ordner anlegen
1. File Station → `docker` → neuer Ordner **zweistil-notify**.
2. Den Inhalt dieses Ordners hochladen: `docker-compose.yml`, Ordner `app` mit `notify.py`.
3. Die Ordner **data** und **ntfy-cache** gleich mit hochladen (sind im Zip schon dabei).

## 2 · Token eintragen (nur auf der NAS!)
1. Container Manager → Container **zweistil-sync** → Details → Umgebung → Wert von `TOKEN` kopieren.
2. In `docker-compose.yml` auf der NAS bei `SYNC_TOKEN` einsetzen. Mit dem Text-Editor-Paket geht das direkt in File Station, sonst am Mac bearbeiten und neu hochladen.
3. Optional `PORTAL_KEY`: Portal-Schlüssel aus der App, falls neue Einträge im Paar-Portal gemeldet werden sollen.

> Der Token gehört nie ins GitHub-Repo, in Mails oder in Screenshots.

## 3 · Projekt starten
Container Manager → **Projekt** → Erstellen:
- Name `zweistil-notify`
- Pfad `/volume1/docker/zweistil-notify`
- Quelle: „vorhandene docker-compose.yml verwenden“ → Fertig.

Danach laufen beide Container und starten nach einem Neustart von selbst (`restart: unless-stopped`).

## 4 · ntfy über Tailscale erreichbar machen (einmalig)
Aufgabenplaner → Erstellen → Geplante Aufgabe → Benutzerdefiniertes Skript:
- Benutzer **root**
- Zeitplan: einmal ausführen
- Skript:
```
/var/packages/Tailscale/target/bin/tailscale serve --bg --https=8445 http://127.0.0.1:8090
```
Speichern, dann einmal „Ausführen“. Die Einstellung bleibt auch nach einem Neustart erhalten.
Test am iPhone mit Tailscale an: `https://synolozgs.tail012e8f.ts.net:8445` muss die ntfy-Seite zeigen.

## 5 · iPhone (Pascal und Dennis je für sich)
1. App **ntfy** aus dem App Store installieren und Mitteilungen erlauben.
2. Zweistil-App → Einstellungen → **Benachrichtigungen**:
   - ntfy-Adresse: `https://synolozgs.tail012e8f.ts.net:8445`
   - Person wählen
   - „Thema erzeugen“ → „Kopieren“
3. ntfy-App → **+** → Thema einfügen → „Anderen Server verwenden“ → dieselbe Adresse → Abonnieren.
4. In der Zweistil-App „Test senden“.

Dennis braucht dafür über Tailscale Zugriff auf Port 8445 der NAS, genauso wie auf 8787 für den Sync.

## Prüfen und Fehlersuche
- Einstellungen → Benachrichtigungen zeigt „Dienst zuletzt aktiv“, wie viele Meldungen in den letzten 24 h verschickt wurden, und Fehler.
- Container Manager → **zweistil-notify** → Protokoll: dort steht jede Meldung mit `→ Pascal …`.
- Erst testen, ohne zu senden: `DRY_RUN: "1"` setzen und das Projekt neu starten.
- Nach einem NAS-Ausfall erst die verschlüsselten Ordner entsperren. Beide Container starten von selbst. Fällt der Sync-Server aus, meldet der Dienst das nach der eingestellten Zeit (Standard 15 Minuten) und noch einmal, wenn er wieder läuft.

## Datenschutz
- Die Inhalte der Meldungen liegen nur auf der NAS, im ntfy-Cache, 72 Stunden lang.
- Über ntfy.sh und Apple läuft nur ein inhaltsloser Weckruf. Das iPhone holt den Text danach über Tailscale von der NAS.
- Die Themen sind zufällig (`zw-p-…`) und nur über Tailscale erreichbar.
