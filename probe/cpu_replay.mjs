// /fixtures: 1) gerçek ağla yanıtları kaydet, 2) önbelleği boş yeni modülle, ağsız (bellekten) yeniden oynat → yalnız JS CPU.
const realFetch = globalThis.fetch;
const tape = new Map(); let replay = false, hits = 0, miss = 0;
const stub = s => /supabase\.co/.test(s) ? new Response('[]', { status: 200, headers: { 'content-type': 'application/json' } }) : null;
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u);
  const st = stub(s); if (st) return st;
  if (/api\.pitchapi\.dev|api-sports\.io|sportscore\.com/.test(s)) return new Response('{}', { status: 404 });
  if (replay) { const t = tape.get(s); if (t) { hits++; return new Response(t.body, { status: t.status, headers: { 'content-type': 'application/json' } }); } miss++; return new Response('{}', { status: 404 }); }
  const r = await realFetch(u, init); const body = await r.text(); tape.set(s, { body, status: r.status });
  return new Response(body, { status: r.status, headers: { 'content-type': 'application/json' } });
};
const env = {};
const ctx = { waitUntil: p => { Promise.resolve(p).catch(() => {}); }, passThroughOnException() {} };
const day = process.argv[3] || new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10);
const paths = [...Array(9).keys()].map(i => `/fixtures?date=${day}&part=${i}&size=20`).concat([`/fixtures?date=${day}&part=s`]);
const W1 = (await import(process.argv[2] + '?rec')).default;
for (const p of paths) await (await W1.fetch(new Request('https://x' + p), env, ctx)).text();
let bytes = 0; for (const t of tape.values()) bytes += t.body.length;
console.log('kaydedilen yanıt:', tape.size, 'toplam', Math.round(bytes / 1024), 'KB');
replay = true;
for (let round = 0; round < 3; round++) {
  const W = (await import(process.argv[2] + '?r' + round)).default; // boş önbellek
  // ısınma: derleme maliyetini ayrı ölç
  const rows = [];
  for (const p of paths) {
    const c0 = process.cpuUsage(); const r = await W.fetch(new Request('https://x' + p), env, ctx); const txt = await r.text(); const c = process.cpuUsage(c0);
    rows.push([p.replace(/.*part=/, 'part='), Math.round((c.user + c.system) / 100) / 10, txt.length]);
  }
  console.log('tur', round, rows.map(r => r[0] + ':' + r[1] + 'ms').join('  '));
}
// sıcak isolate, önbellek temizlenmiş ama derlenmiş kod: aynı modülde MEM'i boşaltmak için tarih değiştir yok — yeni tur zaten soğuk modül.
console.log('replay hits', hits, 'miss', miss);
// tek tek JSON.parse maliyeti
let pj = 0; const c0 = process.cpuUsage(); for (const t of tape.values()) { try { JSON.parse(t.body); } catch (_) {} } const c = process.cpuUsage(c0);
console.log('tüm kayıtları JSON.parse:', Math.round((c.user + c.system) / 100) / 10, 'ms');
const big = [...tape.entries()].sort((a, b) => b[1].body.length - a[1].body.length).slice(0, 8).map(([k, v]) => Math.round(v.body.length / 1024) + 'KB ' + k.replace(/^https:\/\/[^/]+/, '').slice(0, 90));
console.log(big.join('\n'));
