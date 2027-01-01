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
        xml='<rss><channel><item><title>Nike Declares $0.41 Quarterly Dividend</title><link>https://investors.nike.com/news-events/press-releases/sample</link><pubDate>Thu, 19 Nov 26 17:30:00 -0500</pubDate></item></channel></rss>'
        with patch.object(radar,'TODAY',dt.date(2026,11,20)):
            r=list(radar.rss(host,radar.FEEDS[host],xml))
            self.assertIn('0,41',r[0]['summary'])
            with self.assertRaises(ValueError):list(radar.rss(host,radar.FEEDS[host],xml.replace(host,'example.com')))


    def test_no_calendar(self):
        host='www.intc.com'
        xml='<rss><channel><item><title>Intel Announces Date for Third Quarter Results</title><link>https://www.intc.com/news-events/press-releases/sample</link><pubDate>Thu, 19 Nov 26 17:30:00 -0500</pubDate></item></channel></rss>'
        with patch.object(radar,'TODAY',dt.date(2026,11,20)):
            self.assertFalse(list(radar.rss(host,radar.FEEDS[host],xml)))

    def test_inventory(self):
        names=[s['company'] for s in radar.SOURCES]
        self.assertTrue(100<=len(names)<=200)
        self.assertEqual(len(names),len(set(names)))
        self.assertEqual(len(names),len(radar.FEEDS))
        self.assertTrue({'Deutschland','USA','Schweden'}<=set(radar.COUNTRY.values()))

    def test_monitor(self):
        import json
        page=radar.Path('index.html').read_text()
        item=radar.signal('Test','Test',radar.TODAY,'https://example.org/a','Test','Test','Test','Test','Test','Test','Test','Test')
        def run(page):
            return radar.update(page,[({'ok':True,'duplicates':0,'new':0,'checked':1},[item])])
        first,batch=run(page)
        self.assertEqual(len(batch),1)
        second,batch=run(first)
        self.assertFalse(batch)
        data,_=json.JSONDecoder().raw_decode(second.split('const monitor=')[1])
        self.assertEqual(data['sources'][0]['duplicates'],1)

    def test_classification(self):
        self.assertTrue(radar.classify('AG','AG senkt Jahresprognose','')[-1])
        self.assertIsNone(radar.classify('AG','Einladung zur Hauptversammlung',''))
        self.assertIsNone(radar.classify('AG','AG will not acquire firm',''))
        self.assertFalse(radar.valid_link('ci-saab','https://news.cision.com/other/r/xxx'))
