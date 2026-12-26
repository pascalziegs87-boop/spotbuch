#!/usr/bin/env python3
"""Zweistil-Wächter (Mac mini) – läuft alle 15 Minuten als LaunchAgent de.zweistil.waechter.

Prüft n8n samt Abläufen, Ollama, den PDF-Hilfsdienst, das tägliche n8n-Backup, die App-Backups in iCloud,
den freien Speicher und den Weg zum NAS. Er liest nur und repariert nichts.
Das Ergebnis geht als Datensatz ki/waechter_mac an den Sync-Server. Der NAS-Wächter nimmt es in seinen
Bericht auf und schickt bei Störungen den Push. Lokal liegt es in ~/Library/Application Support/Zweistil-Waechter.

Der Sync-Token liegt nur im Schlüsselbund (Dienst zweistil-waechter, Konto sync-token).

  python3 waechter_mac.py          prüfen und melden
  python3 waechter_mac.py --test   nur prüfen und anzeigen, nichts speichern oder senden
"""
import glob, json, os, shutil, sqlite3, subprocess, sys, tempfile, time, urllib.error, urllib.request
from datetime import datetime, timezone

VER = '1.1.0'
E = os.environ.get
HEIM = os.path.expanduser('~')
DIR = E('W_DIR', HEIM + '/Library/Application Support/Zweistil-Waechter')
SYNC = E('W_SYNC', 'https://synolozgs.tail012e8f.ts.net:8787')
N8N = E('W_N8N', 'http://127.0.0.1:5678')
OLLAMA = E('W_OLLAMA', 'http://127.0.0.1:11434')
PDFBILD = E('W_PDFBILD', 'http://127.0.0.1:11435')
N8N_BACKUP = E('W_N8N_BACKUP', HEIM + '/n8n-backup')
ICLOUD = E('W_ICLOUD', HEIM + '/Library/Mobile Documents/com~apple~CloudDocs')
MODELL = 'qwen2.5vl:7b'
# Abläufe, die ständig laufen: Kennung -> so viele Minuten darf der letzte Erfolg her sein
TAKT = {'JMJ3gsYTajTPiEji': 30, 'aiH8vPI7e33cax6v': 30, '887AFK6PiZaXunpJ': 300}
PATH = '/usr/local/bin:/opt/homebrew/bin:/Applications/Docker.app/Contents/Resources/bin:/usr/bin:/bin:/usr/sbin:/sbin'
os.environ['PATH'] = E('W_PATH', PATH)

liste = []


def melde(stufe, kennung, name, text, hilfe=''):
    """Stufe: ok | info | warn | bad"""
    liste.append({'stufe': stufe, 'id': kennung, 'name': name, 'text': text, 'hilfe': hilfe})


def ruf(url, methode='GET', daten=None, kopf=None, zeit=15):
    """-> (Code, Text); Code 0 = keine Antwort"""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, daten, kopf or {}, method=methode), timeout=zeit) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:
        return 0, type(e).__name__


def alter(s):
    return f'{int(s // 60)} Minuten' if s < 7200 else f'{int(s // 3600)} Stunden' if s < 172800 else f'{int(s // 86400)} Tagen'


# ------------------------------------------------------------ Prüfungen
def n8n():
    code, _ = ruf(N8N + '/healthz')
    if code == 200:
        return melde('ok', 'n8n', 'n8n', 'Antwortet.')
    try:
        docker = subprocess.run(['docker', 'inspect', '-f', '{{.State.Status}}', 'n8n'], capture_output=True, text=True, timeout=30)
        stand = docker.stdout.strip()
    except Exception:
        stand = ''
    if stand:
        melde('bad', 'n8n', 'n8n', f'Antwortet nicht, der Container ist im Zustand „{stand}“. Belege und Posen werden nicht verarbeitet.', 'In Docker Desktop den Container n8n neu starten.')
    else:
        melde('bad', 'n8n', 'n8n', 'Antwortet nicht, Docker läuft nicht. Belege und Posen werden nicht verarbeitet.', 'Docker Desktop auf dem Mac mini öffnen.')


def zeit(wert):
    """n8n speichert UTC ohne Zeitzone"""
    if not wert:
        return 0
    return datetime.fromisoformat(str(wert).replace('Z', '')[:19]).replace(tzinfo=timezone.utc).timestamp()


def ablaeufe():
    """Letzter Erfolg und letzter Fehler je aktivem Ablauf. Liest eine Kopie der Datenbank, keine Laufinhalte."""
    tmp = tempfile.mkdtemp(prefix='zw-')  # nur für diesen Benutzer lesbar
    try:
        for f in ('database.sqlite', 'database.sqlite-wal'):
            subprocess.run(['docker', 'cp', f'n8n:/home/node/.n8n/{f}', f'{tmp}/{f}'], capture_output=True, timeout=120)
        if not os.path.exists(tmp + '/database.sqlite'):
            return melde('info', 'ablaeufe', 'n8n-Abläufe', 'Datenbank nicht lesbar, die einzelnen Abläufe sind nicht geprüft.')
        db = sqlite3.connect(tmp + '/database.sqlite')
        try:
            aktiv = dict(db.execute('select id, name from workflow_entity where active = 1'))
            stat = {}
            for wid, art, wann in db.execute("select workflowId, name, latestEvent from workflow_statistics where name in ('production_success', 'production_error')"):
                stat.setdefault(wid, {})[art[11:]] = zeit(wann)
        finally:
            db.close()
    except Exception as e:
        return melde('info', 'ablaeufe', 'n8n-Abläufe', f'Nicht auswertbar ({type(e).__name__}).')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    gut = 0
    for wid, name in aktiv.items():
        s = stat.get(wid, {})
        ok, err = s.get('success', 0), s.get('error', 0)
        hilfe = 'n8n öffnen → Ablauf → Executions: Dort steht der Knoten, an dem er hängt.'
        if err > ok:
            melde('bad', 'n8n-' + wid, f'Ablauf „{name}“', f'Letzter Lauf vor {alter(time.time() - err)} fehlgeschlagen, seitdem kein Erfolg.', hilfe)
        elif wid in TAKT and time.time() - ok > TAKT[wid] * 60:
            melde('bad', 'n8n-' + wid, f'Ablauf „{name}“', f'Läuft nicht mehr: letzter Erfolg vor {alter(time.time() - ok)}.' if ok else 'Ist noch nie erfolgreich gelaufen.', hilfe)
        elif time.time() - err < 86400:  # Läufe ohne Arbeit gelingen immer und würden den Fehler sonst verdecken
            melde('warn', 'n8n-' + wid, f'Ablauf „{name}“', f'Hatte vor {alter(time.time() - err)} einen Fehler, danach lief er wieder. Der fehlgeschlagene Lauf wird nicht nachgeholt.', hilfe)
        else:
            gut += 1
    for wid in TAKT:
        if wid not in aktiv:
            melde('warn', 'n8n-' + wid, 'n8n-Ablauf', f'Ein wichtiger Ablauf ({wid}) ist ausgeschaltet oder fehlt.', 'n8n öffnen und den Ablauf wieder aktivieren.')
    melde('ok', 'ablaeufe', 'n8n-Abläufe', f'{gut} von {len(aktiv)} aktiven Abläufen ohne offenen Fehler.')


def ki():
    code, text = ruf(OLLAMA + '/api/tags')
    if code != 200:
        melde('bad', 'ollama', 'Lokale KI (Ollama)', 'Antwortet nicht. Belege und Posen werden nicht ausgelesen.', 'Ollama auf dem Mac mini öffnen.')
    elif MODELL not in [m.get('name') for m in json.loads(text).get('models', [])]:
        melde('bad', 'ollama', 'Lokale KI (Ollama)', f'Läuft, aber das Modell {MODELL} fehlt.', f'Im Terminal: ollama pull {MODELL}')
    else:
        melde('ok', 'ollama', 'Lokale KI (Ollama)', 'Antwortet, Modell vorhanden.')
    code, text = ruf(PDFBILD + '/')
    if code == 200 and 'bereit' in text:
        melde('ok', 'pdfbild', 'PDF-Hilfsdienst', 'Bereit.')
    else:
        melde('warn', 'pdfbild', 'PDF-Hilfsdienst', 'Antwortet nicht. Belege werden nur noch als Text gelesen und dadurch ungenauer.',
              'Im Terminal: launchctl kickstart -k gui/$(id -u)/de.zweistil.pdfbild')


def n8n_backup():
    tage = sorted((p for p in glob.glob(N8N_BACKUP + '/**/', recursive=True) if any(os.path.isfile(os.path.join(p, f)) for f in os.listdir(p)) and os.path.abspath(p) != os.path.abspath(N8N_BACKUP)), key=os.path.getmtime)
    if not tage:
        return melde('bad', 'n8n-backup', 'n8n-Backup', 'Keine Sicherung gefunden.', 'backup.log in ~/n8n-backup ansehen.')
    neu = max(max(os.path.getmtime(f) for f in glob.glob(p + '*') if os.path.isfile(f)) for p in tage)
    leer = [f for f in glob.glob(tage[-1] + '*') if os.path.isfile(f) and os.path.getsize(f) == 0]
    if time.time() - neu > 36 * 3600:
        melde('bad', 'n8n-backup', 'n8n-Backup', f'Letzte Sicherung vor {alter(time.time() - neu)}, sie sollte täglich laufen.', 'backup.log in ~/n8n-backup ansehen.')
    elif leer:
        melde('bad', 'n8n-backup', 'n8n-Backup', 'Die letzte Sicherung enthält leere Dateien.', 'backup.log in ~/n8n-backup ansehen.')
    else:
        melde('ok', 'n8n-backup', 'n8n-Backup', f'Letzte Sicherung vor {alter(time.time() - neu)}.')


def app_backup():
    hilfe = 'In der App: Einstellungen → „Verschlüsselt sichern (.zwbk)“ und in iCloud Drive im Ordner Zweistil-Backups ablegen.'
    try:
        os.listdir(ICLOUD)
        # nicht geladene Dateien heißen bei älterem macOS „.name.zwbk.icloud“
        d = [f for m in ('*.zwbk', '.*.zwbk.icloud') for o in ('', 'Zweistil-Backups/', 'Zweistil/', 'Zweistil/Zweistil-Backups/') for f in glob.glob(f'{ICLOUD}/{o}{m}')]
    except OSError:
        return melde('info', 'app-backup', 'App-Backup in iCloud', 'macOS lässt Hintergrundprogramme nicht in iCloud Drive lesen, daher nicht geprüft.')
    if not d:
        return melde('warn', 'app-backup', 'App-Backup in iCloud', 'Kein verschlüsseltes Backup gefunden.', hilfe)
    s = time.time() - max(map(os.path.getmtime, d))
    if s > 9 * 86400:
        melde('warn', 'app-backup', 'App-Backup in iCloud', f'Letztes Backup vor {alter(s)}, vorgesehen ist wöchentlich.', hilfe)
    else:
        melde('ok', 'app-backup', 'App-Backup in iCloud', f'Letztes Backup vor {alter(s)}.')


def speicher():
    frei = shutil.disk_usage(HEIM).free / 1e9
    melde('bad' if frei < 8 else 'warn' if frei < 20 else 'ok', 'platz', 'Speicher Mac mini', f'{frei:.0f} GB frei.', 'Platz schaffen, zum Beispiel alte KI-Modelle löschen.' if frei < 20 else '')


def token():
    r = subprocess.run(['security', 'find-generic-password', '-s', 'zweistil-waechter', '-a', 'sync-token', '-w'], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def sicher(f):
    try:
        f()
    except Exception as e:
        melde('info', f.__name__, f'Prüfung {f.__name__}', f'Nicht möglich ({type(e).__name__}).')


# ------------------------------------------------------------ Ablauf
def main():
    test = '--test' in sys.argv
    n8n()
    if liste[-1]['stufe'] == 'ok':
        sicher(ablaeufe)
    for f in (ki, n8n_backup, app_backup, speicher):
        sicher(f)

    ms = int(time.time() * 1000)
    code, _ = ruf(SYNC + '/ping')  # ohne Token: 401 heißt erreichbar
    if code not in (200, 401):
        melde('bad', 'nas', 'NAS', 'Sync-Server vom Mac mini aus nicht erreichbar.' if not code else f'Sync-Server meldet Fehler {code}.', 'NAS an? Tailscale auf Mac mini und NAS verbunden? Dann bericht.txt auf dem NAS ansehen.')
    elif not test:
        tok = token()
        if not tok:
            melde('bad', 'nas', 'NAS', 'Erreichbar, aber im Schlüsselbund fehlt der Sync-Token. Der NAS-Wächter bekommt keine Meldung.',
                  'Im Terminal: security add-generic-password -U -s zweistil-waechter -a sync-token -w')
        else:
            b = json.dumps({'u': ms, 'data': {'id': 'waechter_mac', 'updated': ms, 'at': ms, 'ver': VER, 'pruefungen': liste}}).encode()
            code, _ = ruf(SYNC + '/rec/ki/waechter_mac', 'PUT', b, {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'}, 30)
            if code in (200, 201, 204):
                melde('ok', 'nas', 'NAS', 'Erreichbar, Bericht übergeben.')
            else:
                melde('bad', 'nas', 'NAS', f'Bericht nicht angenommen (Code {code}).', 'Bei Code 401 den Sync-Token im Schlüsselbund neu eintragen.')
    else:
        melde('ok', 'nas', 'NAS', 'Erreichbar.')

    wort = {'bad': 'STÖRUNG', 'warn': 'ACHTUNG', 'info': 'INFO', 'ok': 'OK'}
    zeilen = [f'Zweistil-Wächter Mac mini {VER} – {time.strftime("%d.%m.%Y %H:%M")}', '']
    for s in wort:
        for x in liste:
            if x['stufe'] == s:
                zeilen.append(f'[{wort[s]}] {x["name"]}: {x["text"]}')
                if x['hilfe']:
                    zeilen.append(f'          Was tun: {x["hilfe"]}')
    text = '\n'.join(zeilen) + '\n'
    print(text)
    if test:
        return
    os.makedirs(DIR, exist_ok=True)
    with open(DIR + '/bericht.txt', 'w', encoding='utf-8') as f:
        f.write(text)
    stand = ' '.join(sorted(x['id'] for x in liste if x['stufe'] in ('bad', 'warn')))
    try:
        alt = open(DIR + '/stand.txt', encoding='utf-8').read()
    except OSError:
        alt = None
    if stand != alt:  # Verlauf nur bei Änderung
        with open(DIR + '/protokoll.txt', 'a', encoding='utf-8') as f:
            f.write(time.strftime('%d.%m.%Y %H:%M ') + (stand or 'alles in Ordnung') + '\n')
        with open(DIR + '/stand.txt', 'w', encoding='utf-8') as f:
            f.write(stand)


if __name__ == '__main__':
    main()
