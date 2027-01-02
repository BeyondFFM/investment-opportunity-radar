"""Public IR directory, using the search form and visible German report rows."""
import datetime as dt
import re
from urllib.parse import urljoin

BASE='https://ircenter.handelsblatt.com'
from pathlib import Path
ISIN={}
ALIASES={}
for record in Path(__file__).with_name('dax40.csv').read_text().splitlines():
    name,isin,variants=record.split(';')
    ISIN[name]=isin
    ALIASES[name]=variants.lower().split('|')
SEPTEMBER={'Siemens','Siemens Energy','Siemens Healthineers','Infineon'}

def period_end(name,year,q):
    if name in SEPTEMBER:
        if q==1:year-=1
        q=(q-2)%4+1
    return str(year)+'-'+ENDS[q-1]

def matches(name,text):
    return any(alias in text.lower() for alias in ALIASES[name])

ENDS=['03-31','06-30','09-30','12-31']

def documents(rows,today,name=None):
    for title,link in rows:
        url=urljoin(BASE,link)
        if not re.fullmatch(BASE.replace('.',r'\.')+r'/media/document/[a-f0-9-]{36}/assets/[^/?#]+\.(?:pdf|zip)(?:\?disposition=inline)?',url,re.I):continue
        title=re.sub(r'Zwischen(?:bericht|mitteilung) zum (31\. März|30\. Juni|30\. September)',
                     lambda m:{'31. März':'Q1','30. Juni':'Q2','30. September':'Q3'}[m[1]],title)
        title=title.replace('Konzern Geschäftsbericht','Jahresfinanzbericht')
        title=re.sub('Annual financial report|Annual report','Jahresfinanzbericht',title,flags=re.I)
        title=re.sub('Half.year','Halbjahr',title,flags=re.I)
        if 'English' in title and not name:continue
        match=re.search(r'(Q1|Halbjahr|Q2|Q3|Q4|Jahresfinanzbericht).*?\b(20\d\d)\b.*?(?:German|English)',title,re.I)
        if not match:continue
        q={'halbjahr':2,'jahresfinanzbericht':4}.get(match[1].lower())
        if not q:q=int(match[1][1])
        period=period_end(name,int(match[2]),q)
        if period<=today.isoformat():yield period,url

def fresenius(page,today):
    base='https://www.fresenius.com'
    page.goto(base+'/financial-reports-and-presentations',wait_until='domcontentloaded',timeout=25000)
    page.locator('#mediacenter-list-quarterly a[href$=".pdf"]').first.wait_for(state='attached',timeout=20000)
    rows=page.locator('a[href$=".pdf"]').evaluate_all(
        "links=>links.map(a=>[a.textContent.split('(PDF')[0],a.href])")
    found=[]
    for title,url in rows:
        if not url.startswith(base+'/sites/default/files/'):continue
        match=re.fullmatch(r'(?:Quarterly Financial Report (Q[1-4])|Half-year Financial Report H1|Annual Report) (20\d\d) \(IFRS\)',title.strip(),re.I)
        if match:
            q=int(match[1][1]) if match[1] else (2 if 'half-year' in title.lower() else 4)
            end=period_end('Fresenius',int(match[2]),q)
            if end<=today.isoformat():found.append((end,url))
    return max(found)

def discover(name,today,pause=None,identity=None):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking'])
        page=browser.new_page()
        if name=='Fresenius':return fresenius(page,today)
        path=('/company/5b6e7203-ea7c-11e8-902f-2c44fd856d8c/downloads'
              if name=='Commerzbank' else '/suche?q='+(identity[0] if identity else ISIN[name]))
        paths=[path]
        if name=='Commerzbank':
            paths=[path+'/quartalsberichte',path]
        found=[]
        for i,path in enumerate(paths):
            if i and pause:pause()
            page.goto(BASE+path,wait_until='domcontentloaded',timeout=25000)
            page.locator('tr a[href*="/media/document/"]').first.wait_for(state='attached',timeout=18000)
            title=page.locator('body').inner_text()[:500]
            if not page.url.startswith(BASE+'/company/') or not (identity[1] in title.lower() if identity else matches(name,title)):
                raise ValueError('Emittent unklar')
            rows=page.locator('tr:has(a[href*="/media/document/"])').evaluate_all(
                "rows=>rows.map(r=>[r.innerText.replace(/\\s+/g,' '),r.querySelector('a[href*=\"/media/document/\"]').href])")
            for title,url in rows:
                for end,link in documents([(title,url)],today,name):
                    found.append((end,'German' in title,link))
        browser.close()
    end,_,url=max(found)
    return end,url
