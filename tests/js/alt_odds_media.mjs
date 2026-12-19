// Madde 36-37 ve 40-45 (19 Ara): yedek oran sağlayıcıları (dino.markets, The Odds API) ve medya kanalı doğrulaması.
// Ağ sahtedir; yanıt biçimleri sağlayıcıların kendi belgelerindeki örneklerden alınmıştır (dino.markets/docs/odds,
// the-odds-api.com/liveapi/guides/v4). Gerçek canlı test değildir.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-alt-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { altOddsForMatch, altQuotaLoad, altQuotaGuard, altMarketsFromEvent, mediaFeed, ALT_Q, MEM };\n');
const KV = new Map();
const kv = { get: async k => KV.has(k) ? KV.get(k) : null, put: async (k, v) => { KV.set(k, String(v)); }, delete: async k => { KV.delete(k); } };
const seen = [];
const dinoEvent = (home, away, start, extra = []) => ({
  id: 'x'.repeat(32), kind: 'game', sport: 'soccer', league: 'turkey_super_league', start_time: start, live: false, status: 'scheduled',
  participants: [{ id: 'p1', name: home, role: 'home' }, { id: 'p2', name: away, role: 'away' }], home: { id: 'p1', name: home }, away: { id: 'p2', name: away },
  books: [{ key: 'pinnacle', name: 'Pinnacle', markets: [
    { key: 'moneyline_3way', period: 'game', line: null, main: true, paused: false, outcomes: [{ name: home, side: 'home', price: '1.80' }, { name: 'Draw', side: 'draw', price: '3.60' }, { name: away, side: 'away', price: '4.50' }] },
    { key: 'total', period: 'game', line: '2.5', main: true, paused: false, outcomes: [{ name: 'Over', side: 'over', point: '2.5', price: '1.90' }, { name: 'Under', side: 'under', point: '2.5', price: '1.95' }] },
    { key: 'spread', period: 'game', line: '-1', main: true, paused: false, outcomes: [{ name: home, side: 'home', point: '-1', price: '2.10' }, { name: away, side: 'away', point: '1', price: '1.75' }] },
    { key: 'both_teams_to_score', period: 'game', line: null, main: true, paused: false, outcomes: [{ name: 'Yes', side: 'yes', price: '1.70' }, { name: 'No', side: 'no', price: '2.05' }] },
    { key: 'corners_total', period: 'game', line: '9.5', main: true, paused: true, outcomes: [{ name: 'Over', side: 'over', point: '9.5', price: '1.9' }, { name: 'Under', side: 'under', point: '9.5', price: '1.9' }] },
    { key: 'total', period: 'h1', line: '1.5', main: true, paused: false, outcomes: [{ name: 'Over', side: 'over', point: '1.5', price: '2.5' }] },
    ...extra] }]
});
let dinoMode = 'ok', ytCalls = 0;
globalThis.fetch = async (u, opt = {}) => {
  u = String(u); seen.push(u); const url = new URL(u);
  if (url.hostname === 'api.dino.markets') {
    if (dinoMode === 'quota') return new Response(JSON.stringify({ error: 'out_of_credits', message: 'no credits' }), { status: 429, headers: { 'x-requests-remaining': '0', 'x-requests-used': '2500' } });
    if ((opt.headers || {}).Authorization !== 'Bearer DINO-TEST') return new Response('{}', { status: 401 });
    const evs = [dinoEvent('Galatasaray', 'Fenerbahce', '2026-12-20T17:00:00Z'), dinoEvent('Besiktas', 'Trabzonspor', '2026-12-20T14:00:00Z')];
    return new Response(JSON.stringify({ as_of: '2026-12-19T10:00:00Z', events: evs, next_cursor: null }), { headers: { 'x-requests-last': '2', 'x-requests-used': '40', 'x-requests-remaining': '2460' } });
  }
  if (url.hostname === 'api.the-odds-api.com') {
    return new Response(JSON.stringify([{ id: 'e1', sport_key: url.pathname.split('/')[3], commence_time: '2026-12-20T17:00:00Z', home_team: 'Galatasaray', away_team: 'Fenerbahce', bookmakers: [{ key: 'unibet_eu', title: 'Unibet', markets: [
      { key: 'h2h', outcomes: [{ name: 'Galatasaray', price: 1.8 }, { name: 'Fenerbahce', price: 4.4 }, { name: 'Draw', price: 3.5 }] },
      { key: 'totals', outcomes: [{ name: 'Over', price: 1.9, point: 2.5 }, { name: 'Under', price: 1.9, point: 2.5 }] }] }] }]), { headers: { 'x-requests-used': '3', 'x-requests-remaining': '497', 'x-requests-last': '3' } });
  }
  if (url.hostname === 'www.youtube.com' && /feeds\/videos\.xml/.test(u)) {
    const ch = url.searchParams.get('channel_id');
    return new Response('<feed><author><name>' + (ch === 'UC8W51NTJvusqK0_BBVxqe8g' ? 'Süper Lig' : 'Kanal') + '</name></author><entry><yt:videoId>AAAAAAAAAAA</yt:videoId><title>Özet &amp; goller</title><published>2026-12-18T20:00:00+00:00</published></entry><entry><yt:videoId>BBBBBBBBBBB</yt:videoId><title>Basın toplantısı</title><published>2026-12-17T20:00:00+00:00</published></entry></feed>');
  }
  if (url.hostname === 'www.googleapis.com' && /youtube\/v3\/videos/.test(u)) { ytCalls++; return new Response(JSON.stringify({ items: [{ id: 'AAAAAAAAAAA', status: { embeddable: true, privacyStatus: 'public' } }, { id: 'BBBBBBBBBBB', status: { embeddable: false, privacyStatus: 'public' } }] })); }
  if (/supabase|persist/.test(u)) return new Response('[]');
  return new Response('{}', { status: 404 });
};
const w = await import(f);
const out = {};
const env = { SKORHANE_KV: kv, DINO_API_KEY: 'DINO-TEST' };
// 1) dino.markets: doğru maç, ters sıralı istek, Türkçe pazar adları, yarı/askıdaki pazar elenir
const gs = await w.altOddsForMatch(env, 'tur.1', 'Galatasaray', 'Fenerbahçe', '2026-12-20');
out.gs = { ok: gs.available, provider: gs.provider, source: gs.source, names: gs.markets.map(m => m.name), outs: gs.markets.map(m => m.outcomes.map(o => o.label).join('/')), note: /İddaa'dan değil/.test(gs.bookmakerNote) };
const rev = await w.altOddsForMatch(env, 'tur.1', 'Fenerbahçe', 'Galatasaray', '2026-12-20');
out.reversed = rev.markets[0].outcomes.map(o => o.label + '=' + o.odd);
out.dinoCalls = seen.filter(u => /api\.dino\.markets/.test(u)).length;
out.dinoUrl = seen.find(u => /api\.dino\.markets/.test(u));
out.keyInUrl = seen.some(u => /DINO-TEST/.test(u));
out.kvMonth = KV.get('alt:dino:m:' + new Date().toISOString().slice(0, 7));
out.noMatch = await w.altOddsForMatch(env, 'tur.1', 'Kasımpaşa', 'Göztepe', '2026-12-20');
out.unknownLeague = await w.altOddsForMatch(env, 'tur.3', 'Galatasaray', 'Fenerbahçe', '2026-12-20');
// 2) Kota: aylık güvenlik sınırına gelince istek atılmaz, yenilenme zamanı verilir
const month = new Date().toISOString().slice(0, 7);
KV.set('alt:dino:m:' + month, '2295'); w.ALT_Q.dino = undefined;
const before = seen.length;
let qerr = null; try { await w.altQuotaGuard(env, 'dino', 10); } catch (e) { qerr = { quota: e.quota, retryAt: e.retryAt, msg: e.message }; }
out.quota = { ...qerr, fetched: seen.length - before };
// 3) dino kotası dolu → The Odds API'ye düşer; anahtar yoksa hiç çağrılmaz
w.MEM.clear(); KV.clear(); w.ALT_Q.dino = undefined; w.ALT_Q.toa = undefined; dinoMode = 'quota';
const env2 = { SKORHANE_KV: kv, DINO_API_KEY: 'DINO-TEST', THE_ODDS_API_KEY: 'TOA-TEST' };
const fb = await w.altOddsForMatch(env2, 'tur.1', 'Galatasaray', 'Fenerbahçe', '2026-12-20');
out.fallback = { ok: fb.available, provider: fb.provider, tried: fb.tried.map(t => [t.provider, !!t.quota, !!t.retryAt]), names: fb.markets.map(m => m.name), toaUrl: (seen.find(u => /the-odds-api/.test(u)) || '').replace(/apiKey=[^&]+/, 'apiKey=***') };
out.toaKv = KV.get('alt:toa:m:' + month);
w.MEM.clear();
const none = await w.altOddsForMatch({ SKORHANE_KV: kv }, 'tur.1', 'Galatasaray', 'Fenerbahçe', '2026-12-20');
out.noKeys = none;
// 4) Medya: Süper Lig için doğrulanmış kanal, YouTube anahtarıyla gömülebilirlik; anahtar yoksa bilinmiyor
const m1 = await w.mediaFeed('tur.1', '', { SKORHANE_KV: kv });
out.media = { ok: m1.available, channels: m1.channels, via: m1.via, src: m1.channelSource, emb: m1.items.map(i => i.embeddable), latest: m1.latest };
const m2 = await w.mediaFeed('tur.nt', '', { SKORHANE_KV: kv, YOUTUBE_API_KEY: 'YT-TEST' });
out.mediaKey = { ok: m2.available, channels: m2.channels, emb: m2.items.map(i => i.embeddable), ytCalls, ytKv: KV.get('yt:units:' + new Date().toISOString().slice(0, 10)) };
const m3 = await w.mediaFeed('tur.2', '', { SKORHANE_KV: kv });
out.media2 = { via: m3.via, channels: m3.channels };
console.log(JSON.stringify(out));
