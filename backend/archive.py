"""Store only public fixture data. No mobile credentials or identifiers."""
import os
import asyncio
import json
import time

last = {}
lock = asyncio.Lock()
url = os.getenv("DATABASE_URL")
SQL = """
INSERT INTO public.match_archive AS a (kick, home, away, league, forecast, live_score)
SELECT DISTINCT ON (kick, home, away) kick, home, away, league, forecast, score
FROM jsonb_to_recordset(%s::jsonb)
AS x(kick timestamptz, home text, away text, league text, forecast jsonb, score text)
ON CONFLICT (kick, home, away) DO UPDATE SET
 forecast=coalesce(a.forecast, excluded.forecast),
 live_score=coalesce(excluded.live_score, a.live_score), updated=now()
WHERE (a.forecast IS NULL AND excluded.forecast IS NOT NULL)
 OR (excluded.live_score IS NOT NULL AND excluded.live_score IS DISTINCT FROM a.live_score)
"""

async def connect():
    import psycopg
    return await psycopg.AsyncConnection.connect(url,connect_timeout=7)

def payload(rows):
    return [{k:r.get(k) for k in ('kick','home','away','league','forecast','score')}
            for r in rows if r.get('kick') and not r.get('conflict')]

async def save(kind,rows):
    if not url or not rows:
        return
    async with lock:
        if time.monotonic()<last.get(kind,0):
            return
        try:
            async with await connect() as db:
                await db.execute(SQL,(json.dumps(payload(rows)),))
            last[kind]=time.monotonic()+(55 if kind=='live' else 300)
        except Exception as exc:
            reason = next((k for k in ('authentication','timeout','unsupported','permission','resolve','SSL','endpoint','connection refused','password','invalid') if k in str(exc)), 'other')
            print('archive',type(exc).__name__,reason,getattr(exc,'sqlstate',None),flush=True)
            last[kind]=time.monotonic()+45

async def recent():
    async with await connect() as db:
        cursor=await db.execute("""SELECT home,away,league,kick,forecast,live_score,updated
         FROM public.match_archive WHERE forecast IS NOT NULL OR live_score IS NOT NULL
         ORDER BY updated DESC, kick DESC LIMIT 80""")
        return [dict(zip(('home','away','league','kick','forecast','score','updated'),r))
                for r in await cursor.fetchall()]
