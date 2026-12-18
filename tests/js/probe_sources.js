// Teşhis: ESPN scoreboard "details" kırmızı kart alanları ve SportScore liste alan adları (yalnız okuma, kart alanı var mı?).
(async()=>{
  const out={};
  try{
    const j=await (await fetch('https://site.api.espn.com/apis/site/v2/sports/soccer/tur.1/scoreboard?dates=20261214')).json();
    out.espn=(j.events||[]).map(e=>{const c=e.competitions[0];return {name:e.shortName,details:(c.details||[]).map(d=>({t:d.type&&d.type.text,red:d.redCard,yel:d.yellowCard,team:d.team&&d.team.id,clock:d.clock&&d.clock.displayValue,ath:(d.athletesInvolved||[]).length}))}}).slice(0,9);
  }catch(e){out.espnErr=String(e)}
  try{
    const j=await (await fetch('https://sportscore.com/api/v1/fixtures/?sport=football&date=2026-12-14&status=finished&limit=5')).json();
    out.ssKeys=Object.keys((j.matches||[])[0]||{});out.ssSample=(j.matches||[]).slice(0,2);
  }catch(e){out.ssErr=String(e)}
  console.log(JSON.stringify(out));
})();
