#!/usr/bin/env python3
"""Zweistil-Benachrichtiger (NAS).

Liest die Einstellungen (kv/ntf_cfg) und die Termin-/Aufgabenliste (kv/ntf_items) aus dem
Sync-Server der Zweistil-App, fragt Papierkram über den Proxy des Sync-Servers ab und schickt
Push-Nachrichten über den eigenen ntfy-Server. Nur Python-Standardbibliothek (+ tzdata).
Zustand (was schon gesendet wurde) liegt in /data/state.json.
"""
import hashlib
import json
import os
import ssl
import time
import traceback
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

VER = '1.0.0'
TZ = ZoneInfo(os.environ.get('TZ', 'Europe/Berlin'))
SYNC = os.environ.get('SYNC_URL', 'https://127.0.0.1:8787').rstrip('/')
TOK = os.environ.get('SYNC_TOKEN', '')
NTFY = os.environ.get('NTFY_URL', 'http://127.0.0.1:8090').rstrip('/')
APP = os.environ.get('APP_URL', 'https://pascalziegs87-boop.github.io/spotbuch/')
PURL = os.environ.get('PORTAL_URL', 'https://www.zweistilfotografie.com').rstrip('/')
PKEY = os.environ.get('PORTAL_KEY', '')
STATE_FILE = os.environ.get('STATE_FILE', '/data/state.json')
LOOP = int(os.environ.get('LOOP_SECONDS', '60'))
DRY = os.environ.get('DRY_RUN', '') == '1'

CTX = ssl.create_default_context()
if os.environ.get('SYNC_INSECURE', '1') == '1':  # Sync-Server lokal über 127.0.0.1 – Zertifikat lautet auf den ts.net-Namen
    CTX.check_hostname = False
    CTX.verify_mode = ssl.CERT_NONE

UNIT = {'m': 60, 'h': 3600, 'd': 86400, 'w': 604800}
PEOPLE = {'P': 'Pascal', 'D': 'Dennis'}


def log(*a):
    print(datetime.now(TZ).strftime('%d.%m. %H:%M:%S'), *a, flush=True)


def now():
    return datetime.now(TZ)


# ---------------------------------------------------------------- HTTP
def http(url, method='GET', data=None, headers=None, timeout=45):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    ctx = CTX if url.startswith('https') else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.status, r.read()


def sync(path, method='GET', body=None, timeout=60):
    h = {'Authorization': 'Bearer ' + TOK}
    data = None
    if body is not None:
        h['Content-Type'] = 'application/json'
        data = json.dumps(body).encode()
    _, b = http(SYNC + path, method, data, h, timeout)
    return json.loads(b or b'null')


def pk(path):
    return sync('/pk/' + path, timeout=90)


def pk_all(path, pages=6):
    out = []
    for p in range(1, pages + 1):
        sep = '&' if '?' in path else '?'
        r = pk(f'{path}{sep}page={p}&page_size=100&order_by=document_date&order_direction=desc') or {}
        out += r.get('entries') or []
        if not r.get('has_more'):
            break
    return out


# ---------------------------------------------------------------- Zustand
def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(st):
    tmp = STATE_FILE + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, STATE_FILE)


# ---------------------------------------------------------------- Zeit-Hilfen
def hm(s, default=(9, 0)):
    try:
        a, b = str(s).split(':')[:2]
        return int(a), int(b)
    except Exception:
        return default


def at_day(d, s):
    h, m = hm(s or '09:00')
    return datetime(d.year, d.month, d.day, h, m, tzinfo=TZ)


def pdate(s):
    try:
        return date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def pdt(s):
    try:
        d = datetime.fromisoformat(str(s)[:16])
        return d.replace(tzinfo=TZ) if d.tzinfo is None else d
    except Exception:
        return None


def tmin(v):
    """Uhrzeit eines Termins in Minuten (App speichert teils Minuten, teils 'HH:MM')."""
    if v is None or v == '':
        return None
    if isinstance(v, (int, float)):
        return int(v)
    if ':' in str(v):
        h, m = hm(v)
        return h * 60 + m
    try:
        return int(v)
    except Exception:
        return None


def target(day, t_min, w):
    n = int(w.get('n') or 0)
    u = w.get('u') or 'd'
    sign = 1 if w.get('dir') == 'after' else -1
    if u in ('d', 'w'):
        return at_day(day + timedelta(days=sign * n * (7 if u == 'w' else 1)), w.get('at') or '09:00')
    base = at_day(day, w.get('at') or '09:00') if t_min is None else datetime(day.year, day.month, day.day, tzinfo=TZ) + timedelta(minutes=t_min)
    return base + timedelta(seconds=sign * n * UNIT.get(u, 3600))


def wtxt(w):
    n, u = int(w.get('n') or 0), w.get('u') or 'd'
    a = 'danach' if w.get('dir') == 'after' else 'vorher'
    if u in ('d', 'w'):
        if u == 'w':
            return f'{n} Woche{"" if n == 1 else "n"} {a}'
        return 'heute' if n == 0 else ('morgen' if n == 1 and a == 'vorher' else f'in {n} Tagen' if a == 'vorher' else f'seit {n} Tag{"" if n == 1 else "en"}')
    return f'in {n} {"Std." if u == "h" else "Min."}' if a == 'vorher' else f'seit {n} {"Std." if u == "h" else "Min."}'


REF = {'d': None}
WD = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']


def when_txt(d):
    n = (d - (REF['d'] or now().date())).days
    ab = f'{WD[d.weekday()]} {d.strftime("%d.%m.")}'
    if n == 0:
        return f'heute ({ab})'
    if n == 1:
        return f'morgen ({ab})'
    if n == -1:
        return f'seit gestern ({ab})'
    if n < 0:
        return f'seit {-n} Tagen ({ab})'
    return f'in {n} Tagen ({ab})'


def eur(v):
    try:
        s = f'{float(v):,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
        return (s[:-3] if s.endswith(',00') else s) + ' €'
    except Exception:
        return ''


# ---------------------------------------------------------------- Regeln
class Engine:
    def __init__(self, st):
        self.st = st
        st.setdefault('sent', {})
        st.setdefault('queue', [])
        st.setdefault('log', [])
        self.t = now()

    def __setattr__(self, k, v):
        object.__setattr__(self, k, v)
        if k == 't':
            REF['d'] = v.date()

    # Ruhezeit / Wochentage / Pause
    def quiet(self, p, dt):
        q = p.get('quiet') or {}
        if not q.get('on'):
            return None
        f, t = hm(q.get('from'), (21, 30)), hm(q.get('to'), (7, 30))
        x = (dt.hour, dt.minute)
        inside = (f <= x < t) if f < t else (x >= f or x < t)
        if not inside:
            return None
        end = dt.replace(hour=t[0], minute=t[1], second=0, microsecond=0)
        if end <= dt:
            end += timedelta(days=1)
        return end

    def effective(self, p, rule, dt):
        days = rule.get('days') or []
        for _ in range(8):
            if not days or dt.isoweekday() in days:
                break
            dt = (dt + timedelta(days=1))
        if not rule.get('qi'):
            e = self.quiet(p, dt)
            if e:
                dt = e
        return dt

    def paused(self, p):
        pz = pdt(p.get('pause') or '')
        return bool(pz and self.t < pz)

    def mark(self, key):
        self.st['sent'][key] = int(time.time())

    def was(self, key):
        return key in self.st['sent']

    def due(self, key, eff, window_h=12):
        return (not self.was(key)) and eff <= self.t < eff + timedelta(hours=window_h)

    # Versand
    def send(self, cfg, pid, title, msg, prio=3, tags=None, go=''):
        p = cfg['people'][pid]
        body = {'topic': p['topic'], 'title': title[:250], 'message': (msg or ' ')[:3500], 'priority': int(prio or 3), 'tags': tags or []}
        if go:
            body['click'] = APP + '#go=' + go
        if DRY:
            log('DRY', pid, title, '|', msg)
        else:
            http(NTFY + '/', 'POST', json.dumps(body).encode(), {'Content-Type': 'application/json'}, 20)
        self.st['log'] = ([{'at': int(time.time()), 'p': pid, 't': title}] + self.st['log'])[:40]
        log('→', PEOPLE.get(pid, pid), title)

    def emit(self, cfg, pid, key, eff, title, msg, rule, tags=None, go='', window_h=12):
        if not self.due(key, eff, window_h):
            return
        if not rule.get('qi') and self.quiet(cfg['people'][pid], self.t):
            self.queue(cfg, pid, key, title, msg, rule, tags, go)  # fällt in die Ruhezeit → am Ende der Ruhezeit
            return
        self.send(cfg, pid, title, msg, rule.get('prio', 3), tags, go)
        self.mark(key)

    def queue(self, cfg, pid, key, title, msg, rule, tags=None, go=''):
        """Sofort-Ereignisse: jetzt, oder am Ende der Ruhezeit."""
        if self.was(key):
            return
        eff = self.effective(cfg['people'][pid], rule, self.t)
        self.st['queue'].append({'k': key, 'p': pid, 'eff': eff.isoformat(), 'title': title, 'msg': msg, 'prio': rule.get('prio', 3), 'tags': tags or [], 'go': go})
        self.mark(key)

    def flush(self, cfg):
        keep = []
        for q in self.st['queue']:
            eff = datetime.fromisoformat(q['eff'])
            p = cfg['people'].get(q['p']) or {}
            if not p.get('on') or not p.get('topic'):
                continue
            if eff <= self.t:
                if self.t - eff < timedelta(hours=18) and not self.paused(p):
                    try:
                        self.send(cfg, q['p'], q['title'], q['msg'], q['prio'], q['tags'], q['go'])
                    except Exception as e:
                        log('Senden fehlgeschlagen', e)
                        keep.append(q)
            else:
                keep.append(q)
        self.st['queue'] = keep

    # Wiederholung, solange offen
    def repeat(self, cfg, pid, key, start, rule, title, msg, tags, go):
        rp = rule.get('rep') or {}
        if not rp.get('on'):
            return
        step = max(1, int(rp.get('every') or 1)) * UNIT.get(rp.get('u') or 'd', 86400)
        if rp.get('u') in ('d', 'w', None):
            start = start.replace(hour=hm(rp.get('at'))[0], minute=hm(rp.get('at'))[1], second=0, microsecond=0)
        if start > self.t:
            return
        k = int((self.t - start).total_seconds() // step)
        mx = int(rp.get('max') or 0)
        if mx and k >= mx:
            return
        occ = start + timedelta(seconds=k * step)
        eff = self.effective(cfg['people'][pid], rule, occ)
        self.emit(cfg, pid, f'{key}|r{k}', eff, title, msg, rule, tags, go, window_h=min(12, max(1, step / 3600)))

    # ------------------------------------------------------------ Auswertung
    def people(self, cfg):
        for pid, p in (cfg.get('people') or {}).items():
            if p.get('on') and p.get('topic') and not self.paused(p):
                yield pid, p

    def mine(self, p, pid, who):
        if not who:
            return p.get('incN', True)
        if who == 'B':
            return p.get('incB', True)
        return who == pid

    def items(self, cfg, items):
        today = self.t.date()
        for pid, p in self.people(cfg):
            R = p.get('rules') or {}
            for it in items:
                k = it.get('k')
                if not self.mine(p, pid, it.get('who', '')):
                    continue
                go = it.get('go', '')
                if k == 'task':
                    d = pdate(it.get('due'))
                    if not d:
                        continue
                    ctx = f' · {it["ctx"]}' if it.get('ctx') else ''
                    r = R.get('task_due') or {}
                    if r.get('on') and int(it.get('prio') or 0) >= int(r.get('minprio') or 0) and d >= today - timedelta(days=1):
                        for w in r.get('when') or []:
                            dt = target(d, None, w)
                            sig = hashlib.md5(json.dumps(w, sort_keys=True).encode()).hexdigest()[:6]
                            self.emit(cfg, pid, f'{pid}|td|{it["id"]}|{d}|{sig}', self.effective(p, r, dt), f'📋 {it["t"]}', f'Fällig {when_txt(d)}{ctx}', r, ['clipboard'], go)
                    r = R.get('task_over') or {}
                    if r.get('on') and d < today and int(it.get('prio') or 0) >= int(r.get('minprio') or 0):
                        self.repeat(cfg, pid, f'{pid}|to|{it["id"]}|{d}', at_day(d + timedelta(days=1), '09:00'), r, f'⏰ Überfällig: {it["t"]}', f'Deadline war {when_txt(d)}{ctx}', ['alarm_clock'], go)
                elif k == 'rem':
                    r = R.get('rem') or {}
                    dt = pdt(it.get('at'))
                    if r.get('on') and dt:
                        self.emit(cfg, pid, f'{pid}|rem|{it["id"]}', self.effective(p, r, dt), f'🔔 {it["t"]}', 'Deine Erinnerung aus der Zweistil-App', r, ['bell'], go)
                elif k in ('job', 'dep', 'gs'):
                    rule_key = {'job': 'job', 'dep': 'dep', 'gs': 'gs'}[k]
                    r = R.get(rule_key) or {}
                    d = pdate(it.get('date'))
                    if not r.get('on') or not d or d < today - timedelta(days=1):
                        continue
                    tm = tmin(it.get('time')) if k == 'job' else None
                    for w in r.get('when') or []:
                        dt = target(d, tm, w)
                        sig = hashlib.md5(json.dumps(w, sort_keys=True).encode()).hexdigest()[:6]
                        if k == 'job':
                            zeit = f' · {tm // 60:02d}:{tm % 60:02d} Uhr' if tm is not None else ''
                            title, msg, tags = f'📅 {it["t"]}', f'{when_txt(d).capitalize()}{zeit}', ['date']
                        elif k == 'dep':
                            title, msg, tags = f'💶 Anzahlung offen: {it["t"]}', f'{eur(it.get("amt"))} · Hochzeit {when_txt(d)}', ['moneybag']
                        else:
                            title, msg, tags = f'🎁 {it["t"]} läuft ab', f'{when_txt(d).capitalize()} · noch {eur(it.get("amt"))} offen', ['gift']
                        self.emit(cfg, pid, f'{pid}|{k}|{it["id"]}|{d}|{tm}|{sig}', self.effective(p, r, dt), title, msg, r, tags, go,
                                  window_h=2 if w.get('u') in ('m', 'h') else 12)
                elif k == 'hint':
                    r = R.get('hint') or {}
                    if not r.get('on') or (r.get('onlyhi') and not it.get('hi')):
                        continue
                    seen = self.st.setdefault('hint_seen', {})
                    first = seen.setdefault(it['id'], int(time.time()))
                    if r.get('now'):
                        self.queue(cfg, pid, f'{pid}|hint|{it["id"]}', '⚠️ ' + it['t'], 'Hinweis aus der Zweistil-App', r, ['warning'], go)
                    self.repeat(cfg, pid, f'{pid}|hint|{it["id"]}', datetime.fromtimestamp(first, TZ) + timedelta(days=1), r, '⚠️ ' + it['t'], 'Immer noch offen', ['warning'], go)

    def money(self, cfg, pkd):
        today = self.t.date()
        for pid, p in self.people(cfg):
            R = p.get('rules') or {}
            r = R.get('pay_in') or {}
            if r.get('on'):
                for i in pkd.get('new_paid', []):
                    self.queue(cfg, pid, f'{pid}|pay|{i["id"]}', f'✅ Zahlung eingegangen: {eur(i["amt"])}', f'{i["who"]} · {i["no"]}', r, ['white_check_mark'], 'buero')
            r = R.get('inv_over') or {}
            if r.get('on'):
                for i in pkd.get('open', []):
                    d = pdate(i.get('due'))
                    if not d or d >= today:
                        continue
                    title, msg = f'🧾 Überfällig: {i["who"]}', f'{i["no"]} · {eur(i["amt"])} · fällig war {when_txt(d)}'
                    for w in r.get('when') or []:
                        sig = hashlib.md5(json.dumps(w, sort_keys=True).encode()).hexdigest()[:6]
                        self.emit(cfg, pid, f'{pid}|io|{i["id"]}|{d}|{sig}', self.effective(p, r, target(d, None, w)), title, msg, r, ['receipt'], 'buero')
                    self.repeat(cfg, pid, f'{pid}|io|{i["id"]}|{d}', at_day(d + timedelta(days=1), '09:00') + timedelta(days=1), r, title, msg, ['receipt'], 'buero')
            r = R.get('exp_due') or {}
            if r.get('on'):
                for v in pkd.get('exp', []):
                    d = pdate(v.get('due'))
                    if not d:
                        continue
                    title, msg = f'💸 Zahlen: {v["who"]}', f'{eur(v["amt"])} · fällig {when_txt(d)}'
                    for w in r.get('when') or []:
                        sig = hashlib.md5(json.dumps(w, sort_keys=True).encode()).hexdigest()[:6]
                        self.emit(cfg, pid, f'{pid}|ex|{v["id"]}|{d}|{sig}', self.effective(p, r, target(d, None, w)), title, msg, r, ['money_with_wings'], 'buero')
                    if d < today:
                        self.repeat(cfg, pid, f'{pid}|ex|{v["id"]}|{d}', at_day(d + timedelta(days=1), '09:00'), r, '💸 Überfällig: ' + v['who'], msg, ['money_with_wings'], 'buero')
            r = R.get('inv_draft') or {}
            if r.get('on'):
                for i in pkd.get('draft', []):
                    d = pdate(i.get('d'))
                    if not d:
                        continue
                    title, msg = f'📝 Entwurf nicht versendet: {i["who"]}', f'{eur(i["amt"])} · angelegt {d.strftime("%d.%m.")}'
                    for w in r.get('when') or []:
                        sig = hashlib.md5(json.dumps(w, sort_keys=True).encode()).hexdigest()[:6]
                        self.emit(cfg, pid, f'{pid}|dr|{i["id"]}|{sig}', self.effective(p, r, target(d, None, w)), title, msg, r, ['memo'], 'buero')
                    self.repeat(cfg, pid, f'{pid}|dr|{i["id"]}', at_day(d, '10:00') + timedelta(days=7), r, title, msg, ['memo'], 'buero')

    def digest(self, cfg, items, pkd):
        today = self.t.date()
        for pid, p in self.people(cfg):
            g = p.get('digest') or {}
            if g.get('on') and (not g.get('days') or today.isoweekday() in g['days']):
                eff = at_day(today, g.get('at') or '07:30')
                key = f'{pid}|dig|{today}'
                if self.due(key, eff, 4):
                    lines = self.summary(p, pid, items, pkd, today, today + timedelta(days=1))
                    self.send(cfg, pid, '☀️ Dein Tag bei Zweistil', '\n'.join(lines) or 'Heute steht nichts an. Genieß den Tag!', 2, ['sunny'], '')
                    self.mark(key)
            w = p.get('weekly') or {}
            if w.get('on') and today.isoweekday() == int(w.get('day') or 1):
                eff = at_day(today, w.get('at') or '08:00')
                key = f'{pid}|wk|{today.isocalendar()[0]}-{today.isocalendar()[1]}'
                if self.due(key, eff, 6):
                    lines = self.summary(p, pid, items, pkd, today, today + timedelta(days=7), week=True)
                    self.send(cfg, pid, '🗓 Deine Woche bei Zweistil', '\n'.join(lines) or 'Diese Woche ist frei.', 2, ['calendar'], '')
                    self.mark(key)

    def summary(self, p, pid, items, pkd, a, b, week=False):
        L = []
        jobs = sorted([i for i in items if i.get('k') == 'job' and pdate(i.get('date')) and a <= pdate(i['date']) <= b], key=lambda i: i['date'])
        for j in jobs[:8]:
            d = pdate(j['date'])
            tm = tmin(j.get('time'))
            L.append(f'📅 {WD[d.weekday()] + d.strftime(" %d.%m.") if week else when_txt(d).capitalize()}{f" {tm // 60:02d}:{tm % 60:02d}" if tm is not None else ""} – {j["t"]}')
        T = [i for i in items if i.get('k') == 'task' and self.mine(p, pid, i.get('who', '')) and pdate(i.get('due')) and pdate(i['due']) <= b]
        over = [i for i in T if pdate(i['due']) < a]
        now_ = [i for i in T if pdate(i['due']) >= a]
        if over:
            L.append(f'⏰ {len(over)} überfällige Aufgabe{"" if len(over) == 1 else "n"}: ' + ', '.join(i['t'] for i in over[:3]) + (' …' if len(over) > 3 else ''))
        if now_:
            L.append(f'📋 {len(now_)} Aufgabe{"" if len(now_) == 1 else "n"} {"diese Woche" if week else "heute/morgen"}: ' + ', '.join(i['t'] for i in now_[:4]) + (' …' if len(now_) > 4 else ''))
        op = pkd.get('open') or []
        ov = [i for i in op if pdate(i.get('due')) and pdate(i['due']) < a]
        if op:
            L.append(f'🧾 Offen: {eur(sum(i["amt"] for i in op))} ({len(op)})' + (f' · davon überfällig {eur(sum(i["amt"] for i in ov))}' if ov else ''))
        ex = [v for v in pkd.get('exp') or [] if pdate(v.get('due')) and pdate(v['due']) <= b]
        if ex:
            L.append(f'💸 Selbst zu zahlen: {eur(sum(v["amt"] for v in ex))} ({len(ex)})')
        H = [i for i in items if i.get('k') == 'hint' and i.get('hi')]
        if H:
            L.append(f'⚠️ {len(H)} wichtige Hinweise in der App')
        return L

    def health(self, cfg, ok, why):
        st = self.st
        if ok:
            if st.get('down_since'):
                if st.get('down_sent'):
                    for pid, p in self.people(cfg):
                        r = (p.get('rules') or {}).get('sync_down') or {}
                        if r.get('on') and r.get('rec'):
                            self.queue(cfg, pid, f'{pid}|up|{st["down_since"]}', '✅ NAS-Sync läuft wieder', 'Die Zweistil-App kann wieder synchronisieren.', dict(r, prio=3), ['white_check_mark'], '')
                st['down_since'] = None
                st['down_sent'] = []
            return
        if not st.get('down_since'):
            st['down_since'] = int(time.time())
            st['down_sent'] = []
        mins = (time.time() - st['down_since']) / 60
        for pid, p in self.people(cfg):
            r = (p.get('rules') or {}).get('sync_down') or {}
            if not r.get('on'):
                continue
            for w in r.get('when') or []:
                lim = int(w.get('n') or 0) * UNIT.get(w.get('u') or 'm', 60) / 60
                key = f'{pid}|down|{st["down_since"]}|{lim}'
                if mins >= lim and not self.was(key):
                    self.queue(cfg, pid, key, '🛑 NAS-Sync nicht erreichbar', f'{why} · seit {int(mins)} Min. In der App: Einstellungen → Sync & Geräte → „Verbindung prüfen“.', r, ['rotating_light'], 'set:sync')
                    st.setdefault('down_sent', []).append(key)


# ---------------------------------------------------------------- Datenquellen
def fetch_kv(st, key):
    try:
        m = sync('/manifest', timeout=90) or {}
        recs = m.get('recs') or {}
        r = recs.get(f'kv/{key}')
        if r is None:
            r = next((v for k, v in recs.items() if k.endswith('/' + key)), None)
        if not r or r.get('del'):
            return st.get('kv_' + key)
        if st.get('kvu_' + key) == r.get('u') and st.get('kv_' + key) is not None:
            return st['kv_' + key]
        d = sync(f'/rec/kv/{key}') or {}
        v = d.get('v') if isinstance(d, dict) else None
        if v is None and isinstance(d, dict) and isinstance(d.get('data'), dict):
            v = d['data'].get('v')
        st['kv_' + key] = v
        st['kvu_' + key] = r.get('u')
        return v
    except Exception as e:
        log('kv', key, 'nicht lesbar:', e)
        return st.get('kv_' + key)


def fetch_pk(st):
    """Offene/bezahlte Rechnungen, Entwürfe, zu zahlende Belege."""
    def who(i):
        c = i.get('customer') or {}
        b = i.get('billing') or {}
        return c.get('name') or b.get('company') or b.get('contact_person') or i.get('name') or 'Rechnung'

    def amt(i):
        try:
            o = float(i.get('outstanding_amount') or 0)
            if o > 0:
                return o
        except Exception:
            pass
        try:
            return float(i.get('total_gross') or i.get('amount') or 0)
        except Exception:
            return 0.0

    inv = pk_all('income/invoices', 4)
    vou = pk_all('expense/vouchers', 3)
    paid = {str(i['id']): i for i in inv if i.get('state') == 'paid'}
    known = set(st.get('paid') or [])
    new_paid = []
    if st.get('pk_seeded'):
        for k, i in paid.items():
            if k not in known:
                new_paid.append({'id': k, 'amt': amt(i) if amt(i) else float(i.get('total_gross') or 0), 'who': who(i), 'no': i.get('invoice_no') or ''})
    st['paid'] = sorted(known | set(paid.keys()))[-3000:]
    st['pk_seeded'] = True
    return {
        'new_paid': new_paid,
        'open': [{'id': str(i['id']), 'who': who(i), 'no': i.get('invoice_no') or 'ohne Nr.', 'due': i.get('due_date') or '', 'amt': amt(i)} for i in inv if i.get('state') in ('unpaid', 'overdue')],
        'draft': [{'id': str(i['id']), 'who': who(i), 'd': i.get('document_date') or '', 'amt': amt(i)} for i in inv if i.get('state') == 'draft'],
        'exp': [{'id': str(v['id']), 'who': (v.get('creditor') or {}).get('name') or v.get('name') or 'Beleg', 'due': v.get('due_date') or '', 'amt': amt(v)} for v in vou if v.get('state') == 'unpaid'],
    }


def fetch_portal(st, items):
    if not PKEY:
        return []
    body = json.dumps({'op': 'list'}).encode()
    _, b = http(PURL + '/_functions/portal', 'POST', body, {'Content-Type': 'application/json', 'X-Zweistil-Key': PKEY}, 30)
    lst = (json.loads(b) or {}).get('items') or []
    seen = st.setdefault('portal', {})
    first = not seen
    names = {i['id'][2:]: i['t'].replace('Hochzeit ', '') for i in items if i.get('k') == 'job' and str(i.get('id', '')).startswith('w:')}
    out = []
    for it in lst:
        wid, at = it.get('wid'), int(it.get('coupleAt') or 0)
        if not wid:
            continue
        if not first and at > int(seen.get(wid) or 0):
            out.append({'wid': wid, 'at': at, 'who': names.get(wid, 'Ein Paar')})
        seen[wid] = max(at, int(seen.get(wid) or 0))
    return out


# ---------------------------------------------------------------- Hauptschleife
def main():
    if not TOK:
        log('SYNC_TOKEN fehlt – bitte in der docker-compose.yml eintragen.')
    st = load_state()
    log(f'Zweistil-Benachrichtiger {VER} gestartet · Sync {SYNC} · ntfy {NTFY}' + (' · TESTLAUF (DRY_RUN)' if DRY else ''))
    last = {'cfg': 0, 'pk': 0, 'portal': 0, 'hb': 0, 'prune': 0}
    pkd = st.get('pkd') or {}
    while True:
        eng = Engine(st)
        err = ''
        try:
            ok, why = True, ''
            try:
                sync('/ping', timeout=20)
            except urllib.error.HTTPError as e:
                ok, why = False, ('Datenordner auf der NAS ist gesperrt' if e.code == 503 else f'Sync-Server meldet Fehler {e.code}')
            except Exception as e:
                ok, why = False, f'Sync-Server antwortet nicht ({type(e).__name__})'
            t = time.time()
            if ok and t - last['cfg'] > 240:
                fetch_kv(st, 'ntf_cfg')
                fetch_kv(st, 'ntf_items')
                last['cfg'] = t
            cfg = st.get('kv_ntf_cfg') or {}
            items = (st.get('kv_ntf_items') or {}).get('items') or []
            if not cfg.get('people'):
                if t - last['hb'] > 3600:
                    log('Noch keine Einstellungen aus der App (Einstellungen → Benachrichtigungen).')
                    last['hb'] = t
                time.sleep(LOOP)
                continue
            eng.health(cfg, ok, why)
            if ok and t - last['pk'] > 900:
                try:
                    pkd = fetch_pk(st)
                    st['pkd'] = {k: v for k, v in pkd.items() if k != 'new_paid'}
                except Exception as e:
                    err = f'Papierkram: {e}'
                    log(err)
                last['pk'] = t
            if t - last['portal'] > 600:
                try:
                    for n in fetch_portal(st, items):
                        for pid, p in eng.people(cfg):
                            r = (p.get('rules') or {}).get('portal') or {}
                            if r.get('on'):
                                eng.queue(cfg, pid, f'{pid}|po|{n["wid"]}|{n["at"]}', f'💬 Kundenportal: {n["who"]}', 'Neue Eingaben – in der Hochzeit übernehmen.', r, ['speech_balloon'], 'wed:' + n['wid'])
                except Exception as e:
                    log('Portal:', e)
                last['portal'] = t
            eng.items(cfg, items)
            eng.money(cfg, pkd)
            pkd['new_paid'] = []
            eng.digest(cfg, items, pkd)
            eng.flush(cfg)
            if t - last['prune'] > 86400:
                lim = time.time() - 120 * 86400
                st['sent'] = {k: v for k, v in st['sent'].items() if v > lim}
                last['prune'] = t
            if ok and t - last['hb'] > 600:
                ms = int(time.time() * 1000)
                sent24 = sum(1 for x in st['log'] if x['at'] > time.time() - 86400)
                lastmsg = st['log'][0] if st['log'] else None
                hb = {'at': ms, 'ver': VER, 'sent24': sent24, 'err': err, 'last': (datetime.fromtimestamp(lastmsg['at'], TZ).strftime('%d.%m. %H:%M') + ' – ' + lastmsg['t']) if lastmsg else ''}
                try:
                    sync('/rec/kv/ntf_hb', 'PUT', {'u': ms, 'data': {'k': 'ntf_hb', 'v': hb, 'updated': ms}})
                except Exception as e:
                    log('Lebenszeichen nicht gespeichert:', e)
                last['hb'] = t
        except Exception:
            log('Fehler:', traceback.format_exc())
        save_state(st)
        time.sleep(LOOP)


if __name__ == '__main__':
    main()
