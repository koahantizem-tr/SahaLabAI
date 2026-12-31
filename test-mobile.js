const assert=require('node:assert/strict');
require('node:vm').runInThisContext(require('node:fs').readFileSync('mobile/engine.js','utf8'));
const now=Date.UTC(2026,11,30,8),raw=plan(1,now).map((_,i)=>i===2?'[]':'{"matches":[]}');
assert.equal(raw.length,19);
const game={team1:'A',team2:'B',date:'2026-12-30',time:'20:00'};
raw[3]=JSON.stringify({matches:[game]});
raw[4]=JSON.stringify({matches:Array(6).fill({...game,date:'2026-05-01',score:{ft:[2,1]}})});
raw[1]=JSON.stringify({matches:[{home:'A FC',away:'B',time:'2026-12-30T20:00:00Z',status:'upcoming'}]});
let rows=board(1,now,raw).matches;
assert.equal(rows.length,1);assert.equal(rows[0].label,'23:00');assert.match(rows[0].summary,/İY —  ·  MS/);
assert.equal(tr(utc('2026-07-01T20:00',1)),'2026-07-01 21:00');
let live={home:'A',away:'B',time:'2026-12-30T07:00:00Z',status:'live',home_score:1,away_score:0,url:'/football/demo1/',id:'demo1',stats:[{label:'Corners',home:0,away:3}]};
let key=board(0,now,[JSON.stringify({matches:[live]})]).matches[0].detail;
assert.equal(report(key,JSON.stringify({match:live})),'Korner  0 – 3');
assert.match(report('demo1|0-0',JSON.stringify({match:live})),/değişti/);
assert.equal(board(1,now,raw.map(()=>'' )).matches.length,0);
const radar=require('node:fs').readFileSync('mobile/radar.js','utf8');
require('node:vm').runInThisContext(radar.slice(radar.indexOf('const names='),radar.indexOf('function matchID')));
assert.equal(analyse({stats:[]}).pressure,null);
const check=(home,away)=>analyse({stats:['Corners','Shots on Target'].map(label=>({label,home,away}))});
assert.equal(check(2,2).next,null);
assert.equal(check(0,5).next,1);
assert.equal(check(5,0).next,0);
assert.equal(check(0,0).pressure,null);
assert.equal(recentForecast([[],[]]),'');
const mock=Array(5).fill({ft:[2,1],ht:null});
assert.match(recentForecast([mock,mock]),/İY —/);
assert.equal(past({matches:[{home_slug:'a',status:'upcoming',time:'2026-10-01T00:00Z'}]},'a',now).length,0);
const cut=(start,stop)=>require('node:vm').runInThisContext(radar.slice(radar.indexOf(start),radar.indexOf(stop)));
cut('function nums','const reviews=');
cut('function assess','function settle');
assert.deepEqual(assess({pick:'1',exact:'2-1'},'2 – 1'),{result:true,exact:true});
assert.deepEqual(assess({next:'2',score:'0-0'},'1-1'),{});
assert.deepEqual(assess({next:'2',score:'0-0'},'1-1',[{home_score:0,away_score:1}]),{next:true});
assert.deepEqual(assess({next:'1',score:'0-0'},'0-0'),{next:false});
cut('function rankMatch','function savePrefs');
const ranks=[{live:true,idx:0},{live:true,idx:1,level:2},{live:true,idx:2,level:3},{live:true,idx:3,level:1}];
assert.deepEqual(ranks.sort(order).map(r=>r.idx),[2,1,3,0]);
assert.equal(ranks.slice(1).sort(order)[0].idx,1);
assert.match(plan(1,now,'2027-01-04')[1],/2027-01-04/);
assert.match(plan(2,now,'2026-12-29')[1],/status=finished/);
const before={score:'1-0',at:now-61000,id:'sample',minute:'14',data:{half:'HT',stats:{'Shots on Target':[1,0],Corners:[2,1]}}};
const match={live:true,label:'15 · 1-0',pressure:44,side:1,stats:{'Shots on Target':[1,2],Corners:[2,2]}};
assert.equal(liveTrend(match,null,now).next,null);
assert.equal(liveTrend(match,before,now).projected,'1-1');
assert.equal(liveTrend({...match,label:'15 · 1-1'},before,now).next,null);
assert.equal(liveTrend({...match,label:'46 · 1-0'},before,now).next,null);
assert.equal(liveTrend({...match,label:'45+2 · 1-0'},{...before,minute:'45'},now).next,null);
assert.equal(liveTrend({...match,label:'90+3 · 1-0'},{...before,minute:'90',data:{...before.data,half:'FT',previousId:'prior',side:1}},now).projected,null);
assert.equal(liveTrend({...match,stats:before.data.stats},before,now).next,null);
assert.equal(liveTrend({...match,stats:{...match.stats,'Shots on Target':[0,2]}},before,now).next,null);
assert.deepEqual(assess({data:{half:'HT',projected:'1-1'}},'2-1',[],'1-1'),{half:true});
assert.deepEqual(assess({data:{half:'HT',projected:'1-1'}},'2-1'),{});
assert.deepEqual(assess({data:{half:'FT',projected:'1-1'}},'2-1'),{liveFT:false});
assert.ok(rows[0].elo[0]>rows[0].elo[1]);
assert.equal(utc('2026-08-23T20:00',3),Date.UTC(2026,7,23,17));
const team={pos:1,p:10,w:8,d:1,l:1,gf:22,ga:7,pts:25,team_slug:'aa'};
const payload={competition_slug:'tr',tables:[{rows:[team,{...team,team_slug:'bb',w:1,l:8,gf:7,ga:22,pts:4,pos:12}]}]};
const table=tablePair(payload,{competitionSlug:'tr',slugs:['aa','bb']});
assert.ok(strength({table})>0);
assert.notEqual(recentForecast([mock,mock],{table}),recentForecast([mock,mock]));
assert.equal(tablePair(payload,{competitionSlug:'tr',slugs:['cc','bb']}),null);
assert.deepEqual(assess({data:{preHT:'0-0'}},'2-0',[],'0-0'),{preHT:true});
const weaker={...match,stats:{'Shots on Target':[1,1],Corners:[2,1]}};
assert.equal(liveTrend(weaker,before,now).next,1);
assert.equal(liveTrend(weaker,before,now).projected,null);
assert.equal(liveTrend(weaker,before,now,{'HT-normal--1':{n:12,hits:0}}).next,null);
const history9=[];
function tick(i,on,away=0,clock=String(50+i),score='1-0'){
 const stats={'Shots on Target':[on,away],Corners:[on,away],'Dangerous Attacks':[on*2,away*2]};
 const row={live:true,label:clock+' · '+score,pressure:68,side:0,stats};
 const t=liveTrend(row,history9[0],now+i*60000,{},history9);
 Object.assign(row,t,{trend:t});rankMatch(row);
 history9.unshift({at:now+i*60000,id:'t'+i,minute:clock,score,data:{stats,...t}});
 return row;
}
assert.equal(tick(0,7).level,0);
for(let i=1;i<=10;i++){
 const r=tick(i,i+7);
 if(i===10){
  assert.equal(r.level,3);
  for(const w of [3,5,10])assert.deepEqual(r.windows[w].totals['Shots on Target'],[w,0]);
 }
}
assert.notEqual(tick(11,17).level,3);
assert.equal(tick(12,17,0,'HT').level,0);
assert.equal(tick(13,18).next,null);
assert.equal(tick(14,20,0,'64','2-0').level,0);
assert.equal(tick(15,22,2,'65','2-0').next,null);
assert.equal(liveTrend({...match,label:'45+ · 1-0'},null,now).critical,true);
assert.equal(board(0,now,[JSON.stringify({matches:[{...live,status_text:'HT'}]})]).matches[0].label,'HT · 1-0');
const enriched=analyse({stats:[{label:'xG',home:'1,56',away:0},{label:'Big chances',home:2,away:'1'},{label:'Pass Accuracy',home:'83%',away:'77%'},{label:'Saves',home:null,away:0},{label:'Corners',home:'',away:1},null]});
assert.deepEqual(enriched.stats,{'Expected Goals':[1.56,0],'Big Chances':[2,1],'Pass Accuracy':[83,77]});
assert.equal(enriched.pressure,null);
function twoWay(score,quiet=false){
 const trail=[];
 for(let n=0;n<=3;n++){
  const stats={'Shots on Target':[n,n],Corners:[n,n],'Dangerous Attacks':[2*n,2*n]};
  if(quiet)stats['Shots on Target']=[0,0];
  const minute=String(59+n),at=now+n*60000;
  const row={live:true,label:minute+' · '+score,stats,pressure:50,side:null};
  const t=liveTrend(row,trail[0],at,{},trail);
  if(n<3)assert.equal(t.overLine,undefined);
  trail.unshift({at,id:'b'+n,minute,score,data:{stats,...t}});
 }
 return trail[0].data;
}
assert.equal(twoWay('1-1').overLine,2.5);
assert.equal(twoWay('2-1').overLine,3.5);
assert.equal(twoWay('0-0').overLine,0.5);
assert.equal(twoWay('1-1',true).overLine,undefined);
assert.deepEqual(assess({source:'engine',data:{overLine:2.5}},'2-1'),{overLine:true});
assert.deepEqual(assess({source:'engine',data:{overLine:2.5}},'1-1'),{overLine:false});
{
 const x=[.45,.3,.25,0,1.5,1.5,1.5,1.2,1.2,1.2,.7,.7,.7,.6,.6,.6];
 const plain=lab14(x,true),next=lab14(x,true,.72);
 assert.deepEqual(plain.ft.p,next.ft.p);
 assert.equal(next.enhanced,true);
 assert.deepEqual(plain,lab14(x,true,null));
 assert.ok(next.ft.over>lab14(x,true,.32).ft.over);
 assert.ok(next.ft.both>0&&next.ft.both<1);
}
{
 const recent=Array.from({length:14},(_,i)=>({date:String(20-i),own:i>=9,ft:[2,1],ht:[1,0]}));
 const sliced=sample18(recent,true);
 assert.equal(sliced.all.length,10);assert.equal(sliced.venue.length,5);
 assert.equal(sliced.venue[4],recent[13]);
 const cells=[{i:1,j:1,side:1},{i:1,j:0,side:0},{i:2,j:1,side:0}];
 assert.equal(representative18(cells,[.58,.15,.27],.7),cells[2]);
 assert.equal(representative18(cells,[.58,.15,.27],.38),cells[1]);
 assert.match(form18([recent,recent]),/İY \d-\d/);
}
