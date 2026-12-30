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
  console.log(slug,'recent:',games.length,'halves:',games.filter(g=>g.ht).length,'keys:',Object.keys(data).join(','));
 }
})().catch(err=>console.log(err.name));
