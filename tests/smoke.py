#!/usr/bin/env python3
# Smoke-Test der Zweistil-App: öffnet alle Hauptbildschirme mit Testdaten, klickt alle ungefährlichen Buttons,
# sammelt JS-Fehler und prüft, ob etwas seitlich aus dem Bildschirm ragt und ob Formularfelder ohne App-Design erscheinen.  python3 tests/smoke.py [--full | --formulare]
# --formulare: Schnellprüfung ohne Klicks (hell + dunkel) – vor jeder neuen Funktion laufen lassen. RUN=dark:360 = nur dieser eine Durchlauf.
import asyncio, subprocess, time, sys, json, re
from playwright.async_api import async_playwright
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'));FIX=os.path.join(ROOT,'tests','fixtures')
PORT=os.environ.get('PORT','8811');RUNS=[('light',390),('dark',360),('light',1024)] if '--full' in sys.argv else [('light',390)]
FORMS='--formulare' in sys.argv
if FORMS: RUNS=[('light',390),('dark',360)]
if os.environ.get('RUN'): RUNS=[(os.environ['RUN'].split(':')[0],int(os.environ['RUN'].split(':')[1]))]
SHOTS=os.environ.get('SHOTS')  # Ordner: nur Screenshots je Bildschirm, keine Klicks (z.B. SHOTS=/tmp/s W=1440)
if SHOTS: RUNS=[(os.environ.get('SCHEME','light'),int(os.environ.get('W','1440')))]
srv=subprocess.Popen([sys.executable,'-m','http.server',PORT,'--directory',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1)
EST={'id':77,'estimate_no':'A-00038','name':'Eure Hochzeit am 09.10.2027','state':'sent','total_gross':2109.75,'document_date':'2026-11-26','customer':{'id':9,'name':'Sina Fetting'},'line_items':[{'name':'Hochzeit Medium Solo','price':1549,'quantity':1,'description':'- 8 Stunden'},{'name':'Drohne','price':249,'quantity':1,'optional':True}]}
INV={'id':901,'invoice_no':'R-00120','state':'paid','total_gross':630,'document_date':'2026-11-25','paid_at_date':'2026-11-28','customer':{'id':9,'name':'Sina Fetting'}}
problems=[]
# Felder im Browser-Standardlook (Formular-Rahmen .f vergessen) und Beschriftungen, die neben statt über dem Feld stehen
RAWFORM="""()=>{const out=[],P=['backgroundColor','borderTopWidth','borderTopStyle','borderTopColor','borderTopLeftRadius','paddingTop','paddingLeft'];
  const look=e=>{const c=getComputedStyle(e);return P.map(k=>c[k]).join('|')};
  for(const e of document.querySelectorAll('input,select,textarea')){
    if(e.offsetParent===null||/^(checkbox|radio|range|color|file|hidden|button|submit)$/.test(e.type))continue;
    const n=((e.closest('label')||{}).innerText||e.placeholder||e.getAttribute('aria-label')||e.name||e.className||e.tagName).trim().split('\\n')[0].slice(0,30);
    const old=e.getAttribute('style'),a=look(e);e.style.setProperty('transition','none','important');for(const k of ['background','border','border-radius','padding'])e.style.setProperty(k,'revert','important');
    const b=look(e);if(old===null)e.removeAttribute('style');else e.setAttribute('style',old);
    if(a===b)out.push('ohne Design: '+n);
    const l=e.closest('label');if(l&&getComputedStyle(l).display==='inline'&&l.innerText.trim())out.push('Beschriftung neben Feld: '+n)}
  return out.slice(0,6)}"""
async def run(p,SCHEME,W):
    exe=os.environ.get('CHROME');b=await (p.chromium.launch(executable_path=exe,args=['--no-sandbox']) if exe else p.chromium.launch(args=['--no-sandbox']))
    ctx=await b.new_context(viewport={'width':W,'height':int(os.environ.get('H',0)) or (900 if W>=1200 else 844)},device_scale_factor=1,locale='de-DE',color_scheme=SCHEME,accept_downloads=True)
    await ctx.add_init_script("localStorage.setItem('sb_syncUrl',JSON.stringify('https://nas.test'));localStorage.setItem('sb_syncTok',JSON.stringify('tok123'));localStorage.setItem('sb_portalKey',JSON.stringify('testkey'));navigator.share=undefined;")
    pg=await ctx.new_page();ctx.on('page',lambda pg2:asyncio.ensure_future(pg2.close()) if pg2!=pg else None);errs=[];cur={'s':'load'}
    pg.on('pageerror',lambda e:errs.append((cur['s'],'PAGEERR',str(e)[:300])))
    pg.on('console',lambda m:errs.append((cur['s'],'CONSOLE',m.text[:300])) if m.type=='error' and 'Failed to load resource' not in m.text and 'net::' not in m.text else None)
    pg.on('dialog',lambda d:asyncio.ensure_future(d.dismiss()))
    async def route(r):
      u=r.request.url;m=r.request.method
      if 'leaflet.js' in u: return await r.fulfill(path=''+FIX+'/lstub.js',content_type='application/javascript')
      if u.startswith('https://nas.test'):
        path=u.split('nas.test')[1]
        J=lambda o,st=200: r.fulfill(status=st,body=json.dumps(o),content_type='application/json',headers={'Access-Control-Allow-Origin':'*'})
        if path.startswith('/manifest'): return await J({'recs':{},'blobs':[]})
        if path.startswith('/pk/config'): return await J({'configured':True})
        if path.startswith('/pk/income/estimates/77/pdf') or path.startswith('/pk/income/invoices/901/pdf'): return await r.fulfill(path=FIX+'/sample.pdf',content_type='application/pdf',headers={'Access-Control-Allow-Origin':'*'})
        if path.startswith('/pk/income/estimates/77'): return await J(EST)
        if path.startswith('/pk/income/estimates'): return await J({'entries':[EST]})
        if path.startswith('/pk/income/invoices/901'): return await J(INV)
        if path.startswith('/pk/income/invoices'): return await J({'entries':[INV,{'id':902,'invoice_no':'R-00121','state':'unpaid','total_gross':1450,'document_date':'2026-10-02','due_date':'2026-10-16','customer':{'id':10,'name':'Lea & Tim Beispiel-Mustermann'}},{'id':903,'state':'draft','total_gross':300,'document_date':'2026-12-18','name':'Paarshooting'}]})
        if path.startswith('/pk/income/payment_terms'): return await J({'entries':[{'id':13,'name':'sofort','default_template':True}]})
        if path.startswith('/pk/contact/companies'): return await J({'entries':[{'id':9,'name':'Sina Fetting'}]})
        if re.match(r'^/pk/expense/vouchers/\d+',path): return await J({'id':7,'line_items':[{'category':'Werbekosten','amount':86.5}]})
        if path.startswith('/pk/expense/vouchers'): return await J({'entries':[{'id':5,'state':'paid','name':'Adobe Creative Cloud','document_date':'2026-11-30','total_gross':119.0,'category':'Software/EDV (Büroartikel)'},{'id':6,'state':'unpaid','name':'Fotobuch Druckerei','document_date':'2026-12-01','due_date':'2026-12-15','total_gross':212.4}]})
        if path.startswith('/beleg/list'): return await J({'items':[{'id':'b1','state':'pruefen','f':{'supplier':'Adobe Systems Software Ireland','date':'2026-12-01','total':23.79},'files':[],'cat':''},{'id':'b2','state':'angelegt','pk':7,'f':{'supplier':'Restaurant Lindenhof','date':'2026-11-20','total':86.5},'files':[],'cat':'Werbekosten'},{'id':'b3','state':'pruefen','f':{'supplier':'Foto Koch','date':'2026-11-12','total':1290},'files':[],'cat':'Bürobedarf'}],'rules':[]})
        if path.startswith('/beleg/next'): return await J({'item':None})
        return await J({'entries':[],'ok':True})
      if '/_functions/portal' in u:
        return await r.fulfill(status=200,body=json.dumps({'items':[{'wid':'w1','coupleAt':1796000000000}],'found':True,'entries':{'groups':[{'t':'Brautpaar mit Eltern','who':'beide'}],'contacts':[{'role':'Trauzeugin','name':'Lea','tel':'0151 1'}],'wishes':{'firstLook':True},'wishText':'Bitte viele Detailbilder','consent':{'web':True,'social':False}},'coupleAt':1796000000000,'ok':True}),content_type='application/json',headers={'Access-Control-Allow-Origin':'*'})
      if 'photon.komoot.io' in u: return await r.fulfill(body=json.dumps({'features':[{'geometry':{'coordinates':[7.63,51.22]},'properties':{'name':'Test'}}]}),content_type='application/json',headers={'Access-Control-Allow-Origin':'*'})
      if 'router.project-osrm.org' in u: return await r.fulfill(body=json.dumps({'routes':[{'distance':31500}]}),content_type='application/json',headers={'Access-Control-Allow-Origin':'*'})
      if 'unpkg' in u or 'fonts.' in u or 'open-meteo' in u or 'tile' in u: return await r.fulfill(body='',content_type='text/css')
      await r.continue_()
    await pg.route('**/*',route)
    await pg.goto(f'http://localhost:{PORT}/index.html');await pg.wait_for_timeout(3000)
    E=pg.evaluate
    await E("""(async()=>{const t=Date.now();const db=await new Promise(r=>{const q=indexedDB.open('spotbuch');q.onsuccess=()=>r(q.result)});const put=(st,v)=>new Promise(r=>{const tx=db.transaction(st,'readwrite');tx.objectStore(st).put(v);tx.oncomplete=r});
      const B=(s,ty)=>new Blob([s],{type:ty});
      await put('weddings',{portal:{emails:['sina@example.org'],at:1796000000000,coupleAt:1796000000000,last:{groups:[{t:'Brautpaar mit Eltern',who:'beide'}],contacts:[{role:'Trauzeugin',name:'Lea',tel:'0151 1'}],wishes:{firstLook:true},wishText:'Bitte viele Detailbilder',consent:{web:true,social:false}}},id:'w1',couple:'Sina & Marcel',date:'2027-10-09',status:'vertrag',price:2100,places:[{id:'pl1',type:'location',name:'Schloss Neuenhof',addr:'58513 Lüdenscheid'}],deposit:630,depPaid:true,created:t,email:'sina@test.de',phone:'0171',docs:[{id:'d1',kind:'vertrag',name:'Vertrag.pdf',mime:'application/pdf',at:'2026-11-20',blob:B('%PDF-1.4','application/pdf')}],contract:{names:'Sina & Marcel',date:'2027-10-09',pos:[{t:'Paket',p:1549},{t:'Drohne',p:249,opt:true,on:true}],pct:30,pay:'split',signDate:'2026-11-20',svc:[]},pk:{est:77,estNo:'A-00038',estInfo:{state:'accepted',total:2109.75,no:'A-00038'},inv:[{id:901,kind:'dep',no:'R-00120',state:'paid',total:630,paid:'2026-11-28',date:'2026-11-25'}]},todos:[{t:'Vorgespräch',due:'2026-12-20'}]});
      await put('weddings',{id:'w2',couple:'Lena & Tom',date:'2026-08-15',status:'geliefert',price:1800,deposit:540,depPaid:true,restPaid:true,created:t});
      await put('weddings',{id:'w5',couple:'Jahrestag Paar',date:'2025-12-12',status:'abgeschlossen',price:1700,restPaid:true,reviewAt:'2026-11-01',gallery:{url:'https://x.scrappbook.de/g',sentAt:'2026-01-20'},contacts:[{role:'Braut',name:'Mia',tel:'0170 1234567'}],places:[{id:'pl5',type:'location',name:'Gut Netzwerkhof',addr:'Testweg 1'}],vnd:['v2'],created:t});
      await put('kv',{k:'vnd_v1',id:'v1',type:'location',name:'Gut Netzwerkhof',city:'Lüdenscheid',person:'Frau Test',tel:'02351 1234',light:'Abends Gegenlicht im Innenhof',rain:'Scheune',rules:'Kein Blitz in der Kapelle',rec:3,created:t});
      await put('kv',{k:'cp_t1',id:'t1',date:'2026-11-03',time:'18:30',format:'Reel',saeule:'Duo',thema:'Gleicher Moment, zwei Bilder',status:'Gepostet',frei:true,reach:2400,likes:180,comments:12,shares:30,saves:64,follows:9,dms:2,notiz:'',inhalt:'',caption:'',created:t});
      await put('kv',{k:'cp_t2',id:'t2',date:'2026-11-05',time:'19:00',format:'Carousel',saeule:'Planung',thema:'Zeitplan mit Puffer',status:'Gepostet',frei:true,reach:1300,likes:95,saves:120,shares:14,dms:1,notiz:'',inhalt:'',caption:'',created:t});
      await put('kv',{k:'cp_t3',id:'t3',date:'2026-11-08',time:'10:00',format:'Einzelbild',saeule:'Echte Hochzeiten',thema:'Ein Bild, das bleibt',status:'Gepostet',frei:true,notiz:'',inhalt:'',caption:'',created:t});
      await put('kv',{k:'cpi_i1',t:'Regenplan auf Burg Altena',saeule:'Locations',format:'Reel',quelle:'Story-Frage',created:t});
      const PX=await (await fetch('icon-180.png')).blob();
      await put('kv',{k:'csp_p1',id:'p1',ent:'w',eid:'w2',nm:'Lena & Tom',name:'kuss.jpg',blob:PX,thumb:PX,created:t});
      await put('kv',{k:'csp_p2',id:'p2',ent:'w',eid:'weg',nm:'Altes Paar',name:'alt.jpg',blob:PX,thumb:PX,created:t});
      await put('kv',{k:'csf_f1',id:'f1',name:'Paar ohne Auftrag mit sehr langem Namen',date:'2025-06-01',consent:{social:true,only:true,txt:'Ja, die drei Bilder gern.',docs:[{id:'n1',name:'Freigabe_WhatsApp_Screenshot.png',mime:'image/png',blob:PX,thumb:PX,at:'2026-12-01'}]},created:t});
      await put('kv',{k:'csf_f2',id:'f2',name:'Lea & Tim',date:'',consent:{web:true},created:t});
      await put('kv',{k:'cph_h1',t:'Ihr fragt, wir antworten ehrlich.',created:t});
      await put('kv',{k:'vnd_v2',id:'v2',type:'dj',name:'DJ Testbeat',city:'Hagen',insta:'@testbeat',rec:2,created:t});
      await put('weddings',{id:'w3',couple:'Anfrage Neu',date:'2027-06-02',status:'anfrage',price:1500,created:t});
      await put('weddings',{id:'w4',couple:'Zusage Ohne Vertrag',date:'2027-07-03',status:'zugesagt',price:1900,created:t});
      await put('shoots',{id:'s2',name:'Familie Ko',date:'2026-12-05',price:200,status:'fix',items:[],created:t,consent:{web:true,social:false},bak:{read:t}});
      await put('shoots',{id:'s1',name:'Paarshooting Müller',date:'2026-12-20',time:900,duration:90,price:290,status:'fix',clients:'Anna Müller, 0170 555',costs:[{t:'Fahrt',a:20}],pack:[{t:'Reflektor',done:false,cat:'Licht'}],items:[{kind:'block',title:'Begrüßung & Kennenlernen',min:10}],created:t});
      await put('fairs',{id:'f1',name:'Hochzeitsmesse Lüdenscheid',date:'2027-01-24',status:'angemeldet',fee:390,booth:'Halle 2, Stand 14',place:{name:'Kulturhaus',addr:'Lüdenscheid'},contact:{name:'Messe GmbH',tel:'02351 1234'},todos:[{t:'Flyer',done:false,due:'2026-12-01'}],pack:[{t:'Rollup',done:true},{t:'Visitenkarten',done:false}],costs:[{t:'Flyer',a:120}],leads:[{id:'l1',name:'Mia & Jan',contact:'0170 111',wdate:'2027-08-14',note:'Schloss',wedId:'w2'},{id:'l2',name:'Lea & Tim',contact:'lea@example.com',fu:'2026-12-05'},{id:'l3',name:'Ohne Datum',contact:'0171 222'}],created:t});
      await put('tasks',{id:'t1',t:'Flyer drucken',cat:'marketing',due:'2026-12-10',prio:3,created:t,check:[{t:'Datei',done:true},{t:'Druckerei',done:false}],costs:[{t:'Druck',a:'89',paid:false}],files:[{id:'fx',name:'foto.jpg',mime:'image/jpeg',blob:B('x','image/jpeg')}]});
      await put('vouchers',{id:'gk1',no:'K-001',code:'ABCDEFGH',blanko:true,serie:'2026-12-16',buyer:'',from:'',to:'',msg:'',what:'',value:'',issued:'',exp:'',bill:'offen',red:[],docs:[],created:t});
      await put('vouchers',{id:'g1',no:'G-2026-001',buyer:'Oma Erika',to:'Lisa',what:'Wertgutschein',value:250,issued:'2026-11-02',exp:'2029-12-31',bill:'rg',invNo:'R-90',invAmt:250,red:[],docs:[],created:t});
      await put('kv',{k:'biz',v:{home:{addr:'Teststraße 1, 58511 Lüdenscheid'},absent:[{id:'a1',who:'D',from:'2027-10-09',to:'2027-10-10',note:'Urlaub'}],trips:[]}});
      await put('spots',{id:'sp1',name:'Burg Altena',lat:51.29,lng:7.67,tags:[],created:t});
    })()""")
    await pg.reload();await pg.wait_for_timeout(3500)
    SCREENS=["renderHome()", "renderOrga()", "renderNet()", "renderContent()", "(async()=>{renderContent();await new Promise(r=>setTimeout(r,600));renderCpPost('t1')})()", "(renderContent(),document.querySelector('[data-cp=tab][data-k=ziele]').click())", "(renderContent(),document.querySelector('[data-cp=tab][data-k=ideen]').click())", "(renderContent(),document.querySelector('[data-cp=tab][data-k=schreiben]').click())", "(renderContent(),document.querySelector('[data-cp=tab][data-k=auswertung]').click())", "(renderContent(),document.querySelector('[data-cp=tab][data-k=auswertung]').click(),document.querySelector('[data-cp=am][data-k=alle]').click())", "(renderContent(),document.querySelector('[data-cp=tab][data-k=plan]').click(),document.querySelector('[data-cp=m][data-k=alle]').click())", "renderVnd('v1')", "renderVndEdit('v1')", "renderCare('w5')", "(renderHome(),document.querySelector('[data-hm=belege]').click())", "(async()=>{renderHome();document.querySelector('[data-hm=belege]').click();await new Promise(r=>setTimeout(r,800));await new Promise(r=>setTimeout(r,1500));document.querySelector('[data-bl=tab][data-k=abw]').click()})()", "(async()=>{renderHome();document.querySelector('[data-hm=belege]').click();await new Promise(r=>setTimeout(r,800));document.querySelector('[data-bl=tab][data-k=journal]').click()})()", "(async()=>{renderHome();document.querySelector('[data-hm=belege]').click();await new Promise(r=>setTimeout(r,800));await new Promise(r=>setTimeout(r,1500));renderBelItem('b3')})()", "(renderBuero(),document.querySelector('[data-bzs=steuer]').open=true)", "(async()=>{renderBuero();await new Promise(r=>setTimeout(r,1500));renderBuero();document.querySelector('[data-bzs=op]').open=true})()", "renderWed('w5','pics')", "renderWed('w5','plan')", "renderWeds()", "renderWed('w1','ov')", "renderWed('w3','ov')", "renderWed('w4','ov')", "renderWed('w1','geld')", "renderWed('w1','plan')", "renderWed('w1','pics')", "renderWed('w1','docs')", "renderWed('w3','geld')", "renderWed('w3','plan')", "renderWed('w4','pics')", "renderWed('w2','pics')", "renderWedEdit('w1')", "renderVtr('w1')", "renderShoots()", "renderShoot('s1','ov')", "renderShoot('s1','ablauf')", "renderShoot('s1','ort')", "renderShoot('s1','geld')", "renderShoot('s1','pics')", "renderShoot('s2','ov')", "renderShoot('s2','pics')", "renderFairs()", "renderFair('f1','ov')", "renderFair('f1','leads')", "renderFair('f1','prep')", "renderFair('f1','eval')", "renderTasks()", "renderTaskEdit('t1')", "renderTkImport('- Website bis Freitag')", "renderGs()", "renderGsEdit('g1')", "renderGsEdit('gk1')", "renderGsSerie()", "(location.hash='#gs=K-001.ABCDEFGH')", "renderGsCardLink('gk1')", "gsAssign('gk1')", "renderRev()", "(renderHome(),document.querySelector('[data-hm=rev]').click())", "renderRev('pot')", "document.querySelector('[data-hm=belege]')||renderHome(),renderHome(),document.querySelector('[data-hm=belege]').click()", "document.querySelector('#btnMenu').click()", "renderCard()", "renderPoseLib()", "renderLib()", "renderList()", "renderReview('w2')", "renderHomeEdit()", "(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms));if(!document.querySelector('[data-act=pair]')||document.querySelector('#sheet').hidden){document.getElementById('btnMenu').click();await w(800)}if(!document.querySelector('[data-act=pair]')){document.getElementById('btnMenu').click();await w(800)}document.querySelector('[data-act=pair]').click();document.querySelector('[data-act=pairshow]').click()})()", "(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms));for(let i=0;i<2&&!document.querySelector('[data-stg=nt]');i++){document.getElementById('btnMenu').click();await w(900)}const d=document.querySelector('[data-stg=nt]');d.open=true;d.querySelectorAll('details').forEach(x=>x.open=true)})()", "renderBuero()", "renderBuero(),document.querySelectorAll('.bzs').forEach(d=>d.open=true)", "renderHome(),gxOpen(),document.querySelector('#gxq').value='sina',gxRun('sina')", "gxClose(),renderWed('w3','ov')", "renderHub('geld')", "renderHub('kreativ')", "(()=>{renderHome();const b=document.querySelector('[data-alall]');if(b)b.click()})()", "(()=>{renderHome();const d=document.querySelector('.hall');if(d)d.open=true})()", "renderFrei()", "(renderFrei(),document.querySelector('[data-fr=v][data-v=bilder]').click())", "renderFreiItem('w','w2')", "renderFreiItem('f','f1')", "renderFreiItem('w','w1')", "(async()=>{renderFrLink('f1');await new Promise(r=>setTimeout(r,800))})()", "(async()=>{renderFrLink('f2');await new Promise(r=>setTimeout(r,800));document.querySelector('[data-frl=pk]').click()})()", "(async()=>{renderFreiItem('w','w2');for(let i=0;i<4&&!document.querySelector('.frpo');i++){(document.querySelector('[data-cs=unrev]')||document.querySelector('.csb')).click();await new Promise(r=>setTimeout(r,300))}document.querySelector('.frpo').click();await new Promise(r=>setTimeout(r,600))})()"]
    BAD=re.compile(r'ausschalten|syoff|lösch|entfern|löschen|delete|trennen|abmelden|zurücksetzen|storn|versend|senden|abschließen|unterschreib|signieren|kamera|scan|foto aufnehmen|standort|teilen|share|drucken|export|backup|herunterladen|whatsapp|mail',re.I)
    stats={}
    for sc in [x for i,x in enumerate(SCREENS) if not os.environ.get('ONLY') or str(i) in os.environ['ONLY'].split(',')]:
      cur['s']=sc
      try: await E(sc)
      except Exception as ex: errs.append((sc,'RENDER',str(ex)[:200]));continue
      await pg.wait_for_timeout(500)
      ov=await E("""()=>{const W=innerWidth,out=[];const inScroll=e=>{for(let p=e.parentElement;p;p=p.parentElement){const cs=getComputedStyle(p);if(/(auto|scroll|hidden)/.test(cs.overflowX)&&p.scrollWidth>p.clientWidth+1&&p!==document.body&&p.id!=='sheet')return true}return false};
        for(const e of document.querySelectorAll('#sheet:not([hidden]) *')){const r=e.getBoundingClientRect();if(!r.width||!r.height)continue;if(r.right>W+2&&!inScroll(e)){out.push((e.className||e.tagName)+':'+(e.innerText||'').slice(0,30)+' r='+Math.round(r.right))}}
        return out.slice(0,6)}""")
      if ov: problems.append((sc,'OVERFLOW',' | '.join(ov)))
      rf=await E(RAWFORM)
      if rf: problems.append((f'{SCHEME} {W}px: '+sc,'FORMULAR',' | '.join(rf)))
      if SHOTS:
        os.makedirs(SHOTS,exist_ok=True);await pg.screenshot(path=f'{SHOTS}/{SCREENS.index(sc):02d}.png');continue
      if FORMS: continue
      cands=await E("""()=>{const r=document.querySelector('#sheet:not([hidden])')||document.body;const L=[...r.querySelectorAll('button,[data-act],[data-og],[data-vt],[data-tk],[data-gsa],summary,a[href^="#"]')].filter(e=>e.offsetParent!==null&&!e.disabled);return L.map((e,i)=>({i,t:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,40),a:[...e.attributes].map(a=>a.name+'='+a.value).join(' ').slice(0,120)}))}""")
      stats[sc]=len(cands);n=0
      for c in cands:
        if BAD.search(c['t']+' '+c['a']) or 'close' in c['a'] or 'del' in c['a'].split('=')[-1]: continue
        n+=1
        if n>45: break
        try:
          await E(sc);await pg.wait_for_timeout(150)
          cur['s']=f"{sc} › {c['t'] or c['a'][:50]}"
          ok=await E("({i,bad})=>{const r=document.querySelector('#sheet:not([hidden])')||document.body;const L=[...r.querySelectorAll('button,[data-act],[data-og],[data-vt],[data-tk],[data-gsa],summary,a[href^=\"#\"]')].filter(e=>e.offsetParent!==null&&!e.disabled);const e=L[i];if(!e)return false;const s=((e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,40)+' '+[...e.attributes].map(a=>a.name+'='+a.value).join(' ').slice(0,120));if(new RegExp(bad,'i').test(s))return 'SKIP '+s.slice(0,60);e.click();return true}",{'i':c['i'],'bad':BAD.pattern})
          if isinstance(ok,str): print('übersprungen (Reihenfolge der Knöpfe hat sich geändert):',cur['s'][-60:],'→',ok[5:]) if os.environ.get('LOG') else None  # sonst schaltet der Test z. B. den Sync aus
          await pg.wait_for_timeout(350)
          rf=await E(RAWFORM)
          if rf: problems.append((f"{SCHEME} {W}px: {cur['s']}",'FORMULAR',' | '.join(rf)))
          await E("()=>{const f=document.querySelector('.belfull');if(f)f.remove()}")
        except Exception as ex: errs.append((cur['s'],'CLICK',str(ex)[:200]))
      cur['s']=sc
    print(f'[{SCHEME} {W}px] Bildschirme: {len(SCREENS)}, Klicks: ~{sum(min(v,45) for v in stats.values())}')
    for e in errs: problems.append((f'{SCHEME} {W}px: '+e[0],e[1],e[2]))
    await b.close()
async def main():
  async with async_playwright() as p:
    for sch,w in RUNS: await run(p,sch,w)
try: asyncio.run(main())
finally: srv.kill()
seen=set();out=[]
for e in problems:
  k=(e[1],e[2][:120])
  if k in seen: continue
  seen.add(k);out.append(e)
for e in out: print('PROBLEM',e)
print('OK – keine Fehler gefunden' if not out else f'{len(out)} Problem(e) gefunden');sys.exit(1 if out else 0)
