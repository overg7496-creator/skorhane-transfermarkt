// Teşhis: Wikipedia "Honours" ayrıştırıcısı gerçek sayfalarda (yalnız okuma).
function wikiHonoursParse(html) {
  const strip = v => String(v || "").replace(/<sup[\s\S]*?<\/sup>/g, "").replace(/<style[\s\S]*?<\/style>/g, "").replace(/<[^>]+>/g, "").replace(/&nbsp;|&#160;/g, " ").replace(/&amp;/g, "&").replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/\[\d+\]/g, "").replace(/\s+/g, " ").trim();
  const groups = []; let role = "", group = "", cur = null;
  const re = /<h([2-5])[^>]*>([\s\S]*?)<\/h\1>|<p>\s*<b>([\s\S]*?)<\/b>\s*<\/p>|<dt>([\s\S]*?)<\/dt>|<li>([\s\S]*?)<\/li>/g;
  let m;
  while ((m = re.exec(html))) {
    if (m[2] != null) { const t = strip(m[2]); if (/manag|coach|head coach|teknik/i.test(t)) role = "manager"; else if (/player|playing|oyuncu/i.test(t)) role = "player"; else if (/individual|bireysel/i.test(t)) { group = "Individual"; cur = null; continue; } group = ""; cur = null; continue; }
    const g = m[3] != null ? strip(m[3]) : m[4] != null ? strip(m[4]) : null;
    if (g != null) { group = g.replace(/:$/, ""); cur = null; continue; }
    const li = strip(m[5].replace(/<ul[\s\S]*$/, ""));
    if (!li || li.length > 220) continue;
    const ci = li.indexOf(":");
    const title = (ci > 0 ? li.slice(0, ci) : li.replace(/[\d–\-, ]+$/, "")).trim();
    const tail = ci > 0 ? li.slice(ci + 1) : li.slice(title.length);
    const years = (tail.match(/\b(?:18|19|20)\d{2}(?:\s*[–-]\s*(?:\d{2}|\d{4}))?\b/g) || []).map(x => x.replace(/\s+/g, ""));
    if (!title || title.length < 3) continue;
    const individual = /individual|orders|decorations|bireysel|records/i.test(group);
    if (!cur || cur.group !== group || cur.role !== role) { cur = { role: role || "unknown", group, individual, items: [] }; groups.push(cur); }
    cur.items.push({ title, years, ...(years.length ? {} : { note: tail.trim().slice(0, 80) }) });
  }
  return groups.filter(g => g.items.length).slice(0, 30).map(g => ({ ...g, items: g.items.slice(0, 40) }));
}

(async()=>{
  const out={};
  for(const t of ['Okan Buruk','Pep Guardiola','José Mourinho','Fatih Terim','Carlo Ancelotti','Jorge Jesus']){
    const base='https://en.wikipedia.org/w/api.php?format=json&origin=*&action=parse&redirects=1&page='+encodeURIComponent(t.replace(/ /g,'_'));
    const sj=await (await fetch(base+'&prop=sections',{headers:{'User-Agent':'SkorHane-diagnostic/1.0'}})).json();
    const secs=(sj.parse&&sj.parse.sections)||[];
    const sec=secs.find(x=>/^honou?rs$/i.test(String(x.line||'').trim()))||secs.find(x=>/honou?rs/i.test(String(x.line||'')));
    if(!sec){out[t]='no section';continue}
    const hj=await (await fetch(base+'&prop=text&disableeditsection=1&section='+sec.index,{headers:{'User-Agent':'SkorHane-diagnostic/1.0'}})).json();
    const html=String(hj.parse.text['*']||'');
    const g=wikiHonoursParse(html);
    out[t]=g.map(x=>({role:x.role,group:x.group,ind:x.individual,n:x.items.length,first:x.items.slice(0,3).map(i=>i.title+' '+i.years.join(','))}));
  }
  console.log(JSON.stringify(out));
})();
