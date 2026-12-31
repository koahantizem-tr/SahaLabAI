"""Cross-installation football records. Never expose installation or admin objects."""
import hashlib,json,re
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from fastapi import HTTPException

SPACE=hashlib.sha256(b'SahaLabAI/football/v1').hexdigest()
TR=ZoneInfo('Europe/Istanbul')
VISIBLE="(device=%s OR received < TIMESTAMPTZ '2026-12-30 16:15:53+00')"
def number(x):
    return type(x) in (int,float) and -1e12<x<1e12
def safe(e):
    key=e.get('key','')
    if not isinstance(key,str) or not re.fullmatch(r'[0-9]{13}\|[^|<>]{1,165}\|[^|<>]{1,165}',key):return
    kick=int(key[:13])
    phase=e.get('phase')
    if (phase=='final')!=(e.get('source')=='result'):return
    at=e.get('at')
    if type(at)!=int or not 0<at<4102444800000:return
    d=e.get('data') or {}
    if not isinstance(d,dict):return
    def label(x,n=160):
        return re.sub(r'[<>\x00]','',x)[:n] if isinstance(x,str) else ''
    def score(x):
        return x if isinstance(x,str) and re.fullmatch(r'\d{1,2}\s*[-–:]\s*\d{1,2}',x) else None
    data={'kick':kick}
    for k in ('home','away','league','half','model14','bucket','reason','clock'):
        if isinstance(d.get(k),str):data[k]=label(d[k])
    for k in ('ht','projected','preHT'):
        if score(d.get(k)):data[k]=d[k]
    if isinstance(d.get('state'),str) and re.fullmatch('[a-f0-9]{1,64}',d['state']):data['state']=d['state']
    for k in ('critical','accelerating','stalled','late'):
        if type(d.get(k))==bool:data[k]=d[k]
    if isinstance(d.get('previousId'),str) and re.fullmatch('[0-9a-f]{32}',d['previousId']):data['previousId']=d['previousId']
    if phase=='pre':
        if isinstance(d.get('table'),list) and len(d['table'])==2:
            cols=('pos','p','w','d','l','gf','ga','pts')
            if all(isinstance(t,dict) and all(number(t.get(k)) for k in cols) for t in d['table']):
                data['table']=[{k:t[k] for k in cols} for t in d['table']]
        if isinstance(d.get('elo'),list) and len(d['elo'])==2 and all(map(number,d['elo'])):data['elo']=d['elo']
        profile=d.get('profile')
        if isinstance(profile,dict) and number(profile.get('n')) and number(profile.get('draw')) and (number(profile.get('mean')) or all(number(profile.get(k)) for k in ('home','away'))):
            data['profile']={k:profile[k] for k in ('n','draw','home','away','mean','over','htN','htHome','htAway') if number(profile.get(k))}
            fields=('p','w','d','l','gf','ga')
            venue=profile.get('venue')
            if isinstance(venue,list) and len(venue)==2 and all(isinstance(t,dict) and all(number(t.get(k)) for k in fields) for t in venue):
                data['profile']['venue']=[{k:t[k] for k in fields} for t in venue]
        def valid(v):return isinstance(v,list) and len(v)==2 and all(map(number,v))
        if isinstance(d.get('formRows'),list) and len(d['formRows'])==2 and all(isinstance(t,list) for t in d['formRows']):
            data['formRows']=[[dict(ft=g['ft'],ht=g['ht'] if valid(g.get('ht')) else None,date=label(g.get('date'),10),op=label(g.get('op'),60),own=g.get('own') is True,src=label(g.get('src'),24)) for g in t[:15] if isinstance(g,dict) and valid(g.get('ft'))] for t in d['formRows']]
        market=d.get('market') or {}
        if isinstance(market,dict) and isinstance(market.get('early'),list) and len(market['early'])==3 and all(map(number,market['early'])):
            data['prices']={'early':market['early'],'over25':market.get('over25') if number(market.get('over25')) else None}
        data['model']=label(d.get('model'),480)
        if d.get('late') or at>=kick:data['late']=True
    for k in ('pressure','side','next','pace','overLine','interval'):
        if number(d.get(k)):data[k]=d[k]
    for k in ('stats','delta'):
        if isinstance(d.get(k),dict):
            data[k]={name:v for name,v in list(d[k].items())[:45] if re.fullmatch(r'[\w %./()+-]{1,60}',name) and name not in ('__proto__','constructor','prototype') and isinstance(v,list) and len(v)==2 and all(map(number,v))}
    if phase=='live' and isinstance(d.get('windows'),dict):
        data['windows']={}
        for period in ('3','5','10'):
            w=d['windows'].get(period)
            if isinstance(w,dict) and number(w.get('seconds')) and isinstance(w.get('totals'),dict):
                data['windows'][period]=dict(seconds=w['seconds'],totals={k:v for k,v in w['totals'].items() if k in data.get('stats',{}) and isinstance(v,list) and len(v)==2 and all(map(number,v))})
    if phase=='final':
        if not score(e.get('score')) or not data.get('home') or not data.get('away'):return
        if isinstance(d.get('goals'),list):
            data['goals']=[dict(home_score=int(g['home_score']),away_score=int(g['away_score']),time=label(str(g.get('time','')),10),player=label(g.get('player'),65)) for g in d['goals'][:45] if isinstance(g,dict) and all(re.fullmatch('[0-9]{1,2}',str(g.get(k))) for k in ('home_score','away_score'))]
    grade=[]
    if phase=='final' and isinstance(e.get('grade'),list):
        for g in e['grade'][:80]:
            if isinstance(g,dict) and g.get('source') in ('engine','nvidia') and g.get('phase') in ('pre','live') and type(g.get('hit'))==bool and g.get('metric') in ('preHT','exact','result','next','liveFT','half','overLine','over25','btts'):
                grade.append({k:g[k] for k in ('source','phase','metric','hit')})
    return dict(grade=grade,id=e['id'],key=key,phase=phase,source=e['source'],at=at,score=score(e.get('score')),minute=label(e.get('minute'),20) or None,
                pick=e.get('pick') if e.get('pick') in ('1','X','2') else None,next=e.get('next') if e.get('next') in ('1','2') else None,
                exact=score(e.get('exact')),text=label(e.get('text'),600),data=data)

async def handle(db,body,clean,keys,readable):
    if clean:
        rows=[]
        for e in clean:
            r=safe(e)
            if r is None:continue
            # Keep every distinct observation, collapse repeat uploads from multiple phones.
            fields={k:v for k,v in r.items() if k not in ('id','at')}
            r['fingerprint']=hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()[:32]
            rows.append(r)
        await db.execute("""INSERT INTO public.radar_events(device,event_id,match_key,phase,source,snapshot)
         SELECT %s,x->>'fingerprint',x->>'key',x->>'phase',x->>'source',x-'fingerprint'
         FROM jsonb_array_elements(%s::jsonb) AS x ON CONFLICT DO NOTHING""",(SPACE,json.dumps(rows)))
        changed=sorted({r['key'] for r in rows})
        if changed:
            cur=await db.execute('SELECT DISTINCT match_key FROM public.radar_events WHERE '+VISIBLE+" AND phase='final' AND match_key=ANY(%s)",(SPACE,changed))
            finished=[row[0] for row in await cur.fetchall()]
            if finished:await settle_saved(db,finished,readable)
        return {'saved':len(clean),'skipped':len(clean)-len(rows)}
    args=[SPACE]
    where=VISIBLE
    if 'finishedDay' in body:
        try:start=datetime.strptime(body['finishedDay'],'%Y-%m-%d').replace(tzinfo=TR)
        except (TypeError,ValueError):raise HTTPException(400)
        if not 2002<=start.year<=2099:raise HTTPException(400)
        where+=' AND match_key >= %s AND match_key < %s'
        args.extend(str(int(t.timestamp()*1000))+'|' for t in (start,start+timedelta(days=1)))
    elif keys:
        where+=' AND match_key=ANY(%s)'
        args.append(keys)
        if body.get('preOnly'):where+=" AND phase='pre'"
        elif body.get('resume'):where+=" AND phase='live' AND source='engine'"
    else:raise HTTPException(400)
    offset=body.get('offset',0)
    if type(offset)!=int or not 0<=offset<=100000:raise HTTPException(400)
    query='SELECT snapshot,received,event_id FROM public.radar_events WHERE '+where
    if body.get('resume'):
        query='SELECT snapshot,received,event_id FROM (SELECT snapshot,received,event_id,row_number() OVER (PARTITION BY match_key ORDER BY received DESC) rn FROM public.radar_events WHERE '+where+') t WHERE rn<=14'
    cur=await db.execute('SELECT snapshot FROM ('+query+') z ORDER BY received,event_id LIMIT 251 OFFSET %s',(*args,offset))
    page=await cur.fetchall()
    return {'events':[v for row in page[:250] if (v:=safe(readable(row[0])))],'more':len(page)>250}

async def claim(db,device,body,readable):
    req=body['claim']
    if not isinstance(req,dict):raise HTTPException(400)
    key,source,phase,state=[req.get(k) for k in ('key','source','phase','state')]
    if not isinstance(key,str) or len(key)>350 or not re.fullmatch(r'[0-9]{13}\|[^|<>]+\|[^|<>]+',key):raise HTTPException(400)
    if source not in ('engine','nvidia') or phase not in ('live','pre'):raise HTTPException(400)
    if not isinstance(state,str) or not re.fullmatch('[a-f0-9]{0,64}',state) or (phase=='live' and not state):raise HTTPException(400)
    job=hashlib.sha256(json.dumps([key,source,phase,state]).encode()).hexdigest()
    await db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(job,))
    cur=await db.execute("SELECT snapshot FROM public.radar_events WHERE "+VISIBLE+"""
      AND match_key=%s AND phase=%s AND source=%s
      AND coalesce(snapshot->'data'->>'late','false')!='true'
      AND ((%s='pre' AND (%s='' OR snapshot->'data'->>'state'=%s)) OR (%s='live' AND snapshot->'data'->>'state'=%s AND received>now()-interval '90 seconds'))
      ORDER BY received,event_id LIMIT 8""",(SPACE,key,phase,source,phase,state,state,phase,state))
    for row in await cur.fetchall():
        e=safe(readable(row[0]))
        if e and not e['data'].get('late') and (phase=='live' or source=='nvidia' or e['data'].get('model')):
            return {'status':'ready','event':e}
    cur=await db.execute("""INSERT INTO public.analysis_leases AS l(job,holder,until_at)
        VALUES(%s,%s,now()+interval '80 seconds')
        ON CONFLICT(job) DO UPDATE SET holder=excluded.holder,until_at=excluded.until_at
        WHERE l.until_at<=now() RETURNING job""",(job,device))
    if not await cur.fetchone():return {'status':'wait'}
    if phase=='pre' and source=='engine' and state in ('18','19'):
        from market import history18
        return {'status':'compute',**await history18(db,key)}
    return {'status':'compute'}

async def settle_saved(db,keys,readable):
    from scoring import evaluate,save
    groups={}
    cur=await db.execute('SELECT snapshot FROM public.radar_events WHERE '+VISIBLE+' AND match_key=ANY(%s)',(SPACE,keys))
    for row in await cur.fetchall():
        e=safe(readable(row[0]))
        if e:groups.setdefault(e['key'],{}).setdefault(e['id'],e)
    await save(db,[g for group in groups.values() for g in evaluate(group.values())])

def clean_team(s):
    s=re.sub(r'\b(fc|afc|cf|sl|sk|ac|sc|fk|club)\b','',s.lower())
    return re.sub(r'[ .-]','',s.replace('utd','united'))

async def catch_up(archive,remote,readable):
    import asyncio,logging,time
    while True:
        delay=300
        try:
            now=int(time.time()*1000)
            async with await archive.connect() as db:
                await db.execute("DELETE FROM public.analysis_leases WHERE until_at<now()")
                cur=await db.execute("SELECT match_key FROM public.radar_events WHERE "+VISIBLE+"""
                   AND match_key >= %s AND match_key < %s GROUP BY match_key
                   HAVING NOT bool_or(phase='final')""",(SPACE,str(now-3*86400000),str(now-90*60000)))
                keys={row[0] for row in await cur.fetchall() if re.match(r'^\d{13}\|',row[0])}
            days={datetime.fromtimestamp(int(k[:13])/1000,TR).date() for k in keys}
            for day in sorted(days|{d-timedelta(days=1) for d in days},reverse=True):
                url='https://sportscore.com/api/v1/fixtures/?sport=football&date='+str(day)+'&status=finished&limit=200'
                data=await remote(url)
                batch=[]
                for m in data.get('matches',[]):
                    if m.get('status')!='finished':continue
                    try:
                        kick=int(datetime.fromisoformat(m['time'].replace('Z','+00:00')).timestamp()*1000)
                        key=str(kick)+'|'+clean_team(m['home'])+'|'+clean_team(m['away'])
                        if key not in keys:continue
                        score=str(int(m['home_score']))+'-'+str(int(m['away_score']))
                        detail=dict(home=m['home'],away=m['away'],league=m.get('competition',''),kick=kick)
                        if all(str(m.get(k)).isdigit() for k in ['home_ht_score','away_ht_score']):
                            detail['ht']=str(m['home_ht_score'])+'-'+str(m['away_ht_score'])
                        batch.append(dict(id=hashlib.sha256((key+score).encode()).hexdigest()[:32],key=key,source='result',phase='final',at=now,score=score,text='MS '+score,data=detail))
                    except (KeyError,TypeError,AttributeError,ValueError):continue
                if batch:
                    async with await archive.connect() as db:await handle(db,{},batch,[],readable)
                await asyncio.sleep(2)
        except Exception as exc:
            logging.getLogger('uvicorn.error').warning('Final sync %s',type(exc).__name__)
            retry=getattr(getattr(exc,'response',None),'headers',{}).get('retry-after','')
            if retry.isdigit():delay=max(delay,int(retry))
        await asyncio.sleep(delay)
