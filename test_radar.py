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


    def test_no_calendar(self):
        host='www.intc.com'
        xml='<rss><channel><item><title>Intel Announces Date for Third Quarter Results</title><link>https://www.intc.com/sample</link><pubDate>Thu, 19 Nov 26 17:30:00 -0500</pubDate></item></channel></rss>'
        with patch.object(radar,'TODAY',dt.date(2026,11,20)):
            self.assertFalse(list(radar.rss(host,radar.FEEDS[host],xml)))
