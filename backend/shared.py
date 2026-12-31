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
        data['model']=label(d.get('model'),480)
        if d.get('late') or at>=kick:data['late']=True
    for k in ('pressure','side','next','pace','overLine','interval'):
        if number(d.get(k)):data[k]=d[k]
    for k in ('stats','delta'):
        if isinstance(d.get(k),dict):
            data[k]={name:v for name,v in list(d[k].items())[:45] if re.fullmatch(r'[\w %./()+-]{1,60}',name) and name not in ('__proto__','constructor','prototype') and isinstance(v,list) and len(v)==2 and all(map(number,v))}
    if phase=='final':
        if not score(e.get('score')) or not data.get('home') or not data.get('away'):return
        if isinstance(d.get('goals'),list):
            data['goals']=[dict(home_score=int(g['home_score']),away_score=int(g['away_score']),time=label(str(g.get('time','')),10),player=label(g.get('player'),65)) for g in d['goals'][:45] if isinstance(g,dict) and all(re.fullmatch('[0-9]{1,2}',str(g.get(k))) for k in ('home_score','away_score'))]
    grade=[]
    if phase=='final' and isinstance(e.get('grade'),list):
        for g in e['grade'][:80]:
            if isinstance(g,dict) and g.get('source') in ('engine','nvidia') and g.get('phase') in ('pre','live') and type(g.get('hit'))==bool and g.get('metric') in ('preHT','exact','result','next','liveFT','half','overLine'):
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
      AND (%s='pre' OR (snapshot->'data'->>'state'=%s AND received>now()-interval '90 seconds'))
      ORDER BY received,event_id LIMIT 8""",(SPACE,key,phase,source,phase,state))
    for row in await cur.fetchall():
        e=safe(readable(row[0]))
        if e and not e['data'].get('late') and (phase=='live' or source=='nvidia' or e['data'].get('model')):
            return {'status':'ready','event':e}
    cur=await db.execute("""INSERT INTO public.analysis_leases AS l(job,holder,until_at)
        VALUES(%s,%s,now()+interval '80 seconds')
        ON CONFLICT(job) DO UPDATE SET holder=excluded.holder,until_at=excluded.until_at
        WHERE l.until_at<=now() RETURNING job""",(job,device))
    return {'status':'compute' if await cur.fetchone() else 'wait'}
