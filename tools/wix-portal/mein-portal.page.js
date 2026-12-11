// Seitencode für die Seite „Kundenportal“ (nur für Mitglieder).
// Das Portal liegt in einem HTML-Element (#portalFrame) mit der Adresse
// https://pascalziegs87-boop.github.io/spotbuch/portal/portal.html
import { getMine, saveMine } from 'backend/portal.web';

$w.onReady(function () {
  const f = $w('#portalFrame');
  let data = null;
  const push = () => { if (data) f.postMessage({ zw: 'portal', data }); };
  f.onMessage(async (ev) => {
    const d = ev.data;
    if (!d || !d.zw) return;
    if (d.zw === 'ready') push();
    if (d.zw === 'save') {
      try {
        const r = await saveMine(d.entries);
        f.postMessage({ zw: 'saved', data: { ok: true, at: r.coupleAt } });
      } catch (e) {
        f.postMessage({ zw: 'saved', data: { ok: false, error: String(e.message || e) } });
      }
    }
  });
  getMine()
    .then((r) => { data = r; push(); })
    .catch((e) => { data = { found: false, error: String(e.message || e) }; push(); });
});
