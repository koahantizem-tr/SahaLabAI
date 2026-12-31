"""Settle football forecasts against observed outcomes. Null means unresolved."""
import json,re

def pair(v):
    m=re.fullmatch(r'(\d{1,2})\s*[-–:]\s*(\d{1,2})',str(v))
    if m:return tuple(map(int,m.groups()))

def evaluate(events):
    events=sorted(events,key=lambda e:(e['at'],e['id']))
    finals=[e for e in events if e['phase']=='final' and pair(e.get('score'))]
    if not finals:return []
    h,a=pair(finals[-1]['score'])
    ft=f'{h}-{a}'
    finals=[e['data'] for e in finals if pair(e['score'])==(h,a)]
    ht=next((d['ht'] for d in reversed(finals) if pair(d.get('ht'))),None)
    goals=max((d.get('goals') or [] for d in finals),key=len)
    seen=set();out=[]
    for e in events:
        phase=e['phase'];d=e['data'];src=e['source']
        if phase=='final' or d.get('late') or (phase=='pre' and e['at']>=d['kick']):continue
        def add(metric,pred,actual,group=''):
            if pred is None:return
            key=(src,phase,metric,group)
            counted=actual is not None and key not in seen
            if counted:seen.add(key)
            out.append(dict(k=e['key'],pid=e['id'],phase=phase,src=src,at=e['at'],metric=metric,pred=str(pred),
                 actual=actual,hit=None if actual is None else str(pred)==actual,counted=counted,ft=ft,ht=ht))
        add('result',e.get('pick'),'1' if h>a else '2' if a>h else 'X')
        add('exact',e.get('exact'),ft)
        if phase=='pre':
            add('preHT',d.get('preHT'),ht)
            if src=='engine':
                probs=re.findall(r'%(\d{1,3})',d.get('model','').split('\n')[-1])
                if len(probs)==2:
                    for metric,p,actual in [('over25',int(probs[0]),h+a>=3),('btts',int(probs[1]),min(h,a)>0)]:
                        if p!=50 and p<=100:add(metric,str(int(p>50)),str(int(actual)))
            continue
        if d.get('half')=='HT':add('half',d.get('projected'),ht)
        if d.get('half')=='FT':add('liveFT',d.get('projected'),ft)
        if 'overLine' in d:add('overLine',str(d['overLine']),str(d['overLine']) if h+a>d['overLine'] else 'under',d['overLine'])
        if e.get('next') and pair(e.get('score')):
            x,y=pair(e['score']);actual=None
            if x<=h and y<=a:
                if x==h or y==a:actual='1' if x<h else '2' if y<a else '0'
                else:
                    for g in goals:
                        p=(g['home_score'],g['away_score'])
                        if p in ((x+1,y),(x,y+1)):
                            actual='1' if p[0]>x else '2';break
            add('next',e['next'],actual,(x,y))
    return out

async def save(db,items):
    if not items:return
    await db.execute("""INSERT INTO public.forecast_scores
      (match_key,prediction_id,phase,source,issued_ms,metric,prediction,actual,hit,counted,ft,ht)
      SELECT DISTINCT ON (k,pid,metric) k,pid,phase,src,at,metric,pred,actual,hit,counted,ft,ht
      FROM jsonb_to_recordset(%s::jsonb) AS r(k text,pid text,phase text,src text,at bigint,metric text,pred text,actual text,hit boolean,counted boolean,ft text,ht text)
      ORDER BY k,pid,metric
      ON CONFLICT(match_key,prediction_id,metric) DO UPDATE SET actual=excluded.actual,hit=excluded.hit,
      counted=excluded.counted,ft=excluded.ft,ht=excluded.ht,updated=now()""",(json.dumps(items),))
