// Madde 9: maç önü eksik nedenleri tamamen Türkçe (gerçek tm_injuries nedenlerinden örnekler). Masaüstü Chromium, ağ yok.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(()=>{
    const samples=['hamstring injury','muscular problems','corona virus','minor knock','dead leg','injury to the ankle','torn lateral ankle ligament','broken nose bone','inflammation of pubic bone','torn muscle fiber in the adductor area','bruise on ankle','metatarsal fracture','tear of the lateral meniscus','unknown injury','ill','Yellow card suspension','Red card suspension','Coach\'s decision','some totally new english thing','suspended for 2 matches','Sakatlık'];
    const res={};for(const s of samples)res[s]=trAbsenceReason(s);
    const m={fixture:{id:'x',status:{short:'NS'}},teams:{home:{name:'A'},away:{name:'B'}}};
    const html=matchPreMatchAvailabilityHTML(m,{absences:{available:true,home:[{name:'P1',reason:'some unknown english text',status:'suspended'}],away:[{name:'P2',reason:'hamstring injury',status:'injured'}]}});
    return {res,html:html.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ')};
  });
  console.log(JSON.stringify(out));await b.close();
})();
