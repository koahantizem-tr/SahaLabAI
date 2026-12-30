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
   pairs.push(pair.map(x=>Object.fromEntries(keys.map(k=>[k,x[k]]))));
  }
 }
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
