// Optional check of the public team feed. Never save or print provider payloads.
const fs=require('node:fs'),vm=require('node:vm');
vm.runInThisContext(fs.readFileSync('mobile/engine.js','utf8'));
const source=fs.readFileSync('mobile/radar.js','utf8');
vm.runInThisContext(source.slice(source.indexOf('const names='),source.indexOf('function matchID')));
(async()=>{
 for(const slug of ['birmingham-city','cardiff-city']){
  const response=await fetch(ss+'team/?sport=football&slug='+slug+'&limit=30',{signal:AbortSignal.timeout(12000)});
  if(!response.ok){console.log('Team API',response.status);break}
  const data=await response.json();
  const games=past(data,slug,Date.now());
  if(games.length&&/^[a-z0-9]{5,40}$/i.test(games[0].id)){
   const res=await fetch(ss+'match/?sport=football&id='+games[0].id,{signal:AbortSignal.timeout(10000)});
   if(res.ok){
    const m=(await res.json()).match;
    console.log('Full detail:',m.status,m.id===games[0].id,m.home_ht_score!=null&&m.away_ht_score!=null);
   }
  }
  console.log(slug,'recent:',games.length,'halves:',games.filter(g=>g.ht).length,'keys:',Object.keys(data).join(','));
 }
})().catch(err=>console.log(err.name));

// Read-only deployment probe, independent of the deterministic offline tests.
(async()=>{
 const token=require('node:crypto').randomBytes(32).toString('hex');
 const response=await fetch('https://sahalabai.onrender.com/v1/journal',{method:'POST',
 headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
 body:JSON.stringify({keys:['healthcheck']}),signal:AbortSignal.timeout(55000)});
 console.log('Journal read',response.status,response.ok&&(await response.json()).events.length===0);
})().catch(err=>console.log('Journal read',err.name));

async function inspectSchema(path) {
 const res=await fetch(ss+path,{signal:AbortSignal.timeout(12000)});
 const body=await res.json();
 function shape(obj,n=0){
  if(n>4||!obj||typeof obj!=='object')return typeof obj;
  if(Array.isArray(obj))return [shape(obj[0],n+1)];
  return Object.fromEntries(Object.entries(obj).map(([k,v])=>[k,shape(v,n+1)]));
 }
 console.log('schema',path,JSON.stringify(shape(body)).slice(0,1800));
}
inspectSchema('standings/?sport=football&slug=english-premier-league').catch(e=>console.log(e.name));
inspectSchema('football/live/').catch(e=>console.log(e.name));
inspectSchema('fixtures/?sport=football&status=upcoming&limit=2').catch(e=>console.log(e.name));

// Read-only smoke check of the deployed aggregate and the exact mobile pairing logic.
(async()=>{
 const day='2026-12-30',endpoint='https://sahalabai.onrender.com/v1/market/'+day;
 const res=await fetch(endpoint,{signal:AbortSignal.timeout(60000)});
 if(!res.ok)throw Error('status '+res.status);
 const raw=await res.text();
 const scope={Intl,Date,JSON,Map,Set,rev:1,clean,esc:String,fetchRaw:async url=>url===endpoint?raw:'',repaint(){},recordMatch(){}};
 vm.runInNewContext(source.slice(source.indexOf('function marketName'),source.indexOf('function trendBox')),scope);
 const r={home:'Newcastle United',away:'Nottingham Forest',time:Date.parse(day+'T19:30Z')};
 await scope.markets([r],1);
 if(!r.market)throw Error('Missing pair '+JSON.parse(raw).matches.length);
 const html=scope.marketInfo(r,true);
 console.log('Odds audit',JSON.stringify(r.market),html.includes('İY → MS'),scope.marketInfo(r).includes('0-0 → 0-0'));
 const fixtures=await fetch(plan(1,Date.now(),day)[1],{signal:AbortSignal.timeout(12000)});
 if(fixtures.ok){
  const data=await fixtures.json();
  const fixture=data.matches.find(m=>scope.marketName(m.home)==='newcastle'&&scope.marketName(m.away)==='nottmforest');
  console.log('Odds fixture match',!!fixture,fixture?.time);
 }
})().catch(e=>console.log('Odds audit error',e.message.slice(0,70)));
