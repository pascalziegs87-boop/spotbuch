// backend/portalJobs.js – löscht Portal-Daten nach Ablauf der Löschfrist (läuft täglich, siehe jobs.config)
import wixData from 'wix-data';
export async function purge() {
  const today = new Date();
  const r = await wixData.query('PaarPortal').lt('deleteAfter', today).limit(100).find({ suppressAuth: true });
  for (const it of r.items) await wixData.remove('PaarPortal', it._id, { suppressAuth: true });
  return r.items.length;
}
