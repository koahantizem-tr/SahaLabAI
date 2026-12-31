from playwright.sync_api import sync_playwright
import json,pathlib
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
 page=b.new_page(viewport={'width':414,'height':736},is_mobile=True,has_touch=True)
 def await_check(expr,timeout):
  for _ in range(timeout//100):
   if page.evaluate(expr):return
   page.wait_for_timeout(100)
  raise AssertionError((expr,page.evaluate("rows.map(r=>[r.ready,r.summary,r.error,r.fromArchive])")))
 page.on('pageerror' ,lambda e:print('ERROR',e))
 page.on('console',lambda m:print(m.text[:150]) if m.type=='error' else None)
 page.route('https://**/*',lambda r:r.abort())
 data={'matches':[dict(home=h,away=a,competition=l,competition_slug='league'+str(i),time=f'2026-12-30T10:{30+i}:00Z',home_score='1',away_score='0',home_slug='home'+str(i),away_slug='away'+str(i),status='live',live_minute='64',url='/football/match/team'+str(i)+'/') for i,(h,a,l) in enumerate([('Ankara Yıldız','İzmir Atletik','Türkiye · 1. Lig'),('North City','West United','Premier League'),('Van Xuan Hai Dang Phu Dong U19','Ninh Binh U19','Vietnam U19 Championship')])]}
 detail={'stats':[dict(label=n,home=x,away=y) for n,x,y in [('Shots on Target',10,3),('Corners',6,3),('Dangerous Attacks',55,40),('Shots off Target',4,6),('Ball Possession',59,41)]]}
 page.add_init_script('Date.now=()=>Date.UTC(2026,11,30,10,20);window.sample='+json.dumps(data)+';window.stats='+json.dumps(detail['stats'])+''';
 window.logDB=new Map();
 window.Device={ai(id,op,value){
 if(op==='license'){
 const body=JSON.parse(value);
 const send=x=>receive(id,200,btoa(unescape(encodeURIComponent(JSON.stringify(x)))));
 if(body.access)return send({plan:window.testPlan||'owner',expires:null,server:new Date().toISOString()});
 if(body.claim)return send({status:'compute'});
 if(body.finishedDay)return send({events:[...logDB.values()]});
 if(body.market){
  const sampleStats={n:30,paired:25,over:24,both:19,ht:[['0-0',12]],ft:[['2-1',6]],joint:[['0-0 → 2-1',4]]};
  return send({matches:[{home:'Ankara Yıldız',away:'İzmir Atletik',early:[1.9,3.2,4.2],sample:sampleStats}]});
 }
 if(body.archive)return send({matches:[]});
 for(const e of body.events||[])logDB.set(e.id,e);
 const result=body.keys?{events:[...logDB.values()].filter(e=>body.keys.includes(e.key))}:{saved:body.events.length};
 return receive(id,200,btoa(unescape(encodeURIComponent(JSON.stringify(result)))))}
 receive(id,200,btoa(op==='ask'?JSON.stringify({choices:[{message:{content:JSON.stringify({comment:'Test yorumu',pick:'1',exact:'2-1',next:'1'})}}]}):'ok'))},read(id,url){
 let obj={matches:[]},m=sample.matches.find(g=>url.endsWith(g.url.split('/').slice(-2)[0]));
 if(url.includes('football/live'))obj=sample;
 if(url.includes('/match/'))obj={match:{...m,id:url.split('=').pop(),incidents:m===sample.matches[0]?[{is_goal:true,home_score:1,away_score:0,player:'A. Yıldız',time:33}]:[],stats:m===sample.matches[0]?stats:m===sample.matches[1]?stats.map(x=>({...x,home:5,away:5})):[]}};
 if(url.includes('id=past'))obj={match:{id:url.split('=').pop(),status:'finished',home_ht_score:1,away_ht_score:0}};
 if(url.includes('fixtures'))obj={matches:sample.matches.map((x,i)=>({...x,status:url.includes('status=finished')?'finished':'upcoming',time:x.time}))};
 if(url.includes('/v1/market/')){
  const sampleStats={n:30,paired:25,over:24,both:19,ht:[['0-0',12]],ft:[['2-1',6]],joint:[['0-0 → 2-1',4]]};
  obj={matches:[{home:'Ankara Yıldız',away:'İzmir Atletik',early:[1.9,3.2,4.2],sample:sampleStats}]}
 }
 if(url.includes('standings/')){
  const i=url.slice(-1);
  obj={competition_slug:'league'+i,tables:[{rows:['home','away'].map((s,k)=>({team_slug:s+i,pos:k+1,p:10,w:6-k,d:2,l:2+k,pts:20-k*3,gf:20-k,ga:10+k}))}]}
 }
 if(url.includes('/team/'))obj={matches:Array.from({length:8},(_,i)=>({home_slug:url.split('slug=')[1].split('&')[0],away_slug:'b',home:'Team',away:'Opponent',home_score:i%3+1,away_score:1,url:'/football/match/past'+i+'/',time:new Date(Date.now()-86400000*(i+1)).toISOString(),status:'finished'}))};
 if(url.includes('openligadb'))obj=[];
 setTimeout(()=>receive(id,200,btoa(unescape(encodeURIComponent(JSON.stringify(obj))))),20)
 }}''')
 page.goto(pathlib.Path('mobile/radar.html').resolve().as_uri())
 for i,name in enumerate(['live','pre']):
  if i:page.locator('nav button').nth(i).tap()
  if i:await_check("rows.length===3 && rows.every(r=>r.ready&&r.summary&&!r.summary.includes('İY —'))",timeout=18000)
  else:page.wait_for_timeout(650)
  assert ('Sıradaki gol' if i==0 else 'Skor tahmini') in page.inner_text('body')
  if not i:
   assert page.evaluate("rows.map(severity)")==['none','none','none']
   assert page.evaluate("assess({score:'0-0',next:'2'},'1-1').next===undefined")
   assert page.evaluate("assess({score:'0-0',next:'2'},'1-1',[{home_score:0,away_score:1}]).next===true")
   assert page.evaluate("rows[0].next===null")
   page.evaluate("async()=>{Date.now=()=>Date.UTC(2026,11,30,10,21,1);stats[0].away+=2; stats[1].away++;sample.matches[0].live_minute='65';await refresh()}")
   page.wait_for_timeout(600)
   assert page.evaluate("rows[0].level===3 && rows[0].next===1 && rows[0].trend.projected==='1-1'")
   page.evaluate('refresh()')
   page.wait_for_timeout(400)
   assert page.evaluate('rows[0].cachedReading && rows[0].next===1')
  else:
   assert 'Sıra' in page.inner_text('body')
  print(page.inner_text('body')[:340])
  page.screenshot(path=''+name+'.png',timeout=3000)
  page.evaluate('window.scrollTo(0,350)')
  assert page.evaluate('scrollY>0 && document.querySelector("nav").getBoundingClientRect().top<100')
  page.evaluate('window.scrollTo(0,0)')
  page.locator('article .open').first.tap(timeout=2000)
  page.wait_for_timeout(350)
  if i: assert 'İY —' not in page.inner_text('#detail') and 'Gol haritası' in page.inner_text('#detail') and 'Lig ve saha dengesi' in page.inner_text('#detail')
  assert page.is_visible('#modal')
  assert '0-0 → 2-1' in page.inner_text('#detail') and '24/30 · %80' in page.inner_text('#detail')
  assert ('İsabetli şut' if i==0 else 'Galibiyet') in page.inner_text('#detail')
  if not i:
   assert page.locator('.scorer').count()==1
   page.locator('[data-period="last"]').tap()
   assert '+2' in page.locator('#detail').inner_text()
   page.locator('[data-mode="pace"]').tap()
   page.locator('[data-point]').first.tap()
   assert page.locator('[data-point]').first.get_attribute('aria-pressed')=='true'
   page.locator('[data-mode="pressure"]').tap()
   page.locator('[data-point]').last.tap()
   page.locator('.sheet').evaluate('(s)=>s.scrollTop=240')
   for width in [320,414]:
    page.set_viewport_size({'width':width,'height':736})
    assert page.locator('.sheet').evaluate('s=>s.scrollWidth<=s.clientWidth+1')
  page.screenshot(path=''+name+'detail.png')
  page.locator('#ask').tap()
  await_check("document.querySelector('#response').textContent.includes('Test yorumu')",timeout=3000)
  page.locator('#close').tap()
  page.locator('#search').fill('Ankara')
  assert page.locator('article').count()==1
  page.locator('#search').fill('')
  page.locator('#filter').tap()
  assert page.locator('article').count()>=1
  page.locator('#filter').tap()
  if not i:page.locator('.star').first.tap()
  assert page.locator('.star').first.get_attribute('aria-pressed')=='true'
  page.locator('#fav').tap()
  assert page.locator('article').count()==1
  page.locator('#fav').tap()
  page.set_viewport_size({'width':320,'height':640})
  assert page.evaluate('document.documentElement.scrollWidth')<=320
  page.set_viewport_size({'width':414,'height':736})
 assert page.evaluate("rows.every(r=>historyOf(r).some(e=>e.phase==='pre'&&e.source==='engine'))")
 page.evaluate("async()=>{await flush();events=events.filter(e=>e.phase!=='pre');await refresh()}")
 await_check("rows.length===3&&rows.every(r=>r.fromArchive&&r.summary)",timeout=4000)
 assert page.locator('#day').input_value()=='2026-12-30'
 page.locator('#league').select_option(label='Premier League')
 assert page.locator('article').count()==1
 page.locator('#next').tap()
 page.wait_for_timeout(250)
 assert page.locator('#day').input_value()=='2026-12-31'
 page.evaluate("async()=>{await flush(); Date.now=()=>Date.UTC(2026,11,30,13,20); await sweepFinals()}")
 assert page.evaluate("events.some(e=>e.phase==='final'&&e.grade.some(g=>g.metric==='next'&&!g.hit))")
 assert page.evaluate("logDB.size>0")
 page.locator('nav button').nth(2).tap()
 page.wait_for_timeout(400)
 assert page.locator('#rates').is_visible()
 assert page.evaluate("rows.some(r=>r.grades?.some(g=>g.phase==='pre'&&g.metric==='exact'))")
 assert 'MS' in page.locator('#cards').inner_text()
 page.screenshot(path='finished.png')
 page.locator('article .open').first.tap()
 assert 'Analiz geçmişi' in page.inner_text('#detail') and 'Test yorumu' in page.inner_text('#detail')
 page.locator('#close').tap()
 page.locator('#ai').tap()
 page.locator('#theme').select_option('light')
 page.locator('#sound').select_option('radar')
 page.locator('#alerts').check()
 page.screenshot(path='settings.png')
 page.locator('#token').fill('test-only-dummy-token')
 page.locator('#storeKey').tap()
 assert page.locator('#token').input_value()==''
 page.locator('#historyBtn').tap()
 page.locator('#deleteKey').tap()
 assert 'silindi' in page.locator('#keyState').inner_text()
 page.locator('#close').tap()
 page.evaluate("async()=>{await flush();localStorage.setItem('remoteMock',JSON.stringify([...logDB]))}")
 page.add_init_script("window.addEventListener('DOMContentLoaded',()=>{});")
 page.evaluate("localStorage.removeItem('events7');localStorage.removeItem('outbox7')")
 page.reload()
 page.wait_for_timeout(500)
 page.evaluate("async()=>{logDB=new Map(JSON.parse(localStorage.getItem('remoteMock')));events=[];outbox=[];Date.now=()=>Date.UTC(2026,11,30,10,31);stats[0].away=7;sample.matches[0].live_minute='75';memo.clear();needsRestore=true;await refresh()}")
 page.wait_for_timeout(800)
 assert page.evaluate("rows[0].trend.resume.seconds>150 && rows[0].next===null && rows[0].trend.resume.change['Shots on Target'][1]===2")
 assert page.evaluate("liveHistory(rows[0]).includes('Son kayıttan beri')")
 page.evaluate("async()=>{testPlan='week';await verify();settings()}")
 assert not page.locator('#historyBtn').count() and not page.locator('#issuePass').count()
 page.evaluate("async()=>{testPlan='invalid';await verify();settings()}")
 assert page.evaluate("allowed && !ownerAccess() && document.getElementById('gate').hidden")
 assert not page.locator('#historyBtn').count() and page.locator('#adminLogin').count()
 page.evaluate("async()=>{memo.clear();const orig=Device.read;Device.read=(id,url)=>receive(id,503,'');await refresh();Device.read=orig}")
 assert page.evaluate("rows.length===3&&rows.every(r=>r.stale&&!r.level)&&warning.includes('Son kayıt')")
 b.close()
