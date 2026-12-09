// Seitencode für die Seite „Mein Portal“ (nur für Mitglieder). Das benutzerdefinierte Element heißt #portal.
import { getMine, saveMine } from 'backend/portal.web';

$w.onReady(async function () {
  const el = $w('#portal');
  const load = async () => {
    try {
      const r = await getMine();
      el.setAttribute('portal', JSON.stringify(r));
    } catch (e) {
      el.setAttribute('portal', JSON.stringify({ found: false, error: String(e.message || e) }));
    }
  };
  el.on('save', async (event) => {
    try {
      const r = await saveMine(event.detail);
      el.setAttribute('saved', JSON.stringify({ ok: true, at: r.coupleAt }));
    } catch (e) {
      el.setAttribute('saved', JSON.stringify({ ok: false, error: String(e.message || e) }));
    }
  });
  await load();
});
