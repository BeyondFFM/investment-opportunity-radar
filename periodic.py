"""Issuer financial tables from regulated releases and investor presentations."""
import re,time
from urllib.parse import urljoin,urlsplit
import archive,quarterly,tables

UK={
 'Shell':('SHEL',r'gnw/shell--shel/shell-plc-[1-4](?:st|nd|rd|th)-quarter-20\d\d-and-[a-z-]+/\d+'),
 'Unilever':('ULVR',r'rns/unilever--ulvr/q[1-4]-20\d\d-trading-statement/\d+'),
 'BP':('BP.',r'rns/bp--bp\./[1-4]q\d\d-bp-plc-part-1-of-1/\d+'),
 'Vodafone':('VOD',r'rns/vodafone-group--vod/vodafone-group-h1-fy\d\d-results/\d+')}
ROOT='https://www.investegate.co.uk/'
VESTAS='Vestas Wind Systems'
SITES={n:ROOT+'company/'+v[0] for n,v in UK.items()}
SITES['Catena']='https://www.catena.se/en/investors/reports/'
SITES[VESTAS]='https://www.vestas.com/en/investor/reports-and-presentations/vestas-reporting'
SITES['Sanofi']='https://www.sanofi.com/en/investors/financial-results-and-events/financial-results'

def links(raw,site):
    return [urljoin(site,x) for x in re.findall('href="([^"]+)"',raw.decode(errors='replace')) if urlsplit(urljoin(site,x)).netloc==urlsplit(site).netloc and urljoin(site,x).startswith('https://')]

def discover(n,radar):
    site=SITES[n]
    if n in UK:
        for i in range(1,4):
            time.sleep(1.2)
            for url in links(radar.get(site+('?page='+str(i) if i>1 else '')),site):
                if re.fullmatch(re.escape(ROOT+'announcement/')+UK[n][1],url):return url
        raise ValueError('Kein Ergebnis')
    if n=='Catena':
        paths=re.findall(r'href="(https://storage\.mfn\.se/[a-f0-9-]{36}/interim-report-january-(march|june|september|december)-(20\d\d)\.pdf)"',radar.get(site).decode(errors='replace'),re.I)
        return max((year,['march','june','september','december'].index(month.lower()),url) for url,month,year in paths)[2]
    urls=links(radar.get(site),site)
    if n==VESTAS:
        return max((int(m[2]),int(m[1]),u) for u in urls if (m:=re.search(r'/q([1-4])-(20\d\d)/[^/]*company_announcement\.pdf',u,re.I)))[2]
    page=max((int(m[2]),int(m[1]),u) for u in urls if (m:=re.search(r'/q([1-4])-(20\d\d)-results$',u)))[2]
    return next(u for u in links(radar.get(page),site) if re.search(r'Sanofi_Q[1-4]_20\d\d_Results\.pdf$',u,re.I))

def parse(n,text,today):
    t=' '.join(text.split())
    def match(pattern):
        m=re.search(pattern,t,re.I)
        if not m:raise ValueError('Keine Tabelle')
        return m.groups()
    unit='Mio. EUR'
    label='Umsatz'
    if n=='Catena':
        q,y=match(r'Q([1-4]) (20\d\d) Interim report.{0,115}?Catena in brief')
        _,_,v=match(r'Quarterly overview .{0,150}?(20\d\d) (?:20\d\d ){7}.{0,45}?Q([1-4]) (?:Q[1-4] ){7}.{0,100}?Rental income, SEK M ([\d,]+) ')
        if not re.search(r'Quarterly overview .{0,150}?'+y+r' (?:20\d\d ){7}.{0,45}?Q'+q+r' ',t):raise ValueError('Spalte')
        label='Mieterträge'
        unit='Mio. SEK'
    elif n=='BP':
        word,y,v=match(r'Group income statement (First|Second|Third|Fourth) \w+ \1 .{0,95}?\$ million (20\d\d) 20\d\d 20\d\d 20\d\d 20\d\d Sales and other operating revenues \(Note \d+\) ([\d,]+) ')
        q=str(['first','second','third','fourth'].index(word.lower())+1)
        unit='Mio. USD'
        label='Umsatz und sonstige operative Erlöse'
    elif n=='Shell':
        q,y,v=match(r'Quarters \$ million .{0,30}?Q([1-4]) (20\d\d) Q[1-4] 20\d\d Q\1 20\d\d Reference\* \2 20\d\d ([\d,–-]+) [\d,–-]+ [\d,–-]+ Income attributable to Shell plc shareholders')
        unit='Mio. USD'
        label='Aktionären zurechenbares Ergebnis'
    elif n=='Unilever':
        word,y,v=match(r'(First|Second|Third|Fourth) Quarter Key Figures \1 Quarter (20\d\d) .{0,95}?USG Turnover vs 20\d\d Unilever [-\d.]+% €([\d.]+)bn')
        q=str(['first','second','third','fourth'].index(word.lower())+1)
        unit='Mrd. EUR'
    elif n=='Vodafone':
        fy,py,v=match(r'H1 FY(\d\d) (?:1 )?H1 FY(\d\d) Reported €m €m change % Revenue ([\d,]+) ')
        if int(fy)!=int(py)+1:raise ValueError('Geschäftsjahr')
        q,y='3','20'+py
    elif n==VESTAS:
        q,y,v=match(r'Financial and operational key figures Q([1-4]) Q\1 .{0,30}?mEUR (20\d\d) 20\d\d .{0,65}?Income statement Revenue ([\d,]+) ')
    elif n=='Sanofi':
        q,y,v=match(r'\(€m\) Q([1-4]) 20\d\d Q\1 (20\d\d) Change Sales .{0,120}?Net sales [\d,]+ ([\d,]+) ')
        label='Nettoumsatz'
    else:raise ValueError('Unternehmen')
    end=archive.period_end(n,int(y),int(q))
    if end>today.isoformat():raise ValueError('Stichtag')
    value=format(tables.number(v,False),',f').translate(str.maketrans(',.','.,'))
    return end,('6M' if n=='Vodafone' else 'Q'+q+' '+y),label,value+' '+unit

def refresh(n,f,old,radar):
    import dax
    url=discover(n,radar)
    if old.get('url')==url:return
    if n in UK:time.sleep(1.2)
    raw=radar.get(url,35000000)
    t=quarterly.html_text(raw) if n in UK else dax.layout_pdf(raw)
    end,span,label,value=parse(n,t,radar.TODAY)
    f.update(period=end,span=span,label=label,value=value,provider='Unternehmensmeldung · Investegate' if n in UK else 'Investor Relations',url=url,checked=radar.TODAY.isoformat())
    import comparison
    comparison.document(n,f,t,radar.TODAY)
