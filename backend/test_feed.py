import unittest, asyncio
from unittest.mock import patch
import server as s


class Board(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        s.cache.clear()
        s.locks.clear()

    def test_alias(self):
        a = s.item(s.SS, "Fulham", "Arsenal", "London", s.now())
        b = s.item(s.OF, "Fulham FC", "Arsenal FC", "England", s.now())
        self.assertEqual(len(s.merge([a, b])), 1)
        b["away"] = "Arsenal U21"
        self.assertEqual(len(s.merge([a, b])), 2)

    def test_conflict(self):
        a = s.item(s.SS, "A", "C", "League", score="2-4")
        b = s.item(s.FM, "A", "C", "League", score="3-4")
        self.assertTrue(s.merge([a, b])[0]["conflict"])

    def test_days(self):
        a = s.item(s.SS, "A", "C", "League", s.now())
        b = s.item(s.FM, "A", "C", "League", s.now() + s.timedelta(days=1))
        self.assertEqual(len(s.merge([a, b])), 2)

    def test_live(self):
        data = "Live now: 1 match in 1 competition\n- LIVE HT · A 2 - 1 C · match 1 · https://football-mania.com/match/example-1"
        self.assertEqual(s.parse_fm(data, None)[0]["score"], "2-1")
        self.assertEqual(s.parse_fm(data, "2026-12-30"), [])

    async def test_fallback(self):
        async def down():
            raise TimeoutError

        async def up(day):
            return [s.item(s.FM, "A", "B", "C", score="0-0")]

        with patch.object(s, "sport", down), patch.object(s, "mania", up), patch.dict(
            s.os.environ, {"PERSONAL_MCP": "1"}
        ):
            data = await s.feed("live")
        self.assertEqual(len(data["matches"]), 1)
        self.assertTrue(data["feeds"][0]["error"])

    async def test_shared_cache(self):
        calls = []

        async def load():
            calls.append(1)
            await asyncio.sleep(0.01)
            return []

        await asyncio.gather(*(s.read("one", 60, load) for _ in range(20)))
        self.assertEqual(len(calls), 1)

    async def test_openfootball_format(self):
        async def sample(url):
            return {
                "name": "League",
                "matches": [
                    dict(team1="A", team2="B", date="2026-12-30", time="21:00", score=v)
                    for v in [None, [1, 0], {"ft": [2, 1]}]
                ],
            }

        with patch.object(s, "remote", sample):
            with patch.object(s, "now", lambda: s.datetime(2026, 12, 30, tzinfo=s.TR)):
                rows = await s.football("en", 2026)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["kick"].startswith("2026-12-31T00:00"))

class Legacy(unittest.TestCase):
    def test_read(self):
        e={'phase':'pre','source':'engine','data':{'model':'İY 0-1  ·  MS 1-1'}}
        self.assertEqual(s.readable_event(e)['data']['preHT'],'0-1')
        self.assertNotIn('preHT',e['data'])
        for item in [dict(e,source='nvidia'),dict(e,data={'model':'İY —  ·  MS 1-1'})]:
            self.assertEqual(s.readable_event(item),item)

class Scoring(unittest.TestCase):
    def test_history(self):
        from scoring import evaluate
        def event(i,phase,**extra):
            return dict(key='match',id=str(i),at=i,phase=phase,source='engine',**extra)
        pre=event(1,'pre',pick='1',exact='2-1',data={'kick':10,'preHT':'0-0','model':'3+ gol %55 · KG %43'})
        live=[event(i,'live',score='0-0',next='1',data={'half':'FT','projected':'2-1'}) for i in (11,12)]
        end=event(13,'final',score='2 – 1',data={'ht':'0-0'})
        out=evaluate([pre,*live,end])
        self.assertTrue(all(g['hit'] is None for g in out if g['metric']=='next'))
        end['data']['goals']=[dict(home_score=1,away_score=0)]
        out=evaluate([pre,*live,end])
        self.assertEqual(sum(g['counted'] and g['metric']=='next' for g in out),1)
        self.assertEqual(sum(g['metric']=='next' and g['hit'] for g in out),2)
        self.assertEqual([g['metric'] for g in out if not g['hit']],['btts'])
