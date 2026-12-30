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
 console.log('Private journal',response.status===403);
})().catch(err=>console.log('Private journal',err.name));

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

(async()=>{
 const token=require('node:crypto').randomBytes(32).toString('hex');
 for(const op of ['status','list']){
 const r=await fetch('https://sahalabai.onrender.com/v1/journal',{method:'POST',
 headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
 body:JSON.stringify({access:{op}}),signal:AbortSignal.timeout(55000)});
 console.log('License probe',op,r.status,(await r.json()).error);
 }
})().catch(e=>console.log(e.name));
(async()=>{
 const host='https://sahalabai.onrender.com';
 for (const path of ['/archive','/v1/market/2026-12-30']){
  const res=await fetch(host+path,{signal:AbortSignal.timeout(25000)});
  console.log('Private route',path,res.status);
 }
})().catch(e=>console.log(e.name));
