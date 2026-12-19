// Madde 44 (19 Ara canlı): OddsPapi /v4/account üst düzeyde sayaç vermiyor (alanlar: created_at, language_code, language_name,
// customer_segment, subscriptions). Sayaç abonelik nesnesinde aranır; yalnız alan ADLARI saklanır, anahtar/kimlik adları elenir.
// Abonelik içeriği yapay (gerçek iç alan adları henüz canlıda görülmedi). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-opa-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { opQuotaLoad, OP_Q };\n');
let accountUrl = '';
globalThis.fetch = async (u) => { u = String(u); if (u.includes('/v4/account')) { accountUrl = u; return new Response(JSON.stringify({ created_at: '2026-01-01', language_code: 'en', language_name: 'English', customer_segment: 'free', subscriptions: [{ plan_name: 'Free', status: 'active', api_key: 'gizli', subscription_id: 'abc', requests_used: 37, request_limit: 250, period: { start: '2026-12-01', end: '2026-12-31' } }] })); } return new Response('{}', { status: 404 }); };
const w = await import(f);
const kv = new Map();
const env = { ODDSPAPI_KEY: 'test-key', SKORHANE_KV: { get: async k => kv.get(k) || null, put: async (k, v) => { kv.set(k, v); } } };
const q = await w.opQuotaLoad(env);
console.log(JSON.stringify({ used: q.used, providerCount: w.OP_Q.providerCount, fields: w.OP_Q.accountFields, kvMonth: [...kv.entries()].filter(([k]) => k.startsWith('op:m:')).map(([, v]) => v), keyInFields: JSON.stringify(w.OP_Q.accountFields).includes('gizli') }));
