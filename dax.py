"""Complementary DAX disclosures and financial tables. Never archive PDF or RSS text."""
import quarterly
import archive, io, zipfile, tables, json, os
from pathlib import Path
import datetime as dt
import re, subprocess, time
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from xml.etree import ElementTree as ET

EQS='https://www.investegate.co.uk/company/'
SITES={'Bayer':EQS+'0P6S','RWE':EQS+'0HA0','Allianz':'https://www.experten.de/feed/'}
def news(name,raw):
    if name=='Allianz':
        if b'<!DOCTYPE' in raw.upper():return
        for item in ET.fromstring(raw).findall('channel/item'):
            url=item.findtext('link','')
            if not re.fullmatch(r'https://www\.experten\.de/id/\d+/[A-Za-z0-9_-]*Allianz[A-Za-z0-9_-]*/',url):continue
            if not re.search('Lizenz|Vorstand|startet|erhält|übernimmt|gründet|Partner|Vertrag|Fusion',item.findtext('title',''),re.I):continue
            date=re.sub(r' ([+-]\d\d)$',r' \g<1>00',item.findtext('pubDate',''))
            yield parsedate_to_datetime(date).astimezone(ZoneInfo('Europe/Berlin')).date(),url,'expertenReport · Hinweis'
        return
    slug={'Bayer':'bayer-ag--0p6s','RWE':'rwe-ag--0ha0'}[name]
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',raw.decode(errors='replace'),re.S):
        date=re.search(r'<td>\s*(\d{1,2} [A-Z][a-z]+ 20\d\d)\s*</td>',row)
        link=re.search(r'href="(https://www\.investegate\.co\.uk/announcement/eqs/'+slug+r'/eqs-(pvr|dd|cms|adhoc)-[a-z0-9-]+/\d+)"',row)
        if not date or not link:continue
        label={'pvr':'Stimmrechte','dd':'Eigengeschäft','cms':'Kapitalmarkt','adhoc':'Ad hoc'}[link[2]]
        yield dt.datetime.strptime(date[1],'%d %b %Y').date(),link[1],'EQS · '+label

def layout_pdf(raw):
    if raw.startswith(b'PK'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            files=[f for f in z.infolist() if f.filename.lower().endswith('.pdf')]
            if len(files)!=1 or files[0].file_size>35000000:raise ValueError('PDF im Archiv unklar')
            raw=z.read(files[0])
    if not raw.startswith(b'%PDF-'):raise ValueError('Kein PDF')
    run=subprocess.run(['pdftotext','-layout','-f','1','-l','16','-','-'],input=raw,timeout=18,check=True,capture_output=True)
    return run.stdout.decode('utf-8')

def text_pdf(raw):
    return ' '.join(layout_pdf(raw).split())

def metric(name,t,period):
    year=int(period[:4])
    prior=year-1
    q=archive.ENDS.index(period[5:])+1
    number=r'([−–-]?\d{1,3}(?:\.\d{3})*)'
    day=['31.3','30.6','30.9','31.12'][q-1]
    if name=='Allianz' and 'ALLIANZ' in t:
        prefix=[r'(?:1Q|Q1|3M)',r'(?:6M|1H|H1)',r'9M',r'(?:12M|Gesamtjahr|FY)'][q-1]
        m=re.search(prefix+f' {year} '+r'.{0,8}Das gesamte Geschäftsvolumen beträgt (\d+,\d+) Milliarden Euro',t,re.I)
        if m:return 'Geschäftsvolumen',m[1]+' Mrd. €'
    if name=='RWE' and 'RWE-Konzerns' in t:
        span=['M(?:är|rz|ärz)','Jun[i]?','Sep[t]?','Dez'][q-1]
        head=rf'Jan [–-] {span} Jan [–-] {span} .{{0,35}}?{year} {prior}'
        if q==4:head=rf'{year} {prior} [+/–-]+'
        m=re.search(head+r'.{0,320}?Außenumsatz \(ohne Erdgas- / Stromsteuer\) Mio. € '+number+r' ',t)
        if m:return 'Außenumsatz ohne Erdgas- und Stromsteuer',m[1]+' Mio. €'
    if name=='Bayer' and 'Bayer-Konzern' in t:
        tag=['Q1 ',r'(?:6M|H1) ','9M ',''][q-1]
        head=rf'{tag}{prior} {tag}{year} nominal wpb. Umsatzerlöse '
        pair=number+' '+number
        m=re.search(head+(pair+r' [-–0-9,.]+ [-–0-9,.]+ ' if q in (2,3) else '')+pair+r'(?= |$)',t)
        if m:return 'Umsatz',m.groups()[-1]+' Mio. €'
    if name=='Merck' and 'Merck-Konzern' in t:
        if q==4:
            m=re.search(rf'Merck-Konzern Veränderung in Mio. € {year} {prior} in Mio. € in % Umsatzerlöse '+number+' '+number+' ',t)
            if m:return 'Umsatz',m[1]+' Mio. €'
        tag=['Q1 ',r'Jan\.-Jun[i.]? ',r'Jan\.-Sept\. ',''][q-1]
        head=rf'{tag}{year} {tag}{prior} Veränderung Umsatzerlöse '
        m=re.search(head+(number+' '+number+r' [-–0-9,.]+ % ' if q in (2,3) else '')+number+r'(?= |$)',t)
        if m:return 'Umsatz',m.groups()[-1]+' Mio. €'
    if name=='Commerzbank' and 'Commerzbank' in t:
        d=re.escape(day)
        m=re.search(rf'{d}\.{year} 1\.1\. [–-] ?{d}\.{prior} Operatives Ergebnis \(Mio\. €\) ([−–-]?\d{{1,3}}(?: \d{{3}})?) ',t)
        if m:return 'Operatives Ergebnis',m[1].replace(' ','.')+' Mio. €'
    raise ValueError('Spalten nicht erkannt')

HOSTS=json.loads(Path(__file__).with_name('report_hosts.json').read_text())

DIRECT={'Brenntag','Fresenius Medical Care','Mercedes-Benz Group'}

def issuer_check(f,today,success):
    f.update(attemptDay=today,archiveType='Emittentenarchiv')
    if success:
        f['searched']=today
        f.pop('offline',None)
    else:
        f['offline']=True

def direct(status,f,radar):
    name=status['company']
    url=status.get('reports',{}).get('document','')
    u=urlsplit(url)
    if name not in HOSTS or u.scheme!='https' or u.netloc!=HOSTS[name] or '.pdf' not in u.path.lower():return
    primary=name in DIRECT
    today=radar.TODAY.isoformat()
    if primary:
        if status['reports'].get('state')!='Fund':return
        if url==f.get('url') and f.get('checked')==today and f.get('archiveType') and not f.get('offline'):
            return True
    elif url in (f.get('url'),f.get('tried')):return
    try:
        layout=layout_pdf(radar.get(url,35000000))
        end,label,value,span=tables.extract(name,layout,radar.TODAY)
        if end>f.get('period','') or (primary and end==f.get('period')):
            f.update(period=end,url=url,label=label,value=value,span=span,checked=radar.TODAY.isoformat())
            import comparison
            comparison.document(name,f,layout,radar.TODAY)
            if end>=f.get('latest',''):
                f.pop('latest',None)
                f.pop('link',None)
        f.pop('tried',None)
        return end==f.get('period')
    except ValueError:
        f['tried']=url
    except Exception as exc:
        print('Emittenten-PDF',name,type(exc).__name__)

def refresh(previous,radar):
    import europe
    today=radar.TODAY.isoformat()
    facts={s['company']:dict(s.get('quarter') or s.get('fact9m') or {})
           for s in previous.values() if s.get('company') in archive.ISIN or s.get('company') in europe.IR}
    for name in quarterly.SOURCES:
        if name not in facts:continue
        f=facts[name]
        quarterly.supplement(name,f,radar,layout_pdf)
        if name in quarterly.PRIMARY:
            issuer_check(f,today,f.get('checked')==today and not f.get('sourceError') and f.get('sourceDay')==today)
    # Oldest first. Three scheduled batches cover the entire DAX daily.
    due=sorted(set(archive.ISIN)-DIRECT-quarterly.PRIMARY,key=lambda n:(facts.get(n,{}).get('attemptDay',''),not facts.get(n,{}).get('offline'),n))
    last=0
    def pause():
        nonlocal last
        if last:time.sleep(max(0,61+last-time.monotonic()))
        last=time.monotonic()
    batch=14 if os.getenv('GITHUB_EVENT_NAME')=='schedule' else 2
    if os.getenv('GITHUB_EVENT_NAME')=='workflow_dispatch':
        due=[n for n in due if facts.get(n,{}).get('searched')!=today or any(facts.get(n,{}).get(k) for k in ('offline','sourceError','latest'))]
        due.sort(key=lambda n:(bool(facts.get(n,{}).get('period')),not (facts.get(n,{}).get('offline') or facts.get(n,{}).get('latest') or facts.get(n,{}).get('sourceError')),n))
    for name in due[:batch]:
        f=facts.setdefault(name,{})
        if f.get('attemptDay')==today and os.getenv('GITHUB_EVENT_NAME')!='workflow_dispatch':continue
        f['attemptDay']=today
        try:
            pause()
            end,url=archive.discover(name,radar.TODAY,pause)
            print('Archiv',name,end,flush=True)
            f['searched']=today
            f.pop('offline',None)
            migrating=name=='Hochtief' and bool(f.get('directory'))
            if end<f.get('period','') or (end==f.get('period') and not migrating) or end<f.get('latest',''):continue
            f.update(latest=end,link=url)
            if url.startswith(archive.BASE+'/'):pause()
            raw=radar.get(url,35000000)
            layout=layout_pdf(raw)
            t=' '.join(layout.split())
            try:
                if not re.search(r'Mio\.\s*(?:€|EUR|Euro)|Milliarden Euro',t):raise ValueError('Einheit')
                label,value=metric(name,t,end)
                f.pop('span',None)
            except ValueError:
                try:
                    _,label,value,f['span']=quarterly.extract(name,layout,radar.TODAY,end)
                except ValueError:
                    _,label,value,f['span']=tables.extract(name,layout,radar.TODAY,end)
            f.update(period=end,url=url,label=label,value=value,checked=today)
            import comparison
            comparison.document(name,f,layout,radar.TODAY)
            if migrating:
                for key in ('sourceError','sourceDay','directory'):f.pop(key,None)
                f['archiveType']='IR-Center'
            for key in ('cached','latest','link'):f.pop(key,None)
        except Exception as exc:
            if f.get('searched')!=today:f['offline']=True
            print('Quartalsprüfung',name,type(exc).__name__,str(exc)[:100])
    if os.getenv('GITHUB_EVENT_NAME')=='schedule' and len(facts)>40:
        import europe
        for n in sorted(europe.IR,key=lambda k:facts.get(k,{}).get('attemptDay','')):
            f=facts.setdefault(n,{})
            if f.get('attemptDay')==today:continue
            f['attemptDay']=today
            try:
                pause()
                end,url=archive.discover(n,radar.TODAY,identity=europe.IR[n])
                f.update(searched=today)
                f.pop('offline',None)
                if end<=f.get('period',''):break
                f.update(latest=end,link=url)
                pause()
                layout=layout_pdf(radar.get(url,35000000))
                actual,span,label,value=europe.parse(n,layout,radar.TODAY)
                if actual!=end:raise ValueError('Stichtag')
                f.update(period=end,url=url,span=span,label=label,value=value,checked=today,provider='IR-Center')
                import comparison
                comparison.document(n,f,layout,radar.TODAY)
                f.pop('latest',None)
                f.pop('link',None)
            except Exception:
                if f.get('searched')!=today:f['offline']=True
            break
    return facts

def apply(results,previous,radar,facts):
    paused=False
    for s,_ in results:
        name=s['company']
        if name not in archive.ISIN:
            if name in facts:s['quarter']=facts[name]
            continue
        if name in facts:
            f=s['quarter']=facts[name]
            success=direct(s,f,radar)
            if name in DIRECT:issuer_check(f,radar.TODAY.isoformat(),success)
            end=f.get('latest') or f.get('period')
            b=s.get('reports')
            if b and end and (radar.TODAY-dt.date.fromisoformat(end)).days<=185 and b.get('date','')<end:
                b.update(state='Fund',prior=b['state'],via='Berichtsstichtag',date=end,document=f.get('link') or f['url'])
        if name not in SITES:continue
        prev=previous.get(s['id'],{}).get('news',{})
        latest=[]
        if prev.get('channel')==SITES[name] and prev.get('document'):
            latest.append((dt.date.fromisoformat(prev['date']),prev['document'],prev['via']))
        if not (paused and SITES[name].startswith(EQS)):
            try:
                if SITES[name].startswith(EQS):time.sleep(1)
                latest.extend(news(name,radar.get(SITES[name])))
            except Exception as exc:
                if SITES[name].startswith(EQS) and getattr(exc,'code',None) in (403,429):paused=True
                print('Nachrichten',name,type(exc).__name__)
                s['newsOffline']=True
        latest=[x for x in latest if 0<=(radar.TODAY-x[0]).days<=185]
        if latest:
            day,url,label=max(latest)
            b=s['news']
            if b.get('date','')<day.isoformat():
                b.update(state='Fund',prior=b['state'],via=label,document=url,date=day.isoformat(),channel=SITES[name])
