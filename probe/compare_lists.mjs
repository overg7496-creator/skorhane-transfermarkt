// Eski (main) ve yeni Worker aynı gerçek ESPN yanıtlarıyla: her parçadaki maç kimlikleri ve skorlar aynı mı?
const realFetch = globalThis.fetch; const tape = new Map();
globalThis.fetch = async (u, init) => {
  const s = String(u && u.url || u);
  if (/supabase\.co/.test(s)) return new Response('[]', { status: 200, headers: { 'content-type': 'application/json' } });
  if (/api\.pitchapi\.dev|api-sports\.io|sportscore\.com/.test(s)) return new Response('{}', { status: 404 });
  if (!tape.has(s)) { const r = await realFetch(u, init); tape.set(s, { body: await r.text(), status: r.status }); }
  const t = tape.get(s); return new Response(t.body, { status: t.status, headers: { 'content-type': 'application/json' } });
};
const env = {}, ctx = { waitUntil: p => { Promise.resolve(p).catch(() => {}); }, passThroughOnException() {} };
const days = process.argv.slice(4);
const run = async (file, tag) => { const W = (await import(file + '?' + tag)).default; const out = {};
  for (const day of days) for (const part of [...Array(9).keys(), 's']) {
    const j = await (await W.fetch(new Request(`https://x/fixtures?date=${day}&part=${part}` + (part === 's' ? '' : '&size=20')), env, ctx)).json();
    out[day + ':' + part] = (j.response || []).map(m => m.fixture.id + '|' + m.goals.home + '-' + m.goals.away + '|' + m.fixture.status.short).sort();
  } return out; };
const a = await run(process.argv[2], 'old'), b = await run(process.argv[3], 'new');
let total = 0, diff = [];
for (const k of Object.keys(a)) { total += a[k].length; const sa = new Set(a[k]), sb = new Set(b[k]); const onlyA = a[k].filter(x => !sb.has(x)), onlyB = b[k].filter(x => !sa.has(x)); if (onlyA.length || onlyB.length) diff.push({ k, onlyOld: onlyA.slice(0, 5), onlyNew: onlyB.slice(0, 5) }); }
console.log('KARŞILAŞTIRMA: gün', days.join(','), 'eski maç', total, 'yeni maç', Object.values(b).reduce((x, y) => x + y.length, 0), 'fark', JSON.stringify(diff).slice(0, 1500));
const bytes = (re) => [...tape].filter(([k]) => re.test(k)).reduce((x, [, v]) => x + v.body.length, 0);
console.log('ESPN yanıt boyutu: 3 günlük aralık', Math.round(bytes(/dates=\d{8}-\d{8}/) / 1024), 'KB (iki sürümün toplamı içinde)');
