// Kupa ve ödül adlarının Türkçesi: sayfadaki çeviri bloğu (HON-TR) tarayıcısız çalışır. Adlar 311 gerçek oyuncu ve 30 teknik direktör sayfasından.
// Çalıştırma: node honour_titles.mjs <index.html> <honour_titles.json> → son satırda JSON { ad: [çeviri, ekrandaki metin, İngilizce kaldı mı] }
import fs from 'node:fs'; import vm from 'node:vm';
const h = fs.readFileSync(process.argv[2], 'utf8'), one = re => re.exec(h)[0], blk = h.slice(h.indexOf('/*HON-TR-START*/'), h.indexOf('/*HON-TR-END*/'));
const ctx = vm.createContext({ console }); vm.runInContext(one(/const CT=\{[\s\S]*?\};\n/) + one(/const ADJ=\{.*\};\n/) + blk + ';globalThis.T={honourTitleTR,honourTitleTRSafe,honourHasEnglish};', ctx);
const out = {}; for (const n of JSON.parse(fs.readFileSync(process.argv[3], 'utf8')).titles) { const v = ctx.T.honourTitleTR(n); out[n] = [v, ctx.T.honourTitleTRSafe(n, 'individual'), ctx.T.honourHasEnglish(v)]; }
console.log(JSON.stringify(out));
