#!/bin/bash
# Zweistil-Wächter auf dem Mac mini einrichten (oder aktualisieren). Entfernen: installieren.command --entfernen
set -e
cd "$(dirname "$0")"
DIR="$HOME/Library/Application Support/Zweistil-Waechter"; PL="$HOME/Library/LaunchAgents/de.zweistil.waechter.plist"
launchctl bootout "gui/$(id -u)/de.zweistil.waechter" 2>/dev/null || true
if [ "$1" = --entfernen ]; then
  rm -f "$PL"; security delete-generic-password -s zweistil-waechter -a sync-token >/dev/null 2>&1 || true
  echo "Entfernt. Berichte liegen noch in: $DIR"; exit 0
fi
mkdir -p "$DIR" "$HOME/Library/LaunchAgents"
cp waechter_mac.py "$DIR/waechter_mac.py"
cat > "$PL" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>de.zweistil.waechter</string>
  <key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$DIR/waechter_mac.py</string></array>
  <key>StartInterval</key><integer>900</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$DIR/fehler.log</string>
</dict></plist>
PLIST
launchctl bootstrap "gui/$(id -u)" "$PL"
echo "Eingerichtet. Der Wächter läuft alle 15 Minuten."
if ! security find-generic-password -s zweistil-waechter -a sync-token >/dev/null 2>&1; then
  echo "Es fehlt noch der Sync-Token. Bitte einmal selbst im Terminal eingeben:"
  echo "  security add-generic-password -U -s zweistil-waechter -a sync-token -w"
fi
