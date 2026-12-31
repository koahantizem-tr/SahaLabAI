"""League-level descriptive samples. No future results or synthetic odds."""
import asyncio, csv, io, json, logging
from datetime import datetime, timedelta
from collections import Counter
from zoneinfo import ZoneInfo
import httpx
import archive

DIVS = ('T1','E0','D1','SP1','I1','F1','N1','P1','E1','E2','E3','EC','SC0','SC1','SC2','SC3','D2','SP2','I2','F2','B1','G1')
BASE='https://www.football-data.co.uk/'
totals={}
UK=ZoneInfo('Europe/London')
log=logging.getLogger("uvicorn.error")
UPSERT="""INSERT INTO public.football_prices AS p(division,day,home,away,early,closing,hg,ag,hh,ah)
SELECT * FROM jsonb_to_recordset(%s::jsonb) AS r(division text,day date,home text,away text,early numeric[],closing numeric[],hg smallint,ag smallint,hh smallint,ah smallint)
ON CONFLICT(division,day,home,away) DO UPDATE SET
early=excluded.early,closing=coalesce(excluded.closing,p.closing),hg=excluded.hg,ag=excluded.ag,
hh=coalesce(excluded.hh,p.hh),ah=coalesce(excluded.ah,p.ah),observed=now()
WHERE excluded.hg IS NOT NULL AND (p.early,p.closing,p.hg,p.ag,p.hh,p.ah) IS DISTINCT FROM
(excluded.early,excluded.closing,excluded.hg,excluded.ag,excluded.hh,excluded.ah)"""

def triplet(r,prefix):
    try:
        result=[float(r[prefix+k]) for k in 'HDA']
        if all(1<x<1000 for x in result):
            return result
    except (TypeError,ValueError,KeyError):
        pass

def parse(raw,fixtures=False):
    rows={}
    for r in csv.DictReader(io.StringIO(raw.lstrip('\ufeff'))):
        try:
            div=r['Div']
            if div not in DIVS: continue
            day=datetime.strptime(r['Date'],'%d/%m/%Y').date().isoformat()
            h,a=r['HomeTeam'].strip(),r['AwayTeam'].strip()
            early=triplet(r,'Avg')
            if not h or not a or not early:continue
            row=dict(division=div,day=day,home=h,away=a,early=early)
            if fixtures:
                try:
                    over,under=float(r['Avg>2.5']),float(r['Avg<2.5'])
                    if 1<over<1000 and 1<under<1000:
                        row['over25']=under/(under+over)
                except (KeyError,TypeError,ValueError):
                    pass
            if not fixtures:
                hg,ag=int(r['FTHG']),int(r['FTAG'])
                if min(hg,ag)<0:continue
                row.update(hg=hg,ag=ag,closing=triplet(r,'AvgC'))
                if (r.get('HTHG') or '').isdigit() and (r.get('HTAG') or '').isdigit():
                    hh,ah=int(r['HTHG']),int(r['HTAG'])
                    if hh<=hg and ah<=ag:row.update(hh=hh,ah=ah)
            rows[div,day,h,a]=row
        except (KeyError,ValueError,TypeError,AttributeError):
            continue
    return list(rows.values())

async def refresh():
    today=datetime.now(UK).date()
    year=today.year-int(today.month<7)
    async with await archive.connect() as db:
        cur=await db.execute('SELECT division, min(day),max(day) FROM public.football_prices WHERE hg IS NOT NULL GROUP BY division')
        coverage={d:(a,b) for d,a,b in await cur.fetchall()}
    async with httpx.AsyncClient(follow_redirects=True,timeout=14) as client:
        paths=['fixtures.csv']
        for y in range(year,year-3,-1):
            for d in DIVS:
                if y<year and d in coverage and coverage[d][0].year<=y and coverage[d][1].year>=y+1:continue
                paths.append(f'mmz4281/{y%100:02}{(y+1)%100:02}/{d}.csv')
        for path in paths:
            try:
                resp=await client.get(BASE+path)
                if resp.status_code==429:break
                resp.raise_for_status()
                try: raw=resp.content.decode('utf-8-sig')
                except UnicodeDecodeError:raw=resp.content.decode('latin1')
                rows=parse(raw,path=='fixtures.csv')
                if rows:
                    async with await archive.connect() as db:
                        await db.execute(UPSERT,(json.dumps(rows),))
                    if path=='fixtures.csv':
                        totals.clear()
                        totals.update({(r['division'],r['day'],r['home'],r['away']):r['over25'] for r in rows if 'over25' in r})
                log.info('Football-Data %s %d',path,len(rows))
            except Exception as exc:
                log.warning('Football-Data %s %s',path,type(exc).__name__)
            await asyncio.sleep(1)

async def worker():
    while True:
        try:await refresh()
        except Exception as exc:log.warning('Football-Data %s',type(exc).__name__)
        await asyncio.sleep(6*3600)

def summarize(rows):
    ft,ht,joint=Counter(),Counter(),Counter()
    over=both=0
    for h,a,x,y in rows:
        final=f'{h}-{a}'
        ft[final]+=1
        over+=h+a>2
        both+=min(h,a)>0
        if x is not None and y is not None:
            half=f'{x}-{y}'
            ht[half]+=1
            joint[half+' → '+final]+=1
    def top(c):return sorted(c.items(),key=lambda p:(-p[1],p[0]))[:3]
    return dict(n=sum(ft.values()),paired=sum(joint.values()),over=over,both=both,
                ht=top(ht),ft=top(ft),joint=top(joint))

def compare(history,early,closing):
    def near(a,b):return a and b and all(abs(float(x)-float(y))<=0.50000001 for x,y in zip(a,b,strict=True))
    pre=[r for r in history if near(r[0],early)]
    result={'early':early,'sample':summarize(r[2:] for r in pre)}
    if closing:
        result.update(closing=closing,closeSample=summarize(r[2:] for r in history if near(r[1],closing)),
                      bothSample=summarize(r[2:] for r in pre if near(r[1],closing)))
    return result

async def daily(day):
    if day>datetime.now(UK).date()+timedelta(days=30):return []
    async with await archive.connect() as db:
        cur=await db.execute('SELECT division,home,away,early,closing,hg FROM public.football_prices WHERE day=%s',(day,))
        items=await cur.fetchall()
        out=[]
        for div in sorted(set(row[0] for row in items)):
            cur=await db.execute("""SELECT early,closing,hg,ag,hh,ah FROM public.football_prices
                WHERE division=%s AND day<%s AND day>=%s AND hg IS NOT NULL""",(div,day,day-timedelta(days=1095)))
            history=await cur.fetchall()
            for d,h,a,early,closing,hg in items:
                if d==div:out.append(dict(home=h,away=a,division=d,over25=totals.get((d,day.isoformat(),h,a)),**compare(history,early,closing if hg is not None else None)))
        return out

def team18(s):
    import re,unicodedata
    s=unicodedata.normalize('NFKD',s.lower().replace('ı','i')).encode('ascii','ignore').decode()
    s=re.sub(r'\b(fc|afc|cf|sl|sk|ac|sc|fk|club)\b','',s)
    s=re.sub('[^a-z0-9]','',s.replace('utd','united'))
    return {'manchesterunited':'manunited','manchestercity':'mancity','leedsunited':'leeds','newcastleunited':'newcastle',
            'tottenhamhotspur':'tottenham','nottinghamforest':'nottmforest','coventrycity':'coventry','ipswichtown':'ipswich',
            'westhamunited':'westham','leicestercity':'leicester','sheffieldunited':'sheffieldunited','wolverhamptonwanderers':'wolves',
            'parissaintgermain':'parissg','internazionale':'inter','bayernmunchen':'bayernmunich','borussiadortmund':'dortmund',
            'atleticomadrid':'athmadrid','athleticbilbao':'athbilbao'}.get(s,s)

async def history18(db,key):
    kick,h,a=key.split('|')
    day=datetime.fromtimestamp(int(kick)/1000,UK).date()
    cutoff=min(day,datetime.now(UK).date())
    cur=await db.execute("""SELECT DISTINCT division,home FROM public.football_prices
            WHERE day<%s AND day>=%s AND hg IS NOT NULL""",(cutoff,cutoff-timedelta(days=365)))
    teams=await cur.fetchall()
    pair=[]
    for team in [h,a]:
        hits=[(div,name) for div,name in teams if team18(name)==team18(team)]
        if len(hits)!=1:return {}
        pair.append(hits[0])
    if pair[0][0]!=pair[1][0] or pair[0]==pair[1]:return {}
    div=pair[0][0]
    form=[]
    for _,name in pair:
        cur=await db.execute("""SELECT day,home,away,hg,ag,hh,ah FROM public.football_prices
          WHERE division=%s AND (home=%s OR away=%s) AND day<%s AND hg IS NOT NULL ORDER BY day DESC LIMIT 24""",(div,name,name,cutoff))
        form.append([dict(date=t.isoformat(),op=y if x==name else x,own=x==name,src='Football-Data',
                       ft=[u,v] if x==name else [v,u],ht=None if j is None or k is None else [j,k] if x==name else [k,j])
                   for t,x,y,u,v,j,k in await cur.fetchall()])
    out={'form':form}
    season=cutoff.replace(year=cutoff.year-int(cutoff.month<7),month=7,day=1)
    cur=await db.execute('SELECT home,away,hg,ag,hh,ah FROM public.football_prices WHERE division=%s AND day>=%s AND day<%s AND hg IS NOT NULL',(div,season,cutoff))
    out['profile']=league19(await cur.fetchall(),[p[1] for p in pair])
    cur=await db.execute("SELECT early FROM public.football_prices WHERE division=%s AND day=%s AND home=%s AND away=%s AND hg IS NULL",(div,day,pair[0][1],pair[1][1]))
    row=await cur.fetchone()
    if row:out['prices']=dict(early=list(map(float,row[0])),over25=totals.get((div,day.isoformat(),pair[0][1],pair[1][1])))
    return out

def league19(matches,teams):
    if not matches:return None
    def summarize_team(name,venue):
        pairs=[(h,a) if x==name else (a,h) for x,y,h,a,*rest in matches
               if name in (x,y) and (venue is None or (name==x)==venue)]
        return dict(p=len(pairs),w=sum(h>a for h,a in pairs),d=sum(h==a for h,a in pairs),
            l=sum(h<a for h,a in pairs),gf=sum(h for h,a in pairs),ga=sum(a for h,a in pairs))
    tables={name:summarize_team(name,None) for name in set(x for row in matches for x in row[:2])}
    for t in tables.values():t['pts']=3*t['w']+t['d']
    def key(t):return t['pts'],t['gf']-t['ga'],t['gf']
    for t in tables.values():t['pos']=1+sum(key(v)>key(t) for v in tables.values())
    if not all(t in tables for t in teams):return None
    n=len(matches)
    halves=[r for r in matches if None not in r[4:6]]
    return dict(n=n,home=sum(r[2] for r in matches)/n,away=sum(r[3] for r in matches)/n,
      draw=sum(r[2]==r[3] for r in matches)/n,over=sum(r[2]+r[3]>=3 for r in matches)/n,
      htN=len(halves),htHome=sum(r[4] for r in halves)/max(1,len(halves)),htAway=sum(r[5] for r in halves)/max(1,len(halves)),
      table=[tables[t] for t in teams],venue=[summarize_team(t,i==0) for i,t in enumerate(teams)])
