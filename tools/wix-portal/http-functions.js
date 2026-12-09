// backend/http-functions.js – Schnittstelle für die Zweistil-App (geschützt mit Schlüssel aus dem Secrets Manager)
// Adresse: https://www.zweistilfotografie.com/_functions/portal
import { ok, badRequest, forbidden, serverError } from 'wix-http-functions';
import { getSecret } from 'wix-secrets-backend';
import wixData from 'wix-data';

const COL = 'PaarPortal';
const OPT = { suppressAuth: true };
const ORIGIN = 'https://pascalziegs87-boop.github.io';
const H = { 'Access-Control-Allow-Origin': ORIGIN, 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type, X-Zweistil-Key', 'Content-Type': 'application/json' };

export function options_portal() {
  return ok({ headers: H, body: '' });
}

function same(a, b) {
  a = String(a || ''); b = String(b || '');
  if (!a || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

export async function post_portal(request) {
  try {
    const key = await getSecret('zweistil_portal_key');
    if (!same(request.headers['x-zweistil-key'], key)) return forbidden({ headers: H, body: { error: 'Schlüssel passt nicht' } });
    const b = await request.body.json();
    const wid = String(b.wid || '').slice(0, 64);
    if (b.op === 'list') {
      const r = await wixData.query(COL).limit(1000).find(OPT);
      return ok({ headers: H, body: { items: r.items.map(i => ({ wid: i.wid, coupleAt: i.coupleAt || 0, appAt: i.appAt || 0 })) } });
    }
    if (!wid) return badRequest({ headers: H, body: { error: 'wid fehlt' } });
    const r = await wixData.query(COL).eq('wid', wid).limit(1).find(OPT);
    const it = r.items[0];
    if (b.op === 'get') return ok({ headers: H, body: { found: !!it, entries: it ? it.entries || {} : {}, coupleAt: it ? it.coupleAt || 0 : 0, emails: it ? it.emails : [] } });
    if (b.op === 'delete') { if (it) await wixData.remove(COL, it._id, OPT); return ok({ headers: H, body: { ok: true } }); }
    if (b.op === 'upsert') {
      const emails = (Array.isArray(b.emails) ? b.emails : []).map(e => String(e).trim().toLowerCase()).filter(e => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e)).slice(0, 4);
      if (!emails.length) return badRequest({ headers: H, body: { error: 'Keine gültige E-Mail' } });
      const doc = Object.assign(it || {}, { wid, couple: String(b.couple || '').slice(0, 120), emails, weddingDate: b.weddingDate || null, data: b.data || {}, appAt: Date.now(), deleteAfter: b.deleteAfter || null });
      if (!it) doc.entries = {};
      const saved = it ? await wixData.update(COL, doc, OPT) : await wixData.insert(COL, doc, OPT);
      return ok({ headers: H, body: { ok: true, id: saved._id } });
    }
    return badRequest({ headers: H, body: { error: 'Unbekannte Aktion' } });
  } catch (e) {
    return serverError({ headers: H, body: { error: String(e && e.message || e) } });
  }
}
