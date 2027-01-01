"""Issuer-specific RSS discovery only. No article text or third-party opinions persisted."""
import datetime as dt
import re,time
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

SOURCES={
    'Allianz':('allianz-se','DE0008404005'),
    'Commerzbank':('commerzbank-ag','DE000CBK1001'),
    'RWE':('rwe-ag','DE0007037129'),
    'Bayer':('bayer-ag','DE000BAY0017'),
    'Merck':('merck-kgaa','DE0006599905'),
    'Qiagen':('qiagen-nv','NL0015002SN0'),
}
SITE='https://www.finanznachrichten.de/'

def topic(name,t):
    if not re.search(r'\b'+('Merck KGaA' if name=='Merck' else name)+r'\b',t,re.I):return
    if re.search(r'\?|analyst|kursziel|ziel für|to announce|will (?:announce|report)|preview|erwartet|vorschau|schätzung|kaufempfehlung|conference call|invitation|termin|gerücht|rumou?r|stuft|belässt|ausblick',t,re.I):return
    if re.search(r'\b(?:q[1-4]|[1-4]q|quarter|quartal|quartalszahlen|quartalsergebnis|jahresergebnis|geschäftszahlen|neunmonatsergebnis|halbjahresergebnis|full.year|fiscal.year|geschäftsjahr|jahreszahlen)\b',t,re.I):
        if re.search('ergebnis|reports?|results?|gewinn|umsatz|zahlen|erlös|profit|earnings|revenue|quartalsmitteilung',t,re.I):return 'reports'
        return
    if re.search(r'übernahme|acquisition|erhält|gründet|lizenz|bestätigen|shareholders|aktio[n]äre|vertrag|agreement|fusion|merger|kauft|verkauft|vorstand|aufsichtsrat|charter|startet|in betrieb|approval|zulassung|rejoins|investment|dividende|rückkauf|buyback|partnerschaft|partnership|eröffnet|investiert',t,re.I):return 'news'

def scan(name,raw,today):
    if b'<!DOCTYPE' in raw.upper():raise ValueError('XML')
    root=ET.fromstring(raw)
    slug,isin=SOURCES[name]
    if root.findtext('channel/link','').rstrip('/')!=SITE+'nachrichten-aktien/'+slug+'.htm':raise ValueError('Kanal')
    count=0
    hits={}
    for item in root.findall('channel/item'):
        if item.findtext('{*}isin')!=isin:continue
        link=item.findtext('link','')
        u=urlsplit(link)
        if u.scheme!='https' or u.netloc!='www.finanznachrichten.de' or not u.path.startswith('/nachrichten-'):continue
        date=dt.datetime.fromisoformat(item.findtext('pubDate','').replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Berlin')).date()
        if not 0<=(today-date).days<=185:continue
        count+=1
        kind=topic(name,item.findtext('title',''))
        if not kind:continue
        direct=not u.path.startswith('/nachrichten-aktien/')
        if kind=='reports' and not direct:continue
        hits[kind]=max(hits.get(kind,('',False,'')),(date.isoformat(),direct,link),key=lambda x:(x[1],x[0]))
    return count,hits

def run(results,radar,previous):
    pause=False
    for s,_ in results:
        name=s['company']
        if name not in SOURCES:continue
        slug,isin=SOURCES[name]
        url=SITE+'rss-'+slug+'-aktien-'+isin.lower()
        info=s['feed']={'url':url,'state':'Host pausiert'}
        if pause:continue
        time.sleep(1)
        try:
            count,hits=scan(name,radar.get(url),radar.TODAY)
            info.update(state='Geprüft',count=count)
            for k in ('reports','news'):
                old=previous.get(s['id'],{}).get(k,{})
                if old.get('via')=='FinanzNachrichten.de' and (radar.TODAY-dt.date.fromisoformat(old['date'])).days<=185:
                    hits[k]=max(hits.get(k,('',False,'')),(old['date'],True,old['document']))
                if k not in hits:continue
                date,direct,link=hits[k]
                if not direct:
                    info['hint']=date
                    info['list']=link
                    continue
                if s[k].get('date','')<date:
                    s[k].update(document=link,date=date,state='Fund',prior=s[k]['state'],via='FinanzNachrichten.de')
        except Exception as exc:
            code=getattr(exc,'code',None)
            info['state']='HTTP '+str(code) if code else 'Nicht lesbar'
            pause=code in (403,429)
