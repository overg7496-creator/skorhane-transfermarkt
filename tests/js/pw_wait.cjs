// Tarayıcı sınamalarında sayfadaki uzun işin beklenmesi (26 Ara 2026). scripts/run_tests.py bütün node işlemlerine NODE_OPTIONS ile yükler.
// Kök neden: CI'daki Chromium 131, sürücünün DevTools üzerinden beklediği sözü sürerken çöp toplayıcıya verebiliyor: {"code":-32000,"message":"Promise was collected"}
// (GitHub'da ölçüldü: storage_guard.js 45 çalışmada 1). Playwright 1.49 bu hatayı "Execution context was destroyed, most likely because of a navigation" diye yazıyor;
// sayfa hiçbir yere gitmiyor. Bu yüzden eşzamansız iş sayfada başlatılır, sonucu sayfanın kendi değişkeninde durur, sürücü yalnız yoklar.
// Hiçbir sınama atlanmaz ve yinelenmez: bitmeyen iş süre sonunda, iş sürerken yenilenen sayfa hemen, nedenini yazan bir hatayla düşer.
'use strict';
const Module = require('module'), load = Module._load, WAIT = 240e3; let n = 0;
function patchFrame(page) {
  const F = Object.getPrototypeOf(page.mainFrame()); if (F.skWait) return; F.skWait = true; const evaluate = F.evaluate;
  F.evaluate = async function (fn, arg) {
    if (typeof fn !== 'function') return evaluate.call(this, fn, arg);
    const id = '__skJob' + (++n), first = await evaluate.call(this, new Function('x', 'const r=(' + fn + ')(x[1]);if(!r||typeof r.then!=="function")return{v:r};const j=window[x[0]]={};r.then(v=>{j.v=v;j.s=1},e=>{j.e=e;j.s=2});return{wait:1}'), [id, arg]);
    if (!first.wait) return first.v;
    for (let end = Date.now() + WAIT, gap = 4; ; gap = Math.min(25, gap + 3)) {
      const r = await evaluate.call(this, k => { const j = window[k]; if (!j) return { gone: location.href }; if (!j.s) return null; delete window[k]; if (j.s === 2) throw j.e; return { v: j.v }; }, id);
      if (r && r.gone) throw new Error('Sayfa iş sürerken yenilendi: ' + r.gone); if (r) return r.v;
      if (Date.now() > end) throw new Error('Sayfadaki iş ' + WAIT / 1000 + ' saniyede bitmedi: ' + String(fn).slice(0, 160)); await new Promise(res => setTimeout(res, gap));
    }
  };
}
// Sayfa sınıfı dışarı verilmez: ilk açılan sayfadan bulunur ve bir kez sarılır.
const wrap = (object, key, after) => { const P = Object.getPrototypeOf(object), own = P[key], mark = 'skWait_' + key; if (!own || P[mark]) return; P[mark] = true; P[key] = async function (...a) { const r = await own.apply(this, a); after(r); return r; }; };
const context = c => wrap(c, 'newPage', patchFrame), browser = b => { wrap(b, 'newContext', context); wrap(b, 'newPage', patchFrame); };
Module._load = function (request, ...rest) {
  const out = load.call(this, request, ...rest);
  if (/^playwright(?:-core)?$/.test(request) && out && out.chromium) { wrap(out.chromium, 'launch', browser); wrap(out.chromium, 'launchPersistentContext', context); }
  return out;
};
