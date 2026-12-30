'use strict';
const $=id=>document.getElementById(id);
const esc=x=>String(x==null?'':x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const star='<svg viewBox="0 0 24 24"><path d="M12 2l3 6.5 7 1-5 5 1 7-6-3.5-6 3.5 1-7-5-5 7-1z"/></svg>';
const pulse='<svg viewBox="0 0 24 24"><path d="M1 12h6l3-9 4 18 3-9h6"/></svg>';
let tab=0,rev=0,serial=0,rows=[],opened=null,favs=false,only=false,timer,stamp='',busy=false,warning='',cooldown=0;
const pending=new Map(),memo=new Map(),requests=new Map(),favorites=new Set();
try{JSON.parse(localStorage.getItem('stars')||'[]').forEach(x=>favorites.add(x))}catch(e){}
function receive(id,status,b64){
 const done=pending.get(id);if(!done)return;
 pending.delete(id);
 if(status===429)cooldown=Date.now()+300000;
 try{done(new TextDecoder().decode(Uint8Array.from(atob(b64),c=>c.charCodeAt(0))))}catch(e){done('')}
}
function fetchRaw(url,ttl=60000){
 const old=memo.get(url);
 if(old&&old.until>Date.now())return Promise.resolve(old.data);
 if(requests.has(url))return requests.get(url);
 if(url.startsWith(ss)&&cooldown>Date.now())return Promise.resolve('');
 const req=new Promise(resolve=>{
  const id=++serial,timeout=setTimeout(()=>receive(id,0,''),22000);
  pending.set(id,s=>{clearTimeout(timeout);resolve(s)});
  if(window.Device)window.Device.read(id,url);
  else if(window.webkit)window.webkit.messageHandlers.data.postMessage({id,url});
  else receive(id,0,'');
 }).then(data=>{
  requests.delete(url);
  memo.set(url,{data,until:Date.now()+(data?ttl:30000)});
  if(memo.size>260)memo.delete(memo.keys().next().value);
  return data;
 });
 requests.set(url,req);return req;
}
const names={'Shots on Target':'İsabetli şut','Shots off Target':'İsabetsiz şut','Corners':'Korner','Dangerous Attacks':'Tehlikeli atak','Attacks':'Atak','Ball Possession':'Topa sahip olma %','Yellow Cards':'Sarı kart','Red Cards':'Kırmızı kart','Total Shots':'Şut','Expected Goals':'xG','Blocked Shots':'Engellenen şut','Offsides':'Ofsayt','Fouls':'Faul'};
function analyse(m){
 const stats={};
 for(const v of m.stats||[]){
  if(Object.hasOwnProperty.call(names,v.label)&&[v.home,v.away].every(x=>Number.isFinite(x)&&x>=0))stats[v.label]=[v.home,v.away];
 }
 let sum=0,weight=0,count=0;
 for(const [k,w] of Object.entries({'Shots on Target':4,'Dangerous Attacks':3,'Shots off Target':1.5,'Corners':1.5})){
  if(!stats[k])continue;
  const [a,b]=stats[k];if(!a&&!b)continue;
  sum+=w*(a+1)/(a+b+2);weight+=w;count++;
 }
 const on=stats['Shots on Target']||[0,0],off=stats['Shots off Target']||[0,0];
 const shots=on[0]+on[1]+off[0]+off[1];
 const pressure=count>=2&&shots>=2?Math.round(100*sum/weight):null;
 const side=pressure==null||Math.abs(pressure-50)<6?null:pressure>50?0:1;
 const next=side!==null&&shots>=4&&on[side]>on[1-side]&&Math.abs(pressure-50)>=9?side:null;
 return {stats,pressure,side,next,goals:(m.incidents||[]).filter(x=>x.is_goal)};
}
function past(payload,slug,now){
 let list=[];
 function collect(x){
  if(!x||typeof x!=='object')return;
  if(x.home&&x.away&&x.status){list.push(x);return}
  Object.values(x).forEach(collect);
 }
 collect(payload);
 const seen=new Set(),out=[];
 for(const m of list.sort((a,b)=>utc(b.time)-utc(a.time))){
  const own=m.home_slug===slug, t=utc(m.time);
  if(m.status!=='finished'||!(t<now)||(!own&&m.away_slug!==slug)||seen.has(t))continue;
  const pair=(a,b)=>[a,b].every(n=>/^\d+$/.test(String(n)))?(own?[+a,+b]:[+b,+a]):null;
  const ft=pair(m.home_score,m.away_score);
  if(!ft)continue;
  seen.add(t);out.push({ft,own,id:String(m.url||'').split('/').filter(Boolean).pop(),ht:pair(m.home_ht_score,m.away_ht_score),op:own?m.away:m.home,date:tr(t).slice(0,10)});
  if(out.length===10)break;
 }
 return out;
}
function recentForecast(form){
 if(form.some(a=>a.length<5))return '';
 // Orient both samples towards today's teams. Other opponents never become model targets.
 const games=[];
 form.forEach((list,i)=>list.slice().reverse().forEach(g=>{
  const score={};for(const k of ['ft','ht'])if(g[k])score[k]=i?g[k].slice().reverse():g[k];
  games.push({team1:i?'other':'A',team2:i?'B':'other',score});
 }));
 return predict('A','B',games);
}
async function halves(r){
 if(!r.form||r.halfBusy||r.halfDone||!r.summary||!r.summary.includes('İY —'))return;
 r.halfBusy=true;
 showDetail(r);
 try{
  for(let i=0;i<7&&opened===r;i++){
   const jobs=r.form.map(async list=>{
    if(list.filter(x=>x.ht).length>=5)return;
    const g=list[i];
    if(!g||g.ht||!g.id||!/^[a-z0-9]{5,40}$/i.test(g.id))return;
    try{
     const m=JSON.parse(await fetchRaw(ss+'match/?sport=football&id='+g.id,86400000)).match;
     if(m.status!=='finished'||m.id!==g.id)return;
     const scores=g.own?[m.home_ht_score,m.away_ht_score]:[m.away_ht_score,m.home_ht_score];
     if(scores.every((v,j)=>/^\d+$/.test(String(v))&&+v<=g.ft[j]))g.ht=scores.map(Number);
    }catch(e){}
   });
   await Promise.all(jobs);
   if(r.form.every(list=>list.filter(x=>x.ht).length>=5))break;
  }
  const f=recentForecast(r.form);
  if(f&&!f.includes('İY —'))r.summary=r.summary.replace('İY —',f.split('  ·')[0]);
  r.halfDone=opened===r;
 }finally{
  r.halfBusy=false;
  if(rows[r.idx]===r&&$('c'+r.idx))$('c'+r.idx).innerHTML=cardBody(r);
  if(opened===r)showDetail(r);
 }
}
function matchID(r){return r.url.replace(/\/+$/,'').split('/').pop()}
async function enrich(r,version){
 if(r.loading||r.ready||version!==rev)return;
 r.loading=true;
 try{
  if(r.live){
   if(!r.detail)throw Error('İstatistik bağlantısı yok');
   const m=JSON.parse(await fetchRaw(ss+'match/?sport=football&id='+matchID(r))).match;
   if(!m||m.id!==matchID(r)||m.status!=='live'||m.home_score+'-'+m.away_score!==r.detail.split('|')[1])throw Error('Skor güncelleniyor');
   Object.assign(r,analyse(m));
  }else if(r.slugs&&r.slugs.every(Boolean)){
   const form=await Promise.all(r.slugs.map(async slug=>{
    const raw=await fetchRaw(ss+'team/?sport=football&slug='+encodeURIComponent(slug)+'&limit=30',21600000);
    if(!raw)return [];
    return past(JSON.parse(raw),slug,Math.min(Date.now(),r.time));
   }));
   r.form=form;
   for(const list of form)for(const g of list){
    const saved=memo.get(ss+'match/?sport=football&id='+g.id);
    if(!g.ht&&saved&&saved.until>Date.now()){
     try{
      const pastMatch=JSON.parse(saved.data).match;
      const pair=g.own?[pastMatch.home_ht_score,pastMatch.away_ht_score]:[pastMatch.away_ht_score,pastMatch.home_ht_score];
      if(pastMatch.status==='finished'&&pastMatch.id===g.id&&pair.every((x,j)=>/^\d+$/.test(String(x))&&+x<=g.ft[j]))g.ht=pair.map(Number);
     }catch(e){}
    }
   }
   if(!r.summary){r.summary=recentForecast(form);r.formModel=!!r.summary}
  }
 }catch(e){r.error=e.message==='Skor güncelleniyor'?e.message:'Ayrıntılı veri alınamadı'}
 finally{
  r.ready=true;r.loading=false;
  if(version===rev){
   const card=$('c'+r.idx);
   if(card)card.innerHTML=cardBody(r);
   if(opened===r){showDetail(r);halves(r)}
   if(only)scheduleDraw();
  }
 }
}
let queue=[],running=0,drawTimer,scan=12;
function scheduleDraw(){clearTimeout(drawTimer);drawTimer=setTimeout(draw,250)}
function schedule(r,priority=false){
 if(!r||r.ready||r.loading||r.queued||(!r.live&&r.summary&&!priority))return;
 r.queued=true;
 if(priority)queue.unshift(r);else queue.push(r);
 pump();
}
function pump(){
 while(running<3&&queue.length&&!document.hidden){
  const r=queue.shift();running++;
  enrich(r,rev).finally(()=>{running--;pump()});
 }
}
const observer=new IntersectionObserver(entries=>entries.forEach(e=>{
 if(e.isIntersecting&&e.target.isConnected)schedule(rows[+e.target.dataset.index]);
}),{rootMargin:'220px'});
function club(r,i){
 const n=i?r.away:r.home,logo=(r.logos||[])[i]||'';
 const pic=/^https:\/\/img\.thesports\.com\/[a-zA-Z0-9._/-]+$/.test(logo)?'<img loading="lazy" alt="" src="'+esc(logo)+'">':'';
 const initials=n.split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase();
 return '<span class="club '+(i?'away':'')+'"><span class="badge">'+esc(initials)+pic+'</span><b>'+esc(n)+'</b></span>';
}
document.addEventListener('error',e=>{if(e.target.tagName==='IMG')e.target.remove()},true);
function pitch(r){
 const label=r.label.split(' · ');
 const minute=/^[0-9+]+$/.test(label[0])?label[0]+'′':label[0]==='HT'?'Devre':label[0];
 return '<span class="pitch">'+club(r,0)+'<span class="score">'+esc(r.live?(label[1]||'–').replace('-',' : '):r.label)+'<small>'+esc(r.live?minute:(tab===1?'Bugün':'Yarın'))+'</small></span>'+club(r,1)+'</span>';
}
function bar(values){return '<span class="track">'+values.map(v=>'<i style="flex:'+v+'"></i>').join('')+'</span>'}
function signal(title,value){return '<span class="signal">'+pulse+title+'<strong>'+esc(value)+'</strong><span class="arrow">›</span></span>'}
function analysisBox(r){
 const name=i=>i==null?'Dengeli':i?r.away:r.home;
 if(r.live){
  if(r.pressure==null)return '<span class="strip between"><b>Baskı</b>'+esc(r.error||(r.ready?'Yeterli şut verisi yok':'İstatistik bekleniyor…'))+'</span>'+signal('Sıradaki gol','Sinyal yok');
  return '<span class="strip" style="display:block"><span class="between"><b class="mint">%'+r.pressure+'</b><span class="cut">Baskı · '+esc(name(r.side))+'</span><b class="sky">%'+(100-r.pressure)+'</b></span>'+bar([r.pressure,100-r.pressure])+'<span class="legend"><span>Ev sahibi</span><span>Deplasman</span></span></span>'+signal('Sıradaki gol',r.next==null?'Net sinyal yok':name(r.next));
 }
 if(!r.summary)return '<span class="strip between"><b>İY / MS</b>'+esc(r.error||(r.ready?'Yeterli geçmiş yok':'Takım formu inceleniyor…'))+'</span>'+signal('Maç önü','Form ve detay');
 const parts=r.summary.split('\n');
 const p=parts[1].split("%").slice(1).map(x=>parseInt(x,10));
 p[p.indexOf(Math.max(...p))]+=100-p.reduce((a,b)=>a+b,0);
 return '<span class="strip" style="display:block"><span class="between"><span>Skor tahmini</span><b>'+esc(parts[0])+'</b></span>'+bar(p)+'<span class="legend"><span class="mint">1 · %'+p[0]+'</span><span>X · %'+p[1]+'</span><span class="sky">2 · %'+p[2]+'</span></span></span>'+signal('Gol analizi',parts[2].replace('İki takım gol','KG'));
}
function cardBody(r){
 return '<button class="star '+(favorites.has(r.key)?'active':'')+'" aria-label="Favori" aria-pressed="'+favorites.has(r.key)+'">'+star+'</button><button class="open"><span class="league"><span class="tag">'+(r.live?'<i class="dot"></i>CANLI':'MAÇ ÖNÜ')+'</span><span class="cut">'+esc(r.league)+'</span></span>'+pitch(r)+analysisBox(r)+'</button>';
}
function draw(){
 observer.disconnect();
 const q=$('search').value.trim().toLowerCase();
 let visible=rows.filter(r=>(!favs||favorites.has(r.key))&&[r.home,r.away,r.league].join(' ').toLowerCase().includes(q));
 let rest=0,checking=0;
 if(only){
  const need=visible.filter(r=>r.live||!r.summary||r.formModel);
  need.slice(0,scan).forEach(r=>schedule(r));
  checking=need.slice(0,scan).filter(r=>!r.ready).length;
  rest=need.slice(scan).filter(r=>!r.ready).length;
  visible=visible.filter(r=>r.live?r.side!=null:r.summary);
 }
 $('meta').innerHTML='<b>'+visible.length+' maç</b><span>'+esc(busy?'Güncelleniyor…':warning||'TSİ · '+stamp)+'</span>';
 $('cards').innerHTML=visible.map(r=>'<article id="c'+r.idx+'" data-index="'+r.idx+'" class="'+(r.live?'live':'')+'">'+cardBody(r)+'</article>').join('')||'<div class="empty">'+(busy?'Maçlar yükleniyor…':favs?'Bu sekmede favori bulunamadı':only?'Filtreyle eşleşen analiz henüz yok':warning||'Bu listede maç yok')+'</div>';
 if(only&&checking&&!visible.length)$('cards').innerHTML='<div class="empty">Analiz ediliyor · '+checking+' maç kaldı</div>';
 if(only&&rest){
  const more=document.createElement('button');
  more.textContent='Sonraki '+Math.min(rest,12)+' maçı incele · '+rest+' kaldı';
  more.className='more';
  more.onclick=()=>{scan+=12;draw()};
  $('cards').append(more);
 }
 document.querySelectorAll('article').forEach(a=>observer.observe(a));
}
function showDetail(r){
 let html='<span class="league">'+esc([r.country,r.league].filter(Boolean).join(' · '))+'</span><div class="'+(r.live?'live':'')+'">'+pitch(r)+analysisBox(r)+'</div>';
 if(r.live){
  html+='<h3>Maç istatistikleri</h3>';
  const pairs=Object.entries(r.stats||{});
  if(!pairs.length)html+='<p>'+(r.ready?'Sağlayıcıdan doğrulanmış istatistik gelmedi.':'İstatistikler yükleniyor…')+'</p>';
  for(const [k,[a,b]] of pairs)html+='<div class="line"><b>'+a+'</b><div>'+names[k]+(a+b?bar([a,b]):'')+'</div><b>'+b+'</b></div>';
  if(r.goals&&r.goals.length)html+='<h3>Goller</h3>'+r.goals.map(g=>'<div class="event">'+esc(g.time)+'′ · '+esc(g.player||'Gol')+' · '+esc(g.home_score)+'–'+esc(g.away_score)+'</div>').join('');
  html+='<p>Baskı, maç boyunca biriken isabetli şut, tehlikeli atak, isabetsiz şut ve kornerleri ağırlıklandırır. Yüzdeler baskı payıdır. Sıradaki gol sinyali için en az dört şut, belirgin baskı ve isabet üstünlüğü gerekir. Sinyal deneyseldir.</p>';
 }else{
  html+='<h3>'+esc(tr(r.time).slice(0,10).split('-').reverse().join('.'))+' · '+r.label+' TSİ</h3>';
  if(r.summary)html+='<p>'+(r.formModel?'İki takımın son maçlarına':'İç saha ve deplasman geçmişine')+' göre Poisson tahmini. 1 ev sahibi, X beraberlik, 2 deplasman. KG iki takımın da gol atmasıdır.</p>';
  else html+='<p>Skor tahmini için iki takımın da en az beş önceki sonucu gerekir. İlk yarı ayrıca hesaplanır.</p>';
  if(r.halfBusy)html+='<p>İlk yarı sonuçları inceleniyor…</p>';
  if(r.halfDone&&r.summary.includes('İY —'))html+='<p>İY için yeterli doğrulanmış devre skoru yok.</p>';
  if(!r.ready)html+='<p>Form verisi aranıyor…</p>';
  if(r.form)r.form.forEach((list,i)=>{
   html+='<h3>'+esc(i?r.away:r.home)+' · '+list.length+' maç</h3>';
   if(!list.length){html+='<p>Geçmiş sonuç alınamadı.</p>';return}
   html+='<div class="metrics">'+['Galibiyet','Beraberlik','Mağlubiyet'].map((x,j)=>'<span>'+x+'<b>'+list.filter(g=>Math.sign(g.ft[0]-g.ft[1])===1-j).length+'</b></span>').join('')+'</div>';
   html+=list.slice(0,5).map(g=>'<div class="between event"><small>'+esc(g.date.slice(5).split('-').reverse().join('.'))+'</small><span class="cut">'+esc(g.op)+'</span><small>'+(g.ht?'İY '+g.ht.join('–'):'')+'</small><b>'+g.ft.join('–')+'</b></div>').join('');
  });
 }
 html+='<p>'+esc(r.sources.join(' · '))+'</p>';
 if(/^https:\/\/(sportscore\.com|github\.com|www\.openligadb\.de)\//.test(r.url))html+='<a href="'+esc(r.url)+'">Kaynağı aç ↗</a>';
 $('detail').innerHTML=html;
}
function closePanel(){
 if(!opened)return false;
 opened=null;$('modal').hidden=true;document.body.style.overflow='';return true;
}
$('cards').onclick=e=>{
 const a=e.target.closest('article');if(!a)return;
 const r=rows[+a.dataset.index];
 if(e.target.closest('.star')){
  if(favorites.has(r.key))favorites.delete(r.key);else favorites.add(r.key);
  try{localStorage.setItem('stars',JSON.stringify([...favorites]))}catch(e){}
  draw();return;
 }
 opened=r;$('modal').hidden=false;document.body.style.overflow='hidden';
 showDetail(r);document.querySelector('.sheet').scrollTop=0;
 if(r.queued){queue=queue.filter(x=>x!==r);r.queued=false}
 if(!r.ready&&!r.loading)enrich(r,rev);else if(r.ready)halves(r);
};
$('close').onclick=closePanel;
$('modal').onclick=e=>{if(e.target===$('modal'))closePanel()};
document.onkeydown=e=>{if(e.key==='Escape')closePanel()};
$('fav').innerHTML=star;
$('fav').onclick=()=>{favs=!favs;$('fav').classList.toggle('active',favs);draw()};
$('filter').onclick=()=>{scan=12;only=!only;$('filter').classList.toggle('active',only);draw()};
$('search').oninput=()=>{scan=12;draw()};
async function refresh(){
 clearTimeout(timer);
 if(document.hidden)return;
 const v=++rev,now=Date.now();busy=true;queue=[];draw();
 try{
  const urls=plan(tab,now);
  const raw=await Promise.all(urls.map((url,i)=>fetchRaw(url,i<2?60000:21600000)));
  if(v!==rev)return;
  const data=board(tab,now,raw);
  if(data.feeds.every(f=>f.error))throw Error();
  queue=[];rows=data.matches.map((r,i)=>Object.assign(r,{idx:i,key:r.time+'|'+r.home+'|'+r.away,live:tab===0}));
  stamp=tr(now).slice(-5);
  warning=data.partial?'Bazı veriler eksik · '+stamp:'';
  if(opened){
   const replacement=rows.find(x=>x.key===opened.key);
   if(replacement){opened=replacement;showDetail(opened);schedule(opened,true)}
   else $('detail').innerHTML='<p>Maç artık bu listede görünmüyor.</p>';
  }
 }catch(e){
  if(v!==rev)return;
  rows=[];warning='Veri alınamadı · Tekrar dene';
  if(opened)$('detail').innerHTML='<p>Güncel veriye ulaşılamadı.</p>';
 }finally{
  if(v===rev){
   busy=false;draw();timer=setTimeout(refresh,tab?300000:61000);
  }
 }
}
document.querySelectorAll('nav button').forEach((b,i)=>b.onclick=()=>{
 if(tab===i)return;
 tab=i;only=false;rows=[];warning='';$('filter').textContent=i?'Tahmin var':'Baskı var';
 $('filter').classList.remove('active');
 document.querySelectorAll('nav button').forEach(k=>k.classList.toggle('active',b===k));
 window.scrollTo(0,0);refresh();
});
$('refresh').onclick=()=>{if(!busy)refresh()};
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
refresh();
