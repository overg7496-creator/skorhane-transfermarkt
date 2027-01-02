// Yasal belgelerin web sayfaları (2 Oca 2027): Worker'ın kendisi çalıştırılır, ağa çıkılmaz; metin deposu (ASSETS) diskteki public klasörüdür.
// Kullanım: node legal_site.mjs <Worker.js> <çıkış klasörü>
import fs from 'fs'; import os from 'os'; import path from 'path'; import { fileURLToPath } from 'url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..'), dir = process.argv[3];
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skl-')), f = path.join(tmp, 'w.mjs'); fs.copyFileSync(process.argv[2], f);
let net = 0, reads = 0; globalThis.fetch = async () => { net++; return new Response('{}', { status: 503 }); };
const w = (await import(f)).default, ctx = { waitUntil() {}, passThroughOnException() {} };
const assets = broken => ({ fetch: async r => { reads++; const p = path.join(root, 'public', new URL(r.url).pathname); return !broken && fs.existsSync(p) ? new Response(fs.readFileSync(p)) : new Response('yok', { status: 404 }); } });
const get = async (p, env = { ASSETS: assets() }) => { const r = await w.fetch(new Request('https://site.test' + p), env, ctx); return [r, await r.text()]; };
const out = { pages: {} }; fs.mkdirSync(dir, { recursive: true });
// Metin okunamazsa sayfa boş ya da uydurma çıkmaz: 503 ve e-posta adresi.
{ const [r, b] = await get('/kvkk', { ASSETS: assets(true) }); out.broken = { status: r.status, cc: r.headers.get('cache-control'), mail: b.includes('info@skorhane.com') }; }
for (const p of ['kvkk', 'gizlilik', 'kullanici-sozlesmesi', 'hesap-silme']) for (const l of ['tr', 'en']) {
  const url = '/' + p + (l === 'en' ? '?dil=en' : ''), [r, b] = await get(url), g = re => (b.match(re) || [])[1] || '';
  fs.writeFileSync(path.join(dir, p + '-' + l + '.html'), b);
  out.pages[p + '-' + l] = { status: r.status, type: r.headers.get('content-type'), cc: r.headers.get('cache-control'), lang: g(/<html lang="(\w+)"/), title: g(/<title>([^<]*)/), canon: g(/<link rel="canonical" href="([^"]*)"/), alt: [...b.matchAll(/rel="alternate" hreflang="(\w+)" href="([^"]*)"/g)].map(m => m[1] + ' ' + m[2]), noindex: /noindex/.test(b), bytes: b.length,
    switchTo: g(/<a href="([^"]*)" hreflang="\w+" lang="\w+">/), footer: [...b.slice(b.indexOf('class="lgl"')).matchAll(/href="(\/[a-z-]+(?:\?dil=en)?)"/g)].map(m => m[1]), bad: /\bundefined\b|\bNaN\b|\[object|\{eposta\}|\{ad\}|\*\*|belge:/.test(b.replace(/<script[\s\S]*?<\/script>/g, '')) };
}
{ const [r] = await get('/kvkk/ek'); out.extra = r.status; }
{ const [, b] = await get('/sitemap.xml'); out.sitemap = ['kvkk', 'gizlilik', 'kullanici-sozlesmesi', 'hesap-silme'].map(p => b.includes('<loc>https://site.test/' + p + '</loc>')); }
{ const [, b] = await get('/cevrimdisi'); out.otherFooter = ['/kvkk', '/gizlilik', '/kullanici-sozlesmesi', '/hesap-silme', 'mailto:info@skorhane.com'].map(h => b.includes('href="' + h + '"')); out.otherCss = b.includes('.hk-i'); }
out.net = net; out.reads = reads;
console.log(JSON.stringify(out)); process.exit(0);
