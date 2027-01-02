"""Issuer-specific discovery and extraction. Keep only facts and references."""
import html,json,re,time
from pathlib import Path
from urllib.parse import urljoin,urlsplit,unquote,quote
import archive,tables

SOURCES=json.loads(Path(__file__).with_name('quarter_sources.json').read_text())
PRIMARY={'Infineon','Scout24','Hannover Rück'}
DYNAMIC={'Beiersdorf','Qiagen','Infineon'}
NEWS={'Qiagen','Adidas','Airbus','SAP'}
PATTERNS={
 'DHL Group':r'DHL-Group-(?:Quarterly-Statement|Half-year-Report|Annual-Report)',
 'Beiersdorf':r'quarter-20\d\d-results|half.year.report|quarterly.statement.*results',
 'Heidelberg Materials':r'HM_EN_\d{6}',
 'Infineon':r'infpr20\d{4}-\d+e\.pdf',
 'Scout24':r'Scout24_Report_Q|Half_Year_Report|annual_report',
 'SAP':r'/20\d\d/\d\d/sap-announces-q[1-4]-(?:and-(?:half-year|fy)-)?20\d\d-results/',
 'Adidas':r'/press-releases/.*(?:quarter|half-year|reports|full-year)',
 'Airbus':r'/press-releases/.*airbus-reports-.*results',
 'BASF':r'BASF_(Quarterly-Statement|Half-Year|Report)',
 'Continental':r'continental_(qm_q|halfyearreport|annualreport)',
 'Hannover Rück':r'20\d\d_QB[1-4]_E',
 'Henkel':r'henkel-(quarterly-statement|half-year-financial-report|annual-report)',
 'Hochtief':r'/mmdbdownload\?id=',
 'Qiagen':r'/QIAGEN-Reports-(?:Full-)?Q[1-4]-20\d\d-Results/',
 'Symrise':r'Symrise-Press-Release-(?:Q[1-4]|H1|FY)-20\d\d'}
HOSTS={'Continental':'cdn.continental.com','Hannover Rück':'assets.hannover-re.com'}

def links(name,radar):
    url=SOURCES[name]
    if name in DYNAMIC:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b=pw.chromium.launch(channel='chrome')
            p=b.new_page()
            p.goto(url,wait_until='domcontentloaded',timeout=22000)
            p.wait_for_function("pattern=>Array.from(document.links).some(a=>new RegExp(pattern,'i').test(a.href))",arg=PATTERNS[name],timeout=14000)
            return p.locator('a[href]').evaluate_all('aa=>aa.map(a=>a.href)')
    s=radar.get(url).decode(errors='replace')
    if name=='Rheinmetall':
        # Publicly listed document paths in the financial publications page.
        paths=re.findall(r'path:"([^"]{1,450}?)"',s.replace(r'\u002F','/'))
        return [urljoin(url,quote(x)) for x in paths if re.search(r'/Rheinmetall-(?:Quarterly-Statement|Half-Year-Financial-Report|Annual-Report).*\.pdf$',x,re.I)]
    if name=='Adidas':url=urljoin(url,'/en/')
    return [urljoin(url,html.unescape(x)) for x in re.findall(r'href="([^"]+)"',s)]

def candidates(name,urls,today):
    host=HOSTS.get(name,urlsplit(SOURCES[name]).hostname)
    ranked=[]
    for i,url in enumerate(dict.fromkeys(urls)):
        parts=urlsplit(url)
        if parts.scheme!='https' or parts.netloc!=host:continue
        path=unquote(parts.path)
        if name=='Hochtief':path+='?'+parts.query
        if not re.search(PATTERNS.get(name,'Rheinmetall-'),path,re.I):continue
        if name not in NEWS|{'Hochtief'} and not path.lower().endswith('.pdf'):continue
        years=re.findall(r'(?<!\d)(20\d\d)(?!\d)',path)
        y=int(years[-1]) if years else today.year
        if not today.year-2<=y<=today.year:continue
        q=re.search(r'(?:QB?|Statement_0)([1-4])',path,re.I)
        rank=int(q[1]) if q else (2 if re.search('half.year',path,re.I) else 0)
        if name=='Adidas' and not years:continue
        if name=='Airbus':rank=int(re.search(r'/20\d\d-(\d\d)-',path)[1]) if re.search(r'/20\d\d-\d\d-',path) else 0
        if name in ('Beiersdorf','Adidas'):
            for idx,word in enumerate(('first','second','third','fourth'),1):
                if word+'-quarter' in path.lower():rank=idx
        if name=='Infineon':rank=int(re.search(r'infpr(\d{6})',path,re.I)[1])
        if name=='Heidelberg Materials':rank=int(re.search(r'HM_EN_(\d{6})',path,re.I)[1])
        if name=='Hochtief':rank=int(parts.query.split('=')[1])
        ranked.append((y,rank,-i,url))
    return [r[-1] for r in sorted(ranked,reverse=True)]

def html_text(raw):
    s=re.sub(r'<(script|style).*?</\1>','',raw.decode(errors='ignore'),flags=re.S|re.I)
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',s)).split())

def extract(name,layout,today,expected=None):
    text=' '.join(layout.replace('\u200b','').split())
    if not archive.matches(name,text):raise ValueError('Firma')
    def find(pattern):
        m=re.search(pattern,text,re.I)
        if not m:raise ValueError('Berichtsformat')
        return m.groups()
    def result(y,q,raw,label='Umsatz',unit='Mio. €',cumulative=False,de=False):
        y,q=int(y),int(q)
        end=archive.period_end(name,y,q)
        if end>today.isoformat() or expected and end!=expected:raise ValueError('Stichtag')
        v=format(tables.number(raw,de),',f').translate(str.maketrans(',.','.,'))
        return end,label,v+' '+unit,(str(3*q)+'M' if cumulative else 'Q'+str(q))+' '+str(y)
    if name=='Infineon':
        q,y,v=find(r'Q([1-4]) FY (20\d\d): Revenue of €([\d.]+) billion')
        return result(y,q,str(int(round(float(v)*1000))))
    if name=='Qiagen':
        q,y,v=find(r'Q([1-4]) (20\d\d) results: Net sales of \$([\d.]+) million')
        return result(y,q,v,'Nettoumsatz','Mio. USD')
    if name=='SAP':
        q,y,direction,v=find(r'SAP Announces Q([1-4]) (?:and (?:Half-Year|FY) )?(20\d\d) Results.{0,1000}?Total revenue (up|down) (\d+(?:\.\d+)?)%')
        return result(y,q,('-' if direction.lower()=='down' else '')+v,'Umsatz ggü. Vorjahr','%')
    if name=='Airbus':
        months,y,v=find(r'Amounts in Euros\) Consolidated Airbus ([369]|12)m (20\d\d) \1m 20\d\d Change Revenues , in millions (?:thereof defence, in millions )?([\d,]+) ')
        return result(y,int(months)//3,v,cumulative=True)
    if name=='Adidas':
        q,y,v=find(r'Major developments Q([1-4]) (20\d\d): .{0,130}?net sales of € ([\d.]+) billion')
        return result(y,q,v,'Nettoumsatz','Mrd. €')
    if name=='BASF':
        q,y,v=find(r'Key Figures BASF Group Q([1-4]) (?:January.{1,14}? )?(20\d\d) 20\d\d .{0,55}?Sales million € ([\d,]+) ')
        return result(y,q,v)
    if name=='Continental':
        month,y,v=find(r'Quarterly Statement as at (March|June|September|December) \d+, (20\d\d).{0,13000}?Continuing operations January 1 to [A-Za-z]+ \d+ \w+ Quarter € millions \2 20\d\d \2 20\d\d Sales ([\d,]+) ')
        return result(y,['March','June','September','December'].index(month.title())+1,v,'Umsatz fortgeführter Aktivitäten',cumulative=True)
    if name=='Henkel':
        q,y,v=find(r'in million euros Sales .{0,30}?Q([1-4])/20\d\d Q\1/(20\d\d) .{0,24}?Henkel Group [\d,]+ ([\d,]+) ')
        return result(y,q,v)
    if name=='Hannover Rück':
        q,y,prior,current,v=find(r'Q([1-4]) Quarterly Statement as at \d+ \w+ (20\d\d).{0,350}?in EUR million (20\d\d) (20\d\d).{0,150}?Reinsurance revenue \(gross\) [\d,.]+ [\d,.]+ ([\d,.]+) ')
        if current!=y or int(prior)!=int(y)-1:raise ValueError('Jahre')
        return result(y,q,v,'Rückversicherungsumsatz brutto')
    if name=='Heidelberg Materials':
        y,ord_,v=find(r'\d+ \w+ (20\d\d) .{0,100}?in the (first|second|third|fourth) quarter.{0,220}?Revenue .{0,65}?to €([\d,]+) million')
        return result(y,['first','second','third','fourth'].index(ord_.lower())+1,v)
    if name=='Beiersdorf':
        m,y,v=find(r'Group sales by region \(In € million\).{0,70}?([369]|12)M (20\d\d) nominal organic .{0,300}?Total ([\d,]+) ')
        return result(y,int(m)//3,v,cumulative=True)
    if name=='Hochtief':
        m,y,v=find(r'HOCHTIEF-Konzern Finanzielle Highlights der ersten (drei|sechs|neun) Monate (20\d\d) Operativer Konzerngewinn .{0,80}?auf ([\d.]+) Mio. Euro')
        return result(y,['drei','sechs','neun'].index(m.lower())+1,v,'Operativer Konzerngewinn',cumulative=True,de=True)
    if name=='Symrise':
        q,y,v=find(r'Q([1-4]) (20\d\d).{0,2500}?Group sales .{0,35}?€([\d,]+) million in the (?:first|second|third|fourth) quarter')
        return result(y,q,v)
    if name=='E.ON':
        q,y,v=find(r'Finanzkennzahlen 1\.-([1-4])\. Quartal in Mio € (20\d\d) 20\d\d .{0,650}?Außenumsatz ([\d.]+) ')
        return result(y,q,v,'Außenumsatz',cumulative=True,de=True)
    return tables.extract(name,layout,today,expected)

def supplement(name,f,radar,layout_pdf):
    today=radar.TODAY.isoformat()
    if name not in SOURCES:return
    if f.get('sourceDay')==today and f.get('directory')==SOURCES[name] and not f.get('offline'):return
    f['sourceDay']=today
    f['directory']=SOURCES[name]
    try:
        urls=candidates(name,links(name,radar),radar.TODAY)
        if not urls:raise ValueError('Kein Dokument')
        for url in urls[:3]:
            if url==f.get('url') and name not in PRIMARY:
                if url==urls[0]:f.pop('sourceError',None)
                return
            time.sleep(1)
            raw=radar.get(url,35000000)
            try:
                layout=html_text(raw) if name in NEWS else layout_pdf(raw)
                end,label,value,span=extract(name,layout,radar.TODAY)
            except ValueError:
                f['sourceError']=True
                continue
            if name in PRIMARY and end<f.get('period',''):raise ValueError('Älterer Bericht')
            if end>=f.get('period',''):
                f.update(period=end,url=url,label=label,value=value,span=span,checked=today)
                import comparison
                comparison.document(name,f,layout,radar.TODAY)
                if end>=f.get('latest',''):
                    f.pop('latest',None)
                    f.pop('link',None)
            if url==urls[0]:f.pop('sourceError',None)
            print('Zusatzquelle',name,end,flush=True)
            return
        raise ValueError('Kennzahl offen')
    except Exception as exc:
        f['sourceError']=True
        print('Zusatzprüfung',name,type(exc).__name__,flush=True)
