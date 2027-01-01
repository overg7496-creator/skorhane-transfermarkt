// 1 Oca 2027: yarışma videoları. Kanal susunca düzenleyenin kanalından yalnız o yarışma + kulüplerin kanalları; üç UEFA kupası ayrı; maç başına tek özet.
import { writeFileSync, readFileSync, mkdtempSync } from 'fs'; import os from 'os'; import path from 'path';
const f = path.join(mkdtempSync(path.join(os.tmpdir(), 'skmf-')), 'w.mjs');
writeFileSync(f, readFileSync(process.argv[2], 'utf8').replace('async function leagueClubChannels(env, code) {', 'async function leagueClubChannels(env, code) { return globalThis.CLUBS[code] || [];') + '\nexport { mediaFeed, highlightFeed, hlOnce, hlFixtureSides, MEM };\n');
const day = n => new Date(Date.now() - n * 86400e3).toISOString(), out = {}, CH = {}, TFF = 'UCVoNfzLtczc_TV8-xKjcmKg', SL = 'UC8W51NTJvusqK0_BBVxqe8g', NT = 'UCdenZo5WJsoVvP1YwRTcOKQ', UEFA = 'UCyGa1YEx9ST66rYrJTGIKOw', GS = 'UCgalatasarayyyyyyyyyyyy', KN = 'UCkonyasporrrrrrrrrrrrrr';
let n = 0; const id = () => 'v' + String(++n).padStart(10, '0'), put = (c, name, l) => CH[c] = { name, l: l.map(([t, d]) => ({ id: id(), t, d })) };
globalThis.CLUBS = { 'tur.1': [{ id: GS, n: 'Galatasaray' }, { id: KN, n: 'Konyaspor' }], 'tur.2': [{ id: KN, n: 'Konyaspor' }] };
put(SL, 'Süper Lig', [['Eski yaz videosu', 153], ['Daha eski video', 160]]);
put(NT, 'Milli Takımlar', [['A Millî Takımımız I 2025 Yılı Goller', 366], ['Yemek Sıralama', 356]]);
put(TFF, 'Türkiye Futbol Federasyonu', [['#BizimÇocuklar yılın golü', 0], ['Trendyol Süper Lig’de ayın golleri', 1], ['Saf yetenek! #TrendyolSüperLig', 2], ['Kadın Futbol Süper Ligi goller', 2], ['Gazze Bir Yer Değil', 2], ['Ümit Millî Takımımızın golleri', 3], ['Yeni formayla ilk A Millî Takım maçları', 4],
  ['Maç Özeti I Nesine 2. Lig 17. Hafta I Somaspor - Kastamonuspor', 8], ['Maç Özeti I Nesine 3. Lig 17. Hafta I Karşıyaka - Akşehir', 8], ['Maç Özeti I Nesine 2. Lig 17. Hafta I Muş Spor Kulübü - Şanlıurfaspor', 9]]);
put(GS, 'Galatasaray', [['Galatasaray idmanından kareler', 0], ['Kadın Basketbol maç önü', 0], ['U19 maç özeti', 1], ['Florya günlüğü', 1], ['Maç sonu', 2], ['Yunus Akgün röportajı', 3], ['Hafta içi idmanı', 4], ['Basın toplantısı', 5]]);
put(KN, 'Konyaspor', [['Konyaspor kampı', 1], ['Transfer: yeni oyuncumuz', 2]]);
put(UEFA, 'UEFA', [['This volley!', 0], ['BEST Champions League Goals From 2026', 0], ['BEST Europa League Goals From 2026', 2], ["Best Women's Champions League Goals 2026", 4], ['The BEST Goals From Matchday 6 | Champions League, Europa League & Conference League', 21], ['Best Conference League Saves From Matchday 6', 13]]);
const esc = t => t.replace(/&/g, '&amp;'), feed = c => '<feed><author><name>' + CH[c].name + '</name></author>' + CH[c].l.map(x => '<entry><yt:videoId>' + x.id + '</yt:videoId><title>' + esc(x.t) + '</title><published>' + day(x.d) + '</published></entry>').join('') + '</feed>';
let wiki = true, asked = [];
globalThis.fetch = async u => { const q = new URL(String(u)); asked.push(q.hostname + q.pathname);
  if (q.hostname === 'www.youtube.com') { const c = q.searchParams.get('channel_id') || 'UC' + String(q.searchParams.get('playlist_id') || '').slice(4); return CH[c] ? new Response(feed(c)) : new Response('', { status: 404 }); }
  if (q.hostname === 'www.wikidata.org' && wiki) return new Response(JSON.stringify(q.searchParams.get('sites') ? { entities: { Q1: { id: 'Q1' } } } : { entities: { Q1: { id: 'Q1', claims: { P664: [{ mainsnak: { datavalue: { value: { id: 'Q2' } } } }] } }, Q2: { id: 'Q2', claims: { P2397: [{ mainsnak: { datavalue: { value: UEFA } } }] } } } }), { headers: { 'content-type': 'application/json' } });
  return new Response('<html>', { status: 503 }); };
const W = await import(f), v = d => ({ ok: d.available, via: d.via || '', t: d.items.map(i => i.title), c: [...new Set(d.items.map(i => i.channel))], old: d.items.filter(i => Date.now() - Date.parse(i.published) > 120 * 86400e3).length });
for (const c of ['tur.1', 'tur.nt', 'tur.2', 'uefa.champions', 'uefa.europa', 'uefa.europa.conf']) out[c] = v(await W.mediaFeed(c, '', {}));
const l2 = await W.highlightFeed('tur.3', '', '', {}); out.l2 = { ok: l2.available, t: l2.items.map(i => i.title) }; const one = await W.highlightFeed('tur.3', 'Somaspor', '', {}); out.l2one = one.items.map(i => i.title);
W.MEM.clear(); wiki = false; out.wikiDown = v(await W.mediaFeed('uefa.europa', '', {})); // Wikidata yanıt vermese de yarışmanın videoları gelir
let err = ''; try { await W.mediaFeed('xxx.9', '', {}); } catch (e) { err = 'hata'; } out.unknown = err || 'boş';
out.once = W.hlOnce([{ id: 'a', title: 'Trabzonspor - Kocaelispor | 16. HAFTA MAÇ ÖZETİ', published: day(1), duration: 376 }, { id: 'b', title: 'Trabzonspor - Kocaelispor - Highlights/Özet | Trendyol Süper Lig', published: day(3), duration: 500, blockedTR: true },
  { id: 'c', title: 'Beşiktaş - Rizespor | Özet', published: day(2), duration: 100, blockedTR: true }, { id: 'd', title: 'Beşiktaş - Rizespor - Highlights/Özet', published: day(3), duration: 90 }, { id: 'e', title: 'Trabzonspor - Kocaelispor | Özet', published: day(150) }, { id: 'f', title: 'Haftanın golleri', published: day(1) }]).map(x => x.id).sort();
out.sides = W.hlFixtureSides('Maç Özeti I Nesine 2. Lig 17. Hafta I Somaspor - GMG Kastamonuspor');
console.log(JSON.stringify(out)); process.exit(0);
