// Pure offline calculations. All request URLs are derived here, never from the feed.
var ss='https://sportscore.com/api/v1/', of='https://github.com/openfootball/football.json';
var zones={en:0,pt:0,de:1,nl:1,es:1,it:1,fr:1,tr:3};
function pad(n){return ('0'+n).slice(-2)}
function tr(t){
 var d=new Date(t+10800000);
 return d.getUTCFullYear()+'-'+pad(d.getUTCMonth()+1)+'-'+pad(d.getUTCDate())+' '+pad(d.getUTCHours())+':'+pad(d.getUTCMinutes());
}
function plan(tab,now,date){
 if(tab===0)return [ss+'football/live/'];
 var t=date?utc(date+'T12:00Z'):now+(tab-1)*86400000,d=tr(t),y=+d.slice(0,4)-(Number(d.slice(5,7))<7?1:0);
 var urls=[t-86400000,t].map(function(ms){return ss+'fixtures/?sport=football&date='+tr(ms).slice(0,10)+(tab===2?'&status=finished':'&status=upcoming')+'&limit=200'});
 urls.push('https://api.openligadb.de/getmatchdata/bl1/'+y);
 Object.keys(zones).forEach(function(c){
  [y,y-1].forEach(function(a){urls.push('https://raw.githubusercontent.com/openfootball/football.json/master/'+a+'-'+pad(a+1)+'/'+c+'.1.json')});
 });
 return urls;
}
function utc(s,zone){
 var m=/^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)/.exec(s);
 if(!m)return NaN;
 var y=+m[1],t=Date.UTC(y,+m[2]-1,+m[3],+m[4],+m[5]);
 if(zone==null){
  var z=/([+-])(\d\d):?(\d\d)$/.exec(s);
  return z?t-(z[1]==='+'?1:-1)*(60*Number(z[2])+Number(z[3]))*60000:t;
 }
 function sunday(month){var last=Date.UTC(y,month,0,1);return last-new Date(last).getUTCDay()*86400000}
 if(zone===3)return t-10800000;
 t-=zone*3600000;
 return t-(t>=sunday(3)&&t<sunday(10)?3600000:0);
}
function predict(home,away,history,context){
 function model(phase){
  var games=history.filter(function(g){
   var p=g.score&&g.score[phase];
   return Array.isArray(p)&&p.length===2&&p.every(function(n){return typeof n==='number'&&n>=0&&n%1===0});
  });
  var a=games.filter(function(g){return g.team1===home}).slice(-10);
  var b=games.filter(function(g){return g.team2===away}).slice(-10);
  if(Math.min(a.length,b.length)<5)return null;
  function dist(k){
   function sum(r){return r.reduce(function(v,g){return v+g.score[phase][k]},0)}
   var avg=sum(games)/games.length;
   function sm(r){return (sum(r)+8*avg)/(r.length+8)}
   var rate=avg?sm(a)*sm(b)/avg*Math.exp((k?-1:1)*strength(context)):0,p=[Math.exp(-rate)];
   for(var i=1;i<=30;i++)p.push(p[i-1]*rate/i);
   return p;
  }
  var p=dist(0),q=dist(1),best=-1,res={prob:[0,0,0],over:0,both:0};
  p.forEach(function(x,i){q.forEach(function(y,j){
   var w=x*y;
   if(w>best){best=w;res.score=i+'-'+j}
   res.prob[i>j?0:i===j?1:2]+=w;
   if(i+j>=3)res.over+=w;
   if(i*j)res.both+=w;
  })});
  return res;
 }
 var f=model('ft');if(!f)return '';
 var h=model('ht');
 adjust14(home,away,history,context,f,h);
 if(context?.model14&&context.model14!=='ht14')context.base18=f;
 function pct(x){return '%'+Math.round(100*x)}
 return 'İY '+(h?h.score:'—')+'  ·  MS '+f.score+'\n1/X/2  '+f.prob.map(pct).join(' / ')+'\n3+ gol '+pct(f.over)+'  ·  İki takım gol '+pct(f.both);
}
function clean(s){return s.toLowerCase().replace(/\b(fc|afc|cf|sl|sk|ac|sc|fk|club)\b/g,'').replace(/utd/g,'united').replace(/[ .-]/g,'')}
function board(tab,now,raw,date,defer=false){
 var day=date||tr(now+(tab-1)*86400000).slice(0,10),history=tab===2,all=[],seen={},feeds=[];
 function add(h,a,l,t,src,url,summary,live,meta){
  if(!h||!a||!isFinite(t)||(!live&&((!history&&t<=now)||tr(t).slice(0,10)!==day)))return;
  var key=t+'|'+clean(h)+'|'+clean(a),old=seen[key];
  if(old){
   if(summary)old.summary=summary;
   if(old.sources.indexOf(src)<0)old.sources.push(src);
   return;
  }
  var row={home:h,away:a,league:l||'',label:tr(t).slice(-5),time:t,summary:summary||'',url:url,sources:[src]};
  if(live){
   var score=live.home_score==null||live.away_score==null?'–':live.home_score+'-'+live.away_score;
   row.label=(/^(ht|half[ -]?time|break|devre)$/i.test(live.status_text||'')?'HT':live.live_minute||live.status_text||'Canlı')+' · '+score;
   var id=url.replace(/\/+$/,'').split('/').pop();
   if(/^[a-z0-9]{5,40}$/i.test(id))row.detail=id+'|'+score;
  }
  if(history)row.final=meta&&meta.home_score!=null&&meta.away_score!=null?meta.home_score+' – '+meta.away_score:'—';
  if(meta){row.competitionSlug=meta.competition_slug;row.slugs=[meta.home_slug,meta.away_slug];row.country=meta.country;row.logos=[meta.home_logo,meta.away_logo]}
  seen[key]=row;all.push(row);
 }
 var data=raw.map(function(s,i){
  var r=null;
  try{var v=JSON.parse(s);r=i===2?v:v.matches;if(!Array.isArray(r))r=null}catch(e){}
  feeds.push({source:i<2?'SportScore':i===2?'OpenLigaDB':'OpenFootball',error:r?'':'erişilemedi'});
  return r||[];
 });
 data.slice(0,2).forEach(function(rows){rows.forEach(function(m){
  if(m.status!==(history?'finished':tab?'upcoming':'live'))return;
  add(m.home,m.away,m.competition,utc(m.time),'SportScore','https://sportscore.com/'+String(m.url||'').replace(/^\/+/,''),'',tab?null:m,m);
 })});
 if(tab){
  Object.keys(zones).forEach(function(c,k){
   var current=data[3+2*k],past=data[4+2*k].concat(current).filter(function(m){return m.date<tr(now).slice(0,10)&&m.score}).sort(function(a,b){return a.date<b.date?-1:a.date>b.date?1:0});
   const rating=leagueElo(past);
   current.forEach(function(m){
    if(!m.time||!!(m.score&&m.score.ft)!==history)return;
    var t=utc(m.date+'T'+m.time,zones[c]);if(history&&t>now||(!history&&t<=now)||tr(t).slice(0,10)!==day)return;
    const context={elo:[rating(m.team1),rating(m.team2)]};
    const games=past.filter(g=>g.date<m.date);
    add(m.team1,m.team2,({tr:'Süper Lig',en:'Premier League',it:'Serie A',fr:'Ligue 1',pt:'Primeira Liga',de:'Bundesliga',nl:'Eredivisie',es:'La Liga'})[c],t,'OpenFootball',of,history||defer?'':predict(m.team1,m.team2,games,context),null,history?{home_score:m.score.ft[0],away_score:m.score.ft[1]}:null);
    const fixture=seen[t+'|'+clean(m.team1)+'|'+clean(m.team2)];
    if(fixture&&!history){
     fixture.elo=context.elo;
     fixture.openForm=[m.team1,m.team2].map(team=>games.filter(g=>[g.team1,g.team2].includes(team)&&Array.isArray(g.score?.ft)).slice(-30).reverse().map(g=>{
      const own=g.team1===team;
      const pair=p=>p?.length===2&&p.every(Number.isInteger)?(own?p:p.slice().reverse()):null;
      return {ft:pair(g.score.ft),ht:pair(g.score.ht),date:g.date,op:own?g.team2:g.team1,own,src:'OpenFootball'};
     }).filter(g=>g.ft));
     fixture.recalculate=()=>predict(m.team1,m.team2,games,fixture);
    }
   });
  });
  data[2].forEach(function(m){if(!history&&!m.matchIsFinished&&m.team1&&m.team2)add(m.team1.teamName,m.team2.teamName,m.leagueName,utc(m.matchDateTimeUTC),'OpenLigaDB','https://www.openligadb.de/')});
 }
 return {matches:all.sort(function(a,b){return a.time-b.time}),feeds:feeds,partial:feeds.some(function(f){return f.error!==''})||data.slice(0,2).some(function(a){return a.length>=200})};
}
function report(key,raw){
 var m=JSON.parse(raw).match,parts=key.split('|');
 if(!m||m.id!==parts[0]||m.status!=='live'||m.home_score+'-'+m.away_score!==parts[1])return 'Durum değişti. Listeyi yenileyin.';
 var labels={'Shots on Target':'İsabet','Shots off Target':'İsabetsiz','Corners':'Korner','Dangerous Attacks':'Tehlikeli atak','Ball Possession':'Top %','Expected Goals':'xG','Total Shots':'Şut','Red Cards':'Kırmızı kart'};
 var lines=[],shots;
 (m.stats||[]).forEach(function(x){
  if(!Object.prototype.hasOwnProperty.call(labels,x.label)||typeof x.home!=='number'||typeof x.away!=='number')return;
  lines.push(labels[x.label]+'  '+x.home+' – '+x.away);
  if(x.label==='Shots on Target')shots=x.home-x.away;
 });
 if(shots)lines.push('İsabetli şutta '+(shots>0?'ev sahibi':'deplasman')+' '+Math.abs(shots)+' farkla önde.');
 return lines.join('\n')||'İstatistik yok';
}
function run(input){
 var a=JSON.parse(input);
 if(a.key)return JSON.stringify({summary:report(a.key,a.raw)});
 return JSON.stringify(a.raw?board(a.tab,a.now,a.raw):plan(a.tab,a.now));
}

// Local league Elo, chronological finished fixtures only. Not an external rating.
function leagueElo(games){
 const map=new Map();
 for(const g of games){
  const ft=g.score?.ft;
  if(!g.team1||!g.team2||!Array.isArray(ft)||ft.length!==2||!ft.every(Number.isInteger))continue;
  const [a,b]=[g.team1,g.team2].map(name=>map.get(name)||{elo:1500,n:0});
  const step=20*((Math.sign(ft[0]-ft[1])+1)/2-1/(1+10**((b.elo-a.elo-55)/400)));
  map.set(g.team1,{elo:a.elo+step,n:a.n+1});map.set(g.team2,{elo:b.elo-step,n:b.n+1});
 }
 return name=>{const team=map.get(name);return team?.n>=5?Math.round(team.elo):null};
}
function tablePair(payload,r){
 if(!r.competitionSlug||payload.competition_slug!==r.competitionSlug||!r.slugs?.every(Boolean))return null;
 const pairs=[];
 for(const t of payload.tables||[]){
  if(!Array.isArray(t.rows))continue;
  const pair=r.slugs.map(slug=>t.rows.find(v=>v.team_slug===slug));
  const keys=['pos','p','w','d','l','gf','ga','pts'];
  if(pair.every(x=>x&&keys.every(k=>Number.isInteger(x[k]))&&x.pos>0&&x.p>0&&x.p===x.w+x.d+x.l&&x.gf>=0&&x.ga>=0)){
   const valid=t.rows.filter(x=>keys.every(k=>Number.isInteger(x[k]))&&x.p>0&&x.w+x.d+x.l===x.p);
   const played=valid.reduce((a,x)=>a+x.p,0);
   if(!r.profile&&valid.length===t.rows.length&&valid.length>=4&&played>=20){
    const goals=valid.reduce((a,x)=>a+x.gf,0);
    const conceded=valid.reduce((a,x)=>a+x.ga,0);
    if(goals===conceded)r.tableProfile={n:played/2,mean:2*goals/played,draw:valid.reduce((a,x)=>a+x.d,0)/played};
   }
   pairs.push(pair.map(x=>Object.fromEntries(keys.map(k=>[k,x[k]]))));
  }
 }
 if(pairs.length!==1)r.tableProfile=null;
 return pairs.length===1?pairs[0]:null;
}
function strength(context){
 if(!context)return 0;
 const {table,elo}=context;
 let shift=0;
 if(table){
  const value=t=>(t.pts+0.5*(t.w-t.l)+0.5*(t.gf-t.ga))/(t.p+5);
  shift=(value(table[0])-value(table[1]))*0.075+Math.max(-10,Math.min(10,table[1].pos-table[0].pos))*0.003;
 }
 if(elo?.every(Number.isFinite))shift+=(elo[0]-elo[1])/2200;
 return Math.max(-0.22,Math.min(0.22,shift));
}

// Frozen coefficients fitted on pre-July 2026 games. Features use only earlier days.
// Recover team rates from normalized 1X2 and total-goals prices.
function rates15(q,target){
 let lo=0,hi=12;
 for(let n=0;n<38;n++){
  const t=(lo+hi)/2;
  if(1-Math.exp(-t)*(1+t+t*t/2)<q)lo=t;else hi=t;
 }
 const total=(lo+hi)/2;
 lo=.01*total;hi=.99*total;
 for(let n=0;n<25;n++){
  const u=(lo+hi)/2,v=total-u;
  let diff=0,less=0;
  for(let i=0,a=Math.exp(-u),b=Math.exp(-v);i<45;i++,a*=u/i,b*=v/i){
   diff+=a*(2*less+b-1);less+=b;
  }
  if(diff<target)lo=u;else hi=u;
 }
 return [lo,total-lo];
}
function lab14(x,priced,q25){
 const rates=priced&&Number.isFinite(q25)&&q25>0&&q25<1?rates15(Math.max(.02,Math.min(.98,q25)),x[0]-x[2]):null;
 const model=coeff14[Number(priced)],z=x.map((v,i)=>(v-model.mu[i])/model.sd[i]);
 const dot=w=>z.reduce((a,v,i)=>a+w[i+1]*v,w[0]);
 function grid([rho,h,a],scale){
  const [u,v]=[h,a].map((w,i)=>Math.exp(rates?.length ? .25*dot(w)+.75*Math.log(scale*rates[i]):dot(w)));
  let best=-1,score,p=[0,0,0],over=0,both=0;
  for(let i=0,l=Math.exp(-u);i<10;i++,l*=u/i){
   for(let j=0,r=Math.exp(-v);j<10;j++,r*=v/j){
    const w=l*r*(i>1||j>1?1:i?(j?1-rho:1+v*rho):(j?1+u*rho:1-u*v*rho));
    if(w>best){best=w;score=[i,j]}
    p[i>j?0:i===j?1:2]+=w;
    if(i+j>=3)over+=w; if(i*j)both+=w;
   }
  }
  const sum=p.reduce((a,b)=>a+b);return {score,p:p.map(v=>v/sum),over:over/sum,both:both/sum};
 }
 const ft=grid(model.grids[0],1),ht=grid(model.grids[1],.45);
 if(priced){
  const q=model.cls[0].map(w=>Math.exp(dot(w))),sum=q.reduce((a,b)=>a+b);
  ft.p=ft.p.map((v,i)=>.275*(v+x[i])+.45*q[i]/sum);
  if(!rates)ft.over=.55*ft.over+.45/(1+Math.exp(-dot(model.cls[1][0])));
 }
 if(rates)ft.p=lab14(x,true).ft.p;
 return {ft,ht,enhanced:!!rates};
}
function adjust14(home,away,games,ctx,f,h){
 if(!h||!ctx?.time||!games.length)return;
 const early=ctx.market?.early?.map(Number);
 const priced=early?.length===3&&early.every(n=>Number.isFinite(n)&&n>1);
 const inv=priced?early.map(n=>1/n):[],sum=inv.reduce((a,b)=>a+b,0);
 const x=[...inv.map(n=>n/sum),strength(ctx)];
 const day=Date.parse(tr(ctx.time).slice(0,10));
 for(const phase of ['ft','ht']){
  const list=games.filter(g=>g.date&&Date.parse(g.date)<day&&g.score?.[phase]?.length===2&&g.score[phase].every(n=>Number.isInteger(n)&&n>=0));
  if(list.length<10)return;
  for(let k=0;k<2;k++){
   const avg=list.reduce((a,g)=>a+g.score[phase][k],0)/list.length;
   x.push(avg);
   for(const [j,n] of [home,away].entries()){
    let total=6*avg,wSum=6;
    for(const g of list){
     const side=g.team1===n?0:g.team2===n?1:-1;
     if(side<0)continue;
     const w=2**((Date.parse(g.date)-day)/8640000000)*(side===j?1:.65);
     total+=w*g.score[phase][side===j?k:1-k];wSum+=w;
    }
    x.push(total/wSum);
   }
  }
 }
 if(!x.every(Number.isFinite))return;
 const {ft,ht,enhanced}=lab14(x,!!priced,ctx.market?.over25);
 if(enhanced)f.both=ft.both;
 if(priced){f.score=ft.score.join('-');f.prob=ft.p;f.over=ft.over}
 const end=f.score.split('-').map(Number);
 h.score=ht.score.map((n,i)=>Math.min(n,end[i])).join('-');
 ctx.model14=enhanced?'market15':priced?'lab14':'ht14';
}

const coeff14=[{"mu":[-0.002138817503722282,1.5317756675694991,1.4750558956378457,1.4455860847420443,1.2815274381815238,1.3236935330489772,1.3558076236784367,0.6946998315655588,0.6577261460793962,0.6445828026768252,0.5601347818654152,0.5785751793841531,0.5931535060188191],"sd":[0.13182570365649077,0.12874708344410318,0.32997312636075754,0.2506745719599454,0.10618405574921555,0.23567782220499586,0.3142030676967512,0.07108354689361299,0.1749839850257061,0.14045939107389807,0.0662000732766635,0.13306452277749808,0.16594128293982205],"grids":[[-0.051677700483367894,[0.4018935470883054,0.07164923856306656,0.006598374128419994,0.0841812750828182,0.023409629349422707,0.015309520408617097,-0.036873204575571354,-0.04098536939482181,0.018703657614666212,0.0773704917141879,0.023330398561188685,-0.002756631957873215,-0.013978743441637206,-0.016965011761439455],[0.18511819639553406,-0.07219457452443412,0.022187957691366986,-0.026202913726695785,-0.059664469691189076,-0.0024728530975374656,0.028963733864362462,0.09571612924104085,0.015022600461659296,-0.008025089816508221,-0.0006506882677284351,0.017668801908771698,0.0291757264695621,0.03768414480849004]],[0.025548188099723368,[-0.4209130241460619,0.08110764434480149,0.01395775848368004,0.09332902334870323,0.03199783585141122,0.019059964911033556,-0.043150040844102115,-0.030851469495513067,0.030096239631998322,0.06121239705018673,0.01762822625725478,-0.004392026010806415,-0.018673520811354014,-0.017902401915320366],[-0.6459192129563666,-0.07366140497784687,0.020272532412485656,-0.013953584716776244,-0.0431946069403177,0.0013369406052820203,0.048255925344416875,0.07256819321610002,-0.003927057960833767,0.007791448550868377,-0.018529555348479623,0.016039134469964324,0.019537278462907228,0.051501645766913844]]],"cls":[[[0.2864962088771916,0.1251193367386959,0.0007780864753334945,0.1637858583586597,0.06074859669743992,0.0300598389869244,-0.07274343265159063,-0.14462561943035523,-0.012941898058385306,0.06486662971143377,0.022554503616805915,-0.007059932123323864,-0.07085529018893685,-0.05140839772409164],[-0.14847371860791708,0.00907363592488076,-0.009015577536843275,-0.04936043914533381,0.05957180927968846,-0.014223412935334134,-0.007008617246045118,-0.01531706342678205,0.025563570524625386,0.010758353756220756,0.002306378962833644,-0.019864541766992056,0.07065207549473584,-0.017512535764396795],[-0.13802249026927857,-0.13419297266357652,0.008237491061509837,-0.11442541921332629,-0.12032040597712848,-0.01583642605159031,0.07975204989763568,0.15994268285713717,-0.012621672466240212,-0.07562498346765459,-0.024860882579639587,0.02692447389031571,0.00020321469420094994,0.0689209334884883]],[[0.17454905416057565,0.04631960068758906,0.006304411083059546,0.09994787575988812,-0.06249270655678996,0.022029032358731892,-0.008630751761922241,0.0656768419588322,0.04815387104774494,0.11992113216413668,0.0381891641581048,0.03034128391885623,0.013724897947560885,0.03641730497588526]]]},{"mu":[0.43673239391478763,0.247317352354341,0.315950253730871,-0.002138817503722282,1.5317756675694991,1.4750558956378457,1.4455860847420443,1.2815274381815238,1.3236935330489772,1.3558076236784367,0.6946998315655588,0.6577261460793962,0.6445828026768252,0.5601347818654152,0.5785751793841531,0.5931535060188191],"sd":[0.17579629916593426,0.04603104863278962,0.16041648777908876,0.13182570365649077,0.12874708344410318,0.32997312636075754,0.2506745719599454,0.10618405574921555,0.23567782220499586,0.3142030676967512,0.07108354689361299,0.1749839850257061,0.14045939107389807,0.0662000732766635,0.13306452277749808,0.16594128293982205],"grids":[[-0.06234326527156597,[0.39549999921062823,0.09940121327239673,-0.02536995374583297,-0.10165139554520718,0.00839110805350699,0.010800210714545587,0.034664908271407543,-0.0036110744951359337,0.008893258856398644,-0.007721356648485062,-0.0004351501335328032,0.023247843372546706,0.05375716954306946,0.009343156432734407,-0.006180469133458091,0.00040382344877636247,0.002960804873990818],[0.17681188359487313,-0.11263241104191453,0.0023233695561556368,0.12276427543653459,-0.004769977556109469,0.018817691626538832,0.020322861342129583,-0.02567599131576665,0.005312132644228254,0.0013091650950801859,0.0443087969461956,0.0100598987480261,0.01602506149795713,0.017551687234769468,0.023336705354061932,0.012220543036436137,0.008990422252769149]],[0.013359252664813567,[-0.43023723186745055,0.0929033102727444,-0.03773167892474202,-0.09098334953406186,0.027829341832061573,0.016316316594454507,0.05042686907080224,0.008926721616913946,0.015442473040582556,-0.01706793970159854,-0.00040018759281034116,0.03338251746275772,0.03353408131633526,0.002568044779977973,-0.007745408009693623,-0.003181032880394606,0.001479542255366811],[-0.6553920878534976,-0.0934072670128613,0.00915728608409469,0.09973496238751033,-0.024475833471130783,0.019128675057765245,0.018580414982381322,-0.01853971165819867,0.005602993159074227,0.027169716499772758,0.03774527441905141,-0.00651422664468394,0.02991805025262621,-0.0024194805945920747,0.020071978127310774,0.0051589315047412924,0.02710492382908952]]],"cls":[[[0.28625924849605416,0.24374470354148345,-0.06268825475976962,-0.24912533165152892,-0.028080461168746733,0.012131690216822855,0.03656043767128531,-0.008262222677172724,0.01129750147708012,-0.005040919313976528,-0.03908514416224942,-0.0007557704641284967,0.011910461352232844,-0.012133093572451176,-0.015745419281747445,-0.03896431566839422,-0.0031227754411827743],[-0.13681092158072958,-0.013775767296922934,0.07447839712037652,-0.006274852572238894,0.0237088341310953,-0.011065223217909962,-0.02258543978862408,0.056784850455290144,-0.012938066164154218,-0.016470244869309116,-0.00504731652562773,0.024937099874033374,0.021540178297817347,0.003547510006954714,-0.02129838219880731,0.07083449002653598,-0.008560466490768276],[-0.14944832691532603,-0.2299689362445608,-0.011790142360606763,0.2554001842237675,0.004371627037651478,-0.0010664669989130199,-0.013974997882661011,-0.04852262777811744,0.001640564687074448,0.02151116418328561,0.044132460687876976,-0.02418132940990499,-0.033450639650050386,0.008585583565496512,0.037043801480554917,-0.031870174358141865,0.011683241931950866]],[[0.17572595952718342,-0.0036913720410833755,-0.1620300119810885,0.05053932433868488,0.036443426868596994,0.007657818681916198,0.06554881557099086,-0.05771207615557196,0.027171387664855762,-0.006020633536696026,0.028429406122101708,0.04716607310564842,0.09926223312829915,0.03428077208877863,0.03161150055975337,0.009133186969726726,0.012318632259750781]]]}];

// Form rows are newest first, scored/conceded from that team's point of view.
function sample18(rows,home){
 const seen=new Set(),all=[],venue=[];
 for(const r of rows){
  if(!r.ft||r.date&&seen.has(r.date+'|'+r.op))continue;
  seen.add(r.date+'|'+r.op);
  if(all.length<10)all.push(r);
  if(venue.length<5&&r.own===home)venue.push(r);
 }
 return {all,venue};
}
function form18(form,ctx={}){
 const samples=form.map((rows,i)=>sample18(rows,i===0));
 if(samples.some(x=>x.all.length<5))return '';
 const shift=strength(ctx);
 function rates(phase){
  const stats=samples.map(({all,venue})=>{
   const a=all.filter(r=>r[phase]),v=venue.filter(r=>r[phase]);
   if(a.length<5)return null;
   return [0,1].map(k=>{
    const mean=a.reduce((s,r)=>s+r[phase][k],0)/a.length;
    return (8*mean+v.reduce((s,r)=>s+r[phase][k],0))/(8+v.length);
   });
  });
  if(stats.includes(null))return null;
  return leagueRates19(stats,phase,ctx,shift);
 }
 const full=rates('ft'),half=rates('ht');
 let ft=full,ht=half;
 const early=ctx.market?.early?.map(Number),q=ctx.market?.over25;
 const priced=early?.length===3&&early.every(v=>Number.isFinite(v)&&v>1);
 let probs,over,both;
 if(priced){
  const inv=early.map(v=>1/v),sum=inv.reduce((a,b)=>a+b);
  const market=inv.map(v=>v/sum);
  if(q>0&&q<1){
   const imp=rates15(Math.min(.98,Math.max(.02,q)),market[0]-market[2]);
   ft=full.map((v,i)=>.30*v+.70*imp[i]);
   if(half)ht=half.map((v,i)=>.75*v+.25*.45*imp[i]);
  }
  probs=market;
 }
 const grid=(r,rho)=>{
  const cells=[];
  for(let i=0,a=Math.exp(-r[0]);i<15;i++,a*=r[0]/i){
   for(let j=0,b=Math.exp(-r[1]);j<15;j++,b*=r[1]/j){
    const dc=i>1||j>1?1:i?(j?1-rho:1+r[1]*rho):(j?1+r[0]*rho:1-r[0]*r[1]*rho);
    cells.push({i,j,w:a*b*Math.max(0,dc),side:i>j?0:i===j?1:2});
   }
  }
  const total=cells.reduce((s,c)=>s+c.w,0);
  for(const c of cells)c.w/=total;
  return cells.sort((a,b)=>b.w-a.w);
 };
 const cells=grid(ft,-.045-draw19(ctx.profile||ctx.tableProfile,ctx.table)),sum=fn=>cells.reduce((s,c)=>s+(fn(c)?c.w:0),0);
 const p=[0,1,2].map(k=>sum(c=>c.side===k));
 if(probs)probs=p.map((v,i)=>.45*v+.55*probs[i]);else probs=p;
 over=sum(c=>c.i+c.j>=3);both=sum(c=>c.i*c.j>0);
 // Keep the calibrated league model when it has both history and prices.
 if(ctx.base18&&priced){
  const b=ctx.base18;
  probs=probs.map((v,i)=>.35*v+.65*b.prob[i]);
  over=.35*over+.65*b.over;both=.35*both+.65*b.both;
 }
 const selected=representative18(cells,probs,over);
 const first=ht&&grid(ht,-.03).find(c=>c.i<=selected.i&&c.j<=selected.j);
 ctx.model14='form19';
 const pct=x=>'%'+Math.round(x*100);
 return 'İY '+(first?first.i+'-'+first.j:'—')+'  ·  MS '+selected.i+'-'+selected.j+'\n1/X/2  '+probs.map(pct).join(' / ')+'\n3+ gol '+pct(over)+'  ·  İki takım gol '+pct(both);
}
function representative18(cells,p,over){
 const best=p.indexOf(Math.max(...p)),direction=Math.round(p[best]*100)>=55;
 const total=Math.round(over*100);
 const eligible=cells.filter(c=>(!direction||c.side===best)&&(total>=60?c.i+c.j>=3:total<=40?c.i+c.j<3:true));
 if(!eligible.length||cells.length<10)return eligible[0]||cells[0];
 const mass=new Map(cells.map(c=>[c.i*100+c.j,c.w]));
 const margin=[Array(15).fill(0),Array(15).fill(0)];
 for(const c of cells){margin[0][c.i]+=c.w;margin[1][c.j]+=c.w}
 const cost=margin.map(m=>m.map((_,i)=>m.reduce((s,w,j)=>s+w*Math.abs(i-j),0)));
 const utility=c=>{
  const key=c.i*100+c.j;
  const near=[-1,1,-100,100].reduce((s,d)=>s+(mass.get(key+d)||0),c.w);
  return c.w+.10*p[c.side]+.32*near-.045*(cost[0][c.i]+cost[1][c.j]);
 };
 return eligible.slice(0,20).reduce((a,b)=>utility(a)>=utility(b)?a:b);

}
function season19(rows){
 const p=rows.length,w=rows.filter(g=>g.ft[0]>g.ft[1]).length,d=rows.filter(g=>g.ft[0]===g.ft[1]).length;
 return {p,w,d,l:p-w-d,gf:rows.reduce((s,g)=>s+g.ft[0],0),ga:rows.reduce((s,g)=>s+g.ft[1],0)};
}
function leagueRates19(stats,phase,ctx,shift){
 const info=ctx.profile||ctx.tableProfile||{},teams=ctx.table||info.table,venue=info.venue;
 const first=phase==='ht',n=first?info.htN:info.n;
 return [0,1].map(k=>{
  const fallback=(first?.45:1)*(k?1.17:1.43);
  const ref=first?(k?info.htAway:info.htHome):info.mean!=null?info.mean*fallback/2.60:(k?info.away:info.home);
  const base=Number.isFinite(ref)&&n>0?(ref*n+fallback*28)/(n+28):fallback;
  const level=info.mean!=null?info.mean/2:info.n>0?(info.home+info.away)/2:1.30;
  function ratio(t,field,avg){
   return t?.p>0?(t[field]+9*avg)/((t.p+9)*Math.max(.25,avg)):1;
  }
  const attack=ratio(teams?.[k],'gf',level),defense=ratio(teams?.[1-k],'ga',level);
  const venueBase=k?(info.away||1.17):(info.home||1.43);
  const host=ratio(venue?.[k],'gf',venueBase),guest=ratio(venue?.[1-k],'ga',venueBase);
  const season=base*Math.pow(attack*defense,.68)*Math.pow(host*guest,.32);
  const recent=(stats[k][0]+stats[1-k][1])/2;
  const weight=teams?.every(t=>t.p>=5)?(first?.42:.62):.22;
  return Math.max(.03,Math.min(6,((1-weight)*recent+weight*season)*Math.exp((k?-1:1)*shift*(teams?.length ? .60 : 1))));
 });
}
function draw19(profile,table){
 const values=[];
 if(profile?.n>0)values.push((profile.draw*profile.n+12)/(profile.n+48));
 for(const team of [...(table||[]),...(profile?.venue||[])])if(team.p>0)values.push((team.d+3)/(team.p+12));
 return values.length?Math.max(-.09,Math.min(.09,values.reduce((s,v)=>s+v,0)/values.length-.25)):0;
}
