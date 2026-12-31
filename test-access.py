"""Run in a disposable pg_virtualenv only."""
import asyncio,os,secrets,sys
from pathlib import Path
import psycopg
sys.path.insert(0,'backend')
import access_keys as acl

async def verify():
    async with await psycopg.AsyncConnection.connect('') as db:
        await db.execute('CREATE TEMP TABLE mobile_passes (id uuid default gen_random_uuid(),digest text unique,plan text,bound text,activated timestamptz,expires timestamptz,created timestamptz default now(),disabled boolean default false)')
        class Temporary:
            async def execute(self,statement,params=None):
                return await db.execute(statement.replace('public.mobile_passes','pg_temp.mobile_passes'),params)
        async def hit(device,op,**extra):
            return await acl.handle(Temporary(),device,dict(op=op,**extra))
        code=secrets.token_hex(32)
        await db.execute("insert into pg_temp.mobile_passes(digest,plan) values (%s,'owner')",(acl.digest(code),))
        assert (await hit('owner','activate',code=code))['plan']=='owner'
        assert (await hit('second','activate',code=code))['error']=='invalid'
        assert (await hit('second','issue',plan='owner'))['error']=='denied'
        assert (await hit('owner','issue',plan='owner'))['error']=='plan'
        for plan in acl.PLANS:
            key=await hit('owner','issue',plan=plan)
            a=await hit('a','activate',code=key['code'])
            assert a['plan']==plan
            if plan=='trial':assert (a['expires']-a['server']).total_seconds()==300
            assert (await hit('b','activate',code=key['code']))['error']=='invalid'
            assert (await hit('a','list'))['error']=='denied'
            await hit('owner','change',id=key['id'],plan='week')
            assert (await hit('a','status'))['plan']=='week'
            changed=await hit('owner','replace',id=key['id'],plan='month')
            assert (await hit('a','status'))['error']=='required'
            assert (await hit('b','activate',code=changed['code']))['plan']=='month'
            await hit('owner','revoke',id=key['id'])
            assert (await hit('b','status'))['error']=='required'
        print('PASS: five license plans, binding, permissions, reset and revoke')
if __name__=='__main__':
    assert 'PGPORT' in os.environ
    asyncio.run(verify())

async def shared_test():
    import shared,server
    async with await psycopg.AsyncConnection.connect('') as db:
        await db.execute("CREATE TABLE public.radar_events(device text,event_id text,match_key text,phase text,source text,snapshot jsonb,received timestamptz default now(),primary key(device,event_id))")
        await db.execute("CREATE TABLE public.analysis_leases(job text primary key,holder text,until_at timestamptz)")
    key="1798659000000|fulham|arsenal"
    body={'claim':dict(key=key,phase='pre',source='engine',state='')}
    async def claim(i):
        async with await psycopg.AsyncConnection.connect('') as db:
            return (await shared.claim(db,str(i),body,server.readable_event))['status']
    statuses=await asyncio.gather(*(claim(i) for i in range(5)))
    assert statuses.count('compute')==1 and statuses.count('wait')==4,statuses
    event=dict(id='a'*32,at=1798600000000,key=key,phase='pre',source='engine',data={'model':'İY 0-1  ·  MS 1-2','secret':'hidden'},exact='1-2')
    async with await psycopg.AsyncConnection.connect('') as db:
        await shared.handle(db,{},[event]*5,[],server.readable_event)
        data=await shared.handle(db,{'finishedDay':'2026-12-30'},[],[],server.readable_event)
        assert len(data['events'])==1 and data['events'][0]['data']['preHT']=='0-1' and 'secret' not in str(data)
    assert (await asyncio.gather(*(claim(i) for i in range(5))))==['ready']*5
    print('PASS: five devices, one worker, one saved prediction and five cache hits')
if __name__=='__main__':
    asyncio.run(shared_test())
async def final_test():
    import shared,server
    async with await psycopg.AsyncConnection.connect('') as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS public.forecast_scores (match_key text NOT NULL, prediction_id text NOT NULL, phase text NOT NULL, source text NOT NULL, issued_ms bigint NOT NULL, metric text NOT NULL, prediction text NOT NULL, actual text, hit boolean, counted boolean NOT NULL, ft text NOT NULL, ht text, updated timestamptz DEFAULT now(), PRIMARY KEY(match_key,prediction_id,metric))""")
        key="1798659000000|fulham|arsenal"
        event=dict(id='b'*32,at=1798680000000,key=key,phase='final',source='result',score='1-2',data={'home':'Fulham','away':'Arsenal','ht':'0-1'})
        await shared.handle(db,{},[event],[],server.readable_event)
        cur=await db.execute('SELECT metric,hit FROM public.forecast_scores WHERE counted')
        assert dict(await cur.fetchall())=={'exact':True,'preHT':True}
        print('PASS: final score and half-time accuracy persisted')
if __name__=='__main__':
    asyncio.run(final_test())
