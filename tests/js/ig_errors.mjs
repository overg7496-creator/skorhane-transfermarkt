// Görev 1: Instagram hata sınıflandırması — uygulama düzeyi engel (tüm hesaplar) ile hesap hatası ayrılır. Meta yanıtı sahte.
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
function grab(name) { const i = src.indexOf(name); let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } } return src.slice(i, k + 1); }
let body = null;
globalThis.fetch = async () => ({ ok: false, status: 400, json: async () => body });
const f = new Function('monRecord', 'skTimeout', grab('async function igFetchAccount(') + ';return igFetchAccount;')(() => {}, () => undefined);
const env = { IG_ACCESS_TOKEN: 'EAAtest', IG_USER_ID: '1' };
const run = async b => { body = b; try { await f(env, 'x'); return null; } catch (e) { return { appLevel: e.appLevel, code: e.igCode, msg: e.message }; } };
const out = {
  blocked: await run({ error: { message: 'API access blocked.', type: 'OAuthException', code: 200 } }),
  expired: await run({ error: { message: 'Error validating access token: Session has expired', code: 190 } }),
  badUser: await run({ error: { message: 'Invalid user id', code: 110, error_subcode: 2207013 } }),
  notBusiness: await run({ error: { message: 'Cannot be loaded due to missing permissions or the user is not a business account', code: 100 } })
};
out.tokenNotInMessage = !Object.values(out).some(x => x && /EAAtest/.test(x.msg));
console.log(JSON.stringify(out));
