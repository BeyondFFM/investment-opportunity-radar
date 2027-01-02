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
    def test_archive(self):
        key='ci-assa-abloy'
        xml=b'''<rss><channel><item><title>Quarterly report Q3 2025</title>
        <description>Third quarter 2025 Net sales amounted to SEK 100 million</description>
        <pubDate>Tue, 21 Oct 2025 06:00:00 GMT</pubDate>
        <link>https://news.cision.com/assa-abloy/r/results,c1</link></item></channel></rss>'''
        s=dict(id=key,company='ASSA ABLOY',industry='Tech',country='Schweden',ok=True,quarter=dict(self.f,period='2026-09-30',span='Q3 2026',label='Nettoumsatz',value='120 Mio. SEK'))
        with patch.object(radar,'get',return_value=xml) as get,patch('time.sleep'):
            comparison.backfill([(s,[])],{},radar)
            self.assertIn('startDate=2025-10-01',get.call_args.args[0])
            self.assertEqual(s['_prior']['value'],'100 Mio. SEK')
            self.run_check([(s,[])],{})
            self.assertIn('2025-09-30',s['quarters'])
            comparison.backfill([(s,[])],{key:s},radar)
            self.assertEqual(get.call_count,1)
    def test_change_amount(self):
        self.assertEqual(interims.metric('Revenue increased by 5 per cent, or EUR 25m, to EUR 561m.')[1],'561 Mio. EUR')
        self.assertIsNone(interims.metric('Revenue increased by EUR 25m.'))
    def test_conflict(self):
        s,r=self.rows[0]
        s['quarter'].update(checkBase='110 Mio. €')
        old=dict(self.f,period='2025-12-31',span='Q4 2025',value='100 Mio. €',url='https://example.org/old')
        self.run_check([(s,r)],{s['id']:dict(quarters={old['period']:old})})
        self.assertFalse(r)
        self.assertIn('Abweichender',s['comparison'])
