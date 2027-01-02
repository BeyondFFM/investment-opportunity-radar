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

class Expansion(unittest.TestCase):
    def test_coverage(self):
        sources=radar.SOURCES
        self.assertEqual(len(sources),200)
        self.assertEqual(sum(r['index']=='DAX 40' for r in sources),40)
        self.assertEqual(sum(r['country']=='USA' for r in sources),73)
        self.assertEqual(sum(r['country']=='Deutschland' for r in sources),47)

    def test_atom(self):
        key='https://www.apple.com/newsroom/rss-feed.rss'
        xml=f'<feed xmlns="http://www.w3.org/2005/Atom"><entry><updated>{radar.NOW.isoformat()}</updated><title>Update</title><id>https://www.apple.com/newsroom/test/</id></entry></feed>'
        status={}
        list(radar.rss(key,radar.FEEDS[key],xml,status))
        self.assertEqual(status['checked'],1)
        self.assertFalse(radar.valid_link(key,'https://test.com/news/'))

    def test_lei(self):
        key='lei-MINO79WLOO247M1IL051'
        when=radar.NOW.isoformat()
        event=dict(type='MERGERS_AND_ACQUISITIONS',effectiveDate=when,status='COMPLETED')
        sample=dict(data=dict(id=key[4:],attributes=dict(registration=dict(lastUpdateDate=when),
            entity=dict(eventGroups=[dict(events=[event])]))))
        def run():return list(radar.register(key,radar.encode(sample),dict(checked=0)))
        self.assertEqual(run()[0]['region'],'Niederlande')
        event['status']='IN_PROGRESS'
        self.assertFalse(run())
        sample['data']['id']='wrong'
        with self.assertRaises(ValueError):run()

class InvestorRelations(unittest.TestCase):
    def test_all_issuers(self):
        import issuer
        self.assertEqual(len(issuer.CHANNELS),73)
        self.assertEqual({k:v['company'] for k,v in issuer.CHANNELS.items()},
                         {r['id']:r['company'] for r in radar.SOURCES if r['id'].startswith('lei-')})
        self.assertEqual(sum(r['id'] in issuer.CHANNELS and r['index']=='DAX 40' for r in radar.SOURCES),31)

    def test_documents(self):
        import issuer
        raw=b'<a href="/reports/Q3-2026.pdf">Financial results</a><a href="https://other.invalid/news/2026-01-02/article">Other</a>'
        d=issuer.parse('https://example.org/',raw,'reports',dt.date(2027,1,1))
        self.assertEqual(d['https://example.org/reports/Q3-2026.pdf'][:2],(None,2026))
        self.assertFalse(issuer.parse('https://example.org/',raw,'news',dt.date(2027,1,1)))

    def test_reference(self):
        import issuer
        links=[r['reference'] for r in issuer.CHANNELS.values()]
        self.assertEqual(len(set(links)),73)
        self.assertTrue(all(u.startswith('https://') for u in links))

    def test_report_host(self):
        import issuer
        url='https://cdn.gea.com/reports/2026/q3/quarterly-report.pdf'
        raw=f'<a href="{url}">Q3</a><a href="/securedl/temp/2026-10-10-results.pdf">Q3</a>'
        self.assertEqual(list(issuer.parse('https://www.gea.com/',raw.encode(),'reports',dt.date(2027,1,1))),[url])

class Alternatives(unittest.TestCase):
    def test_separate_items(self):
        import edgar
        a=edgar.reduce_rows([(1,'Example',radar.TODAY,'0000000001-26-000055','2.02,9.01,8.01'),
                              (1,'Example',radar.TODAY,'bad','1.01'),
                              (1,'Example',radar.TODAY,'0000000001-26-000056','9.01')])
        self.assertEqual(len(a[1]),1)
        self.assertEqual(a[1][0][-1],'2.02')

    def test_sitemap(self):
        import extra
        xml=b'<urlset><url><loc>https://www.rwe.com/en/press/rwe-ag/2026-12-10-test/</loc><lastmod>2026-12-25</lastmod></url></urlset>'
        row=list(extra.candidates('RWE',extra.CHANNELS['RWE'][1],xml,None))
        self.assertEqual(row[0][0],dt.date(2026,12,10))

    def test_ids(self):
        import json
        mapping=json.loads(radar.Path('ciks.json').read_text())
        self.assertEqual(len(set(mapping.values())),34)
        self.assertTrue(all(radar.COUNTRY[k]=='USA' for k in mapping))

    def test_feed_labels(self):
        import feeds
        self.assertEqual(feeds.topic('Qiagen','QIAGEN reports full Q3 2026 results'),'reports')
        self.assertIsNone(feeds.topic('Bayer','Bayer will report Q3 results'))
        self.assertIsNone(feeds.topic('Merck','Merck & Co. reports Q3 results'))
        self.assertEqual(feeds.topic('Allianz','Allianz erhält eine Lizenz'),'news')

class DaxReports(unittest.TestCase):
    def test_column_order(self):
        import dax
        b='Bayer-Konzern 9M 2025 9M 2026 nominal wpb. Umsatzerlöse 1.111 2.222 3,1 0,1 3.333 4.444'
        m='Merck-Konzern Jan.-Sept. 2026 Jan.-Sept. 2025 Veränderung Umsatzerlöse 1.111 2.222 3,1 % 3.333 4.444'
        self.assertEqual(dax.metric('Bayer',b,'2026-09-30')[1],'4.444 Mio. €')
        self.assertEqual(dax.metric('Merck',m,'2026-09-30')[1],'3.333 Mio. €')
        with self.assertRaises(ValueError):dax.metric('Bayer',b.replace('2026','2027'),'2026-09-30')

    def test_ticker(self):
        import dax
        raw=b'<tr><td>22 Dec 2026</td><td><a href="https://www.investegate.co.uk/announcement/eqs/bayer-ag--0p6s/eqs-pvr-test/123">test</a></td></tr>'
        self.assertEqual(len(list(dax.news('Bayer',raw))),1)
        self.assertFalse(list(dax.news('RWE',raw)))

    def test_bad_document(self):
        import dax
        with self.assertRaises(ValueError):dax.text_pdf(b'<html>Access denied</html>')

    def test_quarter_change(self):
        import archive, datetime, dax
        url=archive.BASE+'/media/document/'+'a'*36+'/assets/report.pdf'
        rows=[(title+' PDF German',url) for title in
              ['Q1 Mitteilung 2027','Halbjahresfinanzbericht 2027','Jahresfinanzbericht 2026','Q3 Finanzbericht 2026']]
        rows.extend([('Q1 Mitteilung 2027 PDF English',url),('Q1 Mitteilung 2027 PDF German','https://invalid.example/doc.pdf')])
        self.assertEqual([x[0] for x in archive.documents(rows,datetime.date(2027,4,30))],
                         ['2027-03-31','2026-12-31','2026-09-30'])
        text='Bayer-Konzern Q1 2026 Q1 2027 nominal wpb. Umsatzerlöse 1.111 2.222'
        self.assertEqual(dax.metric('Bayer',text,'2027-03-31')[1],'2.222 Mio. €')
        with self.assertRaises(ValueError):dax.metric('Bayer',text,'2028-03-31')

    def test_commerzbank_archive(self):
        import archive,datetime
        url=archive.BASE+'/media/document/'+'a'*36+'/assets/report.pdf'
        rows=[(title+' German',url) for title in ['Zwischenmitteilung zum 31. März 2027',
              'Zwischenbericht zum 30. Juni 2027','Zwischenmitteilung zum 30. September 2027',
              'Konzern Geschäftsbericht 2026','Vergütungsbericht 2026']]
        self.assertEqual([x[0] for x in archive.documents(rows,datetime.date(2027,11,1))],
                         ['2027-03-31','2027-06-30','2027-09-30','2026-12-31'])

    def test_ambiguous_report(self):
        import dax,datetime
        from unittest.mock import patch,Mock
        prev={'a':dict(company='Allianz',quarter=dict(period='2026-09-30',value='143,0 Mrd. €'))}
        radar=Mock(TODAY=datetime.date(2027,4,30))
        radar.get.return_value=b'Access denied'
        with patch('archive.ISIN',{'Allianz':'DE0008404005'}),patch('archive.discover',return_value=('2027-03-31','https://example.org/new.pdf')),patch('dax.time.sleep'):
            fact=dax.refresh(prev,radar)['Allianz']
        self.assertEqual(fact['latest'],'2027-03-31')
        self.assertEqual(fact['period'],'2026-09-30')
        self.assertEqual(fact['value'],'143,0 Mrd. €')

    def test_multiple_documents(self):
        import dax, io, zipfile
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z:
            z.writestr('1.pdf',b'%PDF-')
            z.writestr('2.pdf',b'%PDF-')
        with self.assertRaisesRegex(ValueError,'Archiv unklar'):dax.text_pdf(data.getvalue())

    def test_merck_annual(self):
        import dax
        row='Merck-Konzern Veränderung in Mio. € 2025 2024 in Mio. € in % Umsatzerlöse 21.102 21.156 -54 -0,3 %'
        self.assertEqual(dax.metric('Merck',row,'2025-12-31')[1],'21.102 Mio. €')
        with self.assertRaises(ValueError):dax.metric('Merck',row,'2025-06-30')

class DaxCoverage(unittest.TestCase):
    def test_population(self):
        import archive
        self.assertEqual(set(archive.ISIN),{r['company'] for r in radar.SOURCES if r['index']=='DAX 40'})
        self.assertEqual(len(set(archive.ISIN.values())),40)

    def test_shifted_fiscal_year(self):
        import archive
        for n in archive.SEPTEMBER:
            self.assertEqual(archive.period_end(n,2027,1),'2026-12-31')
            self.assertEqual(archive.period_end(n,2027,4),'2027-09-30')

    def test_bilingual(self):
        import tables
        text='BASF SE\nin Mio. €  Q3 2025  Q3 2026\nUmsatz  2.350  2.150'
        today=dt.date(2026,12,31)
        self.assertEqual(tables.extract('BASF',text,today)[2: ],('2.150 Mio. €','Q3 2026'))
        with self.assertRaises(ValueError):tables.extract('Henkel',text,today)
        with self.assertRaises(ValueError):tables.extract('BASF',text,today,'2026-06-30')
        with self.assertRaises(ValueError):tables.extract('BASF',text.replace('Mio. €','Stück'),today)
        text='SAP SE\nEUR million  9M 2026  9M 2025\nRevenue  1,203.5  1,000'
        self.assertEqual(tables.extract('SAP',text,today)[2:],('1.203,5 Mio. €','9M 2026'))

    def test_three_batches(self):
        import dax, archive
        previous={n:dict(company=n) for n in archive.ISIN}
        with patch('quarterly.supplement'),patch.dict('os.environ',{'GITHUB_EVENT_NAME':'schedule'}),patch('dax.time.sleep'),patch('archive.discover',return_value=('2026-09-30','https://example.org/report')) as search,patch('builtins.print'),patch.object(radar,'get',return_value=b''):
            for _ in range(3):
                for n,f in dax.refresh(previous,radar).items():previous[n]['quarter']=f
            self.assertEqual(search.call_count,34)
            self.assertEqual({call.args[0] for call in search.call_args_list},set(previous)-dax.DIRECT-dax.quarterly.PRIMARY)

    def test_stacked_periods(self):
        import tables
        data=('Deutsche Telekom\nin Mio. €\nQ1-Q3  Q1-Q3  Veränderung  Q3  Q3  Veränderung  Gesamtjahr\n'
              '2026  2025  in %  2026  2025  in %  2025\nUmsatz und Ergebnis\n'
              'Konzernumsatz  90.906  87.361  4,1  31.102  28.935  7,5  119.081')
        self.assertEqual(tables.extract('Deutsche Telekom',data,dt.date(2027,1,1))[2:],('90.906 Mio. €','9M 2026'))

    def test_fresenius(self):
        import tables
        text='Fresenius SE € in millions Q3 / 2026 Growth currency Q1 – 3 / 2026 Growth currency1 Revenue1,2 5,803 6% 4% 17,411 4% 4%'
        self.assertEqual(tables.extract('Fresenius',text,dt.date(2027,1,1))[2:],('5.803 Mio. €','Q3 2026'))

class AdditionalQuarterSources(unittest.TestCase):
    def test_population(self):
        import archive,quarterly,dax
        self.assertEqual(set(quarterly.SOURCES)|set(dax.HOSTS)|{'Hochtief','E.ON','Fresenius','Deutsche Telekom','RWE','Allianz','Merck','Bayer','Commerzbank'},set(archive.ISIN))

    def test_year_change_and_domain(self):
        import quarterly
        root='https://news.sap.com/'
        links=[root+'2026/10/sap-announces-q3-2026-results/',root+'2027/04/sap-announces-q1-2027-results/','https://invalid.example/2027/07/sap-announces-q2-2027-results/']
        self.assertEqual(quarterly.candidates('SAP',links,dt.date(2027,5,1)),[links[1],links[0]])

    def test_currency_and_period(self):
        import quarterly
        today=dt.date(2027,4,30)
        t='QIAGEN Q1 2027 results: Net sales of $555 million'
        self.assertEqual(quarterly.extract('Qiagen',t,today)[2: ],('555 Mio. USD','Q1 2027'))
        with self.assertRaises(ValueError):quarterly.extract('Qiagen',t,today,'2026-12-31')
        with self.assertRaises(ValueError):quarterly.extract('Qiagen',t.replace('$','€'),today)
        with self.assertRaises(ValueError):quarterly.extract('Qiagen',t,dt.date(2027,2,1))
        t='Infineon Q1 FY 2027: Revenue of €4.123 billion'
        self.assertEqual(quarterly.extract('Infineon',t,today),('2026-12-31','Umsatz','4.123 Mio. €','Q1 2027'))

    def test_eon(self):
        import quarterly
        text='E.ON Finanzkennzahlen 1.-3. Quartal in Mio € 2027 2026 +/- % Außenumsatz 56.456 55.033'
        self.assertEqual(quarterly.extract('E.ON',text,dt.date(2027,10,1))[2:],('56.456 Mio. €','9M 2027'))

    def test_keep_confirmed(self):
        import quarterly
        f={'period':'2026-09-30','value':'1 Mio. €'}
        with patch('quarterly.links',return_value=[]):
            quarterly.supplement('Adidas',f,radar,None)
        self.assertTrue(f['sourceError'])
        self.assertEqual(f['period'],'2026-09-30')

    def test_sap_nominal(self):
        import quarterly
        t='SAP Announces Q2 and Half-Year 2027 Results Total revenue down 2% and up 1% at constant currencies'
        self.assertEqual(quarterly.extract('SAP',t,dt.date(2027,8,1))[2:],('-2 %','Q2 2027'))

class International(unittest.TestCase):
    def test_population(self):
        import financials,europe
        rest=[s for s in radar.SOURCES if s['index']!='DAX 40']
        self.assertEqual(len(rest),160)
        self.assertEqual(len(financials.NAMES),83)
        for s in rest:
            self.assertTrue(s['company'] in financials.CIK or s['company'] in europe.SITES or s['id'].startswith('ci-'))

    def test_facts(self):
        import financials
        base=[financials.CIK['Apple'],'Revenues','USD',15000000,'2026-07-01','2026-09-30','0001234567-26-123456','Q3','10-Q','2026-11-05']
        ytd=list(base)
        ytd[4]='2026-01-01'
        ytd[3]=45000000
        out=financials.select([ytd,base],dt.date(2027,1,1))
        self.assertEqual(out['Apple']['value'],'15 Mio. USD')
        self.assertFalse(financials.select([base],dt.date(2026,10,31)))

    def test_feed_fact(self):
        import interims
        s={'company':'Test'}
        day=dt.date(2026,10,24)
        interims.observe(s,'Invitation Q3 2026','Revenue SEK 500 million',day,'https://example.org',day)
        self.assertNotIn('quarter',s)
        interims.observe(s,'Report Q3 2026','Net sales totaled SEK 5,506 million',day,'https://example.org',day)
        self.assertEqual(s['quarter']['value'],'5.506 Mio. SEK')

    def test_preserve(self):
        import financials
        s={'id':'test','company':'Test','index':'','quarter':{'period':'2025-12-31'}}
        old={'test':{'quarter':{'period':'2026-09-30','value':'2 Mio. EUR'}}}
        financials.apply([(s,[])],old,({},{}),{},radar)
        self.assertEqual(s['quarter']['value'],'2 Mio. EUR')

    def test_release_validation(self):
        import releases
        day=dt.date(2026,10,26)
        text='Third quarter 2026 Key highlights Q3 2026 Sales amounted to SEK 23,455 million'
        self.assertEqual(releases.parse('Saab',text,day)[-1],'23.455 Mio. SEK')
        with self.assertRaises(ValueError):releases.parse('Saab',text.replace('SEK','EUR'),day)
        s={'company':'Saab'}
        releases.candidate(s,'Invitation Q3 results',day,'https://example.org',day)
        self.assertNotIn('_report',s)

    def test_public_monitor_links(self):
        from pathlib import Path
        import json
        html=Path(__file__).with_name('index.html').read_text()
        rows=json.JSONDecoder().raw_decode(html.split('const monitor=',1)[1])[0]['sources']
        self.assertEqual(len({s['id'] for s in rows}),200)
        for s in rows:
            f=s.get('quarter',{})
            if f.get('period'):
                self.assertTrue(f['url'].startswith('https://'))
                self.assertTrue(f['value'] and f['label'])
                self.assertLessEqual(f['period'],f['checked'])

    def test_supplementary_results(self):
        import periodic
        t='H1 FY27 1 H1 FY26 Reported €m €m change % Revenue 21,853 19,609 11.4'
        self.assertEqual(periodic.parse('Vodafone',t,dt.date(2027,1,1)),('2026-09-30','6M','Umsatz','21.853 Mio. EUR'))
        with self.assertRaises(ValueError):periodic.parse('Vodafone',t.replace('FY26','FY25'),dt.date(2027,1,1))
        t='(€m) Q3 2025 Q3 2026 Change Sales Growth Net sales 12,434 14,444 +14.3%'
        self.assertEqual(periodic.parse('Sanofi',t,dt.date(2027,1,1))[-1],'14.444 Mio. EUR')
