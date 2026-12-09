#!/bin/bash
# Zweistil Kalender-Abgleich wieder entfernen (Programm, Zeitplan und gespeicherte Zugangsdaten)
PL="$HOME/Library/LaunchAgents/de.zweistil.kalender.plist"
launchctl bootout "gui/$(id -u)" "$PL" 2>/dev/null; rm -f "$PL"
for k in sync-token gcal-zweistil gcal-radotage icloud-user icloud-pw; do security delete-generic-password -s zweistil-kalender -a $k >/dev/null 2>&1; done
rm -rf "$HOME/.zweistil-kalender"
echo "Kalender-Abgleich entfernt. Das App-spezifische Passwort bitte zusätzlich auf appleid.apple.com widerrufen."
