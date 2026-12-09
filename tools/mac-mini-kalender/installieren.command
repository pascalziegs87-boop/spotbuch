#!/bin/bash
# Zweistil Kalender-Abgleich – Einrichtung auf dem Mac mini (einmalig, per Doppelklick oder im Terminal)
set -e
cd "$(dirname "$0")"
DIR="$HOME/.zweistil-kalender"; SVC="zweistil-kalender"; PL="$HOME/Library/LaunchAgents/de.zweistil.kalender.plist"
echo; echo "=== Zweistil Kalender-Abgleich einrichten ==="; echo
if ! /usr/bin/python3 -c 'import zoneinfo' 2>/dev/null; then
  echo "Python fehlt noch. Es öffnet sich gleich ein Fenster zum Installieren der Entwicklerwerkzeuge."
  echo "Danach dieses Skript bitte noch einmal starten."; xcode-select --install || true; exit 1
fi
mkdir -p "$DIR"; chmod 700 "$DIR"
cp kalender_sync.py "$DIR/kalender_sync.py"

frage_geheim() { # $1 = Schlüssel, $2 = Frage
  if security find-generic-password -s "$SVC" -a "$1" >/dev/null 2>&1; then
    read -r -p "$2 – schon gespeichert. Neu eingeben? (j/N) " a; [ "$a" = "j" ] || return 0
  fi
  echo "$2"; echo "(Eingabe bleibt unsichtbar, danach Enter – zur Kontrolle zweimal)"
  security add-generic-password -U -s "$SVC" -a "$1" -w
}

echo "1) Sync-Adresse des NAS – steht in der App unter Einstellungen → Sync mit dem NAS"
OLD=""; [ -f "$DIR/config.json" ] && OLD=$(/usr/bin/python3 -c "import json;print(json.load(open('$DIR/config.json'))['sync_url'])" 2>/dev/null || true)
read -r -p "   Adresse${OLD:+ [$OLD]}: " URL; URL=${URL:-$OLD}
[ -n "$URL" ] || { echo "Ohne Adresse geht es nicht."; exit 1; }
echo; frage_geheim sync-token "2) Sync-Schlüssel (Token) aus der App"
echo; frage_geheim gcal-zweistil "3) Google-Kalender „Zweistil“: geheime Adresse im iCal-Format"
echo; frage_geheim gcal-radotage "4) Google-Kalender „Radotage“: geheime Adresse im iCal-Format"
echo; echo "5) Privater iCloud-Kalender (nur belegte Zeiten, keine Titel)"
if ! security find-generic-password -s "$SVC" -a icloud-user >/dev/null 2>&1; then
  read -r -p "   Deine Apple-ID (E-Mail): " AID; security add-generic-password -U -s "$SVC" -a icloud-user -w "$AID"
fi
frage_geheim icloud-pw "   App-spezifisches Passwort (appleid.apple.com → Anmeldung und Sicherheit → App-spezifische Passwörter)"

cat > "$DIR/config.json" <<EOF
{
  "sync_url": "$URL",
  "days_back": 7,
  "days_ahead": 730,
  "sources": [
    {"id": "zweistil", "label": "Zweistil", "type": "ics", "key": "gcal-zweistil", "who": "B", "titles": true},
    {"id": "radotage", "label": "Radotage", "type": "ics", "key": "gcal-radotage", "who": "P", "titles": true},
    {"id": "privat", "label": "Privat (iCloud)", "type": "caldav", "who": "P", "titles": false, "calendars": []}
  ]
}
EOF
chmod 600 "$DIR/config.json"

echo; echo "=== Test (liest nur, lädt nichts hoch) ==="
/usr/bin/python3 "$DIR/kalender_sync.py" --test || true

cat > "$PL" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>de.zweistil.kalender</string>
  <key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$DIR/kalender_sync.py</string></array>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$DIR/launchd.log</string>
  <key>StandardErrorPath</key><string>$DIR/launchd.log</string>
</dict></plist>
EOF
launchctl bootout "gui/$(id -u)" "$PL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PL"
echo; echo "Fertig. Der Abgleich läuft ab jetzt alle 30 Minuten automatisch."
echo "Status: iCloud Drive → Zweistil-Kalender → status.txt (nur Zahlen, keine Termine)."
echo "Falls macOS fragt, ob „security“ oder „python3“ auf den Schlüsselbund zugreifen darf: „Immer erlauben“."
