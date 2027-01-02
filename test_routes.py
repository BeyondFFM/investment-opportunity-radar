import unittest
from unittest.mock import patch
import dax, radar, releases, financials, quarterly

class ReportRoutes(unittest.TestCase):
    def test_primary_directories(self):
        for name in dax.DIRECT:
            f=dict(offline=True,period='2026-09-30')
            url='https://'+dax.HOSTS[name]+'/report.pdf'
            s=dict(company=name,reports=dict(document=url,state='Fund'))
            with patch.object(radar,'get',return_value=b''),patch('dax.layout_pdf',return_value=''),patch('tables.extract',return_value=('2026-09-30','Umsatz','1 Mio. €','Q3')):
                dax.issuer_check(f,radar.TODAY.isoformat(),dax.direct(s,f,radar))
                self.assertNotIn('offline',f)
                s['reports']['document']='https://example.org/report.pdf'
                dax.issuer_check(f,radar.TODAY.isoformat(),dax.direct(s,f,radar))
                self.assertTrue(f['offline'])
                self.assertEqual(f['url'],url)
    def test_failed_directory_preserves_fact(self):
        for name in quarterly.PRIMARY:
            f=dict(offline=True,value='123',checked=radar.TODAY.isoformat())
            with patch('quarterly.links',return_value=[]):
                quarterly.supplement(name,f,radar,None)
            self.assertTrue(f['sourceError'])
            self.assertEqual(f['value'],'123')
    def test_valiant_recovery(self):
        key='ch-100004287'
        url='https://www.presseportal.ch/de/pm/100004287/100943419'
        old={key:dict(quarter=dict(sourceError=True,period='2026-09-30',url=url))}
        for ok in (False,True):
            s=dict(company='Valiant',id=key,index='',ok=ok,_report=('2026-11-05',url))
            with patch('time.sleep'),patch.object(radar,'get',return_value=b''),patch('quarterly.html_text',return_value=''),patch('releases.parse',return_value=('2026-09-30','9M','Veränderung','5,4 %')):
                releases.apply([(s,[])],old,radar)
                financials.apply([(s,[])],old,({},{}),{},radar)
            self.assertEqual(bool(s['quarter'].get('sourceError')),not ok)
