#!/usr/bin/env python3
# Prüft „Automatisch ausfüllen“ mit nachgestelltem NAS, n8n und Bildmodell.  python3 tests/posen_ki.py   (SHOTS=/ordner für Bilder)
import asyncio, json, os, re, subprocess, sys, time
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'));PORT=os.environ.get('PORT','8851');SHOTS=os.environ.get('SHOTS')
srv=subprocess.Popen([sys.executable,'-m','http.server',PORT,'--directory',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
FLOW={n['name']:n for n in json.load(open(ROOT+'/tools/posen-ki/n8n-posen.json',encoding='utf-8'))['nodes']}
def expr(node,inp,job):  # wertet die Ausdrücke des echten n8n-Ablaufs aus
    e=FLOW[node]['parameters']['jsonBody'][3:-2];assert '}}' not in e,'n8n beendet den Ausdruck beim ersten }}'
    js=f"const $json={json.dumps(inp)},J={json.dumps(job)},$=()=>({{first:()=>({{json:J}})}});console.log({e})"
    return json.loads(subprocess.run(['node','-'],input=js,capture_output=True,text=True,check=True).stdout)
box={'d':None};log=[];mode={'a':{'gesehen':'x','personen':2,'ausschnitt':'nah','pose':'handkuss','zweite':'p_walk'},'fail':False,'dead':False};bad=[]
def ok(n,c,info=''):
    print(('ok     ' if c else 'FEHLER ')+n,'' if c else info)
    if not c: bad.append(n)
def n8n():
    j=box['d']
    if mode['dead'] or not j or j.get('state')!='neu': return
    box['d']=expr('In Arbeit melden',j,j)['data'];ol=expr('Ollama fragen',box['d'],j);log.append(ol)
    ans={'error':'x'} if mode['fail'] else {'message':{'content':json.dumps(mode['a'])}}
    r=expr('Ergebnis ablegen',ans,j);assert r['u']==r['data']['u']>j['u'];box['d']=r['data']
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path=os.environ.get('CHROME') or None,args=['--no-sandbox'])
    c=await b.new_context(viewport={'width':390,'height':844},device_scale_factor=2 if SHOTS else 1,locale='de-DE',service_workers='block')
    await c.add_init_script("localStorage.setItem('sb_syncUrl',JSON.stringify('https://nas.test'));localStorage.setItem('sb_syncTok',JSON.stringify('tok'))")
    g=await c.new_page();g.on('pageerror',lambda e:bad.append(str(e)) or print('JS-Fehler',e));g.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    async def route(r):
      u=r.request.url;H={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'*'}
      if u.startswith('https://nas.test'):
        q=u.split('nas.test')[1];o={'recs':{},'blobs':[]} if q=='/manifest' else {'ok':True,'entries':[],'items':[]}
        if q=='/rec/ki/pai_q' and r.request.method=='PUT': box['d']=json.loads(r.request.post_data)['data']
        elif q=='/rec/ki/pai_q' and r.request.method=='GET':
          n8n();o=box['d']
          if o is None: return await r.fulfill(status=404,body='{}',content_type='application/json',headers=H)
        return await r.fulfill(status=200,body=json.dumps(o),content_type='application/json',headers=H)
      if 'leaflet.js' in u: return await r.fulfill(path=ROOT+'/tests/fixtures/lstub.js',content_type='application/javascript')
      if u.endswith('/index.html'):
        h=open(ROOT+'/index.html',encoding='utf-8').read().replace('PKW=[2500,150000]','PKW=[150,1500]');i=h.rindex('}\n</script>')
        return await r.fulfill(body=h[:i]+'window.__t=s=>eval(s);\n'+h[i:],content_type='text/html; charset=utf-8')
      if u.startswith(f'http://localhost:{PORT}'): return await r.continue_()
      await r.fulfill(body='',content_type='text/css')
    await g.route('**/*',route);await g.goto(f'http://localhost:{PORT}/index.html');await g.wait_for_timeout(2500)
    E=lambda s:g.evaluate('s=>__t(s)',s);W=g.wait_for_timeout
    val=lambda n:E(f"document.querySelector('#pf [name={n}]').value")
    async def run(ms=900): await E("document.querySelector('[data-sh=pki]').click()");await W(ms)
    ids=await E("PKALL().map(p=>p.id)");ok('Katalog: eindeutige Kennungen, alle Merkmale da',len(ids)==len(set(ids)) and await E("PB.every(p=>PKH[p.id])&&PKX.every(p=>p.types.every(t=>PTYPES.some(y=>y[0]===t))&&p.title&&p.guide&&p.tips)"))
    ok('Auftragsdatei passt zur App',await E("JSON.stringify(pkiJob())")==json.dumps(json.load(open(ROOT+'/tools/posen-ki/auftrag.json',encoding='utf-8')),ensure_ascii=False,separators=(',',':')))
    await E("(async()=>{const bl=await (await fetch('icon-512.png')).blob();await saveFrei({k:'csf_x',id:'x',name:'Test',date:'2026-05-01',consent:{web:true},created:1});const p={k:'csp_1',id:'1',ent:'f',eid:'x',nm:'x',name:'a.jpg',blob:bl,thumb:bl,created:1};await DB.put('kv',p);S.csp.push(p);await frToPose('1')})()");await W(600)
    await run();ok('Felder ausgefüllt',await val('title')=='Handkuss' and 'Kuss darauf' in await val('guide') and 'eng geschnitten' in await val('tips'),box['d'])
    if SHOTS: await g.screenshot(path=SHOTS+'/ki1.png')
    ok('Ollama bekommt Bild, Auftrag und Schema',log and len(log[0]['messages'][0]['images'][0])>1000 and 'Kennungen' in log[0]['messages'][0]['content'] and 'handkuss' in log[0]['format']['properties']['pose']['enum'])
    ok('Bild ist danach aus dem Briefkasten weg','img' not in box['d'] and box['d']['state']=='fertig')
    await E("document.querySelectorAll('[data-sh=pkipick]')[1].click()");ok('Zweiter Vorschlag wählbar',await val('title')=='Hand in Hand spazieren')
    await E("document.querySelectorAll('[data-sh=pkipick]')[0].click()");await E("document.querySelector('#pf').requestSubmit()");await W(400)
    await E("(async()=>{const p={...S.csp[0],k:'csp_2',id:'2'};S.csp.push(p);await frToPose('2')})()");await W(500);await run()
    ok('Hinweis: Pose gibt es schon',await E("document.querySelector('#pkiO').innerText.includes('habt ihr schon')"))
    if SHOTS: await g.screenshot(path=SHOTS+'/ki2.png')
    mode['a']={**mode['a'],'pose':'keine','zweite':'keine'};t=await val('title');await run();ok('Nichts erkannt: Felder bleiben',await val('title')==t and await E("document.querySelector('#pkiO').innerText.includes('Keine Pose')"))
    T=lambda:E("document.querySelector('#toast').innerText")
    mode['fail']=True;await run();ok('Fehler vom Modell wird gemeldet','nicht geantwortet' in await T());mode['fail']=False
    mode['dead']=True;await run(2600);ok('Mac mini aus: Meldung, Bild zurückgezogen','antwortet nicht' in await T() and box['d']['state']=='abbruch' and 'img' not in box['d'],box['d'] and box['d'].get('state'))
    ok('Button wieder bereit',await E("!document.querySelector('[data-sh=pki]').disabled"))
    box['d']={**box['d'],'state':'neu','at':time.time()*1000};await run(400);ok('Belegt: zweiter Auftrag wartet','schon ein Bild' in await T())
    await E("SY.busy=false;ls.set('syncUrl','');renderPoseEdit(null,'frei',S.poseNew)");ok('Ohne NAS kein Button',await E("!document.querySelector('[data-sh=pki]')"))
    await b.close()
try: asyncio.run(main())
finally: srv.kill()
print('OK – Posen-Erkennung' if not bad else f'{len(bad)} Fehler');sys.exit(1 if bad else 0)
