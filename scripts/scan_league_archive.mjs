// Madde 25 (19 Ara): PitchAPI kataloğundaki ligler için geçmiş sezon arşivi taraması.
// Canlı Worker'ın herkese açık uçlarını okur (/pitch-league-catalog, /league-history, /league-winners-wd); hiçbir şey yazmaz.
// Kullanım: node scripts/scan_league_archive.mjs [https://skor3.overg7496.workers.dev] > rapor.json
// Çıktı: lig başına sezon sayısı, ilk/son yıl, şampiyon kaynak dağılımı (Transfermarkt/ESPN/Wikidata), Wikidata ile Transfermarkt'ın
// aynı sezon için farklı şampiyon gösterdiği satırlar ve Wikidata sezon yılı kayması (etiket "1959–60" ama yıl 1960) kontrolü.
const BASE = (process.argv[2] || 'https://skor3.overg7496.workers.dev').replace(/\/$/, '');
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function get(path) {
  for (let i = 0; i < 3; i++) {
    try { const r = await fetch(BASE + path + (path.includes('?') ? '&' : '?') + 'scan=' + Date.now(), { signal: AbortSignal.timeout(90000) }); if (r.ok) return await r.json(); if (r.status < 500) return { error: 'HTTP ' + r.status }; } catch (e) { if (i === 2) return { error: String(e.message || e) }; }
    await sleep(2000 * (i + 1));
  }
  return { error: 'tekrar denemeler başarısız' };
}
const norm = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ı/g, 'i').replace(/\b(fc|sk|cf|ac|sc|afc|club|de|futbol|football|calcio|spor|kulubu)\b/g, ' ').replace(/[^a-z0-9]+/g, ' ').trim();
const same = (a, b) => { const x = norm(a), y = norm(b); return !!x && !!y && (x === y || x.includes(y) || y.includes(x)); };
const catalog = await get('/pitch-league-catalog');
const leagues = (catalog.leagues || []).map(l => ({ code: l.code || l.id, name: l.name || l.title || '' })).filter(l => l.code);
const out = { base: BASE, scannedAt: new Date().toISOString(), catalogCount: leagues.length, expected: catalog.expectedCount || null, leagues: [] };
for (const lg of leagues) {
  const h = await get('/league-history?code=' + encodeURIComponent(lg.code)), w = await get('/league-winners-wd?code=' + encodeURIComponent(lg.code));
  const seasons = Array.isArray(h.seasons) ? h.seasons : [];
  const years = seasons.map(s => Number(s.year)).filter(Number.isFinite);
  const src = {}; for (const s of seasons) { const k = s.champion && s.champion.source || 'yok'; src[k] = (src[k] || 0) + 1; }
  const wd = Array.isArray(w.seasons) ? w.seasons : [];
  // Yıl kayması: "1959–60 X" etiketinde başlangıç yılı 1959 olmalı. Etiketteki ilk yıl ile year alanı farklıysa sayılır.
  const shift = wd.filter(s => { const m = String(s.label || '').match(/\b(1[89]\d\d|20\d\d)\s*[–\-\/]\s*(\d{2,4})\b/); return m && Number(m[1]) !== Number(s.year); }).map(s => [s.year, s.label]);
  const byYear = new Map(seasons.map(s => [Number(s.year), s]));
  const conflicts = wd.filter(s => byYear.has(Number(s.year)) && byYear.get(Number(s.year)).champion && s.champion && byYear.get(Number(s.year)).champion.source === 'Transfermarkt' && !same(byYear.get(Number(s.year)).champion.name, s.champion))
    .map(s => ({ year: s.year, transfermarkt: byYear.get(Number(s.year)).champion.name, wikidata: s.champion, label: s.label }));
  // Sürüm 2 (19 Ara): /league-history artık çelişkiyi kendisi işaretler (champion.conflict, Transfermarkt kimliği P7223 ile) ve takvim yılı kaymasını bildirir.
  const marked = seasons.filter(s => s.champion && s.champion.conflict).map(s => ({ year: s.year, transfermarkt: s.champion.name, wikidata: s.champion.conflict.name, label: 'history' }));
  if (marked.length || h.conflicts != null) conflicts.splice(0, conflicts.length, ...marked);
  const status = h.error ? 'hata' : !seasons.length ? 'boş' : seasons.length < 5 ? 'az' : conflicts.length ? 'çelişkili' : 'tamam';
  out.leagues.push({ code: lg.code, name: lg.name, status, seasons: seasons.length, first: years.length ? Math.min(...years) : null, last: years.length ? Math.max(...years) : null,
    sources: src, wikidataSeasons: wd.length, wikidataAdded: h.wikidataAdded || 0, yearShift: shift.slice(0, 5), conflicts: conflicts.slice(0, 10), message: h.message || h.error || '', wdMessage: w.message || w.error || '', tmYearShift: h.tmYearShift || 0, wikidataError: h.wikidataError || '' });
  process.stderr.write(lg.code + ' ' + status + ' ' + seasons.length + '\n');
  await sleep(400);
}
out.summary = out.leagues.reduce((a, l) => (a[l.status] = (a[l.status] || 0) + 1, a), {});
console.log(JSON.stringify(out, null, 1));
