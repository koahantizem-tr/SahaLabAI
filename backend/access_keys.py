import secrets,hashlib
PLANS=('trial','week','fortnight','month','unlimited')

def digest(value):
    return hashlib.sha256(value.strip().upper().encode()).hexdigest()

async def handle(db,device,action):
    # Lock per installation to avoid consuming two keys on simultaneous requests.
    await db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(device,))
    cur=await db.execute("""SELECT plan,expires FROM public.mobile_passes WHERE bound=%s
      AND NOT disabled AND (expires IS NULL OR expires>now())
      ORDER BY (plan='owner') DESC, expires DESC NULLS FIRST LIMIT 1""",(device,))
    row=await cur.fetchone()
    op=action.get('op')
    if op in ('issue','revoke','list','change','replace'):
        if not row or row[0]!='owner':return {'error':'denied'}
        if op=='issue':
            plan=action.get('plan')
            if plan not in PLANS:return {'error':'plan'}
            code='SL-'+secrets.token_hex(16).upper()
            cur=await db.execute('INSERT INTO public.mobile_passes(digest,plan) VALUES (%s,%s) RETURNING id',(digest(code),plan))
            return {'code':code,'id':str((await cur.fetchone())[0])}
        if op in ('change','replace'):
            plan=action.get('plan')
            if plan not in PLANS:return {'error':'plan'}
            key_id=str(action.get('id'))
            if op=='replace':
                code='SL-'+secrets.token_hex(16).upper()
                cur=await db.execute("""UPDATE public.mobile_passes SET digest=%s,plan=%s,bound=NULL,activated=NULL,expires=NULL
                  WHERE id::text=%s AND NOT disabled AND plan!='owner' RETURNING id""",(digest(code),plan,key_id))
                if not await cur.fetchone():return {'error':'missing'}
                return {'code':code,'id':key_id}
            await db.execute("""UPDATE public.mobile_passes SET plan=%s,expires=CASE WHEN activated IS NULL THEN NULL ELSE
              now()+CASE %s::text WHEN 'trial' THEN interval '5 minutes' WHEN 'week' THEN interval '7 days'
              WHEN 'fortnight' THEN interval '15 days' WHEN 'month' THEN interval '1 month' ELSE NULL END END
              WHERE id::text=%s AND NOT disabled AND plan!='owner'""",(plan,plan,key_id))
        if op=='revoke':
            await db.execute("UPDATE public.mobile_passes SET disabled=true WHERE id::text=%s AND plan!='owner'",(str(action.get('id')),))
        cur=await db.execute("""SELECT id,plan,activated,expires FROM public.mobile_passes WHERE NOT disabled AND plan!='owner'
             ORDER BY created DESC LIMIT 100""")
        return {'items':[dict(zip(('id','plan','activated','expires'),r)) for r in await cur.fetchall()]}
    if not row and op=='activate':
        code=action.get('code')
        if not isinstance(code,str) or len(code)>80:return {'error':'invalid'}
        cur=await db.execute("""UPDATE public.mobile_passes SET bound=%s,activated=now(),
          expires=now()+CASE plan WHEN 'trial' THEN interval '5 minutes' WHEN 'week' THEN interval '7 days'
          WHEN 'fortnight' THEN interval '15 days' WHEN 'month' THEN interval '1 month' ELSE NULL END
          WHERE digest=%s AND bound IS NULL AND NOT disabled RETURNING plan,expires""",(device,digest(code)))
        row=await cur.fetchone()
    if not row:return {'error':'invalid' if op=='activate' else 'required'}
    cur=await db.execute('SELECT now()')
    return {'plan':row[0],'expires':row[1],'server':(await cur.fetchone())[0]}
