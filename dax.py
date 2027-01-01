"""Complementary DAX disclosures and financial tables. Never archive PDF or RSS text."""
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
    run=subprocess.run(['pdftotext','-layout','-f','1','-l','6','-','-'],input=raw,timeout=18,check=True,capture_output=True)
    return ' '.join(run.stdout.decode('utf-8').split())

def metric(name,t):
    # Different publishers reverse the current and prior-year columns.
    number=r'(\d{1,3}(?:\.\d{3})+)'
    if name=='Allianz':
        m=re.search(r'9M 2026 .{0,6}Das gesamte Geschäftsvolumen beträgt (\d+,\d+) Milliarden Euro',t)
        if m and 'ALLIANZ' in t:return 'Geschäftsvolumen',m[1]+' Mrd. €'
    if name=='RWE':
        m=re.search(r'Außenumsatz \(ohne Erdgas- / Stromsteuer\) Mio. € '+number,t)
        if m and 'RWE-Konzerns' in t and 'Jan – Sep Jan – Sep +/– Jan – Dez 2026 2025' in t:return 'Außenumsatz ohne Erdgas- und Stromsteuer',m[1]+' Mio. €'
    if name=='Bayer':
        m=re.search(r'9M 2025 9M 2026 nominal wpb. Umsatzerlöse '+number+' '+number+r' [-–0-9,.]+ [-–0-9,.]+ '+number+' '+number,t)
        if m and 'Bayer-Konzern' in t:return 'Umsatz',m[4]+' Mio. €'
    if name=='Merck':
        m=re.search(r'Jan.-Sept. 2026 Jan.-Sept. 2025 Veränderung Umsatzerlöse '+number+' '+number+r' [-–0-9,.]+ % '+number,t)
        if m and 'Merck-Konzern' in t:return 'Umsatz',m[3]+' Mio. €'
    if name=='Commerzbank':
        m=re.search(r'30\.9\.2026 1\.1\. [–-] ?30\.9\.2025 Operatives Ergebnis \(Mio\. €\) (\d \d{3}) ',t)
        if m and 'Commerzbank' in t:return 'Operatives Ergebnis',m[1].replace(' ','.')+' Mio. €'
    raise ValueError('Spalten nicht erkannt')


def read_fact(name,raw,today):
    label,value=metric(name,text_pdf(raw))
    return dict(period=END,url=PDF[name],label=label,value=value,checked=today.isoformat())

def refresh(previous,radar):
    # Rotate static disclosures. At most one request per run to the IR archive.
    facts={s['company']:dict(s['fact9m']) for s in previous.values() if s.get('fact9m') and
           s['fact9m']['url']==PDF.get(s['company']) and s['fact9m']['period']==END}
    candidates=[name for name in PDF if PDF[name].startswith(IR)]
    turn=min(candidates,key=lambda n:facts.get(n,{}).get('attempt',''))
    for name in (turn,'RWE'):
        old=facts.get(name,{})
        if old.get('attempt') and (radar.TODAY-dt.date.fromisoformat(old['attempt'])).days<7:continue
        try:
            facts[name]=read_fact(name,radar.get(PDF[name]),radar.TODAY)
        except Exception as exc:
            print('Bericht',name,type(exc).__name__)
            if old:old['cached']=True
        if name in facts:facts[name]['attempt']=radar.TODAY.isoformat()
    return facts

def apply(results,previous,radar,facts):
    paused=False
    for s,_ in results:
        name=s['company']
        if name not in PDF:continue
        if name in facts:
            f=s['fact9m']=facts[name]
            b=s['reports']
            if (radar.TODAY-dt.date.fromisoformat(END)).days<=185 and b.get('date','')<END:
                b.update(state='Fund',prior=b['state'],via='Berichtsstichtag',date=END,document=f['url'])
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
