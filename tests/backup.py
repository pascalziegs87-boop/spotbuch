#!/usr/bin/env python3
# Backup-Test: iPhone-Verhalten nachgestellt (Teilen geht nur direkt nach einem Tipp). Prüft, dass das verschlüsselte Backup
# von Startseite und Einstellungen startet, erst nach dem Speichern als erledigt gilt und sich entschlüsseln lässt.
import asyncio, hashlib, json, os, subprocess, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'));PORT=os.environ.get('PORT','8812');PW='testpasswort12'
SEED="""async()=>{const db=await new Promise(r=>{const q=indexedDB.open('spotbuch');q.onsuccess=()=>r(q.result)});const put=(s,v)=>new Promise(r=>{const t=db.transaction(s,'readwrite');t.objectStore(s).put(v);t.oncomplete=r});
await put('tasks',{id:'t1',t:'X',created:1,files:[{id:'f',name:'a.jpg',mime:'image/jpeg',blob:new Blob([new Uint8Array(300000).fill(7)],{type:'image/jpeg'})}]});await put('weddings',{id:'w1',couple:'A & B',date:'2027-10-09',status:'vertrag',created:1})}"""
INIT="""window.__shared=[];window.__tap=-1e9;window.__abort=false;addEventListener('click',e=>{if(e.isTrusted)__tap=performance.now()},true);navigator.canShare=()=>true;
navigator.share=async d=>{if(performance.now()-__tap>1000)throw new DOMException('x','NotAllowedError');if(__abort)throw new DOMException('x','AbortError');__shared.push(d.files[0])};"""
STATE="()=>({n:__shared.length,done:!!localStorage.sb_encBkOk,dlg:!!document.querySelector('.bkdlg')})"
async def main():
  async with async_playwright() as p:
    exe=os.environ.get('CHROME');b=await p.chromium.launch(args=['--no-sandbox'],**({'executable_path':exe} if exe else {}))
    c=await b.new_context(viewport={'width':390,'height':844},locale='de-DE');await c.add_init_script(INIT)
    lst=os.path.join(ROOT,'tests','fixtures','lstub.js')
    await c.route(lambda u:'localhost' not in u,lambda r:r.fulfill(path=lst,content_type='application/javascript') if 'leaflet.js' in r.request.url else r.abort())
    pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('dialog',lambda d:asyncio.ensure_future(d.accept(PW)))
    await pg.goto(f'http://localhost:{PORT}/index.html');await pg.wait_for_timeout(3000);await pg.evaluate(SEED);await pg.reload();await pg.wait_for_timeout(3000)
    for name,go in (('Startseite',"()=>{renderHome();document.querySelector('[data-og=bkenc]').click()}"),
                    ('Einstellungen',"async()=>{document.querySelector('#btnMenu').click();await new Promise(r=>setTimeout(r,1200));document.querySelector('[data-act=backupenc]').click()}")):
      await pg.evaluate("()=>{localStorage.removeItem('sb_encBkOk');__shared=[]}");await pg.evaluate(go);await pg.wait_for_selector('.bkdlg',timeout=15000)
      s=await pg.evaluate(STATE);assert not s['done'],f'{name}: gilt als gesichert, bevor gespeichert wurde'
      await pg.evaluate("()=>{__abort=true}");await pg.click('[data-bkd=save]');await pg.wait_for_timeout(300)
      s=await pg.evaluate(STATE);assert s=={'n':0,'done':False,'dlg':True},f'{name}: Abbruch falsch behandelt {s}'
      await pg.evaluate("()=>{__abort=false}");await pg.click('[data-bkd=save]');await pg.wait_for_timeout(500)
      s=await pg.evaluate(STATE);assert s=={'n':1,'done':True,'dlg':False},f'{name}: nicht gespeichert {s}'
      raw=bytes(await pg.evaluate("async()=>[...new Uint8Array(await __shared[0].arrayBuffer())]"))
      d=json.loads(AESGCM(hashlib.pbkdf2_hmac('sha256',PW.encode(),raw[5:21],600000)).decrypt(raw[21:33],raw[33:],None))
      assert d['counts']['weddings']==1 and len(d['blobs'])==1 and len(d['blobs'][0]['d'])==400000,f'{name}: Inhalt unvollständig'
      print(name,'– OK')
    assert not errs,errs
    await b.close()
srv=subprocess.Popen([sys.executable,'-m','http.server',PORT,'--directory',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try: asyncio.run(main())
finally: srv.kill()
print('Backup-Test OK')
