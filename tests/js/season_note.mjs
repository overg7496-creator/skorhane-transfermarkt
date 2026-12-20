// Veri doğruluğu (20 Ara): 2022/23 Süper Lig'de PitchAPI yalnız oynanan maçları sayıyor (Galatasaray 34 maç 82 p); resmî tabloda
// deprem nedeniyle çekilen Hatayspor/Gaziantep FK maçları 3-0 hükmen (36 maç 88 p, tr/en Wikipedia). Sayılar değiştirilmez;
// ilgili sezon satırına ve o sezonun puan tablosuna not eklenir. Diğer sezon/liglere not eklenmez. Taklit ağ, PitchAPI boş döner.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skn-')); const f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
// Puan tablosu kalıcı önbellekten (sk_cache_get) gelir: not, eski kayıtlara da yanıt anında eklenmeli.
const J = b => new Response(JSON.stringify(b), { status: 200, headers: { 'content-type': 'application/json' } });
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u);
  if (/sk_cache_get/.test(s)) { const k = JSON.parse(init && init.body || '{}').p_key || '';
    return J(/team-standings/.test(k) ? { body: { tables: [{ name: 'Süper Lig', rows: [{ team: 'Galatasaray', rank: 1, points: 82 }] }], rounds: [] }, expires_at: new Date(Date.now() + 3600e3).toISOString(), updated_at: new Date().toISOString() } : null); }
  return J({});
};
const w = (await import(f)).default;
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', PITCH_API_KEY: 'k', PLAYER_PROFILE_SUPABASE_URL: 'https://p.supabase.co', PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY: 'k' };
const ctx = { waitUntil() {}, passThroughOnException() {} };
const get = async qs => { const r = await w.fetch(new Request('https://w.dev' + qs), env, ctx); try { return await r.json(); } catch (_) { return {}; } };
const h = await get('/pitch-team-history?code=tur.1&team=Galatasaray&season=2026');
const out = { historyNotes: (h.seasons || []).filter(r => r.note).map(r => r.year), historyYears: (h.seasons || []).map(r => r.year) };
out.st2022 = String((await get('/pitch-team-standings?code=tur.1&season=2022')).notice || '');
out.st2023 = String((await get('/pitch-team-standings?code=tur.1&season=2023')).notice || '');
out.eng2022 = String((await get('/pitch-team-standings?code=eng.1&season=2022')).notice || '');
console.log(JSON.stringify(out)); process.exit(0);
