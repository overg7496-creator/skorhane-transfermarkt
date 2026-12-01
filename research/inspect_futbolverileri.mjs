const ORIGIN = "https://www.futbolverileri.com";
const MAX_HTML = 2_500_000;
const MAX_JS = 8_000_000;

async function get(url, maxBytes) {
  try {
    const response = await fetch(url, {
      redirect: "follow",
      headers: {
        "user-agent": "SkorHane-Research/1.0 (public page inspection; contact: project owner)",
        "accept": "text/html,application/javascript,application/json,application/xml,text/plain,*/*"
      },
      signal: AbortSignal.timeout(20000)
    });
    const buffer = await response.arrayBuffer();
    if (buffer.byteLength > maxBytes) {
      return {url, status: response.status, type: response.headers.get("content-type"), tooLarge: buffer.byteLength};
    }
    return {
      url: response.url,
      requested: url,
      status: response.status,
      type: response.headers.get("content-type") || "",
      text: new TextDecoder().decode(buffer)
    };
  } catch (error) {
    return {url, error: String(error && error.message || error)};
  }
}

const htmlPages = [
  ORIGIN + "/tr",
  ORIGIN + "/",
  ORIGIN + "/tr/oyuncu/401923",
  ORIGIN + "/tr/oyuncu/victor-osimhen",
  ORIGIN + "/tr/player/victor-osimhen"
];
const pages = await Promise.all(htmlPages.map(url => get(url, MAX_HTML)));
const meta = pages.map(({url,requested,status,type,error,tooLarge}) => ({url,requested,status,type,error,tooLarge}));
console.log("PAGE_STATUS", JSON.stringify(meta));

const scriptUrls = new Set();
const discoveredLinks = new Set();
const assetRx = /(?:src|href)=["']([^"'<>]+)["']/gi;
for (const page of pages) {
  if (!page.text) continue;
  for (const match of page.text.matchAll(assetRx)) {
    let value = match[1].replace(/&amp;/g, "&");
    if (/^(?:javascript:|mailto:|tel:|#)/i.test(value)) continue;
    try {
      const url = new URL(value, page.url);
      if (url.origin !== ORIGIN) continue;
      if (/\.m?js(?:[?#]|$)/i.test(url.pathname)) scriptUrls.add(url.href);
      if (/(?:player|oyuncu|api|stat|search|league|squad)/i.test(url.pathname + url.search)) discoveredLinks.add(url.href);
    } catch {}
  }
}
for (const page of pages) {
  if (!page.text) continue;
  const inlineRx = /<script\b[^>]*>([\s\S]*?)<\/script>/gi;
  for (const match of page.text.matchAll(inlineRx)) {
    const body = match[1] || "";
    if (!body.includes("_cf_chl_opt") && /(?:player|oyuncu|statistics|api\/|graphql)/i.test(body)) {
      console.log("INLINE_SCRIPT_MATCH", body.slice(0, 5000).replace(/\s+/g, " "));
    }
  }
}

const staticUrls = [
  ORIGIN + "/robots.txt",
  ORIGIN + "/sitemap.xml",
  ORIGIN + "/sitemap_index.xml",
  ORIGIN + "/tr/sitemap.xml"
];
const staticResults = await Promise.all(staticUrls.map(url => get(url, 1_000_000)));
console.log("STATIC_STATUS", JSON.stringify(staticResults.map(({url,requested,status,type,error}) => ({url,requested,status,type,error}))));
const robots = staticResults.find(item => item.requested && item.requested.endsWith("/robots.txt"));
if (robots && robots.text) console.log("ROBOTS_BODY", robots.text.slice(0, 5000));
for (const item of staticResults) {
  if (!item.text) continue;
  const locRx = /<loc>([^<]+)<\/loc>/gi;
  for (const match of item.text.matchAll(locRx)) {
    if (/(?:player|oyuncu)/i.test(match[1])) discoveredLinks.add(match[1]);
  }
  if (item.requested?.endsWith("/robots.txt")) {
    const sitemapRx = /^Sitemap:\s*(.+)$/gim;
    for (const match of item.text.matchAll(sitemapRx)) staticUrls.push(match[1].trim());
  }
}

console.log("DISCOVERED_LINKS", JSON.stringify([...discoveredLinks].slice(0,300)));
console.log("SCRIPT_COUNT", scriptUrls.size);
const scripts = await Promise.all([...scriptUrls].slice(0,35).map(url => get(url, MAX_JS)));
const findings = new Map();
const patterns = [
  /https?:\\?\/\\?\/[^"'\s<>]{1,500}/gi,
  /["']([^"'\n]{0,180}(?:\/api\/|graphql|player|oyuncu|statistics|stats|matches|transfer|market.?value)[^"'\n]{0,180})["']/gi,
  /(?:fetch|axios\.(?:get|post)|\.get)\s*\(\s*["'`]([^"'`]{1,500})/gi
];
for (const item of scripts) {
  if (!item.text) continue;
  for (const pattern of patterns) {
    for (const match of item.text.matchAll(pattern)) {
      const value = match[1] || match[0];
      if (/(?:api|graphql|player|oyuncu|stat|match|transfer|market.?value)/i.test(value)) {
        const key = value.slice(0,600);
        findings.set(key, (findings.get(key) || 0) + 1);
      }
    }
  }
}
console.log("SCRIPT_STATUS", JSON.stringify(scripts.map(({url,status,type,error,tooLarge}) => ({url,status,type,error,tooLarge}))));
console.log("API_ROUTE_CANDIDATES", JSON.stringify([...findings.entries()].sort((a,b)=>b[1]-a[1]).slice(0,600)));
