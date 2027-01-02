"""Read issuer indexes. Store URLs and dates, never article text."""
import csv
import datetime as dt
import re
import time
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit,unquote
from concurrent.futures import ThreadPoolExecutor
import os, shutil, tempfile, subprocess
import urllib.request

with Path(__file__).with_name('ir.csv').open() as f:
    CHANNELS={r['id']:r for r in csv.DictReader(f,delimiter=';')}

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.entries=[]
        self.href=None
        self.before=''
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.href=dict(attrs).get('href')
            self.buf=[dict(attrs).get('title') or '',dict(attrs).get('download') or '',self.before]
            self.before=''
        if tag=='time' and not self.href and dict(attrs).get('itemprop')=='datePublished':
            self.before=dict(attrs).get('datetime','')
        if tag=='time' and self.href:self.buf.append(dict(attrs).get('datetime') or '')
    def handle_data(self,data):
        if self.href:self.buf.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.href:
            self.entries.append((self.href,' '.join(' '.join(self.buf).split())))
            self.href=None

def pubdate(s):
    m=re.search(r'(?<!\d)(20\d\d)[-/.](\d\d)[-/.](\d\d)(?!\d)',s)
    try:
        if m:return dt.date(*map(int,m.groups()))
        m=re.search(r'(?<!\d)(\d{1,2})\.(\d{1,2})\.(20\d\d)\b',s)
        if m:return dt.date(*map(int,reversed(m.groups())))
        m=re.search(r'\b([A-Za-z]{3,9})\.? (\d{1,2}),? (20\d\d)\b',s)
        if m:return dt.datetime.strptime(m[1][:3]+' '+m[2]+' '+m[3],'%b %d %Y').date()
    except ValueError:pass

def parse(base,raw,kind,today):
    p=Links()
    p.feed(raw.decode('utf-8','replace'))
    if len(p.entries)<2:raise ValueError('Keine Liste')
    found={}
    for path,title in p.entries:
        if not path or path.startswith(('#','?')) or any(x in path for x in ('\\','\n','\r')):continue
        url=urljoin(base,path).split('#')[0]
        u=urlsplit(url)
        host=urlsplit(base).netloc
        cdn={'corporate.brenntag.com':'brenntagprod-media.e-spirit.cloud','www.gea.com':'cdn.gea.com',
             'www.siemens.com':'assets.new.siemens.com','www.omterra.com':'assets.omterra.com',
             'www.siemens-energy.com':'assets.siemens-energy.com','www.volkswagen-group.com':'uploads.vw-mms.de',
             'www.siemens-healthineers.com':'corporate.webassets.siemens-healthineers.com'}
        if u.scheme!='https' or url==base or '/securedl/' in url or re.search(r'(?i)[?&](?:token|signature|key|auth|x-amz-signature)=',url) or len(url)>520:continue
        if u.netloc!=host:
            if not u.path.lower().endswith(('.pdf','.xlsx','.xls')):continue
            if u.netloc!=cdn.get(host) and not re.fullmatch(r's[0-9]+\.q4cdn\.com',u.netloc):continue
        if re.search(r'\.(jpg|png|gif|mp4|svg|zip|webp)$',u.path,re.I):continue
        s=unquote(u.path)
        text=title+' '+s
        if re.search(r'calendar|conference-call|invitation|termin|transcript|presentation|privacy|cookie|datenschutz|careers|jobs|/search/|consensus|analyst|press.kit|information.kit|recap|outlook|guidance|proxy.statement|_CMD_',s,re.I):continue
        if kind=='news' and re.search(r'/investor-relations/financial-calendar|/reports?/',s,re.I):continue
        report=re.search(r'quarter|quartal|ergebnis|result|earning|interim|geschäftsbericht|annual.report|zwischenbericht|financial.report|halbjahr|10-?[qk]|qtr|pressrelease|[1-4]q\d\d|q[1-4]',text,re.I)
        if kind=='reports' and not report:continue
        if kind=='news' and not re.search('press|news|release|media|presse|meldung|story|stories|aktuelles|mitteilung|releases|/ir/news',s,re.I):continue
        day=pubdate(title) or pubdate(s.replace('.','-').replace('_','-'))
        if day is None:
            m=re.search(r'(?<!\d)(20\d\d)([01]\d)([0-3]\d)(?!\d)',s)
            if m:day=pubdate('-'.join(m.groups()))
        if day and day>today:continue
        yr=re.search(r'(?<!\d)(20[12]\d)(?!\d)',text)
        if not day and not yr:
            short=re.search(r'(?:q[1-4]|[1-4](?:st|nd|rd|th)?qtr|[1-4]q)[-_]?(?:fy)?(2[4-9])\b',s,re.I)
            if not short:continue
            yr=re.match(r'(20\d\d)','20'+short[1])
        year=day.year if day else int(yr[1])
        if year>today.year or year<today.year-2:continue
        if not day and not (re.search(r'/20\d\d/[01]\d/[^/]+$',s) or s.endswith('.pdf') or len(s.rstrip('/').split('/')[-1])>14 or 'qtrly/' in s or 'mmdbdownload' in s or 'default.aspx' in s or re.search('20[0-9]{2}-Q[1-4]',s)):continue
        if kind=='news' and re.search(r'financial.report|annual.report|\.xlsx|\.xls$|press.information.kit',s,re.I):continue
        if not day and kind=='reports' and not re.search(r'\.pdf$|[1-4]q|q[1-4]|annual.report|quarter|halbjahr|quartal|qtr|zwischenbericht|results|earnings|\.xlsx',text,re.I):continue
        if len(found)<150:found[url]=(day,year,title)
    return found

def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':'BeyondFFM InvestmentRadar contact https://github.com/BeyondFFM/investment-opportunity-radar/issues'})
    with urllib.request.urlopen(req,timeout=10) as r:
        base=r.geturl()
        if urlsplit(base).scheme!='https' or 'html' not in r.headers.get_content_type():raise ValueError('Format')
        return base,r.read(3500000)

def render(url):
    # Only for accessible dynamic listings, in a fresh sandboxed browser profile.
    with tempfile.TemporaryDirectory() as profile:
        proc=subprocess.run(['google-chrome','--headless','--disable-gpu','--disable-extensions',
            '--disable-background-networking','--user-data-dir='+profile,'--virtual-time-budget=6500',
            '--dump-dom',url],timeout=24,cwd=profile,env={'HOME':profile,'PATH':os.environ['PATH']},
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True)
        return proc.stdout[:4500000]

def enrich(results,radar):
    groups={}
    for status,records in results:
        key=status['id']
        if key not in CHANNELS:continue
        row=CHANNELS[key]
        status['reference']=row['reference']
        for kind in ('reports','news'):
            url=row[kind]
            groups.setdefault(urlsplit(url).netloc,[]).append((key,kind,url))
    def group(tasks):
        out=[]
        pause=False
        for key,kind,url in tasks:
            info={'url':url,'state':'Direktlink'}
            hits=[]
            out.append((key,kind,info,hits))
            if pause:
                info['state']='Host pausiert'
                continue
            if len(out)>1:time.sleep(.8)
            try:
                base,raw=fetch(url)
                found=parse(base,raw,kind,radar.TODAY)
                if not found and shutil.which('google-chrome') and (b'<script' in raw) and not re.search(b'captcha|access denied|just a moment|forbidden',raw,re.I):
                    try:found=parse(base,render(base),kind,radar.TODAY)
                    except (OSError,subprocess.SubprocessError,ValueError):pass
                if not found:
                    continue
                def rank(link):
                    day,year,title=found[link]
                    q=re.search(r'q([1-4])|([1-4])q|(?:first|second|third|fourth).quarter',link.lower())
                    quarter=int(q[1] or q[2] or {'first':1,'second':2,'third':3,'fourth':4}[q[0][:-8]]) if q else 0
                    return (year if day or year<radar.TODAY.year or radar.TODAY.month>3 else year-1, day.month if day else quarter*3, day or dt.date.min)
                best=max(found,key=rank)
                day,year,_=found[best]
                info.update(state='Fund',document=best,date=day.isoformat() if day else str(year))
                if day and pubdate(found[best][2])==day:info['published']=day.isoformat();info['datedDocument']=best
                info['checked']=0
                for link,(day,_,title) in found.items():
                    if not day or not radar.recent(day):continue
                    if not pubdate(title) and (kind=='reports' or urlsplit(link).path.lower().endswith('.pdf')):continue
                    info['checked']+=1
                    name,sector=radar.FEEDS[key]
                    event=radar.classify(name,title,'')
                    if not event:continue
                    cat,summary,fact,analysis,risk,gap,negative=event
                    row=radar.signal(name,sector,day,link,cat,summary,fact,summary,analysis,risk,gap,'Unternehmensseite',negative)
                    row['region']=radar.COUNTRY[key]
                    hits.append(row)
            except Exception as e:
                code=getattr(e,'code',None)
                pause=code in (403,429)
                info['state']='HTTP '+str(code) if code else 'Nicht lesbar'
        return out
    by_id={s['id']:(s,records) for s,records in results}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for group_results in pool.map(group,groups.values()):
            for key,kind,info,hits in group_results:
                s,records=by_id[key]
                s[kind]=info
                s['checked']+=info.get('checked',0)
                records.extend(hits)
    return results
