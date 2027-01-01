import unittest
from unittest.mock import patch
import radar
import datetime as dt

class Test(unittest.TestCase):
    def test_period(self):
        self.assertTrue(radar.recent(radar.TODAY-dt.timedelta(days=6)))
        for days in [-1,7]:
            self.assertFalse(radar.recent(radar.TODAY-dt.timedelta(days=days)))

    def test_feed(self):
        host='investors.nike.com'
        xml='<rss><channel><item><title>Nike Declares $0.41 Quarterly Dividend</title><link>https://investors.nike.com/sample</link><pubDate>Thu, 19 Nov 26 17:30:00 -0500</pubDate></item></channel></rss>'
        with patch.object(radar,'TODAY',dt.date(2026,11,20)):
            r=list(radar.rss(host,radar.FEEDS[host],xml))
            self.assertIn('0,41',r[0]['summary'])
            self.assertFalse(list(radar.rss(host,radar.FEEDS[host],xml.replace(host,'example.com'))))

    def test_sec(self):
        data={'cik':2488,'filings':{'recent':{'form':['8-K'],'filingDate':[str(radar.TODAY)],'accessionNumber':['0000002488-26-000001'],'items':['1.01,2.06']}}}
        records=list(radar.sec(2488,radar.ISSUERS[2488],data))
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]['signal_type'],'Wertminderung')
