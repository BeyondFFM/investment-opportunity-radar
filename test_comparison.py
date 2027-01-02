import datetime as dt
import unittest
from unittest.mock import patch
import comparison,radar,financials,interims

class Comparisons(unittest.TestCase):
    def setUp(self):
        self.date=dt.date(2027,1,25)
        self.f=dict(url='https://example.org/new',period='2026-12-31',span='Q4 2026',label='Umsatz',value='120 Mio. €',published='2027-01-22')
        self.rows=[(dict(s,quarter=dict(self.f)),[]) for s in radar.SOURCES if s['company'] not in financials.CIK]
    def run_check(self,rows,old):
        with patch.object(radar,'TODAY',self.date),patch('builtins.print'):
            comparison.apply(rows,old,radar)
    def test_population_two_reports(self):
        self.assertEqual(len(self.rows),117)
        prev=[(dict(s,quarter=dict(self.f,period='2025-12-31',span='Q4 2025',url='https://example.org/old',value='100 Mio. EUR',published='2026-01-25')),[]) for s,_ in self.rows]
        self.run_check(prev,{})
        self.run_check(self.rows,{s['id']:s for s,_ in prev})
        for s,records in self.rows:
            self.assertEqual(len(records),1)
            self.assertIn('+20,0 %',records[0]['summary'])
            self.assertEqual(len(records[0]['sources']),2)
            self.assertEqual(records[0]['date'],'2027-01-22')
    def test_reject(self):
        for delta in [dict(span='9M'),dict(span='6M'),dict(span='12M'),dict(span='Stichtag'),dict(baseline='0 Mio. €'),dict(baseline='-10 Mio. €'),dict(baseline='110 Mio. USD'),dict(published=None),dict(published='2027-01-18'),dict(published='2027-01-26')]:
            s,r=self.rows[0]
            s['quarter']={**self.f,'baseline':'100 Mio. €',**delta}
            self.run_check([(s,r)],{})
            self.assertFalse(r,delta)
    def test_columns(self):
        f=dict(self.f)
        comparison.document('BMW',f,'BMW Published on 2027-01-22\nEUR million  Q4 2025  Q4 2026\nRevenue  150  120',self.date)
        self.assertEqual(f['pair']['baseline'],'150 Mio. €')
        self.assertEqual(f['pair']['value'],'120 Mio. €')
        self.assertEqual(f['published'],'2027-01-22')
        s,r=self.rows[0]
        s['quarter']=f
        self.run_check([(s,r)],{})
        self.assertEqual(r[0]['direction'],'negative')
    def test_feed(self):
        for phrase,valid in [('year-on-year',True),('previous quarter',False),('',False)]:
            f=dict(self.f,value='120 Mio. SEK')
            comparison.feed_pair(f,'Net sales SEK 120 (100) million '+phrase,0)
            self.assertEqual('baseline' in f,valid)
    def test_no_false_publication(self):
        self.assertIsNone(comparison.publication('Period 2026-12-31, retrieved 2027-01-20','2026-12-31',self.date))
