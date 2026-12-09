// backend/portal.web.js – Paar-Portal: Zugriff für eingeloggte Paare (nur eigene Hochzeit)
import { Permissions, webMethod } from 'wix-web-module';
import { currentMember } from 'wix-members-backend';
import wixData from 'wix-data';

const COL = 'PaarPortal';
const OPT = { suppressAuth: true };

async function myEmail() {
  const m = await currentMember.getMember({ fieldsets: ['FULL'] });
  return m && m.loginEmail ? String(m.loginEmail).trim().toLowerCase() : '';
}
async function myItem() {
  const email = await myEmail();
  if (!email) return null;
  const r = await wixData.query(COL).hasSome('emails', [email]).descending('weddingDate').limit(1).find(OPT);
  return r.items[0] || null;
}

const str = (v, n = 300) => String(v == null ? '' : v).replace(/[<>]/g, '').trim().slice(0, n);
const bool3 = v => (v === true ? true : v === false ? false : null);
function clean(e) {
  e = e && typeof e === 'object' ? e : {};
  const out = {
    groups: (Array.isArray(e.groups) ? e.groups : []).slice(0, 40).map(g => ({ t: str(g.t, 120), who: str(g.who, 300) })).filter(g => g.t),
    contacts: (Array.isArray(e.contacts) ? e.contacts : []).slice(0, 12).map(c => ({ role: str(c.role, 60), name: str(c.name, 80), tel: str(c.tel, 40) })).filter(c => c.name || c.tel),
    wishes: {},
    wishText: str(e.wishText, 2000),
    vendors: str(e.vendors, 1000),
    consent: {}
  };
  for (const k of ['firstLook', 'details', 'getReady', 'bouquet', 'party', 'kids']) out.wishes[k] = !!(e.wishes && e.wishes[k]);
  for (const k of ['web', 'social', 'blog', 'vendor', 'print']) out.consent[k] = bool3(e.consent && e.consent[k]);
  return out;
}

export const getMine = webMethod(Permissions.SiteMember, async () => {
  const it = await myItem();
  if (!it) return { found: false };
  return { found: true, couple: it.couple, weddingDate: it.weddingDate, data: it.data || {}, entries: it.entries || {}, coupleAt: it.coupleAt || 0 };
});

export const saveMine = webMethod(Permissions.SiteMember, async (entries) => {
  const it = await myItem();
  if (!it) throw new Error('Kein Portal für dieses Konto');
  const lock = it.data && it.data.lockAfter;
  if (lock && new Date() > new Date(lock)) throw new Error('Änderungen sind nicht mehr möglich – bitte schreibt uns direkt.');
  it.entries = clean(entries);
  it.coupleAt = Date.now();
  await wixData.update(COL, it, OPT);
  return { ok: true, coupleAt: it.coupleAt };
});
