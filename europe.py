"""Public financial reports from named issuer directories."""
import json,re,html,time
from pathlib import Path
from urllib.parse import urljoin,urlsplit,unquote
from decimal import Decimal
import archive,tables,periodic

SITES=json.loads(Path(__file__).with_name('europe.json').read_text())
IR={'1&1':('DE0005545503','1&1'),'IONOS':('DE000A3E00M1','ionos'),
    'ProSiebenSat.1':('DE000PSM7770','prosiebensat')}
PATTERNS={
'Fraport':'interim.release','freenet':'month.statement|quarterly.statement|half.year.report',
'Deutsche Pfandbriefbank':'quarterly.information|semi.annual.financial','Fielmann':'interim.statement|half.year',
'Vossloh':'praesentation.*_en','ING':'ing-results-presentation','BKW':'halbjahresbericht-de',
'Heineken':'trading.update','Stellantis':'financial-results-presentation','Telefónica':'rdos.*-eng',
'Philips':'quarter-results-.*-report'}

def documents(name,raw):
    site=SITES[name]
    if name=='HelloFresh':
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b=pw.chromium.launch(channel='chrome')
            page=b.new_page()
            page.goto(site,wait_until='domcontentloaded',timeout=20000)
            sel='a[href*="DE000A161408-"]'
            page.locator(sel).first.wait_for(state='attached',timeout=16000)
            urls=page.locator(sel).evaluate_all("aa=>aa.map(a=>a.href)")
        return sorted([(int(m[2]),int(m[1]),u) for u in urls if (m:=re.fullmatch(r'https://ir\.hellofreshgroup\.com/media/document/[a-f0-9-]+/assets/DE000A161408-Q([1-4])-(20\d\d)-EQ-E-\d+\.pdf(?:\?disposition=inline)?',u))],reverse=True)
    if name=='Adecco':
        return sorted(set((int(m[2]),int(m[1]),m[0]) for m in re.finditer(r'https://www\.adeccogroup\.com/[^"<> ]{1,165}/Q([1-4])-(20\d\d)-Results?\.pdf',raw.decode(errors='replace').replace('\\/','/'),re.I)),reverse=True)
    if name=='Schneider Electric':
        return sorted(set((int(m[2]),int(m[1]),urljoin(site,m[0])) for m in re.finditer(r'/ww/en/assets/pdf/release-Q([1-4])-revenues-(20\d\d)',raw.decode(errors='replace'),re.I)),reverse=True)
    found=[]
    for link in re.findall(r'href="([^"]+)"',raw.decode(errors='replace')):
        u=urljoin(site,html.unescape(link))
        parsed=urlsplit(u)
        if parsed.scheme!='https' or parsed.netloc!=urlsplit(site).netloc:continue
        path=unquote(parsed.path).lower()
        if not path.endswith('.pdf') or not re.search(PATTERNS.get(name,r'quarterly.report|interim.statement|quartalsmitteilung|halbjahresbericht'),path):continue
        years=re.findall(r'20[2-9]\d',path)
        q=re.search(r'q([1-4])|([1-4])q20|t([1-4])-eng',path)
        rank=int(next(x for x in q.groups() if x)) if q else 0
        for word,num in [('first',1),('half',2),('second',2),('third',3),('sept',3),('fourth',4)]:
            if word in path:rank=num
        if name=='Telefónica' and re.search(r'rdos\d\dt',path):years=['20'+re.search(r'rdos(\d\d)t',path)[1]]
        if years:found.append((int(years[-1]),rank,u))
    return sorted(set(found),reverse=True)

def parse(name,t,today):
    t=' '.join(t.split())
    def match(pattern):
        m=re.search(pattern,t,re.I)
        if not m:raise ValueError('Keine eindeutige Zahl')
        return m.groups()
    def fact(y,q,x,label='Umsatz',unit='Mio. EUR',cum=False,de=False):
        end=archive.period_end(name,int(y),int(q))
        if end>today.isoformat():raise ValueError('Zukunft')
        val=format(tables.number(x,de),',f').translate(str.maketrans(',.','.,'))
        return end,(str(int(q)*3)+'M' if cum else 'Q'+str(q)+' '+str(y)),label,val+' '+unit
    if name=='HelloFresh':
        q,y,v=match(r'HelloFresh SE Quarterly Statement Q([1-4]) (20\d\d) .{0,1800}Key figures .in MEUR. 3 months ended .{0,145}?Results of operations Group Revenue (?:1 )?([\d,.]+) ')
        return fact(y,q,v)
    if name=='ProSiebenSat.1':
        q,y,v=match(r'in Mio Euro Q([1-4]) (20\d\d) Q\1 20\d\d Veränderung abs. Veränderung in % .{0,135}?Umsatzerlöse ([\d.]+) ')
        return fact(y,q,v,de=True)
    if name=='Schneider Electric':
        y,q,v=match(r'(20\d\d) Q([1-4]) revenues were €([\d,]+) million')
        return fact(y,q,v)
    if name=='Adecco':
        q,y,v=match(r'EUR millions, unless otherwise stated Q([1-4]) (\d\d) Q\1 \d\d CHANGE Reported Organic Revenues ([\d,]+) ')
        return fact('20'+y,q,v)
    if name=='IONOS':
        month,y,v=match(r'AUSGEWÄHLTE KENNZAHLEN \d+\. (März|Juni|September|Dezember) \d+\. \1 (20\d\d) 20\d\d Veränderung ERGEBNIS \(in T€\) Umsatz ([\d.]+) ')
        return fact(y,['märz','juni','september','dezember'].index(month.lower())+1,v,unit='Tsd. EUR',cum=True,de=True)
    if name=='1&1':
        m,y,v=match(r'Kennziffern ([369])M (20\d\d) .{0,130}?Ergebnis \(in Mio. €\) Umsatz ([\d.,]+) ')
        return fact(y,int(m)//3,v,cum=True,de=True)
    if name=='Fraport':
        m,y,v=match(r'€ million ([369])M (20\d\d) \1M 20\d\d Change Change in % Revenue ([\d,.]+) ')
        return fact(y,int(m)//3,v,cum=True)
    if name=='freenet':
        m,y,v=match(r'EUR millions/as indicated ([369])M/(20\d\d) \1M/20\d\d change change Revenues ([\d,.]+) ')
        return fact(y,int(m)//3,v,cum=True)
    if name=='Fielmann':
        m,y,v=match(r'([369])M/(20\d\d) \1M/20\d\d .{0,80}?Total consolidated sales in € m (\d{1,3}\.\d{3}) ')
        return fact(y,int(m)//3,v,cum=True,de=True)
    if name=='Deutsche Pfandbriefbank':
        m,y,v=match(r'Income and expenses in € million 1.1.-\d+\.([369])\.(20\d\d) 1.1.-\d+\.\1\.20\d\d Operating income [\d -]+Net interest income (\d+) ')
        return fact(y,int(m)//3,v,'Zinsüberschuss',cum=True)
    if name=='BKW':
        y,v=match(r'BKW GRUPPE Halbjahresbericht (20\d\d).{0,4500}?\(EBIT\) .{0,40}?auf ([\d.]+) Mio. CHF')
        return fact(y,2,v,'EBIT','Mio. CHF',True)
    if name=='Heineken':
        q,y,v=match(r'Media Release Q([1-4]) (20\d\d).{0,3000}?€ million\).{0,150}?Revenue ([\d,]+) ')
        return fact(y,q,v)
    if name=='Stellantis':
        q,y,v=match(r'Q([1-4]) (20\d\d) RESULTS.{0,6000}?Net Revenues of €([\d.]+)B')
        return fact(y,q,v,'Nettoumsatz','Mrd. EUR')
    if name=='Telefónica':
        v,q,y=match(r'Revenue (?:increased|decreased) by [\d.]+% to €([\d,]+)m in Q([1-4]) (\d\d)\b')
        return fact('20'+y,q,v)
    if name=='Vossloh':
        q,y,v=match(r'Q([1-4]) (20\d\d) .{0,160}?Sales revenues .{0,65}?to €([\d.]+) million')
        return fact(y,q,v)
    if name=='Philips':
        q,y,v=match(r'Quarterly report Q([1-4]) (20\d\d).{0,1200}?Group sales of EUR ([\d.]+) billion')
        return fact(y,q,v,'Konzernumsatz','Mrd. EUR')
    if name=='ING':
        v,q,y=match(r'Fee €([\d,]+) mln [\d.]+% YoY growth in ([1-4])Q(20\d\d)')
        return fact(y,q,v,'Provisionserträge')
    raise ValueError('Format')

def refresh(previous,radar):
    import dax
    facts={}
    for name,site in {**SITES,**periodic.SITES}.items():
        old=previous.get(name,{})
        if name in IR or name=='Valiant':continue  # Dated issuer feed in releases.py
        if old.get('directoryDay')==radar.TODAY.isoformat() and old.get('directory')==site:continue
        f=facts[name]=dict(directory=site,directoryDay=radar.TODAY.isoformat())
        try:
            if name in periodic.SITES:
                periodic.refresh(name,f,old,radar)
                continue
            docs=documents(name,radar.get(site))
            if not docs:raise ValueError('Kein eindeutiges Dokument')
            y,q,url=docs[0]
            if old.get('url')==url:continue
            t=dax.layout_pdf(radar.get(url,35000000))
            end,span,label,value=parse(name,t,radar.TODAY)
            if int(end[:4])!=y:raise ValueError('Jahr')
            f.update(period=end,span=span,label=label,value=value,provider='Investor Relations',url=url,checked=radar.TODAY.isoformat())
            import comparison
            comparison.document(name,f,t,radar.TODAY)
        except Exception as exc:
            f['sourceError']=True
            print('Finanzverzeichnis',name,type(exc).__name__)
    return facts
