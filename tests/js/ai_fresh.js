// Sorun 4 testi: AI ekranı her açılışta temiz; eski sohbet silinmez, istenirse "Son sohbete dön" ile açılır; ilk mesaj yeni sohbet açar.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage();
const calls=[],upto=(f,ms=15000)=>pg.waitForFunction(f,null,{timeout:ms,polling:40}).then(()=>true,()=>false);
await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
  let body={};const post=r.request().postData();let j={};try{j=JSON.parse(post||'{}')}catch(_){}
  if(j.action){calls.push(j.action+(j.action==='chat'||j.action==='messages'?':'+(j.conversation_id||'∅'):''));
    if(j.action==='session')body={session_token:'tok'};
    else if(j.action==='preferences')body={preferences:{answer_length:'auto'}};
    else if(j.action==='messages')body={messages:[{id:'m1',role:'user',content:'ESKİ SORU: Arda Güler kaç gol attı?'},{id:'m2',role:'assistant',content:'ESKİ CEVAP'}]};
    else if(j.action==='new')body={conversation:{id:'conv-new'}};
    else if(j.action==='chat')body={reply:'Yeni cevap',conversation_id:'conv-2',assistant_message_id:'a1'};
  }
  return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)})});
await pg.goto('file://'+file);await upto(()=>window.SkorHaneAIClient&&window.SkorHaneAIClient.open);
await pg.evaluate(()=>{localStorage.setItem('skorhane.ai.activeThread.v1',JSON.stringify({id:'conv-old',scopeKey:'main'}))});
await pg.evaluate(()=>{try{cur=null}catch(_){};return window.SkorHaneAIClient.open()});await upto(()=>document.querySelector('#skAiMessages .sk-ai-resume'));
const out={};
out.open_text_has_old=await pg.evaluate(()=>document.getElementById('skAiMessages').textContent.includes('ESKİ'));
out.resume_button=await pg.evaluate(()=>!!document.querySelector('.sk-ai-resume'));
out.calls_after_open=calls.slice();
await pg.evaluate(()=>window.SkorHaneAIClient.send('Yeni soru'));await upto(()=>document.getElementById('skAiMessages').textContent.includes('Yeni cevap'));
out.chat_call=calls.filter(c=>c.startsWith('chat'));
out.after_send_has_old=await pg.evaluate(()=>document.getElementById('skAiMessages').textContent.includes('ESKİ'));
await pg.evaluate(()=>window.SkorHaneAIClient.close());await pg.evaluate(()=>window.SkorHaneAIClient.open());await upto(()=>document.querySelector('#skAiMessages .sk-ai-resume'));
out.reopen_has_old=await pg.evaluate(()=>document.getElementById('skAiMessages').textContent.includes('Yeni cevap')||document.getElementById('skAiMessages').textContent.includes('ESKİ'));
const r=await pg.$('.sk-ai-resume');if(r){await pg.evaluate(()=>document.querySelector('.sk-ai-resume').click());await upto(()=>document.getElementById('skAiMessages').textContent.includes('ESKİ'))}
out.resume_loads=await pg.evaluate(()=>document.getElementById('skAiMessages').textContent.includes('ESKİ'));
out.messages_calls=calls.filter(c=>c.startsWith('messages'));
console.log(JSON.stringify(out));await b.close();})();
