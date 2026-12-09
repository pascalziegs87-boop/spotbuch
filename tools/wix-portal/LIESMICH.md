# Paar-Portal auf zweistilfotografie.com – Einrichtung

Einmalig, ca. 30 Minuten im Wix-Editor. Die Datensammlung **„Paar-Portal“ (PaarPortal)** ist schon angelegt (nur Admin-Zugriff).

## 1. Schlüssel
1. Zweistil-App → Einstellungen → **Paar-Portal** → „Schlüssel erzeugen“ → kopieren.
2. Wix-Dashboard → Einstellungen → **Secrets Manager** → „Secret hinzufügen“
   - Name: `zweistil_portal_key`
   - Wert: der kopierte Schlüssel
   Den Schlüssel nicht per Mail oder Chat verschicken.

## 2. Mitgliederbereich
Editor → Hinzufügen → **Mitglieder** (Mitgliederbereich / Login-Leiste) hinzufügen.
Unter Website-Mitglieder → Registrierung: „Jeder kann sich registrieren“ (Daten sieht trotzdem nur, wessen E-Mail ihr in der App eingetragen habt).

## 3. Code (Dev Mode muss an sein)
Im Code-Bereich unter **Backend** diese Dateien anlegen und den Inhalt aus diesem Ordner hineinkopieren:
- `portal.web.js`
- `http-functions.js` (falls schon vorhanden: Inhalt ergänzen)
- `portalJobs.js`
- `jobs.config` (falls schon vorhanden: den Job in die Liste ergänzen)

## 4. Seite „Mein Portal“
1. Neue Seite **„Mein Portal“**, URL `/mein-portal`, Berechtigung: **Nur Mitglieder**. Nicht ins Hauptmenü (der Link kommt per Einladungsmail; optional im Mitgliedermenü).
2. Hinzufügen → Code einbetten → **Benutzerdefiniertes Element**, über die ganze Breite ziehen.
   - Quelle: **Server-URL** `https://pascalziegs87-boop.github.io/spotbuch/portal/portal-element.js`
   - Tag-Name: `zweistil-portal`
   - Element-ID (Eigenschaften): `portal`
3. Seitencode: Inhalt von `mein-portal.page.js` einfügen.
4. Veröffentlichen.

## 5. Testen
App → Einstellungen → Paar-Portal → „Verbindung testen“. Dann bei einer Test-Hochzeit eure eigene E-Mail eintragen, „Portal freischalten“, auf der Website mit dieser E-Mail registrieren und „Mein Portal“ öffnen.

## Datenschutz (vor dem ersten echten Paar)
- Wix-Auftragsverarbeitungsvertrag annehmen (Wix-Konto → Datenschutz) und ablegen.
- Datenschutzerklärung um den Abschnitt „Paar-Portal“ ergänzen, Hinweis in den Vertrag aufnehmen.
- Ins Portal kommen nur Status, Ablauf, Zahlungsstand (ohne Bankdaten) und Galerie-Link. Löschung automatisch 90 Tage nach Galerie-Versand (täglicher Job), Sperre für Änderungen zwei Wochen vor der Hochzeit.
