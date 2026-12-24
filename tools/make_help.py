# Erzeugt hilfe.pdf – das Handbuch der Zweistil-App im Zweistil-Design.
# Version und „Was ist neu“ kommen automatisch aus index.html (VERSION, CHANGELOG).
# Aufruf im Repo-Ordner:  python3 tools/make_help.py
import re, os, datetime, ast
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak,
                                Table, TableStyle, Image, KeepTogether, NextPageTemplate, CondPageBreak)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
VERSION = re.search(r"VERSION='([\d.]+)'", SRC).group(1)
cl = SRC[SRC.index('CHANGELOG=[') + len('CHANGELOG='):]
cl = cl[:cl.index('\n];') + 3] if '\n];' in cl[:400000] else cl[:cl.index('];') + 1]
CHANGELOG = re.findall(r"\[\s*'([\d.]+)'\s*,\s*'((?:[^'\\]|\\.)*)'\s*\]", cl)
TODAY = datetime.date.today().strftime('%d.%m.%Y')

# ---- Schriften & Farben (Zweistil: Sand aus dem Logo, ruhiges Anthrazit, Creme) ----
FD = '/usr/share/fonts/opentype/inter/'
def font(name, f):
    try: pdfmetrics.registerFont(TTFont(name, FD + f)); return True
    except Exception: return False
if not (font('Z', 'Inter-Regular.otf') and font('ZB', 'Inter-Bold.otf') and font('ZM', 'Inter-SemiBold.otf') and font('ZI', 'Inter-Italic.otf')):
    DJ = '/usr/share/fonts/truetype/dejavu/'
    for n, f in (('Z', 'DejaVuSans.ttf'), ('ZB', 'DejaVuSans-Bold.ttf'), ('ZM', 'DejaVuSans-Bold.ttf'), ('ZI', 'DejaVuSans-Oblique.ttf')):
        import os
        pdfmetrics.registerFont(TTFont(n, DJ + (f if os.path.exists(DJ + f) else 'DejaVuSans.ttf')))
from reportlab.lib.fonts import addMapping
addMapping('Z', 0, 0, 'Z'); addMapping('Z', 1, 0, 'ZB'); addMapping('Z', 0, 1, 'ZI'); addMapping('Z', 1, 1, 'ZB')

SAND = colors.HexColor('#C5B1A0'); SAND_D = colors.HexColor('#8C7460'); CREAM = colors.HexColor('#F6F1EA')
INK = colors.HexColor('#2B2B2B'); MUTE = colors.HexColor('#6B6560'); LINE = colors.HexColor('#E4DCD2')
AREA = {'frei': '#2b8a8a', 'weds': '#C2417A', 'shoots': '#D9822B', 'tasks': '#3A7BD5', 'fairs': '#7A5AB8', 'spots': '#2F8F6A', 'poses': '#A0627A',
        'studio': '#7D6B5A', 'gs': '#B8862E', 'rev': '#3F6FB5', 'buero': '#7A5CC2', 'belege': '#2B8A8A', 'card': '#444444', 'nw': '#0F8B8D', 'content': '#2F4536', 'care': '#C2417A'}

st = {}
st['h1'] = ParagraphStyle('h1', fontName='ZB', fontSize=22, leading=27, textColor=INK, spaceBefore=0, spaceAfter=10)
st['h2'] = ParagraphStyle('h2', fontName='ZB', fontSize=13.5, leading=18, textColor=INK, spaceBefore=12, spaceAfter=4)
st['p'] = ParagraphStyle('p', fontName='Z', fontSize=10, leading=14.6, textColor=INK, spaceAfter=6)
st['lead'] = ParagraphStyle('lead', parent=st['p'], fontSize=11, leading=16, textColor=MUTE, spaceAfter=10)
st['li'] = ParagraphStyle('li', parent=st['p'], leftIndent=13, bulletIndent=2, spaceAfter=3)
st['tip'] = ParagraphStyle('tip', parent=st['p'], fontSize=9.5, leading=13.5, textColor=INK, spaceAfter=0)
st['small'] = ParagraphStyle('small', parent=st['p'], fontSize=8.5, leading=12, textColor=MUTE)
st['toc0'] = ParagraphStyle('toc0', fontName='ZM', fontSize=11, leading=20, textColor=INK, leftIndent=0)
st['toc1'] = ParagraphStyle('toc1', fontName='Z', fontSize=9.5, leading=15, textColor=MUTE, leftIndent=14)

# ---- Bausteine ----
def H1(t, key=None): p = Paragraph(t, st['h1']); p._toc = (0, re.sub('<[^>]+>', '', t)); return p
def H2(t): p = Paragraph(t, st['h2']); p._toc = (1, re.sub('<[^>]+>', '', t)); return p
def P(t): return Paragraph(t, st['p'])
def L(*items): return [Paragraph(i, st['li'], bulletText='•') for i in items]
def N(*items): return [Paragraph(i, st['li'], bulletText=f'{n}.') for n, i in enumerate(items, 1)]
def TIP(t, label='Tipp', col=SAND_D):
    tb = Table([[Paragraph(f'<font name="ZB" color="{col.hexval() if hasattr(col,"hexval") else col}">{label}</font>  {t}', st['tip'])]], colWidths=[170 * mm])
    tb.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), CREAM), ('LEFTPADDING', (0, 0), (-1, -1), 10), ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                            ('TOPPADDING', (0, 0), (-1, -1), 8), ('BOTTOMPADDING', (0, 0), (-1, -1), 8), ('LINEBEFORE', (0, 0), (0, -1), 3, col)]))
    return KeepTogether([Spacer(1, 3), tb, Spacer(1, 8)])
def AREA_HEAD(key, title, sub):
    c = colors.HexColor(AREA[key])
    tb = Table([['', Paragraph(f'<font name="ZB" size="15">{title}</font><br/><font color="#6B6560" size="9.5">{sub}</font>', st['p'])]],
               colWidths=[9 * mm, 161 * mm], rowHeights=[15 * mm])
    tb.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, 0), c), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (1, 0), (1, 0), 10),
                            ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 0)]))
    p = tb; p._toc = (1, title)
    return [CondPageBreak(60 * mm), Spacer(1, 8), p, Spacer(1, 6)]
def TABLE(rows, widths):
    data = [[Paragraph(f'<font name="ZB">{c}</font>' if i == 0 else c, st['tip']) for c in r] for i, r in enumerate(rows)]
    tb = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    tb.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), CREAM), ('LINEBELOW', (0, 0), (-1, -1), 0.5, LINE), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                            ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('LEFTPADDING', (0, 0), (-1, -1), 6)]))
    return [tb, Spacer(1, 8)]

# ---- Inhalt ----
story = []
story += [NextPageTemplate('inhalt'), PageBreak()]
story += [Paragraph('Inhalt', st['h1']), Spacer(1, 4)]
toc = TableOfContents(); toc.levelStyles = [st['toc0'], st['toc1']]; toc.dotsMinLevel = 0
story += [toc, PageBreak()]

story += [H1('1 · So funktioniert die App')]
story += [Paragraph('Die Zweistil-App ist euer gemeinsames Werkzeug für alles rund um Zweistil Fotografie: Anfragen und Hochzeiten, Shootings, Aufgaben, Messen, Gutscheine, Umsatz und Büro – dazu eure Foto-Spots, Posen und Studio-Setups.', st['lead'])]
story += [H2('Aufbau'), P('Die App ist eine Web-App, die ihr wie eine normale App auf dem Home-Bildschirm startet. Sie funktioniert auch offline; die Daten liegen auf dem Gerät und werden über euer NAS zwischen Pascal und Dennis abgeglichen.')]
story += L('<b>Leiste unten (Handy & Tablet):</b> fünf feste Einstiege – <b>Heute</b> (Startseite), <b>Orga</b> (Hochzeiten, Shootings, Messen, Aufgaben, Gutscheine, Netzwerk), <b>Geld</b> (Umsatz, Offene Posten, Belege, Büro), <b>Kreativ</b> (Spots & Karte, Posen, Studio, Content, Visitenkarte) und <b>Suche</b>. Rote Zahlen zeigen, wo etwas ansteht. Zurück führt in den Bereich, aus dem du kamst; beim Tippen blendet sich die Leiste aus.',
           '<b>Heute:</b> Begrüßung, Wetter und goldene Stunde, „Zu beachten“ (die vier wichtigsten Hinweise, „Alle anzeigen“ für den Rest), darunter nur deine angepinnten Bereiche – alles andere unter „Alle Bereiche“. Anpinnen unter „Startseite anpassen“ (höchstens 6). Oben rechts: <b>Einstellungen</b> (Zahnrad) – in sechs Gruppen zum Aufklappen: Sync & Geräte, Papierkram, Paar-Portal, Kalender-Abgleich, Backup & Export, Hilfe & Info. Jede Gruppe zeigt ihren Status schon im zugeklappten Zustand.',
           '<b>Orga:</b> Hochzeiten, Shootings, Messen, Aufgaben, Gutscheine und das Netzwerk teilen sich eine Kopfzeile, über die du zwischen den Bereichen wechselst. Die Zahl an jedem Symbol zeigt, wie viel dort ansteht.',
           '<b>Zu beachten:</b> Wichtige Hinweise (fällige Aufgaben, offene Datensicherung, fälliges Backup, Terminkonflikte) erscheinen gesammelt in der Übersicht.',
           '<b>Zurück:</b> Oben links bzw. rechts führt der Pfeil eine Ebene zurück; auf dem iPhone geht auch Wischen vom linken Rand.')
story += [H2('Am Rechner: Werkbank'), P('Ab einer Fensterbreite von 1100 px zeigt die App links eine dunkle Leiste mit großen Symbolen für alle Bereiche. Ab 1200 px stehen bei Hochzeiten, Shootings, Messen und im Netzwerk Liste und Detail nebeneinander: links suchen, filtern (Anstehend, Erledigt, Alle) und mit „Neu“ anlegen, rechts das geöffnete Element. Auf dem Handy und Tablet gibt es stattdessen die Leiste unten.')]
story += [H2('Globale Suche'), P('Die Suche (Leiste unten bzw. Lupe am Rechner) durchsucht alles auf einmal: Hochzeiten, Shootings, Aufgaben, Messen, Gutscheine und Spots – auch nach Orten, E-Mail, Telefon, Notizen sowie Rechnungs- und Angebotsnummern. Am Rechner öffnest du sie mit <b>⌘K</b> oder <b>/</b>, wählst mit den Pfeiltasten und öffnest mit Enter.')]
story += [H2('Am Rechner (Desktop-Ansicht)'), P('Ab einer Fensterbreite von 1100 Pixeln zeigt die App links eine feste Seitenleiste mit allen Bereichen und der Suche. Der Inhalt wird breiter, die Startkacheln stehen in vier Spalten. Auf dem Handy und Tablet gibt es stattdessen die Leiste unten.')]
story += [TIP('Alle Änderungen landen sofort auf dem Gerät. Ist der NAS-Sync eingerichtet, sieht der andere sie nach wenigen Sekunden – auch unterwegs über das VPN.')]

story += [PageBreak(), H1('2 · Ersteinrichtung')]
story += [Paragraph('Einmal pro Gerät, etwa zehn Minuten. Danach läuft alles automatisch.', st['lead'])]
story += [H2('App installieren')]
story += N('Die App-Adresse in <b>Safari</b> öffnen (auf dem iPhone unbedingt Safari).', 'Unten auf <b>Teilen</b> tippen → <b>„Zum Home-Bildschirm“</b>.', 'Ab jetzt die App immer über das Symbol auf dem Home-Bildschirm starten – nur so bleiben die Daten dauerhaft gespeichert und Standort und Kamera funktionieren.', 'In den Einstellungen bei Bedarf <b>„Speicher dauerhaft machen“</b> tippen.')
story += [H2('Sync mit dem NAS')]
story += [P('Der Sync hält die Daten von Pascal und Dennis gleich. Er läuft über euer NAS und ist von unterwegs nur über das VPN erreichbar.')]
story += N('Einstellungen → <b>Sync & Geräte</b>.', 'Adresse des Sync-Servers und den Schlüssel eintragen – oder einfacher per QR-Code (nächster Abschnitt).', 'Einmal <b>„Jetzt synchronisieren“</b> – danach läuft der Abgleich automatisch.')
story += [TIP('Der erste Sync auf einem neuen Gerät lädt alles vom NAS: erst Hochzeiten, Shootings und Aufgaben, die Fotos zuletzt. Der Fortschritt steht unter Einstellungen → Sync & Geräte (Anzahl und MB). Ist die Verbindung sehr langsam, bricht eine Anfrage nach einer Zeitgrenze ab; der nächste Sync macht genau dort weiter. App dabei im Vordergrund lassen.', 'Erster Sync', colors.HexColor('#2f7d57'))]
story += [TIP('Nach einem Ausfall der NAS: erst die verschlüsselten Ordner entsperren. Dann in der App Einstellungen → Sync & Geräte → „Verbindung prüfen“. Die Prüfung geht Internet, Adresse, Tailscale, Sync-Server, Token und gesperrten Ordner der Reihe nach durch und sagt bei der ersten Station, die hakt, genau, was zu tun ist. Läuft der Server unter einem anderen Port, stellt ein Tipp die Adresse um.', 'Nach einem NAS-Ausfall', colors.HexColor('#d64545'))]
story += [H2('Einrichtung für Dennis per QR-Code oder Code')]
story += N('Auf einem eingerichteten Gerät: Einstellungen → Sync & Geräte → <b>Weiteres Gerät verbinden</b> → „Verbindungs-Code anzeigen“. Darunter steht der Code auch in Klarschrift, mit „Code kopieren“.', 'Auf dem neuen Gerät die App öffnen → <b>Verbinden – QR-Code oder Code</b>.', 'QR-Code scannen – oder den kopierten Code einfügen („Aus Zwischenablage einfügen“) und „Verbinden“. Adresse, Schlüssel, Name und Bewertungslink werden übernommen.')
story += [TIP('QR-Code und Code enthalten den Sync-Schlüssel. Sie verschwinden nach zwei Minuten von selbst. Nicht fotografieren, nicht per Mail verschicken – den kopierten Code nur über einen sicheren Messenger (z. B. Signal, WhatsApp) schicken und danach dort löschen.', 'Wichtig', colors.HexColor('#B3402C'))]
story += [H2('Papierkram verbinden')]
story += [P('Angebote und Rechnungen kommen aus Papierkram. Der Zugang liegt ausschließlich auf dem NAS – nie auf dem Handy. Nach eingerichtetem Sync: Einstellungen → <b>Papierkram</b>. Die App legt dort nur Entwürfe an; abschließen und versenden machst du selbst.')]
story += [H2('Weitere Grunddaten')]
story += L('<b>Büro:</b> Heimatadresse (für Fahrtkosten), Arbeitszeiten, Steuersatz und Kilometerpauschale im Bereich Büro hinterlegen.', '<b>Startseite:</b> Bereiche anpinnen, Kacheln sortieren und ausblenden (Kapitel 6).', '<b>Google-Bewertungslink</b> für die Bewertungsanfrage nach der Lieferung.')

story += [PageBreak(), H1('3 · Die Bereiche im Einzelnen')]
story += AREA_HEAD('weds', 'Hochzeiten', 'Vom ersten Kontakt bis zur fertigen Galerie')
story += [P('Die Liste zeigt alle Hochzeiten nach Jahr mit Summen, Status und Countdown. <b>+ Neue Anfrage</b> legt eine Hochzeit an; Datum, Paar, Orte und Paket trägst du unter <b>Bearbeiten</b> ein.')]
story += [P('<b>Der Status</b> zeigt, wo eine Hochzeit steht: Anfrage → Angebot raus → Zusage → Vertrag → Anzahlung da → Vorbereitung → Bearbeitung → Geliefert → Abgeschlossen (oder Abgesagt). Die Fortschrittsleiste oben in jeder Hochzeit fasst das in sechs Phasen zusammen.')]
story += [P('<b>„Als Nächstes“</b> zeigt immer den einen Schritt, der gerade dran ist – mit dem passenden Knopf, z. B. „Vertrag erstellen“, „Signiertes PDF hochladen“, „Bilder sichern“ oder „Galerie verschicken“.')]
story += [P('<b>Fünf Bereiche</b> in der Kopfzeile jeder Hochzeit:')]
story += TABLE([['Bereich', 'Was du dort findest'],
                ['Übersicht', 'Als Nächstes, Terminkonflikte, Kalender-Export, Shooting anlegen, Licht; je Bereich eine Zeile mit Zusammenfassung; Trauung, Paket, goldene Stunde, Notizen'],
                ['Geld', 'Honorar, bezahlt, offen; Angebot (Papierkram oder PDF), Vertrag, Anzahlungs- und Schlussrechnung'],
                ['Planung', 'Verfügbarkeit von Pascal und Dennis, Fahrt, Wetter, Orte mit Karten, Tagesablauf mit Shootings, Kontakte, Aufgaben, Gruppenfotos'],
                ['Bilder', 'Datensicherung, Scrappbook-Galerie, Freigaben fürs Portfolio, Nacharbeit'],
                ['Dateien', 'Alle Dokumente der Hochzeit: öffnen, teilen, entfernen, neue hochladen']], [30, 140])
story += [H2('Angebot, Vertrag und Rechnungen')]
story += N('<b>Angebot:</b> aus Papierkram übernehmen oder als PDF hochladen. Schlusstexte mit Extras oder Geschenken zeigt die App als Hinweis an.',
           '<b>Vertrag erstellen:</b> direkt aus dem Angebot – die Hauptpositionen mit Beträgen werden übernommen, gebuchte Optionen als „verbindlich gebucht“, das Angebot wird mit Nummer und Datum genannt. Beträge immer mit zwei Nachkommastellen.',
           '<b>Unterschreiben:</b> in der App per Finger – oder per Adobe Sign. Dann das fertig signierte PDF über <b>„Unterschriebenen Vertrag hochladen“</b> ablegen; das Datum wird aus dem Adobe-Protokoll übernommen, der Status springt auf „Vertrag“.',
           '<b>Rechnungen:</b> Anzahlung und Schlussrechnung als Entwurf in Papierkram anlegen oder hochladen; „Aktualisieren“ holt den Zahlstatus.')
story += [H2('Bilder nach der Hochzeit')]
story += L('<b>Datensicherung:</b> Karten auslesen → zweite Kopie → aufs NAS → prüfen. Erst dann ist „Karten formatiert“ freigegeben.', '<b>Galerie:</b> Scrappbook-Link eintragen (geht schon vor der Hochzeit) und mit „Galerie ist versendet“ abschließen – das setzt den Status auf „Geliefert“ und legt die Schlussrechnung als Entwurf an.', '<b>Veröffentlichung:</b> je Kanal (Website, Instagram, Blog, Dienstleister, Werbung & Messe) antippen: offen → erlaubt → nicht erlaubt. Wie und wann eingeholt, Einschränkungen notieren, Widerruf möglich.')

story += AREA_HEAD('shoots', 'Shootings', 'Paar-, Familien-, Business- und Hochzeitstag-Shootings')
story += [P('Jedes Shooting ist aufgebaut wie eine Hochzeit: oben die Fortschrittsleiste (Anfrage → Termin fix → Shooting → Bearbeitung → Geliefert), darunter „Als Nächstes“ – z. B. Ort festlegen, Posen planen, am Tag selbst „Shooting starten“, danach Bilder sichern und Galerie verschicken.')]
story += TABLE([['Bereich', 'Was du dort findest'],
                ['Übersicht', 'Als Nächstes, Starten, Kalender, Licht, Moodboard, Fortschritt der Posen, Zusammenfassung je Bereich, Zeit, Kunden, Notizen'],
                ['Ablauf', 'Posen mit Uhrzeit und Lichtphase, Blöcke (Pause, Ortswechsel …), Ideen-Fotos, Packliste'],
                ['Ort', 'Spot oder Ort der Hochzeit mit Karten-Link, Wetter, Verfügbarkeit und Fahrt'],
                ['Geld', 'Honorar, Kosten, Gewinn, bezahlt; Angebot und Rechnung über Papierkram; Dateien'],
                ['Bilder', 'Datensicherung, Scrappbook-Galerie („Galerie ist versendet“ setzt auf „Geliefert“), Freigaben']], [30, 140])
story += [P('Ein Shooting am Hochzeitstag erscheint automatisch im Ablauf der Hochzeit und hat nur Übersicht, Ablauf und Ort.')]
story += AREA_HEAD('tasks', 'Aufgaben', 'Alles, was zu tun ist – mit Frist, Ampel und Anhängen')
story += L('<b>Anlegen:</b> oben eintippen. Längeren Text einfügen (z. B. eine Mail) – die App erkennt daraus einzelne Aufgaben mit Datum und schlägt sie zum Übernehmen vor.',
           '<b>Priorität</b> per Ampel (rot, gelb, grün), <b>Frist</b>, <b>Kategorie</b>, <b>Checkliste</b>, <b>Kosten</b> und <b>Anhänge</b> mit Vorschau für Bilder und PDFs.',
           '<b>Sortieren und filtern</b> nach Frist, Priorität, Kategorie, Kosten und mehr – die Auswahl merkt sich die App.')
story += AREA_HEAD('fairs', 'Messen', 'Hochzeitsmessen planen und auswerten')
story += [P('Fortschritt: Überlegen → Angemeldet → Bezahlt → Messetag → Nachfassen. „Als Nächstes“ führt dich durch Anmeldung, Standgebühr, Packliste, Kontakte am Messetag und das Nachfassen danach.')]
story += TABLE([['Bereich', 'Was du dort findest'],
                ['Übersicht', 'Als Nächstes, Kalender, Visitenkarte, Kontakt erfassen, Zeit, Stand, Ort und Veranstalter, Notizen'],
                ['Kontakte', 'Kontakte vom Stand erfassen; je Kontakt „nachgefasst“ abhaken oder mit einem Tipp als Hochzeit anlegen; Status gebuchter Hochzeiten'],
                ['Vorbereitung', 'Aufgaben mit Fristen, weitere Aufgaben, Packliste'],
                ['Auswertung', 'Kosten (Standgebühr + eigene Posten), Umsatz aus gebuchten Messe-Kontakten, Ergebnis, Kosten pro Kontakt und pro Buchung']], [30, 140])
story += AREA_HEAD('gs', 'Gutscheine', 'Verkaufen, gestalten, einlösen')
story += L('<b>Neuer Gutschein:</b> Für, Von, Wert oder Leistung, Nachricht – erst beim Speichern wird er angelegt. Ändern später nur über <b>Bearbeiten</b>.',
           '<b>Digital:</b> eine einzige Seite mit Vorderseite, Nachricht, Gutschein-Nr. und QR-Code – zum Verschicken per WhatsApp oder Mail. <b>Druck:</b> PDF mit Vorder- und Rückseite (A5, 1 mm Beschnitt).',
           '<b>Druckserie mit QR-Codes:</b> „Druckserie mit QR-Codes“ reserviert z. B. 50 fortlaufende Kartennummern (K-001 …) mit eigenem Prüfcode und erzeugt das Druck-PDF für die Druckerei. Diese Nummern bekommt nie ein digitaler Gutschein. Freie Karten stehen unten in der Liste.',
           '<b>Karte verkaufen:</b> QR-Code der Karte scannen → „Neu vergeben“ (Käufer, Für, Wert/Leistung, Rechnung eintragen) oder „Mit vorhandenem Gutschein verknüpfen“ (z. B. aus einer Papierkram-Rechnung) – der Gutschein übernimmt Nummer und QR-Code der Karte. Erst danach gilt die Karte beim Prüfen als gültig.',
           '<b>Übersicht:</b> verkauft und berechnet, nur ausgegeben, eingelöst, Restwert, Ablaufdatum. Aus Papierkram importierte Gutscheine werden nicht neu erzeugt.',
           '<b>Einlösen:</b> QR-Code scannen oder Code eingeben.')
story += AREA_HEAD('care', 'Nachbetreuung', 'Bewertung, Hochzeitstag, Folge-Shooting')
story += L('<b>Wo:</b> in der Hochzeit unter <b>Bilder → Nachbetreuung</b>, sobald die Galerie raus ist.',
           '<b>Bewertung nachfassen:</b> Zwei Wochen nach der Anfrage ohne Bewertung erscheint ein Hinweis unter „Zu beachten“ – mit fertigem, freundlichem Text. „Bewertung ist da“ beendet die Erinnerung.',
           '<b>Hochzeitstag:</b> Eine Woche vor jedem Hochzeitstag (bis zum 10.) kommt ein Hinweis mit fertigem Gruß, beim ersten Jahrestag auf Wunsch mit Angebot für ein Folge-Shooting (Paar oder Familie).',
           '<b>Senden:</b> per WhatsApp an die hinterlegten Nummern oder per Mail. Texte lassen sich anpassen und als Vorlage speichern ({paar}, {jahre}, {angebot}, {link}).',
           '<b>Pausieren:</b> pro Paar abschaltbar.')
story += AREA_HEAD('weds', 'Paar-Portal', 'Paare tragen selbst ein – auf eurer Website')
story += L('<b>Einrichten (einmalig):</b> Einstellungen → Paar-Portal → „Schlüssel erzeugen“ und den Schlüssel in Wix unter Secrets Manager als „zweistil_portal_key“ speichern. Die Website-Teile (Seite „Mein Portal“, Backend-Code) stehen in der Anleitung tools/wix-portal/LIESMICH.md.',
           '<b>Pro Hochzeit:</b> unter Planung die E-Mail-Adressen des Paares eintragen, „Portal freischalten“ und „Einladung senden“. Mit „Portal aktualisieren“ gehen neuer Status, Ablauf, Zahlungsstand und Galerie-Link raus.',
           '<b>Eingaben:</b> „Eingaben holen“ zeigt Gruppenfotos, Ansprechpartner, Wünsche und Freigaben; jeweils mit „Übernehmen“ in die Hochzeit. Neue Eingaben erscheinen unter „Zu beachten“.',
           '<b>Datenschutz:</b> keine Verträge, keine Bankdaten im Portal; zwei Wochen vor der Hochzeit wird das Portal für Änderungen gesperrt, 90 Tage nach der Galerie werden die Portal-Daten automatisch gelöscht.')
story += AREA_HEAD('nw', 'Netzwerk', 'Locations und Dienstleister')
story += L('<b>Locations</b> mit Ansprechpartner, Adresse und Location-Wissen: Licht & Tageszeit, gute Spots, Regenplan, Regeln vor Ort (Blitz, Drohne, Zeiten), Anfahrt & Parken.',
           '<b>Dienstleister</b> wie DJ, Floristik, Planung, Trauredner:in, Catering, Haare & Make-up – mit Kontakt, Website, Instagram, Notizen und Empfehlung (1–3 Sterne).',
           '<b>In der Hochzeit:</b> Unter <b>Planung</b> ordnest du Dienstleister zu. Eine Location aus dem Netzwerk wird am Namen des Ortes automatisch erkannt; ihr Location-Wissen steht dann direkt in der Planung.',
           '<b>Zusammen bei:</b> Jeder Eintrag zeigt, bei welchen Hochzeiten ihr zusammengearbeitet habt – praktisch für Empfehlungen. Das Netzwerk wird über den NAS-Sync mit Dennis geteilt und ist in der globalen Suche.')
story += AREA_HEAD('frei', 'Bildfreigaben', 'Freigegebene Bilder und schriftliche Freigabe pro Paar')
story += L('<b>Übersicht:</b> alle Hochzeiten und Shootings mit Stand der Freigabe, Anzahl abgelegter Bilder und Hinweis, ob ein Nachweis da ist. Filter: Freigegeben, Nur ausgewählte, Nicht geklärt, Nachweis fehlt, Gesperrt.',
           '<b>Bilder ablegen:</b> Paar öffnen, „Bilder hinzufügen“, mehrere auf einmal sind möglich. Gespeichert wird eine Kopie mit bis zu 3000 Pixeln; die Originale bleiben, wo sie sind. Bild antippen zum Ansehen und Teilen.',
           '<b>Bilder wiederfinden:</b> „Alle Bilder“ zeigt die Galerie nach Paaren sortiert, mit Suche und Filter. Über „Mehrere auswählen“ teilt oder sichert ihr mehrere Bilder auf einmal, zum Beispiel für ein Karussell. Gesperrte Bilder sind ausgegraut und nicht auswählbar. Ein Tipp auf den Namen öffnet das Paar mit dem Nachweis.',
           '<b>Schriftliche Freigabe:</b> Screenshot, Foto oder PDF ablegen oder die Nachricht des Paares als Text einfügen. „Anfrage-Text kopieren“ legt eine fertige Nachricht in die Zwischenablage, mit der ihr das Paar fragen könnt.',
           '<b>Veröffentlichung:</b> pro Zweck (Website, Instagram, Blog, Dienstleister, Werbung) antippen und wählen, ob das für alle oder nur für die ausgewählten Bilder gilt. Dieselbe Karte steht im Auftrag unter „Bilder“.',
           '<b>Mit dem Auftrag verbinden:</b> Eine Freigabe ohne Auftrag öffnen und „Auftrag zuordnen“ wählen. Passende Hochzeiten und Shootings stehen oben. Bilder, Nachweis und Einstellungen ziehen zum Auftrag um. Widersprechen sich zwei Angaben, gilt die engere.',
           '<b>Auch beim Auftrag:</b> Die freigegebenen Bilder stehen zusätzlich bei jeder Hochzeit und jedem Shooting, als kleine Vorschau in der Liste und komplett unter „Bilder“. Es sind dieselben Bilder, nichts wird doppelt gespeichert.',
           '<b>Als Posing-Karte:</b> „Posing-Karte“ unter einem Bild antippen, Titel und Anweisung ergänzen, speichern. Die Karte liegt mit eigener Bildkopie in der Posen-Bibliothek. Ein grüner Haken zeigt, dass es zu dem Bild schon eine Karte gibt. Bitte keine Namen in den Titel schreiben, die Karten seht nicht nur ihr.',
           '<b>Alte Aufträge aus Papierkram:</b> Fehlt der Auftrag in der App, wählt ihr unter „Aus Papierkram anlegen“ den Kunden und seine Rechnungen. Daraus entsteht eine abgeschlossene Hochzeit oder ein Shooting mit verknüpften Rechnungen. Hochzeitstag-Grüße sind dafür pausiert. In Papierkram ändert sich nichts.',
           '<b>Paar anlegen:</b> für Paare, zu denen es in der App keinen Auftrag gibt. Bilder und Nachweise werden mit dem NAS abgeglichen und sind im Backup enthalten.')
story += AREA_HEAD('content', 'Content', 'Redaktionsplan, Ideen, Schreiben, Auswertung und Ziele')
story += L('<b>Redaktionsplan:</b> alle Posts nach Kalenderwoche, mit Datum, Uhrzeit, Format (Reel, Carousel, Einzelbild, Stories), Säule und Status von „Idee“ bis „Gepostet“. Das Häkchen „Freigabe“ setzt ihr, wenn ein Post so raus darf.',
           '<b>Post öffnen:</b> Skript oder Slides und Caption mit „Kopieren“-Knopf, dazu etwa eine Woche nach dem Posten die Zahlen aus Instagram: Reichweite, Likes, Kommentare, Geteilt, Speicherungen, neue Follower und DMs. Hat eine Caption mehr als 5 Hashtags, warnt die App, denn Instagram nimmt höchstens 5.',
           '<b>Mit Claude schreiben:</b> Im Post gibt es Vorlagen für Hooks, Reel-Skript, Carousel und Caption. „Kopieren“ legt einen fertigen Auftrag mit Thema, Format und eurem Profil in die Zwischenablage, „In Claude“ öffnet ihn direkt in Claude. Kundendaten und Notizen kommen nicht mit.',
           '<b>Ideen:</b> Speicher für spontane Einfälle, Story-Fragen und Kundenfragen, mit Säule und Format. „In den Plan“ macht daraus einen Post mit Status „Idee“; das Datum passt ihr danach an.',
           '<b>Schreiben:</b> die Zweistil-Hook-Sammlung nach Themen (Fehler, Duo, Planung, Location, echte Hochzeit, Angebot, Messe, Frage) mit Kopier-Knopf, dazu eigene Hooks, die gut liefen. Darunter euer Profil (Zielgruppe, Problem, Wunsch, Lösung, Stimme), das in jede Vorlage einfließt.',
           '<b>Auswertung:</b> pro Monat die Summen aller geposteten Beiträge, Empfehlungen, ein Vergleich der Formate und Säulen (Speicherungen und Geteilt zählen doppelt, Follower dreifach, DMs fünffach), die Reichweite je Wochentag und die fünf stärksten Posts.',
           '<b>Stories:</b> unter jeder Woche ein Feld für die Story-Ideen von Montag, Mittwoch und Freitag.',
           '<b>Ziele:</b> jede Hochzeitsanfrage, jeden Gutschein und jedes Paarshooting mit Quelle eintragen. Die Karten zeigen den Stand zum Jahresziel (20, 10, 5), die Tabelle, welche Säulen die meisten Speicherungen bringen.',
           '<b>Am Rechner:</b> links Monat, Filter, Überblick und Ziele, in der Mitte die Wochen, rechts daneben der geöffnete Post.',
           '<b>Gemeinsam:</b> Der Plan wird über den NAS-Sync mit Dennis geteilt. Unter „Ich bin“ stellt ihr ein, wer gerade arbeitet; jeder Post zeigt, wer ihn zuletzt geändert hat. Mit „Aus HTML-Planer übernehmen“ holt ihr den Stand aus der Datei zweistil-content-daten.json.')
story += AREA_HEAD('rev', 'Umsatz', 'Was schon da ist und was noch kommt')
story += [P('Pro Jahr und Monat: berechnet, noch zu berechnen und potenziell. Regeln: Mit Vertrag zählt die Anzahlung im Monat der Vertragsunterschrift, der Rest im Monat der Hochzeit. Gibt es eine Rechnung, zählt ihr Rechnungsdatum. Angenommene Angebote ohne Vertrag zählen mit dem Angebotsbetrag, offene Angebote als „potenziell“.')]
story += L('<b>Kommt noch:</b> ganz oben die Liste der Aufträge, aus denen der offene Umsatz noch kommt – sortiert nach Fälligkeit, mit Hinweis, wenn eine Rechnung schon raus, aber noch nicht bezahlt ist. Ein Tipp auf einen Auftrag öffnet ihn.', '<b>Direkt hinspringen:</b> Die Umsatz-Kachel und „Kommt noch aus gebuchten Aufträgen“ in der Umsatz-Übersicht der Startseite führen direkt zu dieser Liste. Am Desktop zeigt schon das Darüberfahren mit der Maus die wichtigsten offenen Aufträge.')
story += AREA_HEAD('buero', 'Büro', 'Für euch als Kleinunternehmer')
story += L('<b>Offene Posten:</b> alle offenen Rechnungen aus Papierkram mit Summe, überfällige zuerst und rot mit Tagen Verzug, dazu noch zu zahlende Belege und nicht versendete Entwürfe. Von jeder Zeile direkt zum Auftrag oder nach Papierkram; bei überfälligen schreibt „Erinnern“ eine freundliche Zahlungserinnerung zum Weiterschicken.')
story += L('<b>Kleinunternehmergrenze</b> (25.000 € Vorjahr / 100.000 € laufendes Jahr) im Blick.', '<b>Fahrtenbuch:</b> Strecke berechnen, 0,30 €/km, CSV-Export.', '<b>Inventar & AfA:</b> geringwertige Wirtschaftsgüter sofort, sonst linear verteilt.', '<b>Steuer-Rücklage:</b> rechnet mit Papierkram wie eure EÜR – Einnahmen aus allen bezahlten Rechnungen (nach Zahlungseingang), Ausgaben aus allen Belegen des Jahres, automatisch geladen. Abschreibung und Fahrten aus der App nur abziehen, wenn sie nicht schon in Papierkram gebucht sind. Daraus je Person Gewinnanteil und Rücklage nach eigenem Steuersatz.', '<b>Zeitplanung und Abwesenheiten</b> – Abwesenheiten erscheinen als Terminkonflikt in den Hochzeiten.')
story += AREA_HEAD('belege', 'Belege', 'Eingangsrechnungen sammeln')
story += [P('Belege fotografieren oder hochladen; über den Belege-Eingang auf dem NAS kommen sie automatisch an. Regeln ordnen wiederkehrende Belege selbst zu; per Papierkram werden sie als Entwurf gebucht.')]
story += L('<b>Buchungsprüfung:</b> Jeder Beleg wird mit früheren Belegen desselben Lieferanten in Papierkram verglichen. Die bisher genutzte Kategorie erscheint als Vorschlag und lässt sich mit einem Tipp übernehmen. Hinweise gibt es außerdem bei mehr als 800 € (eventuell Abschreibung) und bei Bewirtung.', '<b>Abweichungen:</b> eigener Reiter und Hinweis unter „Zu beachten“, wenn ein Beleg anders gebucht ist als sonst.', '<b>Journal:</b> pro Monat, was eingegangen, angelegt, doppelt oder abweichend ist. Gebucht wird weiterhin von euch in Papierkram.')
story += AREA_HEAD('spots', 'Spots & Karte', 'Eure Foto-Locations')
story += [P('Spots mit Fotos samt Kameradaten, goldener und blauer Stunde, Parkplatz, Regen-Alternative und Notizen. Die Karte zeigt alle Spots; Export als GPX oder KML für Navi und Google My Maps.')]
story += AREA_HEAD('poses', 'Posen & Studio', 'Bibliothek und Lichtaufbau')
story += [P('<b>Posen:</b> Bibliothek mit Beispielbildern, nach Art gefiltert, für Shooting-Listen. Neue Karten legt ihr mit eigenem Foto an oder direkt aus den Bildfreigaben. „Automatisch ausfüllen“ lässt die Bild-KI auf eurem Mac mini die Pose erkennen und trägt Titel, Art, Anweisung und Notizen als Vorschlag ein. Bitte immer kurz prüfen. <b>Studio:</b> Lichtaufbauten mit Skizze zum Nachbauen und Produktfotos.')]
story += AREA_HEAD('card', 'Visitenkarte', 'Kontakt per QR-Code')
story += [P('Zeigt eure digitale Visitenkarte als QR-Code – auf Messen einfach scannen lassen.')]

story += [CondPageBreak(90 * mm), Spacer(1, 10), H1('4 · Backup und Datensicherheit')]
story += [Paragraph('Eure Daten liegen dreifach: auf den Handys, auf dem NAS und als verschlüsseltes Backup im iCloud Drive.', st['lead'])]
story += TABLE([['Sicherung', 'Wo', 'Wie oft', 'Wie'],
                ['NAS-Sync', 'NAS zu Hause', 'laufend', 'automatisch, sobald eingerichtet'],
                ['Verschlüsseltes Backup (.zwbk)', 'iCloud Drive', 'wöchentlich', 'Einstellungen → Backup & Export → „Verschlüsselt sichern“; App erinnert nach 7 Tagen'],
                ['Unverschlüsseltes Backup (.json)', 'nach Wahl', 'bei Bedarf', 'Einstellungen → Backup & Export']], [44, 28, 27, 71])
story += [H2('Verschlüsselt sichern')]
story += N('Einstellungen → Backup & Export → <b>„Verschlüsselt sichern (.zwbk)“</b>.', 'Beim ersten Mal ein Passwort festlegen. Es bleibt nur auf diesem Gerät und steckt nie im Backup.', 'Wenn „Backup ist bereit“ erscheint: <b>„Jetzt sichern“</b> → „In Dateien sichern“ → iCloud Drive → Ordner „Zweistil-Backups“.')
story += [TIP('Ohne Passwort kann niemand die Datei lesen – auch ihr nicht. Passwort in den Passwort-Manager und auf Papier ins Notfall-Kuvert.', 'Wichtig', colors.HexColor('#B3402C'))]
story += [H2('Was im Backup steckt')]
story += [P('Alles aus der App: Spots und Fotos, Posen, Shootings, Hochzeiten mit Verträgen, Unterschriften und Dokumenten, Rechnungs-PDFs, Messen, Aufgaben mit Anhängen, Gutscheine, Ausrüstung und Einstellungen. Nicht enthalten: der Sync-Schlüssel und alles, was nur auf dem NAS liegt (Belege-Eingang, Papierkram-Zugang).')]
story += [H2('Wiederherstellen')]
story += N('Einstellungen → Backup & Export → <b>„Backup einlesen (.json / .zwbk)“</b>.', 'Datei wählen – bei .zwbk wird das gespeicherte Passwort versucht, sonst fragt die App danach.', 'Vorhandene Einträge werden zusammengeführt.')
story += [TIP('Einmal im Quartal testweise wiederherstellen: Datei öffnen, Passwort eingeben, abbrechen. Kommt keine Fehlermeldung, ist das Backup lesbar.')]

story += [CondPageBreak(70 * mm), H2('Kalender-Abgleich')]
story += [P('Damit die Verfügbarkeit stimmt, liest der Mac mini alle 30 Minuten eure Kalender und schickt die Termine über den NAS-Sync in die App: den Zweistil- und den Radotage-Kalender (Google) mit Titel, aus dem privaten iCloud-Kalender nur die belegten Zeiten – ohne Titel, Ort und Notizen. Die Zugangsdaten liegen nur im Schlüsselbund des Mac mini.')]
story += N('Auf dem Mac mini im Terminal: <b>bash ~/Library/Mobile\\ Documents/com~apple~CloudDocs/Zweistil-Kalender/installieren.command</b>.',
           'Abgefragt werden: Sync-Adresse und Sync-Schlüssel (aus der App), die „Geheime Adresse im iCal-Format“ der Google-Kalender Zweistil und Radotage sowie Apple-ID und ein App-spezifisches Passwort (appleid.apple.com).',
           'Die Einrichtung macht einen Testlauf und startet den Abgleich. Status: Einstellungen → Kalender-Abgleich in der App.')
story += [TIP('Termine, die sich nicht mit der Shooting-Zeit überschneiden (±1 Stunde Anfahrt), erscheinen nur als Hinweis. Läuft der Abgleich zwei Tage nicht, meldet sich die App unter „Zu beachten“.')]
story += [CondPageBreak(80 * mm), H2('Push-Benachrichtigungen (ntfy)')]
story += [P('Wichtiges meldet sich als Push aufs Handy – auch wenn die App zu ist: Aufgaben und Fristen, eigene Erinnerungen, Termine, Anzahlungen, Gutscheine, Zahlungseingänge, überfällige Rechnungen, zu zahlende Belege, neue Einträge im Paar-Portal und ein Ausfall des Sync-Servers. Ein kleiner Dienst auf der NAS („Zweistil-Benachrichtiger“) liest dazu eure Einstellungen aus dem Sync und schickt über den eigenen ntfy-Server auf der NAS. Pascal und Dennis haben je ein eigenes Thema und eigene Regeln.')]
story += N('Einmalig auf der NAS: Ordner <b>zweistil-notify</b> aus dem Repo nach /volume1/docker kopieren, im Container Manager als Projekt starten (Anleitung LIESMICH.md im Ordner).',
           'iPhone: App <b>ntfy</b> installieren. In der Zweistil-App: Einstellungen → <b>Benachrichtigungen</b> → ntfy-Adresse eintragen, „Pascal“ oder „Dennis“ wählen, Thema erzeugen und kopieren.',
           'In der ntfy-App „+“ → Thema einfügen → bei „Anderen Server verwenden“ die ntfy-Adresse eintragen. Dann „Test senden“.')
story += L('<b>Wann:</b> je Anlass beliebig viele Zeitpunkte, z. B. „3 Tage vorher um 18:00“, „2 Stunden vorher“, „1 Tag nach Fälligkeit“ – oder sofort.',
           '<b>Wiederholen:</b> solange offen, alle X Stunden/Tage zu einer Uhrzeit, mit Höchstzahl.',
           '<b>Filter:</b> Mindest-Priorität bzw. nur wichtige Hinweise, Wochentage, Dringlichkeit (leise bis dringend), Ruhezeit durchbrechen.',
           '<b>Ruhezeit, Pause, Tageszusammenfassung und Wochenvorschau</b> je Person. Was in die Ruhezeit fällt, kommt am Ende der Ruhezeit.',
           '<b>Eigene Erinnerung</b> an einer Aufgabe: im Aufgaben-Editor unter „Erinnerungen“ Datum und Uhrzeit hinzufügen.')
story += [TIP('Die Inhalte der Meldungen bleiben auf eurer NAS; Apple bekommt nur ein „es gibt etwas Neues“. Damit die Meldung aufs iPhone geladen wird, muss Tailscale an sein. Den Status („zuletzt gesendet“, Fehler) zeigt Einstellungen → Benachrichtigungen.', 'Datenschutz', colors.HexColor('#2f7d57'))]
story += [PageBreak(), H1('5 · Datenschutz')]
story += L('Kundendaten liegen auf euren Geräten und eurem NAS – nicht bei fremden Cloud-Diensten.', 'Zugriff von unterwegs nur über das eigene VPN; Dennis erreicht über das VPN nur den Sync.', 'Papierkram-Zugang nur auf dem NAS; die App legt dort ausschließlich Entwürfe an.', 'Freigaben fürs Portfolio werden je Hochzeit dokumentiert und können widerrufen werden.')

story += [H1('6 · Individuell einstellbar')]
story += TABLE([['Was', 'Wo', 'Wirkung'],
                ['Startseite', 'Heute → Startseite anpassen', 'Bereiche anpinnen (Handy), Kacheln sortieren und ausblenden'],
                ['Hell / Dunkel', 'iPhone-Einstellungen', 'Die App folgt automatisch dem Erscheinungsbild'],
                ['Wer bin ich', 'bei der QR-Einrichtung', 'Pascal oder Dennis – für Verfügbarkeit und Nacharbeit'],
                ['Google-Bewertungslink', 'Bewertungsanfrage', 'Link und Text für die Nachricht ans Paar'],
                ['Büro-Werte', 'Büro', 'Heimatadresse, Arbeitszeiten, Steuersatz, km-Pauschale, Kosten, Abwesenheiten'],
                ['Aufgaben-Ansicht', 'Aufgaben', 'Sortierung und Filter bleiben gespeichert'],
                ['Kartenansicht', 'Spots & Karte', 'Kartenstil und Sortierung bleiben gespeichert'],
                ['Backup-Passwort', 'Einstellungen', 'Auf dem Gerät merken oder vergessen'],
                ['Papierkram', 'Einstellungen', 'Verbindung; die zuletzt genutzte Kategorie wird vorgeschlagen'],
                ['Benachrichtigungen', 'Einstellungen → Benachrichtigungen', 'Je Person und Anlass: Zeitpunkte, Wiederholung, Ruhezeit, Dringlichkeit, Zusammenfassungen']], [38, 50, 82])

story += [CondPageBreak(80 * mm), Spacer(1, 10), H1('7 · Was ist neu')]
story += [Paragraph(f'Die letzten Versionen bis {VERSION}. Die vollständige Liste steht in der App unter Einstellungen → Hilfe & Info → „Version · Was ist neu“.', st['lead'])]
for v, t in CHANGELOG[:18]:
    t = t.encode().decode('unicode_escape').encode('latin-1', 'ignore').decode('utf-8', 'ignore') if '\\u' in t else t
    story += [KeepTogether([Paragraph(f'<font name="ZB" color="#8C7460">Version {v}</font>', st['p']), Paragraph(t.replace('&', '&amp;').replace('<', '&lt;'), st['tip']), Spacer(1, 7)])]

story += [H1('8 · Hilfe bei Problemen')]
story += TABLE([['Problem', 'Lösung'],
                ['Neue Version', 'Die App meldet sich in der Mitte mit „Neue Version“ – „OK, neu starten“ lädt sie sofort neu. Daten bleiben erhalten.'],
                ['Sync läuft nicht', 'VPN verbunden? Unterwegs ohne VPN ist das NAS nicht erreichbar.'],
                ['Datei „noch nicht da“', 'Kurz synchronisieren – große Dateien kommen etwas später an.'],
                ['Daten weg nach iPhone-Aufräumen', 'App immer vom Home-Bildschirm starten und „Speicher dauerhaft machen“; Backup einlesen.'],
                ['Backup-Passwort vergessen', 'Das verschlüsselte Backup lässt sich nicht öffnen – NAS-Sync oder ein .json-Backup nutzen.']], [55, 115])

# ---- Seiten-Layout ----
W, H = A4
def cover(c, d):
    c.saveState(); c.setFillColor(CREAM); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(SAND); c.rect(0, 0, W, 16 * mm, fill=1, stroke=0)
    lg = os.path.join(ROOT, 'logo.png'); c.drawImage(lg, W / 2 - 42 * mm, H - 128 * mm, 84 * mm, 92.6 * mm, mask='auto')
    c.setFillColor(INK); c.setFont('ZB', 30); c.drawCentredString(W / 2, H - 160 * mm, 'Zweistil-App')
    c.setFont('Z', 15); c.setFillColor(MUTE); c.drawCentredString(W / 2, H - 171 * mm, 'Handbuch · Bedienung · Einrichtung · Backup')
    c.setFillColor(SAND_D); c.setFont('ZM', 11); c.drawCentredString(W / 2, H - 192 * mm, f'Revision zur App-Version {VERSION}  ·  Stand {TODAY}')
    c.setFillColor(colors.white); c.setFont('Z', 9); c.drawCentredString(W / 2, 6.5 * mm, 'Zweistil Fotografie · Dennis Vanselow & Pascal Ziegs GbR')
    c.restoreState()
def page(c, d):
    c.saveState(); c.setStrokeColor(LINE); c.setLineWidth(0.6); c.line(20 * mm, H - 15 * mm, W - 20 * mm, H - 15 * mm)
    c.setFont('ZM', 8.5); c.setFillColor(SAND_D); c.drawString(20 * mm, H - 12 * mm, 'Zweistil-App · Handbuch')
    c.setFillColor(MUTE); c.setFont('Z', 8.5); c.drawRightString(W - 20 * mm, H - 12 * mm, f'Version {VERSION}')
    c.drawCentredString(W / 2, 10 * mm, str(d.page)); c.restoreState()

class Doc(BaseDocTemplate):
    def afterFlowable(self, f):
        t = getattr(f, '_toc', None)
        if t: self.notify('TOCEntry', (t[0], t[1], self.page))
out = os.path.join(ROOT, 'hilfe.pdf')
doc = Doc(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=22 * mm, bottomMargin=18 * mm,
          title='Zweistil-App – Handbuch', author='Zweistil Fotografie', subject=f'App-Version {VERSION}', creator='tools/make_help.py')
fr = Frame(20 * mm, 18 * mm, W - 40 * mm, H - 40 * mm, id='f')
doc.addPageTemplates([PageTemplate('cover', [Frame(0, 0, W, H, id='c')], onPage=cover), PageTemplate('inhalt', [fr], onPage=page)])
doc.multiBuild(story)
print('hilfe.pdf erstellt – Version', VERSION, '–', len(CHANGELOG), 'Changelog-Einträge')
