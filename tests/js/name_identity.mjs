// Ad/kimlik eşleştirme: Türkçe ı/İ ve ø/ł gibi harfler, aynı adlı farklı oyuncular, isimle bulunan Pitch satırlarında tek kimlik.
// Worker'ın geçici bir kopyası iç fonksiyonları dışa aktaracak şekilde yüklenir (ağ yok).
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skn-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { selectPlayerCandidate, playerCandidateScore, pitchPickSinglePlayer, pitchNorm, nkp, pitchTeamTextNorm };\n');
globalThis.fetch=async()=>new Response('{}',{status:200});
const w=await import(f);
const out={};
out.norm=[w.pitchNorm('Fıratcan Üzüm'),w.pitchNorm('Martin Ødegaard'),w.pitchNorm('İrfan Can Kahveci'),w.nkp('Barış Alper Yılmaz'),w.pitchTeamTextNorm('Kasımpaşa')];
const firat=[{name:'Fıratcan Üzüm',tm:'508994',team:'Genclerbirligi Ankara',pos:'Defensive Midfield'}];
out.firat=(w.selectPlayerCandidate(firat,'Firatcan Üzüm','Gençlerbirliği','')||{}).tm||null;
const twins=[{name:'Ousmane Diabaté',tm:'1',team:'Genclerbirligi Ankara'},{name:'Ousmane Diabate',tm:'2',team:'Some Other FC'}];
out.twinsWithTeam=(w.selectPlayerCandidate(twins,'Ousmane Diabate','Gençlerbirliği','')||{}).tm||null;
out.twinsNoTeam=(w.selectPlayerCandidate(twins,'Ousmane Diabate','','')||{}).tm||null;
const row=(pid,tid,home,away,date,code)=>({line:[pid,'Ousmane Diabate',tid],home,away,played_at:date,league_code:code});
const G={id:'t_g',name:'Gençlerbirliği'},K={id:'t_k',name:'Kocaelispor'},X={id:'t_x',name:'Lorient'},Y={id:'t_y',name:'Brest'};
const rows=[row('p_A','t_g',G,K,'2026-12-10','tur.1'),row('p_B','t_x',X,Y,'2026-12-12','fra.1'),row('p_A','t_g',K,G,'2026-12-03','tur.1'),row('p_B','t_x',Y,X,'2026-12-05','fra.1')];
out.pickByTeam=[...new Set(w.pitchPickSinglePlayer(rows,'Gençlerbirliği','').map(r=>r.line[0]))];
out.pickByLeague=[...new Set(w.pitchPickSinglePlayer(rows,'','fra.1').map(r=>r.line[0]))];
out.pickNewest=[...new Set(w.pitchPickSinglePlayer(rows,'','').map(r=>r.line[0]))];
out.singlePidKept=w.pitchPickSinglePlayer(rows.filter(r=>r.line[0]==='p_A'),'Lorient','').length;
console.log(JSON.stringify(out));
