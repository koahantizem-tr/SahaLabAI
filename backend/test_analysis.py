import unittest
from unittest.mock import patch
import server as s
from analysis import forecast


class Model(unittest.IsolatedAsyncioTestCase):
    def test_history(self):
        rows = [{"team1": "a", "team2": "b", "score": {"ft": [2, 1]}}] * 6
        self.assertIsNone(forecast("a", "b", rows[:4]))
        f = forecast("a", "b", rows)
        self.assertAlmostEqual(sum(f["prob"]), 1, places=3)
        self.assertIsNone(f["iy"])
        self.assertGreater(f["prob"][0], f["prob"][2])

    async def test_detail(self):
        async def fetch(url):
            return {
                "match": {
                    "id": "demo1",
                    "status": "live",
                    "home_score": 1,
                    "away_score": 0,
                    "stats": [
                        {"label": "Corners", "home": 0, "away": 3},
                        {"label": "Shots on Target", "home": None, "away": 0},
                    ],
                }
            }

        m = s.item(s.SS, "A", "B", "League", score="1-0", minute="50")
        m["sid"] = "demo1"
        s.cache.clear()
        s.locks.clear()

        async def load():
            return [m]

        await s.read("SportScore:live", 60, load)
        with patch.object(s, "remote", fetch):
            report = await s.detail("demo1")
            self.assertEqual(report["stats"], {"Corners": [0, 3]})
            m["score"] = "2-0"
            with self.assertRaises(s.HTTPException):
                await s.detail("demo1")
