import unittest
import datetime as dt
import radar,financials,events
from unittest.mock import patch

class Detection(unittest.TestCase):
    def test_population(self):
        cases=[
            ('raises its earnings outlook','Prognoseanhebung'),
            ('issues profit warning','Ergebniswarnung oder gesenkter Ausblick'),
            ('wins a major contract','Auftrag'),
            ('announces a strategic partnership','Strategische Partnerschaft'),
            ('signs a definitive agreement to acquire ABC','Übernahmevereinbarung'),
            ('acquires a 20% stake in ABC','Beteiligung'),
            ('cuts its quarterly dividend','Dividendenänderung'),
            ('starts a share repurchase program','Rückkaufprogramm'),
            ('Umsatz steigt um 12,5 % gegenüber dem Vorjahresquartal','Vorjahresvergleich'),
            ('net income fell 25% year-over-year','Auffällige Vorjahresabweichung')]
        self.assertEqual(len(radar.SOURCES),200)
        for s in radar.SOURCES:
            for title,kind in cases:
                event=radar.classify(s['company'],s['company']+' '+title,'')
                self.assertEqual(event[0],kind)
    def test_reject(self):
        for t in ['AG denies profit warning','AG may cut dividend','AG will announce results',
                  'AG organic revenue up 30% YoY','AG revenue up 30%','AG revenue up 12% sequentially',
                  'AG erhöht Dividende nicht','AG cancels strategic partnership','AG steigert Umsatzprognose nicht']:
            self.assertIsNone(radar.classify('AG',t,''),t)
    def test_quarter(self):
        day=dt.date(2027,1,2)
        a=[financials.CIK['Apple'],'Revenues','USD',12000000,'2026-09-01','2026-11-30','0001234567-26-123456','Q3','10-Q','2026-12-30']
        b=a[:]
        b[3:6]=[10000000,'2025-09-01','2025-11-30']
        def compare(*rows):return financials.select([a,*rows],day)['Apple']
        for k,v in [(2,'EUR'),(1,'NetIncomeLoss'),(4,'2025-01-01'),(3,0),(3,-1),(6,'0001234567-26-123457')]:
            bad=b[:]
            bad[k]=v
            self.assertFalse(compare(bad)['changes'])
        self.assertFalse(compare(b,b[:3]+[9000000]+b[4:])['changes'])
        s=dict(company='Apple',industry='Tech',country='USA',quarter=compare(b))
        records=[]
        with patch.object(radar,'TODAY',day):
            events.filings([(s,records)],radar)
            self.assertIn('+20,0',records[0]['summary'])
            self.assertEqual(records[0]['date'],a[-1])
        with patch.object(radar,'TODAY',day+dt.timedelta(days=7)):
            events.filings([(s,records)],radar)
            self.assertEqual(len(records),1)
