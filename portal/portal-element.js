/* Zweistil Paar-Portal – benutzerdefiniertes Element für die Wix-Seite „Mein Portal“.
   Tag-Name im Wix-Editor: zweistil-portal. Daten kommen über das Attribut „portal“ (JSON) vom Seitencode,
   Änderungen gehen als Event „save“ (detail = Eingaben) zurück. Keine Daten werden hier gespeichert. */
(() => {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmtD = d => { try { return new Date(d + (String(d).length === 10 ? 'T12:00' : '')).toLocaleDateString('de-DE', { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' }) } catch (e) { return d } };
  const WISH = [['firstLook', 'First Look vor der Trauung'], ['getReady', 'Getting Ready begleiten'], ['details', 'Viele Detailbilder (Ringe, Deko, Papeterie)'], ['bouquet', 'Brautstraußwurf'], ['party', 'Party & Tanzfläche'], ['kids', 'Kinder der Gäste besonders im Blick']];
  const CONS = [['web', 'Website'], ['social', 'Instagram & Social Media'], ['blog', 'Blog & Wettbewerbe'], ['vendor', 'Dienstleister (Location, Planer …)'], ['print', 'Werbung & Messe']];
  const TABS = [['ov', 'Übersicht'], ['plan', 'Ablauf'], ['groups', 'Gruppenfotos'], ['wish', 'Wünsche'], ['cons', 'Freigaben']];
  const CSS = `@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600&family=Inter:wght@400;500;600&display=swap');
  :host{display:block;font-family:Inter,system-ui,sans-serif;color:#1B1D21;--sand:#C5B1A0;--sandd:#6E5A49;--cream:#F6F1EA;--line:#E3D7CB}
  *{box-sizing:border-box}.w{background:var(--cream);padding:28px clamp(16px,4vw,48px);min-height:600px}
  h1,h2{font-family:'Cormorant Garamond',serif;font-weight:600;margin:0}h1{font-size:clamp(34px,5vw,52px);line-height:1.05}h2{font-size:28px;margin:22px 0 10px}
  .k{font-size:12px;letter-spacing:3px;text-transform:uppercase;color:var(--sandd);font-weight:600;margin:0}
  .sub{color:#3d3a36;margin:6px 0 0}.tabs{display:flex;gap:6px;overflow-x:auto;margin:22px 0 4px;padding-bottom:4px}
  .tabs button{flex:none;border:1px solid var(--line);background:#fff;border-radius:999px;padding:10px 16px;font:inherit;font-weight:500;cursor:pointer;color:#1B1D21}
  .tabs button.on{background:#1B1D21;color:#fff;border-color:#1B1D21}
  .card{background:#fff;border-radius:18px;padding:18px 20px;margin:12px 0}.dark{background:#1B1D21;color:var(--cream)}
  .dark .k{color:var(--sand)}.bar{display:flex;gap:6px;margin:18px 0 6px}.bar i{flex:1;height:6px;border-radius:3px;background:var(--line)}.bar i.on{background:#8C7460}
  .bl{display:flex;justify-content:space-between;font-size:12.5px;color:#5a554f}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
  .row{display:grid;grid-template-columns:64px 1fr;gap:10px;padding:10px 0;border-bottom:1px solid #EFE7DD}.row:last-child{border:0}
  label{display:flex;flex-direction:column;gap:4px;font-size:13px;color:#5a554f;margin:8px 0}input,textarea{font:inherit;font-size:15px;color:#1B1D21;border:1px solid var(--line);border-radius:10px;padding:11px 12px;background:#fff;width:100%}
  .ck{flex-direction:row;align-items:center;gap:10px;font-size:15px;color:#1B1D21}.ck input{width:20px;height:20px;flex:none}
  .btn{border:0;border-radius:12px;background:#1B1D21;color:#fff;font:inherit;font-weight:600;padding:13px 18px;cursor:pointer}.btn.s{background:var(--sand);color:#1B1D21}
  .lnk{border:0;background:none;color:var(--sandd);font:inherit;font-weight:600;cursor:pointer;padding:6px 0}
  .g{display:flex;gap:10px;align-items:flex-start;padding:10px 0;border-bottom:1px solid #EFE7DD}.g b{display:block}.n{width:28px;height:28px;border-radius:50%;background:var(--sand);display:grid;place-items:center;font-weight:600;flex:none}
  .seg{display:flex;gap:6px;flex-wrap:wrap}.seg button{border:1px solid var(--line);background:#fff;border-radius:10px;padding:8px 12px;font:inherit;cursor:pointer}.seg button.on{background:#1B1D21;color:#fff}
  .st{position:sticky;bottom:12px;display:flex;align-items:center;gap:12px;justify-content:flex-end;margin-top:18px}.msg{font-size:13px;color:#5a554f}
  .note{font-size:13px;color:#4b4640;background:#EFE7DD;border-radius:14px;padding:14px 16px;margin-top:18px}`;

  class ZweistilPortal extends HTMLElement {
    static get observedAttributes() { return ['portal', 'saved']; }
    constructor() { super(); this.r = this.attachShadow({ mode: 'open' }); this.tab = 'ov'; this.p = null; this.e = null; this.dirty = false; this.msg = ''; }
    connectedCallback() { this.render(); if (this.bound) return; this.bound = true; this.r.addEventListener('click', ev => this.click(ev)); this.r.addEventListener('input', ev => this.input(ev)); this.r.addEventListener('change', ev => this.input(ev)); }
    attributeChangedCallback(n, o, v) {
      let d = null; try { d = JSON.parse(v || 'null') } catch (e) { }
      if (n === 'portal') { this.p = d || { found: false }; this.e = JSON.parse(JSON.stringify((d && d.entries) || {})); this.e.groups = this.e.groups || []; this.e.contacts = this.e.contacts || []; this.e.wishes = this.e.wishes || {}; this.e.consent = this.e.consent || {}; this.dirty = false; this.render(); }
      if (n === 'saved') { this.msg = d && d.ok ? 'Gespeichert ✓' : 'Nicht gespeichert: ' + ((d && d.error) || 'Fehler'); if (d && d.ok) this.dirty = false; this.render(); }
    }
    save() { this.msg = 'Speichert …'; this.render(); this.dispatchEvent(new CustomEvent('save', { detail: this.e })); }
    click(ev) {
      const b = ev.target.closest('[data-a]'); if (!b) return; const a = b.dataset.a;
      if (a === 'tab') { this.tab = b.dataset.t; this.render(); this.scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
      if (a === 'save') return this.save();
      if (a === 'gadd') { const t = this.r.querySelector('#gt').value.trim(), w = this.r.querySelector('#gw').value.trim(); if (!t) return; this.e.groups.push({ t, who: w }); this.dirty = true; this.render(); return; }
      if (a === 'gdel') { this.e.groups.splice(+b.dataset.i, 1); this.dirty = true; this.render(); return; }
      if (a === 'gup') { const i = +b.dataset.i; if (i > 0) { const g = this.e.groups; [g[i - 1], g[i]] = [g[i], g[i - 1]]; this.dirty = true; this.render(); } return; }
      if (a === 'cadd') { this.e.contacts.push({ role: '', name: '', tel: '' }); this.dirty = true; this.render(); return; }
      if (a === 'cdel') { this.e.contacts.splice(+b.dataset.i, 1); this.dirty = true; this.render(); return; }
      if (a === 'cons') { const k = b.dataset.k, v = b.dataset.v; this.e.consent[k] = v === 'y' ? true : v === 'n' ? false : null; this.dirty = true; this.render(); return; }
    }
    input(ev) {
      const t = ev.target, f = t.dataset.f; if (!f) return;
      if (f === 'wish') this.e.wishes[t.dataset.k] = t.checked;
      else if (f === 'c') this.e.contacts[+t.dataset.i][t.dataset.k] = t.value;
      else this.e[f] = t.value;
      this.dirty = true; const m = this.r.querySelector('.msg'); if (m) m.textContent = 'Nicht gespeicherte Änderungen';
    }
    render() {
      const p = this.p, e = this.e || {};
      if (!p) { this.r.innerHTML = `<style>${CSS}</style><div class="w"><p class="sub">Lädt …</p></div>`; return; }
      if (!p.found) { this.r.innerHTML = `<style>${CSS}</style><div class="w"><p class="k">Paar-Portal</p><h1>Willkommen!</h1><p class="sub">Für dieses Konto haben wir noch kein Portal freigeschaltet. Bitte meldet euch mit der E-Mail-Adresse an, die wir von euch haben – oder schreibt uns kurz.</p>${p.error ? `<p class="msg">${esc(p.error)}</p>` : ''}</div>`; return; }
      const d = p.data || {}, days = p.weddingDate ? Math.round((new Date(p.weddingDate + 'T12:00') - new Date()) / 864e5) : null, steps = d.steps || ['Angebot', 'Vertrag', 'Planung', 'Hochzeit', 'Galerie'], st = +d.step || 0;
      const locked = d.lockAfter && new Date() > new Date(d.lockAfter);
      const T = {
        ov: () => `<div class="bar">${steps.map((s, i) => `<i class="${i <= st ? 'on' : ''}"></i>`).join('')}</div><div class="bl">${steps.map(s => `<span>${esc(s)}</span>`).join('')}</div>
          ${d.next ? `<div class="card dark"><p class="k">Als Nächstes für euch</p><h2 style="margin:4px 0">${esc(d.next.t)}</h2>${d.next.s ? `<p class="sub" style="color:#d8cfc5">${esc(d.next.s)}</p>` : ''}${d.next.tab ? `<p><button class="btn s" data-a="tab" data-t="${esc(d.next.tab)}">Jetzt öffnen</button></p>` : ''}</div>` : ''}
          ${d.gallery ? `<div class="card"><p class="k">Eure Galerie</p><p><a class="btn" href="${esc(d.gallery)}" target="_blank" rel="noopener" style="text-decoration:none;display:inline-block">Galerie öffnen</a></p></div>` : ''}
          <div class="grid">${(d.pay || []).length ? `<div class="card"><p class="k">Zahlungen</p>${d.pay.map(x => `<div class="row" style="grid-template-columns:1fr auto"><span>${esc(x.label)}</span><b>${esc(x.state)}</b></div>`).join('')}</div>` : ''}
          <div class="card"><p class="k">Euer Team</p><p style="margin:8px 0">Pascal &amp; Dennis – zwei Blickwinkel, ein Tag.</p>${d.team && d.team.mail ? `<a class="lnk" href="mailto:${esc(d.team.mail)}">E-Mail schreiben</a><br>` : ''}${d.team && d.team.tel ? `<a class="lnk" href="tel:${esc(d.team.tel)}">Anrufen</a>` : ''}</div></div>`,
        plan: () => `<h2>Euer Ablauf</h2><div class="card">${(d.timeline || []).length ? d.timeline.map(r => `<div class="row"><b>${esc(r.t || '–')}</b><span>${esc(r.title || '')}${r.place ? `<br><small style="color:#5a554f">${esc(r.place)}</small>` : ''}</span></div>`).join('') : '<p class="sub">Den Ablauf planen wir gemeinsam – sobald er steht, seht ihr ihn hier.</p>'}</div>
          <h2>Ansprechpartner am Tag</h2><p class="sub">Wen können wir am Tag fragen, z. B. Trauzeug:innen?</p><div class="card">${e.contacts.map((c, i) => `<div class="grid" style="grid-template-columns:1fr 1fr 1fr auto;align-items:end;gap:8px"><label>Rolle<input data-f="c" data-i="${i}" data-k="role" value="${esc(c.role)}" placeholder="Trauzeugin" ${locked ? 'disabled' : ''}></label><label>Name<input data-f="c" data-i="${i}" data-k="name" value="${esc(c.name)}" ${locked ? 'disabled' : ''}></label><label>Telefon<input data-f="c" data-i="${i}" data-k="tel" value="${esc(c.tel)}" inputmode="tel" ${locked ? 'disabled' : ''}></label>${locked ? '' : `<button class="lnk" data-a="cdel" data-i="${i}" aria-label="Entfernen">✕</button>`}</div>`).join('')}${locked ? '' : '<button class="lnk" data-a="cadd">+ Person hinzufügen</button>'}</div>
          <label>Eure Dienstleister (DJ, Floristik, Planung …)<textarea data-f="vendors" rows="3" ${locked ? 'disabled' : ''}>${esc(e.vendors || '')}</textarea></label>`,
        groups: () => `<h2>Wer soll mit aufs Bild?</h2><p class="sub">Pro Gruppe rechnen wir rund 2–3 Minuten. Am besten 10–12 Gruppen – in der Reihenfolge, wie ihr sie fotografieren möchtet.</p>
          <div class="card">${e.groups.length ? e.groups.map((g, i) => `<div class="g"><span class="n">${i + 1}</span><div style="flex:1"><b>${esc(g.t)}</b><small style="color:#5a554f">${esc(g.who)}</small></div>${locked ? '' : `<button class="lnk" data-a="gup" data-i="${i}" aria-label="Nach oben">↑</button><button class="lnk" data-a="gdel" data-i="${i}" aria-label="Entfernen">✕</button>`}</div>`).join('') : '<p class="sub">Noch keine Gruppe.</p>'}
          ${locked ? '' : `<label>Neue Gruppe<input id="gt" placeholder="z. B. Familie der Braut"></label><label>Wer gehört dazu?<input id="gw" placeholder="Namen, mit Komma getrennt"></label><button class="btn" data-a="gadd">Gruppe hinzufügen</button>`}</div>`,
        wish: () => `<h2>Das ist uns wichtig</h2><div class="card">${WISH.map(([k, l]) => `<label class="ck"><input type="checkbox" data-f="wish" data-k="${k}" ${e.wishes[k] ? 'checked' : ''} ${locked ? 'disabled' : ''}>${l}</label>`).join('')}
          <label>Sonst noch etwas? Wünsche, No-Gos, Überraschungen<textarea data-f="wishText" rows="5" ${locked ? 'disabled' : ''}>${esc(e.wishText || '')}</textarea></label></div>`,
        cons: () => `<h2>Dürfen wir eure Bilder zeigen?</h2><p class="sub">Freiwillig und jederzeit widerrufbar – ihr entscheidet je Kanal. Personen zeigen wir nur, wenn ihr zustimmt.</p>
          <div class="card">${CONS.map(([k, l]) => `<div class="g" style="align-items:center"><div style="flex:1">${l}</div><div class="seg"><button class="${e.consent[k] === true ? 'on' : ''}" data-a="cons" data-k="${k}" data-v="y">Ja</button><button class="${e.consent[k] === false ? 'on' : ''}" data-a="cons" data-k="${k}" data-v="n">Nein</button></div></div>`).join('')}</div>`
      };
      const tab = T[this.tab] ? this.tab : 'ov';
      this.r.innerHTML = `<style>${CSS}</style><div class="w"><p class="k">Eure Hochzeit${p.weddingDate ? ' · ' + esc(fmtD(p.weddingDate)) : ''}</p><h1>Hallo ${esc(p.couple || '')}</h1>${days != null && days >= 0 ? `<p class="sub">Noch ${days} Tag${days === 1 ? '' : 'e'}. Hier seht ihr, wo wir stehen – und was ihr schon für uns eintragen könnt.</p>` : ''}
        <div class="tabs" role="tablist">${TABS.map(([k, l]) => `<button role="tab" class="${k === tab ? 'on' : ''}" aria-selected="${k === tab}" data-a="tab" data-t="${k}">${l}</button>`).join('')}</div>
        ${T[tab]()}
        ${tab !== 'ov' && !locked ? `<div class="st"><span class="msg">${esc(this.msg || (this.dirty ? 'Nicht gespeicherte Änderungen' : ''))}</span><button class="btn" data-a="save">Speichern</button></div>` : ''}
        ${locked ? '<p class="note">Eure Angaben sind jetzt fest eingeplant. Änderungen bitte direkt per Mail oder Telefon.</p>' : ''}
        <p class="note">Eure Angaben sehen nur ihr beide und wir.${d.deleteAfter ? ` Sie werden am ${esc(fmtD(d.deleteAfter))} gelöscht.` : ''} Mehr dazu in unserer Datenschutzerklärung.</p></div>`;
    }
  }
  if (!customElements.get('zweistil-portal')) customElements.define('zweistil-portal', ZweistilPortal);
})();
