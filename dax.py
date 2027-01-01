"""Complementary DAX disclosures and financial tables. Never archive PDF or RSS text."""
import archive
import datetime as dt
import re, subprocess, time
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from xml.etree import ElementTree as ET

IR='https://ircenter.handelsblatt.com/media/document/'
EQS='https://www.investegate.co.uk/company/'
SITES={'Bayer':EQS+'0P6S','RWE':EQS+'0HA0','Allianz':'https://www.experten.de/feed/'}
PDF={
 'Allianz':IR+'d9acfa60-b5c7-4e3a-8fbb-d74a761885fe/assets/DE0008404005-Q3-2026-EQ-D-00.pdf?disposition=inline',
 'Bayer':IR+'e775bcbb-1c5f-443d-96a1-9aaad90c7076/assets/DE000BAY0017-Q3-2026-EQ-D-00.pdf?disposition=inline',
 'Merck':IR+'288e3c53-fa56-4c95-bfbc-fb0becd8a835/assets/DE0006599905-Q3-2026-EQ-D-00.pdf?disposition=inline',
 'Commerzbank':IR+'88eaf012-1177-4050-9d31-e4c17635f44f/assets/Commerzbank_Zwischenmitteilung_9M_2026_.pdf?disposition=inline',
 'RWE':'https://www.rwe.com/rwe-zwischenmitteilung-Q1-Q3-2026'
}
END='2026-09-30'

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

def text_pdf(raw):
    if not raw.startswith(b'%PDF-'):raise ValueError('Kein PDF')
    run=subprocess.run(['pdftotext','-layout','-f','1','-l','16','-','-'],input=raw,timeout=18,check=True,capture_output=True)
    return ' '.join(run.stdout.decode('utf-8').split())

def metric(name,t,period=END):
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
        tag=['Q1 ',r'Jan\.-Jun[i.]? ',r'Jan\.-Sept\. ',''][q-1]
        head=rf'{tag}{year} {tag}{prior} Veränderung Umsatzerlöse '
        m=re.search(head+(number+' '+number+r' [-–0-9,.]+ % ' if q in (2,3) else '')+number+r'(?= |$)',t)
        if m:return 'Umsatz',m.groups()[-1]+' Mio. €'
    if name=='Commerzbank' and 'Commerzbank' in t:
        d=re.escape(day)
        m=re.search(rf'{d}\.{year} 1\.1\. [–-] ?{d}\.{prior} Operatives Ergebnis \(Mio\. €\) ([−–-]?\d{{1,3}}(?: \d{{3}})?) ',t)
        if m:return 'Operatives Ergebnis',m[1].replace(' ','.')+' Mio. €'
    raise ValueError('Spalten nicht erkannt')

def refresh(previous,radar):
    today=radar.TODAY.isoformat()
    facts={s['company']:dict(s.get('quarter') or s.get('fact9m') or {})
           for s in previous.values() if s.get('company') in archive.ISIN}
    # Two searches per run, oldest first. Allow at least 60 seconds between archive visits.
    due=sorted(archive.ISIN,key=lambda n:facts.get(n,{}).get('attemptDay',''))
    last=0
    def pause():
        nonlocal last
        if last:time.sleep(max(0,61+last-time.monotonic()))
        last=time.monotonic()
    for name in due[:2]:
        f=facts.setdefault(name,{})
        if f.get('attemptDay')==today:continue
        f['attemptDay']=today
        try:
            pause()
            end,url=archive.discover(name,radar.TODAY)
            print('Archiv',name,end,flush=True)
            f['searched']=today
            f.pop('offline',None)
            if end<=f.get('period','') or end<f.get('latest',''):continue
            f.update(latest=end,link=url)
            pause()
            raw=radar.get(url,35000000)
            t=text_pdf(raw)
            if not re.search(r'Mio\.\s*(?:€|EUR|Euro)|Milliarden Euro',t):raise ValueError('Einheit')
            label,value=metric(name,t,end)
            f.update(period=end,url=url,label=label,value=value,checked=today)
            for key in ('cached','latest','link'):f.pop(key,None)
        except Exception as exc:
            if f.get('searched')!=today:f['offline']=True
            print('Quartalsprüfung',name,type(exc).__name__,str(exc)[:100])
    return facts

def apply(results,previous,radar,facts):
    paused=False
    for s,_ in results:
        name=s['company']
        if name not in PDF:continue
        if name in facts:
            f=s['quarter']=facts[name]
            end=f.get('latest') or f.get('period')
            b=s['reports']
            if end and (radar.TODAY-dt.date.fromisoformat(end)).days<=185 and b.get('date','')<end:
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
