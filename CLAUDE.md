# Zweistil-App – Arbeitsregeln

Single-File-PWA (`index.html` + `sw.js`), gehostet über GitHub Pages. Bei jeder Änderung: `VERSION` in index.html, `CHANGELOG`-Eintrag und den Cache-Namen `zweistil-shell-<VERSION>` in sw.js gemeinsam erhöhen.

## Release-Prüfung (Pascal möchte das ausdrücklich)

- **Jede Änderung:** `sh tests/lint.sh` (Syntax, ESLint auf nicht definierte Namen/Doppeldeklarationen, Version = sw.js = CHANGELOG).
- **Größerer Versionssprung** (Minor/Major, z. B. 2.40.x → 2.41.0): zusätzlich vor dem Push
  `python3 tests/smoke.py --full` – öffnet alle Hauptbildschirme mit Testdaten (hell 390 px, dunkel 360 px, Tablet 1024 px),
  klickt alle ungefährlichen Buttons, meldet JS-Fehler und seitlich überstehende Elemente. Lokal ggf. `CHROME=/usr/bin/google-chrome`.
  Gefundene Fehler beheben, erneut prüfen, und Pascal im Ergebnis kurz sagen, was geprüft wurde und was auffiel.
- Neue Bildschirme/Funktionen in `tests/smoke.py` (Liste `SCREENS`, Testdaten im Seed) mit aufnehmen.
- Zusätzlich prüft die GitHub-Action „App-Prüfung“ jeden Push automatisch (Lint immer, Smoke-Test bei Minor/Major-Sprüngen oder per Hand gestartet).

## Kompatibilität
- Keine Regex-Lookbehinds `(?<=…)`/`(?<!…)` – iOS < 16.4 kann die App sonst gar nicht starten.
- Geheimnisse (Sync-Token, Papierkram-Token) nie ins Repo – das Repo ist öffentlich.
