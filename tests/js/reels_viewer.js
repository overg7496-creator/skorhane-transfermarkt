// Sorun 8 testi: Keşfet > Reels tam ekran oynatıcı. Gerçek akış biçimi (video alanı dolu / boş), oynatılamayan video,
// yalnız sesli (görüntüsüz) video, hızlı geçiş, yüklenirken çıkış. Not: masaüstü Chromium; gerçek Android cihaz testi DEĞİL.
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const file=process.argv[2];const fx=path.join(__dirname,'..','fixtures');
(async()=>{const b=await chromium.launch({args:['--autoplay-policy=no-user-gesture-required']});const pg=await b.newPage({viewport:{width:412,height:860}});
const img='data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="16"><rect width="10" height="16" fill="#3a6"/></svg>');
const post=(i,video)=>({id:'r'+i,account:'acc'+i,name:'Hesap '+i,product:'REELS',type:'VIDEO',time:new Date().toISOString(),image:img,video,permalink:'https://www.instagram.com/reel/AbC'+i+'/',likes:10,comments:1,caption:'Reel '+i});
const feed={posts:[post(0,'https://cdn.test/vid.webm'),post(1,''),post(2,'https://cdn.test/broken.mp4'),post(3,'https://cdn.test/aud.webm')],failed:[]};
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
  if(u.includes('/ig-feed'))return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(feed)});
  if(u.endsWith('/vid.webm'))return r.fulfill({status:200,contentType:'video/webm',body:fs.readFileSync(path.join(fx,'vid.webm'))});
  if(u.endsWith('/aud.webm'))return r.fulfill({status:200,contentType:'video/webm',body:fs.readFileSync(path.join(fx,'aud.webm'))});
  if(u.endsWith('/broken.mp4'))return r.fulfill({status:403,body:'expired'});
  if(u.includes('instagram.com'))return r.fulfill({status:200,contentType:'text/html',body:'<html><body style="background:#000"></body></html>'});
  return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'})});
await pg.goto('file://'+file);await pg.waitForTimeout(400);
await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove()});
await pg.evaluate(()=>window.SKDISCOVER.open());await pg.waitForTimeout(500);
await pg.evaluate(()=>document.querySelector('[data-kd-tab="reels"]').click());await pg.waitForTimeout(200);
const state=i=>pg.evaluate(i=>{const sec=document.querySelectorAll('.rvw-s')[i];if(!sec)return 'yok';const box=sec.querySelector('.rvw-m');const v=box.querySelector('video');const st=box.querySelector('.kd-state');
  return {video:!!v,playing:!!(v&&!v.paused&&v.currentTime>0),revealed:!!box.querySelector('.kd-vwrap.kd-on'),poster:!!box.querySelector('img'),overlay:st?st.className.replace('kd-state ',''):'',err:st&&st.querySelector('b')?st.querySelector('b').textContent:'',noplay:!!box.querySelector('.rvw-noplay'),igLink:!!box.querySelector('a[href*="instagram.com/reel"]')||!!sec.querySelector('.rvw-open')}},i);
const out={};
await pg.evaluate(()=>document.querySelector('[data-kd-reel="0"]').click());await pg.waitForTimeout(2500);
out.valid_video=await state(0);
const goto=async i=>{await pg.evaluate(i=>{const sc=document.querySelector('.rvw-scroll');sc.scrollTop=sc.children[i].offsetTop},i);await pg.waitForTimeout(900)};
await goto(1);out.no_video_url=await state(1);out.prev_unmounted=await pg.evaluate(()=>!document.querySelectorAll('.rvw-s')[0].querySelector('video'));
await pg.evaluate(()=>document.querySelectorAll('.rvw-s')[1].querySelector('[data-kd-embed]').click());await pg.waitForTimeout(400);
out.embed_has_fallback=await pg.evaluate(()=>!!document.querySelectorAll('.rvw-s')[1].querySelector('.rvw-embfallback'));
await goto(2);await pg.waitForTimeout(1200);out.broken_url=await state(2);
await goto(3);await pg.waitForTimeout(5200);out.audio_only=await state(3);
// hızlı geçiş: 0→3→0 arka arkaya, tek video oynamalı
await goto(0);await goto(3);await goto(0);await pg.waitForTimeout(1500);
out.fast_switch_active_videos=await pg.evaluate(()=>document.querySelectorAll('.rvw video').length);
// yüklenirken çıkış
await pg.evaluate(()=>document.querySelector('[data-kd-vclose]').click());await pg.waitForTimeout(200);
out.after_close_videos_in_dom=await pg.evaluate(()=>document.querySelectorAll('video').length);
out.viewer_closed=await pg.evaluate(()=>!document.querySelector('.rvw'));
console.log(JSON.stringify(out));await b.close();})();
