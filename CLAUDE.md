# Zweistil-App – Arbeitsregeln

Single-File-PWA (`index.html` + `sw.js`), gehostet über GitHub Pages. Bei jeder Änderung: `VERSION` in index.html, `CHANGELOG`-Eintrag und den Cache-Namen `zweistil-shell-<VERSION>` in sw.js gemeinsam erhöhen.

## Release-Prüfung (Pascal möchte das ausdrücklich)

- **Jede Änderung:** `sh tests/lint.sh` (Syntax, ESLint auf nicht definierte Namen/Doppeldeklarationen, Version = sw.js = CHANGELOG).
- **Bevor eine neue Funktion gebaut wird, und vor jedem Push:** `python3 tests/smoke.py --formulare` (ca. 2 Min., ohne Klicks).
  Prüft auf allen Bildschirmen (hell und dunkel), ob Felder im weißen Browser-Look erscheinen oder Beschriftungen neben statt über dem Feld stehen.
  Meldet sie `FORMULAR`, erst das beheben, dann die neue Funktion bauen. Formulare immer in `<div class="f"><section class="grp">…` setzen.
- **Änderungen an Backup, Teilen oder Speichern:** `python3 tests/backup.py` (stellt die iPhone-Regel nach, dass Teilen nur direkt nach einem Tipp geht).
- **Änderungen an Bildfreigaben oder Papierkram-Verknüpfung:** `python3 tests/freigaben.py`.
- **Änderungen an der Posen-Erkennung:** `python3 tests/posen_ki.py`, nach Änderungen am Katalog vorher `node tools/posen-ki/erzeuge_auftrag.js`.
- **Änderungen am Wächter für NAS und Mac mini (`tools/zweistil-waechter`):** `python3 tests/waechter.py`.
- **Größerer Versionssprung** (Minor/Major, z. B. 2.40.x → 2.41.0): zusätzlich vor dem Push
  `python3 tests/smoke.py --full` – öffnet alle Hauptbildschirme mit Testdaten (hell 390 px, dunkel 360 px, Tablet 1024 px),
  klickt alle ungefährlichen Buttons, meldet JS-Fehler und seitlich überstehende Elemente. Lokal ggf. `CHROME=/usr/bin/google-chrome`.
  Gefundene Fehler beheben, erneut prüfen, und Pascal im Ergebnis kurz sagen, was geprüft wurde und was auffiel.
- Neue Bildschirme/Funktionen in `tests/smoke.py` (Liste `SCREENS`, Testdaten im Seed) mit aufnehmen.
- Zusätzlich prüft die GitHub-Action „App-Prüfung“ jeden Push automatisch (Lint und Formular-Prüfung immer, Smoke-Test bei Minor/Major-Sprüngen oder per Hand gestartet).

## Handbuch (hilfe.pdf)
- Bei jeder Version `python3 tools/make_help.py` ausführen – Version und „Was ist neu“ kommen automatisch aus `VERSION`/`CHANGELOG`; `tests/lint.sh` bricht ab, wenn das PDF nicht zur Version passt.
- Neue Funktionen oder geänderte Bedienung zusätzlich im passenden Kapitel in `tools/make_help.py` beschreiben (Bereiche, Ersteinrichtung, Backup, Individuell einstellbar).
- In der App erreichbar über Einstellungen → „Hilfe & Handbuch“; `hilfe.pdf` ist im Service Worker vorgeladen.

## Kompatibilität
- Keine Regex-Lookbehinds `(?<=…)`/`(?<!…)` – iOS < 16.4 kann die App sonst gar nicht starten.
- Geheimnisse (Sync-Token, Papierkram-Token) nie ins Repo – das Repo ist öffentlich.
