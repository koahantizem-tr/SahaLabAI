import asyncio, re, ssl, os, time, unicodedata
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta
from pathlib import Path
from difflib import SequenceMatcher
from fastapi import FastAPI
from fastapi.responses import FileResponse
from analysis import forecast, describe
import httpx

app = FastAPI(docs_url=None, redoc_url=None)
TR = ZoneInfo("Europe/Istanbul")
cache = {}
locks = {}

clock = time.monotonic
FM = "Football Mania"
SS = "SportScore"
OL = "OpenLigaDB"
OF = "OpenFootball"


def now():
    return datetime.now(TR)


async def remote(url, body=None):
    headers = {
        "User-Agent": "SahaLab/0.2",
        "Accept": "application/json, text/event-stream",
    }
    async with httpx.AsyncClient(
        timeout=14, headers=headers, verify=ssl.create_default_context()
    ) as c:
        r = await c.post(url, json=body) if body else await c.get(url)
        r.raise_for_status()
        return r.json()


async def read(key, ttl, loader):
    for old in list(cache):
        if cache[old][0] + 900 < clock() and not locks[old].locked():
            cache.pop(old, None)
            locks.pop(old, None)
    async with locks.setdefault(key, asyncio.Lock()):
        if key not in cache or clock() >= cache[key][0]:
            rows = []
            error = ""
            wait = ttl
            try:
                rows = await asyncio.wait_for(loader(), 17)
            except Exception as exc:
                error = "erişilemedi"
                if isinstance(exc, httpx.HTTPStatusError):
                    error = "HTTP " + str(exc.response.status_code)
                    retry = exc.response.headers.get("retry-after", "")
                    if exc.response.status_code == 429:
                        wait = max(180, int(retry) if retry.isdigit() else 300)
                else:
                    wait = 60
                print(key, type(exc).__name__, flush=True)
            cache[key] = (
                clock() + wait,
                dict(
                    source=key.split(":")[0],
                    key=key,
                    error=error,
                    count=len(rows),
                    at=now().isoformat(),
                ),
                rows,
            )
        return cache[key][1:]


def item(src, h, a, league, when=None, score=None, minute="", url=""):
    return dict(
        home=h,
        away=a,
        league=league,
        kick=when.astimezone(TR).isoformat() if when else None,
        score=score,
        minute=str(minute or ""),
        sources=[src],
        url=url,
        conflict=False,
    )


async def sport(day=None):
    path = (
        "fixtures/?sport=football&date=" + day + "&status=upcoming&limit=200"
        if day
        else "football/live/"
    )
    data = await remote("https://sportscore.com/api/v1/" + path)
    out = []
    for m in data["matches"]:
        if m["status"] != ("upcoming" if day else "live"):
            continue
        kick = datetime.fromisoformat(m["time"].replace("Z", "+00:00"))
        pair = [m["home_score"], m["away_score"]]
        score = "-".join(map(str, pair)) if not day and None not in pair else None
        out.append(
            item(
                SS,
                m["home"],
                m["away"],
                m["competition"],
                kick,
                score,
                (m.get("live_minute") or m.get("status_text")) if not day else "",
                "https://sportscore.com/" + m.get("url", "").lstrip("/"),
            )
        )
        if not day:
            out[-1]["sid"] = m.get("url", "").strip("/").split("/")[-1]
    return out


def parse_fm(text, day):
    rows = []
    league = "Football Mania"
    if not re.search(r"\d+ match(?:es)? in |No (?:live )?matches", text, re.I):
        raise ValueError("unknown feed")
    for line in text.splitlines():
        if "https://football-mania.com/fixtures/" in line:
            league = line.split(" [")[0]
            continue
        if not line.startswith("- "):
            continue
        parts = line[2:].split(" · ")
        if len(parts) < 4 or not parts[-1].startswith("https://football-mania.com/"):
            continue
        tag, names = parts[:2]
        if day:
            if not re.fullmatch(r"\d\d:\d\d", tag) or " vs " not in names:
                continue
            h, a = names.split(" vs ", 1)
            rows.append(
                item(
                    FM,
                    h,
                    a,
                    league,
                    datetime.fromisoformat(day + "T" + tag).replace(tzinfo=TR),
                    url=parts[-1],
                )
            )
        elif tag.startswith("LIVE"):
            g = re.fullmatch(r"(.+) (\d+) - (\d+) (.+)", names)
            if g:
                rows.append(
                    item(
                        FM,
                        g[1],
                        g[4],
                        league,
                        None,
                        g[2] + "-" + g[3],
                        tag[4:].strip(),
                        parts[-1],
                    )
                )
    if not day and not rows and re.search(r"\b[1-9]\d* match(?:es)? in ", text):
        raise ValueError("live schema")
    return rows


async def mania(day=None):
    args = {"format": "text", "timezone": "Europe/Istanbul"}
    if day:
        args["date"] = day
    params = dict(name="get_day_fixtures" if day else "get_live_scores", arguments=args)
    r = await remote(
        "https://livescoremcp.com/mcp",
        dict(jsonrpc="2.0", id=1, method="tools/call", params=params),
    )
    if r["result"].get("isError"):
        raise ValueError()
    return parse_fm(r["result"]["content"][0]["text"], day)


async def football(code, season):
    zone = {
        "en": "London",
        "es": "Madrid",
        "it": "Rome",
        "fr": "Paris",
        "de": "Berlin",
        "pt": "Lisbon",
        "nl": "Amsterdam",
    }[code]
    link = f"https://raw.githubusercontent.com/openfootball/football.json/master/{season}-{(season+1)%100:02d}/{code}.1.json"
    data = await remote(link)
    previous = []
    if any(
        str(now().date()) <= m["date"] <= str(now().date() + timedelta(days=2))
        for m in data["matches"]
    ):

        async def previous_results():
            base = f"https://raw.githubusercontent.com/openfootball/football.json/master/{season-1}-{season%100:02d}/{code}.1.json"
            return (await remote(base))["matches"]

        _, previous = await read(f"previous:{code}:{season}", 86400, previous_results)
    out = []
    history = sorted(
        (
            r
            for r in previous + data["matches"]
            if r["date"] < str(now().date()) and r.get("score")
        ),
        key=lambda r: r["date"],
    )
    for m in data["matches"]:
        if (
            m.get("score")
            and (not isinstance(m["score"], dict) or m["score"].get("ft"))
        ) or not re.fullmatch(r"\d\d:\d\d", m.get("time") or ""):
            continue
        kick = datetime.fromisoformat(m["date"] + "T" + m["time"]).replace(
            tzinfo=ZoneInfo("Europe/" + zone)
        )
        if (
            not now().date()
            <= kick.astimezone(TR).date()
            <= now().date() + timedelta(days=2)
        ):
            continue
        out.append(
            item(
                OF,
                m["team1"],
                m["team2"],
                data["name"],
                kick,
                url="https://github.com/openfootball/football.json",
            )
        )
        out[-1]["forecast"] = forecast(
            m["team1"], m["team2"], [r for r in history if r["date"] < m["date"]]
        )
    return out


async def germany(season):
    data = await remote(f"https://api.openligadb.de/getmatchdata/bl1/{season}")
    return [
        item(
            OL,
            m["team1"]["teamName"],
            m["team2"]["teamName"],
            m["leagueName"],
            datetime.fromisoformat(m["matchDateTimeUTC"].replace("Z", "+00:00")),
            url="https://www.openligadb.de/",
        )
        for m in data
        if not m["matchIsFinished"] and m.get("matchDateTimeUTC")
    ]


def normal(name):
    s = unicodedata.normalize("NFKD", name.casefold().replace("ı", "i"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\b(fc|afc|cf|sl|sk|ac|sc|fk|club)\b", " ", s)
    return " ".join(re.findall(r"\w+", s)).replace("utd", "united")


def similar(a, b):
    if not a or not b:
        return False
    if re.findall(r"\b(?:u\d+|women|w|ii|b|reserves)\b", a) != re.findall(
        r"\b(?:u\d+|women|w|ii|b|reserves)\b", b
    ):
        return False
    return a == b or SequenceMatcher(None, a, b).ratio() >= 0.92


def merge(rows):
    out = []
    groups = {}
    for m in rows:
        key = (m["kick"] or "")[:16] if not m["minute"] and not m["score"] else "live"
        names = normal(m["home"]), normal(m["away"])
        for pair, d in groups.setdefault(key, []):
            if pair != names and (
                m["sources"][0] in d["sources"]
                or not all(similar(a, b) for a, b in zip(pair, names))
            ):
                continue
            if m.get("forecast"):
                d["forecast"] = m["forecast"]
            for src in m["sources"]:
                if src not in d["sources"]:
                    d["sources"].append(src)
            if m["score"] and d["score"] and m["score"] != d["score"]:
                d["conflict"] = True
            if not d["score"]:
                d["score"] = m["score"]
            if m["url"].startswith("https://football-mania.com/"):
                d["url"] = m["url"]
            break
        else:
            d = {**m, "sources": m["sources"][:]}
            groups[key].append((names, d))
            out.append(d)
    return sorted(out, key=lambda d: (d["kick"] or "", d["league"]))


@app.get("/feed/{kind}")
async def feed(kind: str):
    if kind not in ("live", "today", "tomorrow"):
        return {"matches": [], "feeds": []}
    live = kind == "live"
    today = now()
    day = today.date() + timedelta(days=int(kind == "tomorrow"))
    date = None if live else str(day)
    jobs = []
    if live:
        jobs.append(read(SS + ":live", 60, sport))
    else:
        for dt in (day - timedelta(days=1), day):
            jobs.append(read(SS + ":" + str(dt), 600, lambda dt=dt: sport(str(dt))))
    if os.getenv("PERSONAL_MCP", "0") == "1":
        jobs.append(
            read(FM + ":" + (date or "live"), 60 if live else 600, lambda: mania(date))
        )
    if not live:
        season = day.year - int(day.month < 7)
        jobs.append(read(OL + ":" + str(season), 21600, lambda: germany(season)))
        jobs.extend(
            read(
                OF + ":" + code + str(season),
                21600,
                lambda code=code: football(code, season),
            )
            for code in ("en", "de", "es", "fr", "it", "nl", "pt")
        )
    results = await asyncio.gather(*jobs)
    tick = now()
    allrows = []
    meta = []
    for stat, rows in results:
        if not live:
            rows = [
                r
                for r in rows
                if r["kick"][:10] == date and r["kick"] > tick.isoformat()
            ]
        allrows.extend(rows)
        meta.append(dict(stat, selected=len(rows)))
    matches = merge(allrows)
    for m in matches:
        m["label"] = (
            "Skor çelişkisi"
            if m["conflict"]
            else (
                m["minute"] + " · " + (m["score"] or "–") if live else m["kick"][11:16]
            )
        )
        m["summary"] = describe(m)
        m["detail"] = None
        if live and not m["conflict"] and m.get("sid"):
            m["detail"] = m["sid"]
    if asyncio.current_task() is getattr(app.state,"warmer",None): record(kind, matches)
    return dict(
        matches=matches,
        feeds=meta,
        at=tick.isoformat(),
        date=date,
        partial=any(
            x["error"] or (x["source"] == SS and x["count"] >= 200) for x in meta
        ),
    )


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("index.html"))


from fastapi import HTTPException
from collections import deque

detail_calls = deque()


async def stats(match_id):
    while detail_calls and clock() - detail_calls[0] >= 60:
        detail_calls.popleft()
    if len(detail_calls) >= 5:
        raise HTTPException(429, "Detay kotası dolu")
    detail_calls.append(clock())
    m = (
        await remote(
            "https://sportscore.com/api/v1/match/?sport=football&id=" + match_id
        )
    )["match"]
    if m.get("id") != match_id:
        raise ValueError("match")
    import re
    labels = {k.lower(): k for k in ["Shots on Target", "Shots off Target", "Corners", "Dangerous Attacks", "Attacks", "Ball Possession", "Yellow Cards", "Red Cards", "Total Shots", "Expected Goals", "Blocked Shots", "Offsides", "Fouls", "Big Chances", "Big Chances Missed", "Goalkeeper Saves", "Saves", "Total Passes", "Accurate Passes", "Pass Accuracy", "Crosses", "Successful Crosses", "Key Passes", "Tackles", "Interceptions", "Clearances", "Duels Won", "Aerial Duels Won", "Shots Inside Box", "Shots Outside Box", "Hit Woodwork", "Free Kicks", "Goal Kicks", "Throw Ins", "Penalties", "Substitutions", "Expected Assists", "Touches in Opposition Box"]}
    labels.update({"xg": "Expected Goals", "xa": "Expected Assists", "corner kicks": "Corners", "possession": "Ball Possession", "shots blocked": "Blocked Shots", "shots total": "Total Shots", "shots insidebox": "Shots Inside Box", "shots outsidebox": "Shots Outside Box", "throw-ins": "Throw Ins", "passes accurate": "Accurate Passes"})
    pairs = {}
    for row in m.get("stats") or []:
        if not isinstance(row, dict):
            continue
        label = str(row.get("label")).strip()
        key = labels.get(label.lower())
        if not key or (key in pairs and key != label):
            continue
        raw = [str(row.get(side)).strip() for side in ("home", "away")]
        if all(re.fullmatch(r"[0-9]+(?:[.,][0-9]+)?%?", x) for x in raw):
            values = [float(x.rstrip("%").replace(",", ".")) for x in raw]
            if max(values) <= 100000:
                pairs[key] = values
    return [
        dict(
            stats=pairs,
            score=f"{m.get('home_score')}-{m.get('away_score')}",
            status=m.get("status"),
        )
    ]


@app.get("/detail/{match_id}")
async def detail(match_id: str):
    current = cache.get("SportScore:live")
    if (
        not current
        or current[0] + 60 < clock()
        or not re.fullmatch("[A-Za-z0-9]{5,40}", match_id)
    ):
        raise HTTPException(404, "Listeyi yenileyin")
    match = next((r for r in current[2] if r.get("sid") == match_id), None)
    if not match:
        raise HTTPException(404, "Maç bulunamadı")
    info, rows = await read("detail:" + match_id, 60, lambda: stats(match_id))
    if not rows:
        raise HTTPException(503, "Detay alınamadı")
    m = rows[0]
    if m["status"] != "live" or m["score"] != match["score"]:
        raise HTTPException(409, "Skor değişti, listeyi yenileyin")
    return dict(
        summary=describe({**match, **m}) or "İstatistik yok",
        stats=m["stats"],
        at=info["at"],
    )

import archive
import logging

workers = set()

def record(kind, matches):
    if archive.url:
        task = asyncio.create_task(archive.save(kind, matches))
        workers.add(task)
        task.add_done_callback(workers.discard)

async def warm_archive():
    try:
        for kind in ("today", "tomorrow", "live"):
            await feed(kind)
        await asyncio.gather(*list(workers))
        print("Archive verified",len(await archive.recent()),flush=True)
    except Exception as exc:
        print("Archive check",type(exc).__name__, flush=True)

@app.on_event("startup")
async def prepare_archive():
    if archive.url:
        app.state.warmer=asyncio.create_task(warm_archive())

# An installation is identified by a random bearer token, never a provider key.
import hashlib
import json
from fastapi import Request
import access_keys
import shared
journal_window = deque()

def readable_event(e):
    # Recover structured values only from explicit legacy engine predictions.
    if e.get('phase')=='pre' and e.get('source')=='engine':
        data=e.get('data') or {}
        if isinstance(data,dict) and not data.get('preHT'):
            m=re.match(r'^İY\s+(\d{1,2}-\d{1,2})(?=\s|$)',str(data.get('model') or e.get('text') or ''))
            if m:return {**e,'data':{**data,'preHT':m[1]}}
    return e


@app.post("/v1/journal")
async def journal(request: Request):
    if not archive.url:
        raise HTTPException(503)
    auth = request.headers.get("authorization","")
    if not re.fullmatch(r"Bearer [a-f0-9]{64}", auth):
        raise HTTPException(401)
    device = hashlib.sha256(auth.encode()).hexdigest()
    while journal_window and journal_window[0][0] < clock()-60:
        journal_window.popleft()
    if len(journal_window)>=900 or sum(d==device for _,d in journal_window)>=160:
        raise HTTPException(429)
    journal_window.append((clock(),device))
    buf = bytearray()
    async for part in request.stream():
        buf.extend(part)
        if len(buf)>131072:
            raise HTTPException(413)
    try:
        body=json.loads(buf)
        if not isinstance(body,dict):raise ValueError()
        events=body.get('events',[])
        keys=body.get('keys',[])
        if not isinstance(body.get('access',{}),dict): raise ValueError()
        if not isinstance(events,list) or len(events)>24 or not isinstance(keys,list) or len(keys)>200:
            raise ValueError()
        if any(not isinstance(k,str) or len(k)>360 for k in keys):
            raise ValueError()
        clean=[]
        for e in events:
            if (not re.fullmatch('[a-f0-9]{32}',e['id']) or e['phase'] not in ('live','final','pre')
                or e['source'] not in ('engine','nvidia','result') or not isinstance(e['key'],str)
                or not 1<=len(e['key'])<=360 or len(json.dumps(e,ensure_ascii=False))>30000):
                raise ValueError()
            clean.append({k:e[k] for k in ('id','key','phase','source','at','score','minute','pick','exact','next','text','data','grade') if k in e})
    except (ValueError,KeyError,TypeError,AttributeError,RecursionError):
        raise HTTPException(400)
    if body.get('shared') is not True and sum(d==device for _,d in journal_window)>35 and 'access' in body and body['access'].get('op')=='activate':
        raise HTTPException(429)
    async with await archive.connect() as db:
        if 'access' in body:
            return await access_keys.handle(db,device,body['access'])
        if body.get('shared') is True:
            if "claim" in body:return await shared.claim(db,device,body,readable_event)
            return await shared.handle(db,body,clean,keys,readable_event)
        owner=await db.execute("SELECT id FROM public.mobile_passes WHERE plan='owner' AND bound=%s AND NOT disabled",(device,))
        identity=await owner.fetchone()
        if not identity:raise HTTPException(403)
        if body.get('archive'):
            return {"matches":await archive.recent()}
        if 'market' in body:
            try: day=date.fromisoformat(body['market'])
            except (ValueError,TypeError):raise HTTPException(400)
            return await market_results(day)
        legacy=body.get('legacy','')
        if not isinstance(legacy,str) or not re.fullmatch('[a-f0-9]{64}',legacy):raise HTTPException(400)
        previous=hashlib.sha256(('Bearer '+legacy).encode()).hexdigest()
        device=hashlib.sha256(('owner:'+str(identity[0])).encode()).hexdigest()
        partitions=[device,previous]
        # The original single-owner archive predates the installation gate.
        # Limit legacy reads to the fixed migration boundary, even if keys rotate.
        if 'finishedDay' in body:
            try:
                start=datetime.strptime(body['finishedDay'],'%Y-%m-%d').replace(tzinfo=TR)
                offset=int(body.get('offset',0))
                if not 0<=offset<=100000: raise ValueError()
            except (ValueError,TypeError,OverflowError):raise HTTPException(400)
            bounds=[str(int(t.timestamp()*1000))+'|' for t in (start,start+timedelta(days=1))]
            cur=await db.execute("""SELECT snapshot FROM public.radar_events
                WHERE (device=ANY(%s) OR received < TIMESTAMPTZ '2026-12-30 16:15:53+00')
                AND match_key >= %s AND match_key < %s AND phase IN ('final','pre')
                ORDER BY received,device,event_id LIMIT 101 OFFSET %s""",(partitions,*bounds,offset))
            page=await cur.fetchall()
            return {'events':[readable_event(row[0]) for row in page[:100]],'more':len(page)>100}
        if body.get('preOnly') and keys:
            cur=await db.execute("""SELECT DISTINCT ON (match_key,source) snapshot
                FROM public.radar_events WHERE (device=ANY(%s) OR received < TIMESTAMPTZ '2026-12-30 16:15:53+00') AND phase='pre' 
                AND match_key=ANY(%s) AND COALESCE(snapshot->'data'->>'late','false')!='true'
                ORDER BY match_key,source,received DESC""",(partitions,keys))
            return {'events':[readable_event(row[0]) for row in await cur.fetchall()]}
        if body.get('resume') and keys:
            cur=await db.execute("""SELECT snapshot FROM (SELECT snapshot,row_number() OVER
             (PARTITION BY match_key ORDER BY (snapshot->>'at') DESC) AS rn FROM public.radar_events
             WHERE device=ANY(%s) AND phase='live' AND source='engine' AND match_key=ANY(%s)) AS t WHERE rn<=14""",(partitions,keys[:24]))
            return {'events':[readable_event(row[0]) for row in await cur.fetchall()]}
        if clean:
            await db.execute("""INSERT INTO public.radar_events(device,event_id,match_key,phase,source,snapshot)
            SELECT %s, obj->>'id',obj->>'key',obj->>'phase',obj->>'source',obj
            FROM jsonb_array_elements(%s::jsonb) AS obj ON CONFLICT DO NOTHING""",(device,json.dumps(clean)))
        if keys:
            cur=await db.execute("""SELECT snapshot FROM public.radar_events WHERE (device=ANY(%s) OR received < TIMESTAMPTZ '2026-12-30 16:15:53+00') AND match_key=ANY(%s)
                 ORDER BY received DESC LIMIT 1200""",(partitions,keys))
            return {'events':[readable_event(row[0]) for row in await cur.fetchall()]}
    return {'saved':len(clean)}

import market
from datetime import date

@app.on_event("startup")
async def market_boot():
    if archive.url:
        task=asyncio.create_task(market.worker())
        app.state.market_worker=task
        app.state.final_worker=asyncio.create_task(shared.catch_up(archive,remote,readable_event))


async def market_results(day: date):
    if not archive.url:
        raise HTTPException(503)
    info,data=await read('odds:'+day.isoformat(),300,lambda:market.daily(day))
    if info["error"]: raise HTTPException(503)
    return {"matches":data}
