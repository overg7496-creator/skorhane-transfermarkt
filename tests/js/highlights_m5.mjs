// Madde 5 (20 Ara): "Özetler" — yalnız ligin Türkiye'deki resmî yayıncısının kanalı. Ağ sahte: YouTube uzun video akışı (RSS),
// YouTube Data API (videos.list: süre + gömülebilirlik + bölge) ve Supabase kalıcı önbellek taklit edilir.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skh-')); const f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
const calls = []; const store = new Map(); let ytDown = false;
const J = (b, status = 200) => new Response(JSON.stringify(b), { status, headers: { 'content-type': 'application/json' } });
const entry = (id, title, published) => `<entry><yt:videoId>${id}</yt:videoId><title>${title.replace(/&/g, '&amp;')}</title><published>${published}</published></entry>`;
const now = Date.now(), ago = h => new Date(now - h * 3600e3).toISOString();
const FEEDS = {
  'UULFPe9vNjHF1kEExT5kHwc7aw': ['beIN SPORTS Türkiye', [
    ['bein0000001', 'Liverpool - Tottenham | 16. Hafta MAÇ ÖZETİ | Premier League - 2026/27', ago(2)],
    ['bein0000002', 'Galatasaray - Alanyaspor - Highlights/Özet | Trendyol Süper Lig - 2026/27', ago(3)],
    ['bein0000003', 'Galatasaray - Alanyaspor Maç Sonu Teknik Direktör Okan Buruk\'un Açıklamaları', ago(3)],
    ['bein0000004', 'Galatasaray - Alanyaspor | Başakşehir - Erzurumspor | Tartışmalı Pozisyonlar | Trio', ago(1)],
    ['bein0000005', 'Fatih Karagümrük - Bodrum FK | 19. Hafta Maç ÖZETİ | Trendyol 1. Lig - 2026/27', ago(4)],
    ['bein0000006', 'Manchester City - Hull City | 16. Hafta MAÇ ÖZETİ | Premier League - 2026/27', ago(5)],
    ['bein0000007', 'Saint-Pierre Milizac - Paris Saint-Germain | MAÇ ÖZETİ | Fransa Kupası Son 64 Turu - 2026/2027', ago(6)],
    ['bein0000008', 'ÖZET | Yukatel Denizli Basket - Pizzabulls Bordo Bandırma | Türkiye Sigorta Basketbol Süper Ligi', ago(7)],
    ['bein0000009', 'Lens - Marseille | 16. Hafta MAÇ ÖZETİ | Ligue 1 - 2026/27', ago(8)]]],
  'UULFCUP-lWggERaEFd0qFPI7JA': ['S Sport Plus', [
    ['ssp00000001', 'TÜRKÇE ÖZET | Roma - Juventus | Serie A 2026/27 16. Hafta', ago(2)],
    ['ssp00000002', 'TÜRKÇE ÖZET | Leipzig - B. Dortmund | Bundesliga 2026/27 14. Hafta', ago(3)],
    ['ssp00000003', 'DOLUDİZGİN! | Barcelona - Real Sociedad | LaLiga 2026/27 17. Hafta', ago(4)],
    ['ssp00000004', 'TÜRKÇE ÖZET | Sevilla - Racing Santander | LaLiga 2026/27 17. Hafta', ago(5)],
    ['ssp00000005', '(ÖZET) Charlotte Hornets - Portland Trail Blazers |  2026/27 NBA Sezonu', ago(6)],
    ['ssp00000006', 'TÜRKÇE ÖZET | Bayern Münih - Werder Bremen | Bundesliga 2026/27 14. Hafta', ago(7)],
    ['ssp00000007', 'TÜRKÇE ÖZET | Lecce - Inter | Serie A 2026/27 16. Hafta', ago(8)]]],
  'UULFfYNqluOf8EbQkL44otydMw': ['TRT SPOR', [
    ['trt00000001', 'Konferans Ligi 6. Hafta | Kızılyıldız - Trabzonspor (Özet)', ago(30)],
    ['trt00000002', '🔴 CANLI | Galatasaray - Alanyaspor | Stadyum', ago(2)]]],
  'UULFb5OsXSwzcyqZFoKKs3Su3g': ['tabii Spor', [['tab00000001', '1978 Dünya Kupası Arjantin - Hollanda Finali | Dünya Kupalarındaki Finallerin Özetleri tabii\'de!', ago(40)]]]
};
let metaCalls = 0;
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u); calls.push(s);
  if (/youtube\.com\/feeds\/videos\.xml/.test(s)) {
    if (ytDown) return new Response('down', { status: 503 });
    const pid = new URL(s).searchParams.get('playlist_id') || '';
    const fd = FEEDS[pid]; if (!fd) return new Response('nf', { status: 404 });
    return new Response(`<?xml version="1.0"?><feed><title>${fd[0]}</title><author><name>${fd[0]}</name></author>${fd[1].map(x => entry(...x)).join('')}</feed>`, { status: 200, headers: { 'content-type': 'application/atom+xml' } });
  }
  if (/googleapis\.com\/youtube\/v3\/videos/.test(s)) {
    metaCalls++;
    const ids = new URL(s).searchParams.get('id').split(',');
    return J({ items: ids.map((id, i) => ({ id, status: { embeddable: id !== 'ssp00000004', privacyStatus: 'public' }, contentDetails: { duration: i % 2 ? 'PT9M41S' : 'PT1H2M3S', ...(id === 'bein0000006' ? { regionRestriction: { blocked: ['TR'] } } : {}) } })) });
  }
  if (/rest\/v1\/rpc\/sk_cache_get/.test(s)) { const b = JSON.parse(init && init.body || '{}'); const v = store.get(b.p_key); return J(v ? { body: v, expires_at: new Date(now + 86400e3).toISOString(), updated_at: new Date().toISOString() } : null); }
  if (/rest\/v1\/rpc\/sk_cache_put/.test(s)) { const b = JSON.parse(init && init.body || '{}'); store.set(b.p_key, b.p_body); return J(null); }
  if (/rest\/v1\//.test(s)) return J(null);
  return J({});
};
const w = (await import(f)).default;
const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE_ROLE_KEY: 'k', YOUTUBE_API_KEY: 'k', SKORHANE_KV: { async get() { return null; }, async put() {} } };
const pending = []; const ctx = { waitUntil(p) { pending.push(p); }, passThroughOnException() {} };
const get = async (qs, p = '/highlights') => { const r = await w.fetch(new Request('https://w.dev' + p + '?' + qs), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0)); return b; };
const out = {};
const t = b => (b.items || []).map(x => x.title);
const eng = await get('code=eng.1');
out.eng = { available: eng.available, titles: t(eng), broadcaster: eng.broadcaster, channels: (eng.channels || []).map(c => c.id), rights: eng.rights, verified: eng.verified,
  durations: (eng.items || []).map(x => x.duration || 0), blocked: (eng.items || []).filter(x => x.blockedTR).map(x => x.id) };
out.tur1 = t(await get('code=tur.1'));
out.tur2 = t(await get('code=tur.2'));
out.fra1 = t(await get('code=fra.1'));
out.esp1 = await get('code=esp.1').then(b => ({ titles: t(b), embeddable: b.items.map(x => x.embeddable) }));
out.ita1 = t(await get('code=ita.1'));
out.ger1 = t(await get('code=ger.1'));
out.ucl = await get('code=uefa.champions').then(b => ({ available: b.available, message: b.message, reason: b.reason, broadcaster: b.broadcaster }));
out.conf = t(await get('code=uefa.europa.conf'));
out.ned = await get('code=ned.1').then(b => ({ available: b.available, message: b.message, reason: b.reason }));
out.teamGS = t(await get('code=tur.1&team=Galatasaray'));
out.teamFB = await get('code=tur.1&team=Fenerbahce&alt=Fenerbahçe').then(b => ({ available: b.available, message: b.message, reason: b.reason }));
out.teamBVB = t(await get('code=ger.1&team=Borussia%20Dortmund'));
out.teamBayern = t(await get('code=ger.1&team=Bayern%20Munich&alt=Bayern%20M%C3%BCnih'));
out.teamInter = t(await get('code=ita.1&team=Internazionale'));
out.teamMilan = t(await get('code=ita.1&team=AC%20Milan'));
out.teamManU = await get('code=eng.1&team=Manchester%20United').then(b => b.available);
out.teamTS = t(await get('code=uefa.europa.conf&team=Trabzonspor'));
out.metaCallsAfterFirstRound = metaCalls;
out.accKeys = [...store.keys()].filter(k => k.startsWith('hl-acc:')).sort();
// Birikim: akıştan düşen eski özet kalıcı kayıttan gelir, aynı video iki kez yazılmaz.
FEEDS.UULFPe9vNjHF1kEExT5kHwc7aw[1] = [['bein0000010', 'Arsenal - Chelsea | 17. Hafta MAÇ ÖZETİ | Premier League - 2026/27', ago(1)], ['bein0000001', 'Liverpool - Tottenham | 16. Hafta MAÇ ÖZETİ | Premier League - 2026/27', ago(2)]];
// Yeni isolate (boş bellek önbelleği), aynı kalıcı kayıt.
const f2 = path.join(tmp, 'w2.mjs'); fs.copyFileSync(process.argv[2], f2);
const w2 = (await import(f2)).default;
{ out.keys = [...store.keys()].filter(k => !k.startsWith('hl-acc:')).slice(0, 12); for (const k of [...store.keys()]) if (/(^|:)(hl:v\d+|yt-up[^:]*|yt-deep[^:]*):/.test(k)) store.delete(k); // yarım saat geçti: hazır yanıtların süresi doldu, birikim kaydı duruyor
  const r = await w2.fetch(new Request('https://w.dev/highlights?code=eng.1'), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0));
  out.accumulated = t(b); out.accIds = b.items.map(x => x.id); out.accDurKept = b.items.map(x => x.duration || 0); }
out.metaCallsTotal = metaCalls;
// Akış çökünce: kalıcı birikim döner, boş yanıt doğru verinin üstüne yazılmaz.
ytDown = true; for (const k of [...store.keys()]) if (/(^|:)(hl:v\d+|yt-deep[^:]*):/.test(k)) store.delete(k);
const f3 = path.join(tmp, 'w3.mjs'); fs.copyFileSync(process.argv[2], f3);
const w3 = (await import(f3)).default;
{ const r = await w3.fetch(new Request('https://w.dev/highlights?code=eng.1'), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0)); out.down = { available: b.available, n: (b.items || []).length, stale: b.stale }; }
{ const r = await w3.fetch(new Request('https://w.dev/highlights?code=por.1'), env, ctx); const b = await r.json(); await Promise.allSettled(pending.splice(0)); out.downNoStore = { available: b.available, message: b.message, retry: b.retry }; }
out.accAfter = (store.get('hl-acc:v1:eng.1') || {}).items.length;
out.table = (await (await w.fetch(new Request('https://w.dev/media-broadcasters'), env, ctx)).json()).rows.map(r => [r.code, r.broadcaster, r.channels.map(c => c.id).join(','), !!r.rights, r.verified]);
out.calls = calls.filter(c => /youtube\.com\/feeds/.test(c)).length;
console.log(JSON.stringify(out));
