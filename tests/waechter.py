#!/usr/bin/env python3
"""Prüft den NAS- und den Mac-Wächter (tools/zweistil-waechter) mit nachgestelltem Docker, Sync-Server und ntfy.

Jeder Fall stellt einen Ausfall nach und prüft Bericht, Reparatur und Push. Kein echtes NAS nötig.
Aufruf: python3 tests/waechter.py
"""
import http.server, json, os, re, shutil, sqlite3, ssl, subprocess, sys, tempfile, threading, time
from pathlib import Path

SKRIPT = Path(__file__).resolve().parent.parent / 'tools/zweistil-waechter/nas/waechter.sh'
TOKEN = 'geheim"$x\\y-123'.replace('"', '').replace('\\', '')
TMP = Path(tempfile.mkdtemp(prefix='waechter-'))
fehler = []

DOCKER = r'''#!/bin/sh
# nachgestelltes docker: Zustand je Container liegt in $D/<name>
D=__D__
echo "$*" >> $D/aufrufe
case "$1" in
  info) [ ! -e $D/aus ];;
  inspect) f=$D/$4; [ -e "$f" ] || exit 1
    case "$3" in
      *Config.Env*) echo 'PATH=/bin'; echo 'TOKEN=__TOKEN__';;
      *Mounts*) echo /volume1/zweistil-app/data;;
      *ExitCode*) echo 137;;
      *) cat "$f";; esac;;
  logs) echo 'Fehler im Dienst, Token __TOKEN__ benutzt';;
  start|restart) [ -e $D/kaputt ] || { echo running > $D/$2; rm -f $D/haengt; };;
esac
'''


class Sync(http.server.BaseHTTPRequestHandler):
    welt = None

    def log_message(self, *a): pass

    def antwort(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        w = self.welt
        if (w.d / 'haengt').exists(): return self.antwort(503, {})
        if self.headers.get('Authorization') != 'Bearer ' + w.token: return self.antwort(401, {})
        if self.path == '/ping': return self.antwort(200, {'records': 3})
        if self.path == '/manifest': return self.antwort(200, {'recs': {k: {'u': v['u']} for k, v in w.recs.items()}, 'blobs': []})
        r = w.recs.get(self.path[5:])
        return self.antwort(200, r) if r else self.antwort(404, {})

    def do_PUT(self):
        self.welt.recs[self.path[5:]] = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.antwort(200, {})


class Ntfy(http.server.BaseHTTPRequestHandler):
    welt = None

    def log_message(self, *a): pass

    def do_POST(self):
        m = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        w = self.welt
        if not w.ntfy_an: self.send_response(500)
        else: w.push.append(m); self.send_response(200)
        self.end_headers()


class Welt:
    """Ein frisches, gesundes NAS."""
    def __init__(self, name, tage=60):
        self.name, self.push, self.ntfy_an, self.token = name, [], True, TOKEN
        self.w = TMP / name; self.d = self.w / 'docker'; self.root = self.w / 'root'; b = self.w / 'bin'
        for p in (self.d, b, self.root / 'proc', self.root / 'volume1/@zweistil-app@', self.root / 'var/packages/HyperBackup/var/log/synolog'): p.mkdir(parents=True)
        for c in ('zweistil-sync', 'zweistil-ntfy', 'zweistil-notify'): (self.d / c).write_text('running\n')
        (b / 'docker').write_text(DOCKER.replace('__D__', str(self.d)).replace('__TOKEN__', TOKEN))
        (b / 'tailscale').write_text(f'#!/bin/sh\n[ ! -e {self.w}/ts-aus ]\n')
        (b / 'df').write_text(f'#!/bin/sh\necho "Filesystem 1024-blocks Used Available Capacity Mounted on"\necho "/dev/x 100 50 50 $(cat {self.w}/voll)% /volume1"\n')
        for f in b.iterdir(): f.chmod(0o755)
        (self.w / 'voll').write_text('50')
        self.ordner(True)
        self.raid('[UU]')
        self.hb([(1, '[Local][Fotos] Backup task finished successfully.')])
        n = int(time.time() * 1000)
        self.recs = {'kv/ntf_hb': {'u': n, 'data': {}}, 'kv/cal': {'u': n - 3 * 3600_000, 'data': {}},
                     'kv/ntf_cfg': {'u': n, 'data': {'v': {'people': {'P': {'on': True, 'topic': 'thema-p'}}}}}}
        crt, key = self.w / 'c.pem', self.w / 'k.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key, '-out', crt, '-subj', '/CN=x', '-days', str(tage)], check=True, capture_output=True)
        S = type('S', (Sync,), {'welt': self}); N = type('N', (Ntfy,), {'welt': self})
        self.s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), S)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(crt, key)
        self.s.socket = ctx.wrap_socket(self.s.socket, server_side=True)
        self.n = http.server.ThreadingHTTPServer(('127.0.0.1', 0), N)
        for x in (self.s, self.n): threading.Thread(target=x.serve_forever, daemon=True).start()

    def ordner(self, offen): (self.root / 'proc/mounts').write_text('/volume1/@zweistil-app@ /volume1/zweistil-app ecryptfs rw 0 0\n' if offen else '/dev/x /volume1 btrfs rw 0 0\n')
    def raid(self, s): (self.root / 'proc/mdstat').write_text(f'md2 : active raid1 sda3[0]\n      123 blocks [2/2] {s}\n\nmd0 : active raid1 sda1[0]\n      9 blocks [4/2] [UU__]\n')
    def hb(self, zeilen):
        t = lambda d: time.strftime('%Y/%m/%d %H:%M:%S', time.localtime(time.time() - d * 86400))
        (self.root / 'var/packages/HyperBackup/var/log/synolog/synobackup.log').write_text(''.join(f'info\t{t(d)}\tSYSTEM:\t{m}\n' for d, m in zeilen))

    def lauf(self, stunde=12):
        e = dict(W_PATH=f'{self.w}/bin:/usr/bin:/bin', W_DIR=str(self.w / 'dir'), W_ROOT=str(self.root), W_PORT=str(self.s.server_port),
                 W_NTFY=f'http://127.0.0.1:{self.n.server_port}', W_WARTE='0', W_STUNDE=str(stunde))
        (self.w / 'dir').mkdir(exist_ok=True)
        r = subprocess.run(['sh', str(SKRIPT)], env=e, capture_output=True, text=True, timeout=60)
        self.aus, self.code = r.stdout, r.returncode
        if r.stderr.strip(): self.pruefe(False, 'Fehlerausgabe: ' + r.stderr[:300])
        for f in [*(self.w / 'dir').rglob('*')]:
            if f.is_file() and TOKEN in f.read_text(errors='replace'): self.pruefe(False, f'Token steht in {f.name}')
        self.pruefe(TOKEN not in r.stdout, 'Token in der Ausgabe')
        return r.stdout

    def aufrufe(self, wort): return len(re.findall(rf'^{wort} ', (self.d / 'aufrufe').read_text(), re.M))

    def pruefe(self, ok, was):
        if not ok: fehler.append(f'{self.name}: {was}\n{getattr(self, "aus", "")}')

    def hat(self, *worte):
        for x in worte: self.pruefe(x in self.aus, f'„{x}“ fehlt im Bericht')


w = Welt('gesund'); w.lauf(); w.lauf()
w.hat('Alles läuft', 'Backup [Local][Fotos]: Letzte Sicherung erfolgreich', 'Zertifikat: Noch'); w.pruefe(not w.push and w.code == 0, 'kein Push erwartet')
w.pruefe(w.aufrufe('restart') + w.aufrufe('start') == 0, 'darf nichts neu starten')
w.pruefe(len(w.recs.get('ki/waechter', {}).get('data', {}).get('pruefungen', [])) > 8, 'Bericht nicht auf dem Sync-Server')

w = Welt('gestoppt'); (w.d / 'zweistil-ntfy').write_text('exited\n'); w.lauf()
w.hat('zweistil-ntfy: War gestoppt (Code 137), der Wächter hat ihn wieder gestartet'); w.pruefe(w.aufrufe('start') == 1, 'ein Start erwartet')

w = Welt('absturz'); (w.d / 'zweistil-sync').write_text('exited\n'); (w.d / 'kaputt').touch()
for _ in range(5): w.lauf()
w.hat('nicht mehr selbst'); w.pruefe(w.aufrufe('start') == 3, 'höchstens 3 Starts'); w.pruefe((w.w / 'dir/letzter-fehler-zweistil-sync.txt').read_text().count('***') == 1, 'Protokoll geschwärzt')

w = Welt('pause'); (w.w / 'dir').mkdir(); (w.w / 'dir/pause').touch(); (w.d / 'zweistil-sync').write_text('exited\n'); w.lauf()
w.pruefe(w.aufrufe('start') == 0, 'Pause muss Reparatur verhindern')

w = Welt('gesperrt'); w.ordner(False); (w.d / 'haengt').touch(); w.lauf(); w.lauf()
w.hat('Der Ordner „zweistil-app“ ist gesperrt', 'Wartet auf den gesperrten'); w.pruefe(w.aufrufe('restart') == 0, 'bei gesperrtem Ordner kein Neustart')

w = Welt('spaet-entsperrt'); (w.d / 'haengt').touch(); w.lauf()
w.hat('Nach dem Neustart läuft er wieder', 'Sync-Server: Antwortet'); w.pruefe(w.aufrufe('restart') == 1, 'ein Neustart erwartet')

w = Welt('push'); w.lauf(); w.raid('[U_]'); w.lauf(); w.pruefe(not w.push, 'erst nach zwei Läufen melden')
w.lauf(); w.lauf(); w.pruefe(len(w.push) == 1 and w.push[0]['topic'] == 'thema-p' and 'Platte' in w.push[0]['message'], f'genau ein Push erwartet, war {w.push}')
w.raid('[UU]'); w.lauf(); w.lauf(); w.pruefe(len(w.push) == 2 and 'wieder' in w.push[1]['title'], 'Entwarnung fehlt')

w = Welt('nacht'); w.raid('[_U]'); w.lauf(2); w.lauf(3); w.pruefe(not w.push, 'nachts kein Push'); w.lauf(7); w.pruefe(len(w.push) == 1, 'Push am Morgen fehlt')

w = Welt('push-kaputt'); w.lauf(); w.ntfy_an = False; w.raid('[U_]'); w.lauf(); w.lauf(); w.pruefe(w.code == 1, 'Fehlercode für DSM-Mail erwartet'); w.lauf(); w.pruefe(w.code == 0, 'nicht bei jedem Lauf mailen')

w = Welt('docker-aus'); (w.d / 'aus').touch(); w.lauf(); w.hat('Docker antwortet nicht')

w = Welt('zert', tage=5); w.lauf(); w.hat('Zertifikat: Läuft in')

w = Welt('token'); w.token = 'anderer'; w.lauf(); w.hat('nimmt aber den eigenen Token nicht an'); w.pruefe(w.aufrufe('restart') == 0, 'kein Neustart bei 401')

w = Welt('rest'); (w.w / 'ts-aus').touch(); (w.w / 'voll').write_text('97')
w.hb([(20, '[Local][Fotos] Backup task finished successfully.'), (1, '[Local][App] Failed to run backup task.'), (12, '[NAS][Alt] Backup task finished successfully.')])
w.recs['kv/ntf_hb']['u'] -= 3 * 3600_000
w.recs['ki/waechter_mac'] = {'u': int(time.time() * 1000), 'data': {'pruefungen': [{'stufe': 'bad', 'id': 'n8n', 'name': 'n8n', 'text': 'Antwortet nicht.', 'hilfe': 'Docker starten.'}]}}
w.lauf()
w.hat('Tailscale: Nicht verbunden', '97 % belegt', 'Backup [Local][Fotos]: Letzte erfolgreiche Sicherung vor 20 Tagen', '[Local][App]: Die letzte Sicherung ist am', 'vor 12 Tagen',
      'Benachrichtiger: Letztes Lebenszeichen vor 3 Stunden', 'Mac: n8n: Antwortet nicht')

w = Welt('timemachine')
for n, t in (('Mini', 1), ('MacBook Pascal', 5), ('Alt', 90)):
    b = w.root / f'volume1/TimeMachine/{n}.sparsebundle/bands'; b.mkdir(parents=True); os.utime(b, (time.time() - t * 86400 - 60,) * 2)
w.lauf(); w.hat('[OK] Time Machine Mini', '[STÖRUNG] Time Machine MacBook Pascal: Letzte Sicherung vor 5 Tagen', '[INFO] Time Machine Alt')

# ------------------------------------------------------------ Mac-Teil
MAC = SKRIPT.parent.parent / 'mac/waechter_mac.py'


class Dienst(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        t = m.dienst.get(self.path)
        self.send_response(200 if t is not None else 503 if self.path != '/ping' else 401); self.end_headers(); self.wfile.write((t or '').encode())

    def do_PUT(self):
        ok = self.headers.get('Authorization') == 'Bearer ' + TOKEN
        if ok: m.bericht = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(200 if ok else 401); self.end_headers()


class Mac:
    pruefe, hat = Welt.pruefe, Welt.hat

    def __init__(self, name):
        self.name, self.bericht = name, None
        self.w = TMP / name; b = self.w / 'bin'; self.db = self.w / 'database.sqlite'
        for p in (b, self.w / 'icloud/Zweistil-Backups', self.w / 'n8n-backup/2026-12-26'): p.mkdir(parents=True)
        (self.w / 'icloud/Zweistil-Backups/a.zwbk').write_text('x'); (self.w / 'n8n-backup/2026-12-26/a.json').write_text('{}')
        (b / 'docker').write_text(f'#!/bin/sh\ncase $1 in cp) [ "${{2##*/}}" = database.sqlite ] && cp {self.db} "$3";; inspect) cat {self.w}/zustand;; esac\n')
        (b / 'security').write_text(f'#!/bin/sh\n[ -e {self.w}/kein-token ] && exit 44\necho \'{TOKEN}\'\n')
        for f in b.iterdir(): f.chmod(0o755)
        self.dienst = {'/healthz': 'ok', '/api/tags': json.dumps({'models': [{'name': 'qwen2.5vl:7b'}]}), '/': 'bereit'}
        d = sqlite3.connect(self.db)
        d.execute('create table workflow_entity (id text, name text, active int)'); d.execute('create table workflow_statistics (workflowId text, name text, latestEvent text)')
        for i in ('JMJ3gsYTajTPiEji', 'aiH8vPI7e33cax6v', '887AFK6PiZaXunpJ', 'mail'):
            d.execute('insert into workflow_entity values (?,?,1)', (i, 'Ablauf ' + i)); d.execute("insert into workflow_statistics values (?, 'production_success', ?)", (i, self.vor(5)))
        d.commit(); d.close()

    @staticmethod
    def vor(minuten): return time.strftime('%Y-%m-%d %H:%M:%S.000', time.gmtime(time.time() - minuten * 60))

    def sql(self, q, *a):
        d = sqlite3.connect(self.db); d.execute(q, a); d.commit(); d.close()

    def lauf(self, *arg):
        u = f'http://127.0.0.1:{mac_server.server_port}'
        e = dict(os.environ, W_PATH=f'{self.w}/bin:/usr/bin:/bin', W_DIR=str(self.w / 'dir'), W_SYNC=u, W_N8N=u, W_OLLAMA=u, W_PDFBILD=u,
                 W_N8N_BACKUP=str(self.w / 'n8n-backup'), W_ICLOUD=str(self.w / 'icloud'), TMPDIR=str(self.w))
        r = subprocess.run([sys.executable, str(MAC), *arg], env=e, capture_output=True, text=True, timeout=60)
        self.aus = r.stdout
        self.pruefe(not r.stderr, r.stderr[-500:]); self.pruefe(TOKEN not in r.stdout, 'Token in der Ausgabe')
        self.pruefe(not list(self.w.glob('zw-*')), 'Kopie der Datenbank nicht gelöscht')


mac_server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Dienst)
threading.Thread(target=mac_server.serve_forever, daemon=True).start()

m = Mac('mac-gesund'); m.lauf(); m.pruefe('STÖRUNG' not in m.aus and 'ACHTUNG' not in m.aus, 'gesunder Mac meldet etwas'); m.hat('4 von 4', 'Bericht übergeben')
m.pruefe(m.bericht and len(m.bericht['data']['pruefungen']) >= 7, 'Bericht nicht gesendet')

m = Mac('mac-test'); m.lauf('--test'); m.pruefe(m.bericht is None and not (m.w / 'dir').exists(), '--test darf nichts senden oder speichern')

m = Mac('mac-ablauf'); m.sql("insert into workflow_statistics values ('mail', 'production_error', ?)", m.vor(1)); m.sql("update workflow_statistics set latestEvent = ? where workflowId = 'aiH8vPI7e33cax6v'", m.vor(180))
m.sql("update workflow_entity set active = 0 where id = '887AFK6PiZaXunpJ'"); m.lauf()
m.hat('„Ablauf mail“: Letzter Lauf vor 1 Minuten fehlgeschlagen', 'Läuft nicht mehr: letzter Erfolg vor 3 Stunden', '(887AFK6PiZaXunpJ) ist ausgeschaltet')

m = Mac('mac-verdeckt'); m.sql("insert into workflow_statistics values ('mail', 'production_error', ?)", m.vor(600)); m.lauf(); m.hat('[ACHTUNG] Ablauf „Ablauf mail“: Hatte vor 10 Stunden einen Fehler')

m = Mac('mac-aus'); m.dienst = {}; (m.w / 'zustand').write_text('exited'); (m.w / 'kein-token').touch(); shutil.rmtree(m.w / 'icloud/Zweistil-Backups')
f = m.w / 'n8n-backup/2026-12-26/a.json'; os.utime(f, (time.time() - 3 * 86400,) * 2); m.lauf()
m.hat('Zustand „exited“', '(Ollama): Antwortet nicht', 'PDF-Hilfsdienst: Antwortet nicht', 'Kein verschlüsseltes Backup', 'n8n-Backup: Letzte Sicherung vor 3 Tagen', 'fehlt der Sync-Token')

shutil.rmtree(TMP)
if fehler: print('\n\n'.join(fehler)); print(f'WAECHTER: {len(fehler)} Fehler'); sys.exit(1)
print('WAECHTER OK')
