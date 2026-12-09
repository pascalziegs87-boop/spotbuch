#!/usr/bin/env python3
"""Zweistil Kalender-Abgleich (läuft auf dem Mac mini).

Liest
  - die Google-Kalender „Zweistil“ und „Radotage“ über ihre geheime iCal-Adresse (mit Titeln),
  - den privaten iCloud-Kalender per CalDAV (nur belegte Zeiten, Titel/Ort/Notizen werden sofort verworfen)
und schreibt das Ergebnis als Datensatz kv/cal auf den NAS-Sync der Zweistil-App.

Geheimnisse (Sync-Token, Kalender-Adressen, App-spezifisches Passwort) liegen nur im
macOS-Schlüsselbund dieses Macs (Dienst „zweistil-kalender“). Keine Zusatzpakete nötig.

  python3 kalender_sync.py          Abgleich ausführen
  python3 kalender_sync.py --test   nur lesen und zählen, nichts hochladen
"""
import base64, datetime as dt, hashlib, json, os, re, ssl, subprocess, sys, time, urllib.request
from xml.etree import ElementTree as ET
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo('Europe/Berlin')
except Exception:  # sehr altes Python
    TZ = None

HOME = os.path.expanduser('~/.zweistil-kalender')
CFG = os.path.join(HOME, 'config.json')
STATE = os.path.join(HOME, 'state.json')
LOG = os.path.join(HOME, 'log.txt')
STATUS_DIR = os.path.expanduser('~/Library/Mobile Documents/com~apple~CloudDocs/Zweistil-Kalender')
SERVICE = 'zweistil-kalender'

def log(msg):
    line = time.strftime('%Y-%m-%d %H:%M:%S ') + msg
    print(line)
    try:
        with open(LOG, 'a', encoding='utf-8') as f: f.write(line + '\n')
        if os.path.getsize(LOG) > 400_000:
            os.replace(LOG, LOG + '.1')
    except Exception: pass

def secret(key):
    r = subprocess.run(['security', 'find-generic-password', '-s', SERVICE, '-a', key, '-w'], capture_output=True, text=True)
    if r.returncode != 0: return None
    return r.stdout.strip()

def http(url, method='GET', body=None, headers=None, timeout=60):
    req = urllib.request.Request(url, data=body.encode() if isinstance(body, str) else body, method=method, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
        return r.read().decode('utf-8', 'replace'), r.geturl()

# ---------------- iCalendar lesen ----------------
def unfold(text):
    return re.sub(r'\r?\n[ \t]', '', text).replace('\r\n', '\n').split('\n')

def parse_ics(text):
    """Liefert eine Liste von VEVENT-Dicts: {NAME: (params, value) | [(params, value), ...]}"""
    evs, cur, depth = [], None, 0
    for line in unfold(text):
        if not line: continue
        if line == 'BEGIN:VEVENT': cur, depth = {}, 0; continue
        if cur is None: continue
        if line.startswith('BEGIN:'): depth += 1; continue
        if line.startswith('END:'):
            if line == 'END:VEVENT' and depth == 0: evs.append(cur); cur = None
            else: depth -= 1
            continue
        if depth: continue  # z. B. VALARM
        m = re.match(r'([A-Za-z0-9-]+)((?:;[^:]*)?):(.*)', line)
        if not m: continue
        name, ps, val = m.group(1).upper(), m.group(2), m.group(3)
        params = dict(p.split('=', 1) for p in ps.split(';')[1:] if '=' in p)
        params = {k.upper(): v.strip('"') for k, v in params.items()}
        if name in ('EXDATE', 'RDATE'):
            cur.setdefault(name, []).append((params, val))
        else:
            cur[name] = (params, val)
    return evs

def to_local(params, val):
    """-> (datetime naiv in Europe/Berlin, ganztägig?)"""
    v = val.strip()
    if params.get('VALUE') == 'DATE' or re.fullmatch(r'\d{8}', v):
        return dt.datetime.strptime(v[:8], '%Y%m%d'), True
    d = dt.datetime.strptime(v[:15], '%Y%m%dT%H%M%S')
    if v.endswith('Z'):
        d = d.replace(tzinfo=dt.timezone.utc)
    elif params.get('TZID') and TZ:
        try: d = d.replace(tzinfo=ZoneInfo(params['TZID']))
        except Exception: d = d.replace(tzinfo=TZ)
    if d.tzinfo and TZ: d = d.astimezone(TZ).replace(tzinfo=None)
    elif d.tzinfo: d = d.replace(tzinfo=None)
    return d, False

def parse_dur(s):
    m = re.fullmatch(r'([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', s.strip())
    if not m: return dt.timedelta(0)
    w, d, h, mi, se = (int(x or 0) for x in m.groups()[1:])
    return dt.timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=se)

WD = {'MO': 0, 'TU': 1, 'WE': 2, 'TH': 3, 'FR': 4, 'SA': 5, 'SU': 6}

def nth_weekdays(year, month, byday):
    """BYDAY in Monat (z. B. 2TU, -1FR, MO) -> Liste von Tagen"""
    import calendar
    days = calendar.monthrange(year, month)[1]
    out = []
    for b in byday:
        m = re.fullmatch(r'([+-]?\d+)?([A-Z]{2})', b)
        if not m: continue
        n, wd = m.group(1), WD[m.group(2)]
        cand = [d for d in range(1, days + 1) if dt.date(year, month, d).weekday() == wd]
        if n:
            k = int(n)
            if -len(cand) <= k <= len(cand) and k != 0: out.append(cand[k - 1 if k > 0 else k])
        else: out += cand
    return sorted(set(out))

def expand(start, rule, win_end, max_n=3000):
    """Einfache RRULE-Auswertung (DAILY/WEEKLY/MONTHLY/YEARLY, INTERVAL, COUNT, UNTIL, BYDAY, BYMONTHDAY, BYMONTH)."""
    import calendar
    r = dict(p.split('=', 1) for p in rule.split(';') if '=' in p)
    freq, iv = r.get('FREQ'), int(r.get('INTERVAL', 1))
    count = int(r['COUNT']) if 'COUNT' in r else None
    until = None
    if 'UNTIL' in r:
        u = r['UNTIL']
        until = to_local({}, u)[0] if 'T' in u else dt.datetime.strptime(u[:8], '%Y%m%d') + dt.timedelta(hours=23, minutes=59)
    byday = r['BYDAY'].split(',') if 'BYDAY' in r else None
    bymd = [int(x) for x in r['BYMONTHDAY'].split(',')] if 'BYMONTHDAY' in r else None
    bymon = [int(x) for x in r['BYMONTH'].split(',')] if 'BYMONTH' in r else None
    tm = dt.timedelta(hours=start.hour, minutes=start.minute, seconds=start.second)
    out, n = [], 0
    def emit(d):
        nonlocal n
        if d < start: return True
        if until and d > until: return False
        if d > win_end: return False
        n += 1; out.append(d)
        return not (count and n >= count)
    if freq == 'DAILY':
        d = start
        while len(out) < max_n:
            if (not bymon or d.month in bymon) and (not byday or any(b[-2:] == list(WD)[d.weekday()] for b in byday)):
                if not emit(d): break
            d += dt.timedelta(days=iv)
            if d > win_end or (until and d > until): break
    elif freq == 'WEEKLY':
        days = sorted({WD[b[-2:]] for b in byday}) if byday else [start.weekday()]
        wk = start - dt.timedelta(days=start.weekday())
        wk = dt.datetime(wk.year, wk.month, wk.day)
        go = True
        while go and len(out) < max_n and wk <= win_end:
            for wdn in days:
                d = wk + dt.timedelta(days=wdn) + tm
                if not emit(d): go = False; break
            wk += dt.timedelta(weeks=iv)
            if until and wk > until: break
    elif freq in ('MONTHLY', 'YEARLY'):
        y, mo = start.year, start.month
        go = True
        while go and len(out) < max_n:
            months = [mo] if freq == 'MONTHLY' else (bymon or [start.month])
            for mm in months:
                last = calendar.monthrange(y, mm)[1]
                if bymd: dl = sorted({(x if x > 0 else last + 1 + x) for x in bymd if 1 <= (x if x > 0 else last + 1 + x) <= last})
                elif byday: dl = nth_weekdays(y, mm, byday)
                else: dl = [start.day] if start.day <= last else []
                for day in dl:
                    d = dt.datetime(y, mm, day) + tm
                    if not emit(d): go = False; break
                if not go: break
            if freq == 'MONTHLY':
                mo += iv
                while mo > 12: mo -= 12; y += 1
            else: y += iv
            if dt.datetime(y, mo if freq == 'MONTHLY' else 1, 1) > win_end: break
    else:
        out = [start]
    return out

def events_from_ics(text, win_start, win_end):
    """-> Liste (start, end, ganztägig, titel)"""
    evs = parse_ics(text)
    overrides = {}
    for e in evs:
        if 'RECURRENCE-ID' in e:
            overrides.setdefault(e.get('UID', ({}, ''))[1], set()).add(to_local(*e['RECURRENCE-ID'])[0])
    out = []
    for e in evs:
        if e.get('STATUS', ({}, ''))[1].upper() == 'CANCELLED': continue
        if e.get('TRANSP', ({}, ''))[1].upper() == 'TRANSPARENT': continue  # als „frei“ markiert
        if 'DTSTART' not in e: continue
        s, ad = to_local(*e['DTSTART'])
        if 'DTEND' in e: en = to_local(*e['DTEND'])[0]
        elif 'DURATION' in e: en = s + parse_dur(e['DURATION'][1])
        else: en = s + (dt.timedelta(days=1) if ad else dt.timedelta(0))
        dur = en - s
        title = e.get('SUMMARY', ({}, ''))[1].replace('\\,', ',').replace('\\;', ';').replace('\\n', ' ').strip()
        if 'RRULE' in e and 'RECURRENCE-ID' not in e:
            ex = {to_local(p, v2)[0] for p, v in e.get('EXDATE', []) for v2 in v.split(',')}
            ex |= overrides.get(e.get('UID', ({}, ''))[1], set())
            starts = [d for d in expand(s, e['RRULE'][1], win_end) if d not in ex]
        else:
            starts = [s]
        for st in starts:
            en2 = st + dur
            if en2 <= win_start or st > win_end: continue
            out.append((st, en2, ad, title))
    return out

# ---------------- iCloud per CalDAV ----------------
NS = {'d': 'DAV:', 'c': 'urn:ietf:params:xml:ns:caldav'}

def dav(url, method, body, auth, depth='0'):
    txt, final = http(url, method, body, {'Authorization': auth, 'Depth': depth, 'Content-Type': 'application/xml; charset=utf-8'})
    return ET.fromstring(txt), final

def icloud_events(user, pw, names, win_start, win_end):
    auth = 'Basic ' + base64.b64encode(f'{user}:{pw}'.encode()).decode()
    root = 'https://caldav.icloud.com'
    x, final = dav(root + '/', 'PROPFIND', '<d:propfind xmlns:d="DAV:"><d:prop><d:current-user-principal/></d:prop></d:propfind>', auth)
    princ = x.find('.//d:current-user-principal/d:href', NS).text
    base = re.match(r'https://[^/]+', final).group(0)
    x, _ = dav(base + princ, 'PROPFIND', '<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><c:calendar-home-set/></d:prop></d:propfind>', auth)
    home = x.find('.//c:calendar-home-set/d:href', NS).text
    if home.startswith('/'): home = base + home
    hb = re.match(r'https://[^/]+', home).group(0)
    x, _ = dav(home, 'PROPFIND', '<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><d:displayname/><d:resourcetype/><c:supported-calendar-component-set/></d:prop></d:propfind>', auth, '1')
    cals = []
    for resp in x.findall('d:response', NS):
        if resp.find('.//d:resourcetype/c:calendar', NS) is None: continue
        comps = [c.get('name') for c in resp.findall('.//c:supported-calendar-component-set/c:comp', NS)]
        if comps and 'VEVENT' not in comps: continue
        nm = (resp.findtext('.//d:displayname', '', NS) or '').strip()
        if names and nm not in names: continue
        cals.append((nm, resp.findtext('d:href', '', NS)))
    fmt = lambda d: d.strftime('%Y%m%dT000000Z')
    q = ('<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><c:calendar-data/></d:prop>'
         f'<c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT"><c:time-range start="{fmt(win_start)}" end="{fmt(win_end)}"/></c:comp-filter></c:comp-filter></c:filter></c:calendar-query>')
    out, used = [], []
    for nm, href in cals:
        x, _ = dav(hb + href if href.startswith('/') else href, 'REPORT', q, auth, '1')
        n0 = len(out)
        for cd in x.findall('.//c:calendar-data', NS):
            for st, en, ad, _title in events_from_ics(cd.text or '', win_start, win_end):
                out.append((st, en, ad, ''))  # Titel wird bewusst verworfen
        used.append(f'{nm} ({len(out) - n0})')
    return out, used

# ---------------- Hauptprogramm ----------------
def main():
    test = '--test' in sys.argv
    cfg = json.load(open(CFG, encoding='utf-8'))
    now = dt.datetime.now()
    win_start = dt.datetime(now.year, now.month, now.day) - dt.timedelta(days=cfg.get('days_back', 7))
    win_end = win_start + dt.timedelta(days=cfg.get('days_ahead', 730))
    ev, src = [], {}
    for s in cfg['sources']:
        sid = s['id']
        try:
            if s['type'] == 'ics':
                url = secret(s['key'])
                if not url: src[sid] = {'label': s['label'], 'ok': False, 'n': 0, 'err': 'nicht eingerichtet'}; continue
                url = re.sub(r'^webcal://', 'https://', url)
                items = events_from_ics(http(url)[0], win_start, win_end)
            else:
                user, pw = secret('icloud-user'), secret('icloud-pw')
                if not user or not pw: src[sid] = {'label': s['label'], 'ok': False, 'n': 0, 'err': 'nicht eingerichtet'}; continue
                items, used = icloud_events(user, pw, s.get('calendars') or [], win_start, win_end)
                log(f'{s["label"]}: Kalender {", ".join(used) or "keine gefunden"}')
            for st, en, ad, title in items:
                e = {'s': st.strftime('%Y-%m-%d') if ad else st.strftime('%Y-%m-%dT%H:%M'),
                     'e': en.strftime('%Y-%m-%d') if ad else en.strftime('%Y-%m-%dT%H:%M'),
                     'ad': ad, 'who': s.get('who', 'P'), 'src': sid}
                if s.get('titles') and title: e['t'] = title[:80]
                ev.append(e)
            src[sid] = {'label': s['label'], 'ok': True, 'n': len(items)}
            log(f'{s["label"]}: {len(items)} Einträge')
        except Exception as ex:
            src[sid] = {'label': s['label'], 'ok': False, 'n': 0, 'err': type(ex).__name__}
            log(f'{s["label"]}: FEHLER {type(ex).__name__}: {str(ex)[:200]}')
    ev.sort(key=lambda e: (e['s'], e['src']))
    payload = {'ev': ev, 'src': src}
    h = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    st = {}
    try: st = json.load(open(STATE))
    except Exception: pass
    gen = int(time.time() * 1000)
    status = [time.strftime('Letzter Lauf: %d.%m.%Y %H:%M')] + [f'{v["label"]}: {"OK" if v["ok"] else "FEHLER " + v.get("err", "")} – {v["n"]} Einträge' for v in src.values()]
    if test:
        log('Test: ' + ' | '.join(status[1:])); print('\n'.join(status)); return
    if h == st.get('hash') and time.time() - st.get('put', 0) < 12 * 3600:
        log('Keine Änderung – nichts hochgeladen')
    else:
        payload['gen'] = gen
        tok, url = secret('sync-token'), cfg['sync_url'].rstrip('/')
        body = json.dumps({'u': gen, 'data': {'k': 'cal', 'v': payload, 'updated': gen}})
        http(url + '/rec/kv/cal', 'PUT', body, {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
        json.dump({'hash': h, 'put': time.time()}, open(STATE, 'w'))
        log(f'Hochgeladen: {len(ev)} Einträge')
        status.append('Hochgeladen.')
    try:
        os.makedirs(STATUS_DIR, exist_ok=True)
        open(os.path.join(STATUS_DIR, 'status.txt'), 'w', encoding='utf-8').write('\n'.join(status) + '\n')
    except Exception: pass

if __name__ == '__main__':
    try: main()
    except Exception as ex:
        log(f'Abbruch: {type(ex).__name__}: {str(ex)[:300]}'); sys.exit(1)
