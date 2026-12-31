import unittest
from market import parse,compare
class MarketTests(unittest.TestCase):
    def test_comparison(self):
        odds=[1.5,3,6]
        rows=[(odds,odds,2,1,0,0)]*24+[([2,3.5,5.5],None,0,0,None,None)]*6+[([2.01,3,6],None,4,0,1,0)]
        result=compare(rows,odds,None)
        self.assertNotIn('closing',result)
        self.assertEqual(result['sample']['n'],30)
        self.assertEqual(result['sample']['paired'],24)
        self.assertEqual(result['sample']['both'],24)
        self.assertEqual(result['sample']['joint'],[('0-0 → 2-1',24)])
        self.assertEqual(compare(rows,odds,odds)['bothSample']['n'],24)
    def test_parse(self):
        raw='Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,HTHG,HTAG,AvgH,AvgD,AvgA,AvgCH,AvgCD,AvgCA\nT1,10/10/2026,A,B,2,1,0,0,1.5,3,5,1.4,4,6'
        self.assertEqual(parse(raw)[0]['closing'],[1.4,4,6])
        self.assertNotIn('closing',parse(raw,True)[0])
        self.assertFalse(parse(raw.replace('1.5','nan')))
    def test_totals(self):
        raw='Div,Date,HomeTeam,AwayTeam,AvgH,AvgD,AvgA,Avg>2.5,Avg<2.5\nT1,10/10/2026,A,B,1.5,3,5,1.6,2.4'
        self.assertAlmostEqual(parse(raw,True)[0]['over25'],.6)
        self.assertNotIn('over25',parse(raw.replace('1.6','nan'),True)[0])
    def test_team_names(self):
        from market import team18
        self.assertEqual(team18("Leeds United"),team18("Leeds"))
        self.assertNotEqual(team18("Leeds U19"),team18("Leeds"))
    def test_profile(self):
        from market import league19
        p=league19([('A','B',2,1,1,0),('B','A',1,1,None,None),('A','C',0,1,0,1)],['A','B'])
        self.assertEqual(p['table'][0]['pts'],4)
        self.assertEqual(p['venue'][0]['p'],2)
        self.assertEqual(p['venue'][1]['ga'],2)
        self.assertEqual(p['htN'],2)
        self.assertAlmostEqual(p['draw'],1/3)
