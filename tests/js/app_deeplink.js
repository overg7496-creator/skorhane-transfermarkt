// Web sitesinden uygulamaya derin bağlantı (19 Ara, Aşama 3): /?ac=… uygulamanın doğru ekranını açar, adres temizlenir.
const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
const start=src.indexOf('const DEEP_LINK=');const end=src.indexOf('renderDates();renderTabs();load();loadLeagueLogos();',start);
if(start<0||end<0)throw new Error('derin bağlantı kodu yok');
const code=src.slice(start,end);
function run(search,data){
  const calls=[];let replaced='';
  const env={location:{search,pathname:'/'},history:{state:null,replaceState:(s,t,u)=>{replaced=u}},state:{date:new Date('2026-12-20T12:00'),data:data||[]},
    openLeague:(n,c)=>calls.push(['lig',c]),openPlayer:it=>calls.push(['oyuncu',it.name,it.tm]),openTeam:k=>calls.push(['takim',JSON.parse(k)[1],JSON.parse(k)[3]]),
    openRefereeProfile:it=>calls.push(['hakem',it.name,it.qid]),openHub:p=>calls.push(['merkez',p]),openSearch:()=>calls.push(['ara']),openMatch:id=>calls.push(['mac',id]),
    currentTeamSeason:()=>2026,setTimeout:(f)=>f()};
  const f=new Function(...Object.keys(env),code+'\nhandleDeepLink();return {day:state.date.toISOString().slice(0,10)};');
  const r=f(...Object.values(env));return {calls,replaced,day:r.day};
}
const out={
  lig:run('?ac=lig&kod=tur.1'),
  oyuncu:run('?ac=oyuncu&tm=401923&ad=Victor%20Osimhen'),
  takim:run('?ac=takim&kod=tur.1&ad=Galatasaray'),
  hakem:run('?ac=hakem&ad=Halil%20Umut%20Meler&qid=Q56745574'),
  merkez:run('?ac=merkez&s=fifa'),
  mac:run('?ac=mac&id=p%3Am_0sT8gu&t=2026-12-19',[{fixture:{id:'p:m_0sT8gu'}}]),
  bad:run('?ac=lig&kod=%3Cscript%3E'),
  none:run(''),
};
console.log(JSON.stringify(out));
