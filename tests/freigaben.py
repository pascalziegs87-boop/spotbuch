#!/usr/bin/env python3
# Prüft: Freigabe ohne Auftrag mit Auftrag/Papierkram verbinden, Widerspruch, Rückgängig, Neuladen.  python3 tests/freigaben.py   (SHOTS=/ordner für Bilder)
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'));PORT=os.environ.get('PORT','8831');SHOTS=os.environ.get('SHOTS')
srv=subprocess.Popen([sys.executable,'-m','http.server',PORT,'--directory',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
INV=[{'id':1,'invoice_no':'R-1','state':'paid','total_gross':600,'document_date':'2025-01-10','paid_at_date':'2025-01-12','name':'Anzahlungsrechnung: Hochzeit 14.06.2025','customer':{'id':5,'name':'Mira & Jan Muster'}},
     {'id':2,'invoice_no':'R-2','state':'paid','total_gross':1400,'document_date':'2025-07-10','paid_at_date':'2025-07-12','name':'Schlussrechnung: Hochzeit 14.06.2025','customer':{'id':5,'name':'Mira & Jan Muster'}},
     {'id':3,'invoice_no':'R-3','state':'paid','total_gross':1800,'document_date':'2026-08-20','paid_at_date':'2026-08-22','name':'Rechnung','customer':{'id':6,'name':'Lena Beispiel'}},
     {'id':4,'invoice_no':'R-4','state':'canceled','total_gross':99,'document_date':'2026-08-20','name':'Rechnung','customer':{'id':7,'name':'Storno Kunde'}}]
SEED="""(async()=>{const t=Date.now(),db=await new Promise(r=>{const q=indexedDB.open('spotbuch');q.onsuccess=()=>r(q.result)});const put=(st,v)=>new Promise(r=>{const x=db.transaction(st,'readwrite');x.objectStore(st).put(v);x.oncomplete=r});
 const PX=await (await fetch('icon-180.png')).blob();
 await put('weddings',{id:'w2',couple:'Lena & Tom',date:'2026-08-15',status:'abgeschlossen',price:1800,restPaid:true,created:t,consent:{web:true,social:true},pk:{inv:[{id:3,kind:'all',no:'R-3',state:'paid',total:1800,paid:'2026-08-22',date:'2026-08-20',chk:t}]}});
 await put('kv',{k:'csf_f1',id:'f1',name:'Lena & Tom',date:'2026-08-15',consent:{social:false,web:true,only:true,txt:'Bitte nur die drei Bilder.',docs:[{id:'n1',name:'Screenshot.png',mime:'image/png',blob:PX,thumb:PX,at:'2026-12-01'}]},created:t});
 await put('kv',{k:'csf_f2',id:'f2',name:'Mira & Jan',date:'',consent:{social:true},created:t});
 for(const [i,f] of [['a','f1'],['b','f1'],['c','f2']])await put('kv',{k:'csp_'+i,id:i,ent:'f',eid:f,nm:'x',name:i+'.jpg',blob:PX,thumb:PX,created:t})})()"""
bad=[];writes=[]
def ok(n,c,info=''):
    print(('ok     ' if c else 'FEHLER ')+n,'' if c else info)
    if not c: bad.append(n)
async def main():
  async with async_playwright() as p:
    exe=os.environ.get('CHROME');b=await p.chromium.launch(executable_path=exe or None,args=['--no-sandbox'])
    c=await b.new_context(viewport={'width':390,'height':844},device_scale_factor=2 if SHOTS else 1,locale='de-DE',service_workers='block')
    await c.add_init_script("localStorage.setItem('sb_syncUrl',JSON.stringify('https://nas.test'));localStorage.setItem('sb_syncTok',JSON.stringify('tok'))")
    g=await c.new_page();g.on('pageerror',lambda e:bad.append(str(e)) or print('JS-Fehler',e))
    async def route(r):
      u=r.request.url
      if u.startswith('https://nas.test'):
        H={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'*'};q=u.split('nas.test')[1]
        if q.startswith('/pk/') and r.request.method not in('GET','OPTIONS'): writes.append(q)
        o={'configured':True} if q.startswith('/pk/config') else next((i for i in INV if q.startswith(f"/pk/income/invoices/{i['id']}")),{}) if q.startswith('/pk/income/invoices/') else {'entries':INV} if q.startswith('/pk/income/invoices') else {'recs':{},'blobs':[]} if q.startswith('/manifest') else {'ok':True,'entries':[],'items':[]}
        return await r.fulfill(status=200,body=json.dumps(o),content_type='application/json',headers=H)
      if 'leaflet.js' in u: return await r.fulfill(path=ROOT+'/tests/fixtures/lstub.js',content_type='application/javascript')
      if u.endswith('/index.html'):  # App-Code liegt in einem Block: Zugriff für den Test öffnen
        h=open(ROOT+'/index.html',encoding='utf-8').read();i=h.rindex('}\n</script>')
        return await r.fulfill(body=h[:i]+'window.__t=s=>eval(s);\n'+h[i:],content_type='text/html; charset=utf-8')
      if u.startswith(f'http://localhost:{PORT}'): return await r.continue_()
      await r.fulfill(body='',content_type='text/css')
    await g.route('**/*',route);url=f'http://localhost:{PORT}/index.html'
    await g.goto(url);await g.wait_for_timeout(2000);await g.evaluate(SEED);await g.reload();await g.wait_for_timeout(2500)
    E=lambda s,*a:g.evaluate(s,*a) if a else g.evaluate('s=>__t(s)',s);W=g.wait_for_timeout;click=lambda s:E("s=>document.querySelector(s).click()",s)
    async def shot(n):
      if SHOTS: await W(300);await g.screenshot(path=f'{SHOTS}/{n}.png')
    al=await E("orgAlerts().length");tk=await E("S.tasks.length")
    await E("renderFrei()");await shot('1_uebersicht');await click('.frsolo');ok('Filter zeigt nur Freigaben ohne Auftrag',await E("document.querySelectorAll('#frL .frr').length")==2)
    await E("renderFreiItem('f','f1')");await shot('2_vorschlag');ok('Vorschlag Lena & Tom',await E("(document.querySelector('[data-fr=take]')||{dataset:{}}).dataset.id")=='w2')
    old=await E("JSON.stringify(wed('w2').consent)")
    await click('[data-fr=take]');await W(500);await shot('3_verbunden')
    s=await E("({c:wed('w2').consent,p:frPics('w','w2').length,f:S.csf.length,v:S.view,k:S.frK})")
    ok('Bilder und Nachweis umgezogen',s['p']==2 and len(s['c']['docs'])==1 and s['f']==1 and s['v']=='freiItem' and s['k']=='w',s)
    ok('Widerspruch: engere Angabe gilt',s['c']['social'] is False and s['c']['web'] is True and s['c']['only'] is True,s)
    ok('Rechnung sichtbar',await E("document.querySelector('.pkinv').innerText.includes('R-3')"))
    await E("[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Rückgängig').click()");await W(500)
    ok('Rückgängig stellt alles her',await E("JSON.stringify(wed('w2').consent)")==old and await E("frPics('f','f1').length")==2 and await E("S.csf.length")==2)
    await E("frTake('f1','w','w2')");await W(400)
    await E("renderFrLink('f2')");await W(700);await shot('4_zuordnen')
    ok('Papierkram: nur freie Rechnungen',await E("[...document.querySelectorAll('[data-frl=pk]')].map(b=>b.dataset.id).join()")=='c5')
    await click('[data-frl=pk]');await W(200);await shot('5_anlegen')
    ok('Termin und Art erkannt',await E("[frNd.value,document.querySelector('[data-frnk] [aria-pressed=true]').dataset.v,document.querySelector('[data-frnk2=\"0\"]').value,document.querySelector('[data-frnk2=\"1\"]').value].join()")in('2025-06-14,w,dep,fin','2025-06-14,w,fin,dep'))
    await click('[data-frl=create]');await W(700);await shot('6_neu')
    n=await E("(()=>{const x=S.weds.find(w=>w.couple==='Mira & Jan');return x&&{id:x.id,st:x.status,price:x.price,dep:x.deposit,dp:x.depPaid,rp:x.restPaid,inv:x.pk.inv.length,cust:x.pk.cust,pics:frPics('w',x.id).length,csf:S.csf.length}})()")
    ok('Alte Hochzeit angelegt',n and [n[k] for k in('st','price','dep','dp','rp','inv','cust','pics','csf')]==['abgeschlossen',2000,600,True,True,2,5,1,0],n)
    ok('Umsatz genau einmal gezählt',await E("revItems().R.filter(r=>r.id==='%s').reduce((a,r)=>a+r.T,0)"%n['id'])==2000)
    await E("renderWeds()");await shot('7_liste');ok('Vorschau in der Hochzeitsliste',await E("document.querySelectorAll('.orow .frst').length")==2)
    await E("renderWed('w2','ov')");await shot('8_auftrag');ok('Vorschau in der Übersicht des Auftrags',await E("!!document.querySelector('[data-wtab=pics] .frst')"))
    await E("renderWed('w2','pics')");await E("document.querySelector('.frjp').scrollIntoView({block:'center'})");await shot('9_bilder');ok('Bilder im Auftrag',await E("document.querySelectorAll('.frjp .frp').length")==2)
    await click('.frjp [data-fr=open]');await click('[data-fr=back]');ok('Zurück zum Auftrag',await E("S.view+S.wedTab")=='wedpics')
    await E("(async()=>{await saveShoot({id:'s9',name:'Shooting Test',type:'paar',date:'2026-05-01',status:'geliefert',items:[],spots:[],clients:'',notes:'',created:1});await saveFrei({k:'csf_f8',id:'f8',name:'Shooting Test',date:'2026-05-01',consent:{web:true},created:1});const p={...S.csp[0],k:'csp_z',id:'z',ent:'f',eid:'f8'};await DB.put('kv',p);S.csp.push(p);await frTake('f8','s','s9');renderShoots()})()");await W(400)
    ok('Vorschau in der Shooting-Liste',await E("document.querySelectorAll('[data-sh=open] .frst').length")==1)
    for t in('ov','geld','pics'): await E(f"renderWed('{n['id']}','{t}')");await W(200)
    ok('Keine neuen Hinweise oder Aufgaben',await E("orgAlerts().length")==al and await E("S.tasks.length")==tk,[al,await E("orgAlerts().map(a=>a.txt)")])
    ok('Nichts in Papierkram geschrieben',not writes,writes)
    await g.reload();await W(2500)
    ok('Nach Neuladen gespeichert',await E("S.csf.length===0&&frPics('w','w2').length===2&&frPics('w','%s').length===1&&wed('w2').consent.docs[0].blob.size>0"%n['id']))
    await E("renderPkInvLink('w','w2',true)");await W(500);await click('[data-pki=back]');ok('Zurück zur Freigabe',await E("S.view")=='freiItem')
    await E("renderPkInvLink('w','w2')");await W(500);await click('[data-pki=back]');ok('Zurück zur Hochzeit',await E("S.view")=='wed')
    await E("(async()=>{await saveFrei({k:'csf_f9',id:'f9',name:'Test Neu',date:'2025-05-01',consent:{web:true},created:1});renderFrNew('f9');await frCreate()})()");await W(400)
    await E("[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Rückgängig').click()");await W(400)
    ok('Rückgängig löscht neu angelegten Auftrag',await E("!S.weds.some(w=>w.couple==='Test Neu')&&!!frFree('f9')"))
    # Posing-Karte aus einem freigegebenen Bild
    pc="S.poses.size";n0=await E(pc);await E("renderFreiItem('w','w2')");await shot('10_knopf')
    ok('Knopf unter jedem Bild',await E("document.querySelectorAll('.frpo').length")==2)
    await click('.frpo');await W(500);await shot('11_formular');ok('Formular mit Foto und Art',await E("S.view+document.querySelectorAll('.pprev img').length+[...document.querySelectorAll('[data-multi=types] [aria-pressed=true]')].map(b=>b.dataset.v).sort()")=='poseEdit1hochzeit,paar')
    await click('[data-sh=poseback]');ok('Abbrechen legt nichts an',await E("S.view")=='freiItem' and await E(pc)==n0)
    await click('.frpo');await W(500);await E("(()=>{const f=document.querySelector('#pf');f.querySelector('[name=title]').value='Handkuss';f.requestSubmit()})()");await W(500);await shot('12_haken')
    ok('Karte angelegt, zurück beim Bild',await E("S.view")=='freiItem' and await E(pc)==n0+1 and await E("document.querySelectorAll('.frpo.on').length")==1)
    await click('.frpo.on');ok('Haken öffnet die Karte',await E("document.querySelector('#pf [name=title]').value")=='Handkuss')
    await E("renderPoseLib()");await W(300);await shot('13_bibliothek');ok('Karte in der Bibliothek',await E("body.innerText.includes('Handkuss')"))
    await E("renderFrei();S.frV='bilder';renderFrei()");await shot('14_galerie');ok('Knopf in der Galerie',await E("document.querySelectorAll('.frpo').length")==await E("document.querySelectorAll('#frL .frp').length"))
    await E("[...document.querySelectorAll('.frpo:not(.on)')][0].click()");await W(500);await click('[data-sh=cropopen]');await W(500);await click('[data-sh=cropok]');await W(700);await E("document.querySelector('#pf').requestSubmit()");await W(400)
    ok('Zuschneiden vor dem Speichern',await E(pc)==n0+2 and await E("S.view")=='frei' and await E("[...S.poses.values()].filter(p=>p.src&&p.crop).length")==1)
    await E("S.frV='';renderWed('w2','pics')");await click('.frpo.on');await click('[data-sh=poseback]');ok('Zurück zum Auftrag nach der Karte',await E("S.view+S.wedTab")=='wedpics')
    await E("(async()=>{const w=wed('w2');w.consent.rev='2026-12-24';await saveWed(w);renderFreiItem('w','w2')})()");await W(300)
    ok('Gesperrt: kein neuer Knopf, Karte bleibt erreichbar',await E("document.querySelectorAll('.frpo').length")==await E("document.querySelectorAll('.frpo.on').length") and await E("document.querySelectorAll('.frpo.on').length")>=1)
    await click('.frpo.on');await W(200);await shot('15_gesperrt');ok('Hinweis auf der Karte',await E("!!document.querySelector('#pf .frwarn')"))
    await g.reload();await W(2500);ok('Karten nach Neuladen da',await E("[...S.poses.values()].filter(p=>p.src&&p.blob.size>0).length")==2)
    await b.close()
try: asyncio.run(main())
finally: srv.kill()
print('OK – Freigaben und Aufträge' if not bad else f'{len(bad)} Fehler');sys.exit(1 if bad else 0)
