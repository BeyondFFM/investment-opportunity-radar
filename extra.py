"""Additional public issuer sources. Only dated, same-origin issuer links qualify."""
import datetime as dt
import re,time
import xml.etree.ElementTree as ET
from html import unescape
from urllib.parse import urljoin,urlsplit
from concurrent.futures import ThreadPoolExecutor
from issuer import Links,pubdate

CHANNELS={
    'Adidas':('reports','https://company.adidas.com/en/media/press-releases'),
    'Mastercard':('news','https://www.presseportal.de/rss/pm_113997.rss2'),
    'BMW':('news','https://newsroom.bmwgroup.com/global/'),
    'Mercedes-Benz Group':('news','https://group.mercedes-benz.com/company/news/'),
    'MTU Aero Engines':('news','https://www.mtu.de/newsroom/press/latest-press-releases/'),
    'Rheinmetall':('reports','https://www.rheinmetall.com/sitemap.site_1.xml'),
    'RWE':('news','https://www.rwe.com/sitemap.xml'),
    'Zalando':('news','https://corporate.zalando.com/en/newsroom/news-stories')
}

def clean(s):
    return ' '.join(unescape(re.sub('<[^>]+>',' ',s)).split())

def candidates(name,base,raw,get):
    if name=='Mastercard':
        from email.utils import parsedate_to_datetime
        if b'<!DOCTYPE' in raw.upper():return
        for item in ET.fromstring(raw).findall('channel/item'):
            link=item.findtext('link','')
            if link.startswith('https://www.presseportal.de/pm/113997/'):
                yield parsedate_to_datetime(item.findtext('pubDate')).date(),link,item.findtext('title','')
        return
    if base.endswith('.xml'):
        if b'<!DOCTYPE' in raw.upper():return
        for item in ET.fromstring(raw).findall('{*}url'):
            link=item.findtext('{*}loc','')
            path=urlsplit(link).path
            if name=='RWE' and not path.startswith('/en/press/rwe-ag/'):continue
            if name=='Rheinmetall' and not (path.startswith('/en/media/news-watch/news/') and re.search('quarterly-statement|financial-report|annual-results|half-year-results|quarterly-results',path)):continue
            yield pubdate(path),link,''
        return
    html=raw.decode('utf-8','replace')
    if name=='Adidas':
        p=Links()
        p.feed(html)
        for link,t in p.entries:
            if 'press-releases/' in link and re.search(r'quarter|financial results|record results|reports .+results',t,re.I):
                yield pubdate(t),urljoin('https://company.adidas.com/en/',link),t
    if name=='BMW':
        for link,title,chunk in re.findall(r'<a class="pp-block-item-container" href="([^"]+)" title="([^"]+)"(.{1,3200}?)pp_timewrapper',html,re.S):
            m=re.search(r'\b(\d{1,2} [A-Za-z]+ 20\d\d)\b',clean(chunk))
            if m:
                try:day=dt.datetime.strptime(m[1],'%d %B %Y').date()
                except ValueError:continue
                yield day,link,clean(title)
    if name=='MTU Aero Engines':
        for date,link,title in re.findall(r'news-list-date">\s*(\d\d/\d\d/20\d\d)\s*</span>\s*<a href="([^"]+)"[^>]*>(.*?)</a>',html,re.S):
            yield dt.datetime.strptime(date,'%m/%d/%Y').date(),urljoin(base,link),clean(title)
    if name=='Zalando':
        for part in html.split('field authored-on">')[1:]:
            m=re.search(r'<a [^>]*href="(/en/[^"]+)"[^>]*>(.*?)</a>',part[:2000],re.S)
            if m:yield pubdate(clean(part[:60])),urljoin(base,m[1]),clean(m[2])
    if name=='Mercedes-Benz Group':
        links=list(dict.fromkeys(re.findall(r'href="(/company/news/[^"]+\.html)" class="teaser__link',html)))
        for path in links[:3]:
            time.sleep(.8)
            link=urljoin(base,path)
            if urlsplit(link).netloc!=urlsplit(base).netloc:continue
            page=get(link).decode('utf-8','replace')
            m=re.search(r'property="article:published_time" content="(\d{4}-\d\d-\d\d)',page)
            title=re.search('<title>(.*?)</title>',page,re.S)
            if m:yield pubdate(m[1]),link,clean(title[1]) if title else ''

def run(results,radar):
    def one(pair):
        s,records=pair
        name=s['company']
        if name not in CHANNELS:return
        kind,url=CHANNELS[name]
        old=s[kind]
        if old.get('state') in ('HTTP 403','HTTP 429','Host pausiert') and urlsplit(url).netloc==urlsplit(old['url']).netloc:return
        try:
            seen={}
            for day,link,title in candidates(name,url,radar.get(url),radar.get):
                u=urlsplit(link)
                if u.scheme!='https' or u.netloc!=urlsplit(url).netloc or not day or not 0<=(radar.TODAY-day).days<=185:continue
                seen[link]=(day,title)
            if not seen:return
            best=max(seen,key=lambda k:seen[k][0])
            if old.get('date','')>=seen[best][0].isoformat():return
            s[kind]=dict(old,via='Mastercard Deutschland' if name=='Mastercard' else 'Unternehmensseite',date=seen[best][0].isoformat(),document=best,state='Fund',prior=old['state'])
            for link,(day,title) in seen.items():
                if not radar.recent(day):continue
                s['checked']+=1
                event=radar.classify(name,title,'') if title else None
                if event:
                    cat,summary,fact,analysis,risk,gap,negative=event
                    row=radar.signal(name,s['industry'],day,link,cat,summary,fact,summary,analysis,risk,gap,'Unternehmensseite',negative)
                    row['region']=s['country']
                    records.append(row)
        except Exception as exc:print('Zusatzkanal',name,type(exc).__name__)
    with ThreadPoolExecutor(4) as pool:list(pool.map(one,results))

