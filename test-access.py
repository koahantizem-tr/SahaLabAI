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
