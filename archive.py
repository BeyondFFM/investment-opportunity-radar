"""Public IR directory, using the search form and visible German report rows."""
import datetime as dt
import re
from urllib.parse import urljoin

BASE='https://ircenter.handelsblatt.com'
ISIN={'Allianz':'DE0008404005','Bayer':'DE000BAY0017','Commerzbank':'DE000CBK1001',
      'Merck':'DE0006599905','RWE':'DE0007037129'}
ENDS=['03-31','06-30','09-30','12-31']

def documents(rows,today):
    for title,link in rows:
        url=urljoin(BASE,link)
        if not re.fullmatch(BASE.replace('.',r'\.')+r'/media/document/[a-f0-9-]{36}/assets/[^/?#]+\.pdf(?:\?disposition=inline)?',url,re.I):continue
        match=re.search(r'(Q1|Halbjahr|Q2|Q3|Q4|Jahresfinanzbericht).*?\b(20\d\d)\b.*?German',title,re.I)
        if not match:continue
        q={'halbjahr':2,'jahresfinanzbericht':4}.get(match[1].lower())
        if not q:q=int(match[1][1])
        period=match[2]+'-'+ENDS[q-1]
        if period<=today.isoformat():yield period,url

def discover(name,today):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking'])
        page=browser.new_page()
        path=('/company/5b6e7203-ea7c-11e8-902f-2c44fd856d8c/downloads'
              if name=='Commerzbank' else '/suche?q='+ISIN[name])
        page.goto(BASE+path,wait_until='domcontentloaded',timeout=25000)
        page.locator('tr a[href*="/media/document/"]').first.wait_for(state='attached',timeout=18000)
        if not page.url.startswith(BASE+'/company/') or name.lower() not in page.locator('body').inner_text()[:500].lower():
            raise ValueError('Emittent unklar')
        rows=page.locator('tr:has(a[href*="/media/document/"])').evaluate_all(
            "rows=>rows.map(r=>[r.innerText.replace(/\\s+/g,' '),r.querySelector('a[href*=\"/media/document/\"]').href])")
        browser.close()
    return max(documents(rows,today))
