"""Issuer and register monitor. Persist facts and operating metrics, never feed text."""
import events
import csv
import datetime as dt
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ZONE=ZoneInfo('Europe/Berlin')
NOW=dt.datetime.now(ZONE)
TODAY=NOW.date()
with Path(__file__).with_name('sources.csv').open() as f:
    SOURCES=list(csv.DictReader(f,delimiter=';'))
FEEDS={s['id']:(s['company'],s['industry']) for s in SOURCES}
COUNTRY={s['id']:s['country'] for s in SOURCES}

def endpoint(key):
    if key.startswith('https://'):return key
    if key.startswith('lei-'):return 'https://api.gleif.org/api/v1/lei-records/'+key[4:]
    if key.startswith('ci-'):
        return 'https://news.cision.com/'+key[3:]+'/ListItems?format=rss'
    if key.startswith(('de-','ch-')):
        domain='de' if key.startswith('de-') else 'ch/de'
        return 'https://www.presseportal.'+domain+'/rss/pm_'+key[3:]+'.rss2'
    return 'https://'+key+('/releases.xml' if key.startswith('nvidia') else '/news-events/press-releases/rss')

def valid_link(key,link):
    if any(ord(x)<33 or x in '<>\\' for x in link):return False
    url=urlsplit(link)
    if key.startswith('https://'):
        if url.scheme!='https' or url.path in ('','/'):return False
        return url.netloc==urlsplit(key).netloc or (key=='https://news.microsoft.com/source/feed/' and url.netloc in {'commandline.microsoft.com','azure.microsoft.com','news.xbox.com','www.microsoft.com'})
    if key=='nvidianews.nvidia.com' and url.netloc=='blogs.nvidia.com':
        return url.scheme=='https' and url.path.startswith('/blog/')
    if url.scheme!='https' or url.netloc!=urlsplit(endpoint(key)).netloc:return False
    if key.startswith('ci-'):return url.path.startswith('/'+key[3:]+'/r/')
    if key.startswith(('de-','ch-')):
        return url.path.startswith(('/de' if key.startswith('ch-') else '')+'/pm/'+key[3:]+'/')
    return url.path.startswith(('/news-events/press-releases/','/releases/'))

def get(url,limit=5000000):
    req = urllib.request.Request(url, headers={'User-Agent':'BeyondFFM InvestmentRadar contact https://github.com/BeyondFFM/investment-opportunity-radar/issues'})
    with urllib.request.urlopen(req,timeout=10) as response:
        return response.read(limit)

def recent(date):
    return 0 <= (TODAY-date).days < 7

def signal(company,industry,date,url,kind,summary,fact,note,analysis,risk,gap,source,negative=False):
    return dict(company=company,industry=industry,date=date.isoformat(),region='USA',
        signal_type=kind,summary=summary,fact=fact,conclusion=analysis,
        direction='negative' if negative else 'neutral',evidence_strength='mittel',
        reasons={'evidence_strength':'Ein Unternehmensbeleg ohne unabhängige Bestätigung.'},
        sources=[dict(id='Q1',publisher=company,kind=source,title=kind,url=url,
                      date=date.isoformat(),accessed_at=TODAY.isoformat(),
                      fact_note=note,rights_status='Keine Freigabe fremder Texte')],
        references={k:['Q1'] for k in ('fact','summary','conclusion','counterarguments','evidence_strength')},
        counterarguments=[risk],data_gaps=[gap],notes='Automatische Auswertung strukturierter Meldungen. Keine redaktionelle Einzelprüfung.')

def classify(name,title,lead):
    t=title
    if re.search(r'^(invitation|einladung)|webcast|conference call|terminankündigung|kalender|schedules|to announce|will announce|date for|publication on|angeblich|rumou?r',t,re.I):return
    if re.search(r'\bdivestment of .+ will not be completed|verkauf .+ (?:abgebrochen|gescheitert)',t,re.I):
        return ('Verkaufsabbruch','Geplanter Verkauf entfällt',
            name+' meldet, dass ein geplanter Verkauf nicht zustande kommt.',
            'Der bislang vorgesehene Mittelzufluss aus dem Verkauf entfällt. Das kann die Tilgung von Schulden verzögern.',
            'Die betroffenen Vermögenswerte können weiterhin Erträge liefern.',
            'Gibt es einen Ersatzkäufer und welche Finanzierung wird bis dahin benötigt?',True)
    if events.BLOCK.search(t):return
    expanded=events.detect(name,t,lead)
    if expanded and expanded[0]!='Auftrag':return expanded
    if re.search('Ausbau .{0,30}KI-Kapazitäten',t,re.I) and re.search(r'baut .{0,45}KI-Rechenkapazitäten .{0,55}aus',lead,re.I):
        return ('Kapazitätsausbau','Mehr Rechenkapazität für KI',name+' erweitert die Rechenkapazitäten für KI-Anwendungen.',
            'Der Ausbau kann mehr Kundenlast abdecken. Für den Ertrag zählt die Auslastung nach Inbetriebnahme.',
            'Zusätzliche Hardware bindet vorab Kapital.','Wie viel der Kapazität ist bereits gebucht?',False)
    if re.search(r'(?:erhält|gewinnt|sichert sich) (?:einen )?(?:Groß)?auftrag',t,re.I) and name.split()[0].casefold() in t.casefold():
        return ('Auftrag','Neuer Auftrag',name+' meldet einen Auftrag.',
            'Der Auftrag kann die Auslastung erhöhen. Die Umsatzwirkung hängt vom Zeitplan ab.',
            'Kostensteigerungen können die Marge belasten.','Welcher Anteil ist verbindlich und wann beginnt die Lieferung?',False)
    if re.search('will not|not complet|terminated|cancelled|abgesagt|nicht abgeschlossen|verzichtet',t,re.I):return
    m=re.search(r'reports one.off costs of MSEK (\d+)\b(?![.,]\d)',t,re.I)
    if m:
        v=m[1]+' Mio. SEK'
        return ('Sonderbelastung','Einmalkosten von '+v,name+' meldet einen Einmalaufwand von '+v+'.',
            'Der Aufwand belastet das ausgewiesene Ergebnis. Für den Vergleich mit Vorperioden sollte er getrennt betrachtet werden.',
            'Ein Teil der Belastung kann zahlungsunwirksam sein.','Wie hoch ist der tatsächliche Mittelabfluss?',True)
    m=re.search(r'\b(?:for|worth|value to [\w.-]+) (USD|EUR|SEK|NOK) (\d+(?:\.\d+)?)\s?(M|million|billion|bn)\b',t,re.I)
    if m and re.search(r'\b(?:builds?|replace|awarded|contract|order|wins)\b',t,re.I) and re.search(r'contract|agreement|order|to build',lead,re.I):
        v=m[2].replace('.',',')+(' Mio. ' if m[3].lower() in ('m','million') else ' Mrd. ')+m[1].upper()
        subject=next((x for pat,x in [('data cent','Rechenzentrum'),('bridge','Brücke'),('STEM facility','Forschungsgebäude'),('hospital','Krankenhaus'),('school','Schule')] if pat.lower() in t.lower()),'Projekt')
        return ('Auftrag',subject+' · '+v,name+' beziffert den Auftragswert auf '+v+' ('+subject+').',
            'Das Projekt stützt die Auslastung. Für den Jahresumsatz ist der Anteil der im Geschäftsjahr erbrachten Leistungen entscheidend.',
            'Steigende Bau- und Materialkosten können die Marge belasten.','Wie sind Preisänderungen und Teilabnahmen geregelt?',False)
    if re.search(r'\b(?:share buybacks? in|buyback of (?:class . )?shares|aktienrückkauf.+wochen)',t,re.I) and re.search('repurchased|bought back|acquired|zurückgekauft',lead,re.I):
        m=re.search(r'(?:repurchased|bought back|acquired) (?:a total of )?([0-9]{1,3}(?:,[0-9]{3})*) (?:of its |own |class [ab] )*shares',lead,re.I)
        amount=(m[1].replace(',','.')+' Aktien') if m else 'eigene Aktien'
        return ('Aktienrückkauf','Rückkauf · '+amount,name+' meldet den Rückkauf von '+amount+'.',
          'Der Rückkauf bindet Liquidität. Erst die Entwicklung der ausstehenden Aktien zeigt den Nettoeffekt.',
          'Die Aktien könnten später für Vergütungsprogramme verwendet werden.','Wie viele Aktien werden eingezogen?',False)
    if re.search(r'\b(?:senkt|reduziert) (?:die |seine |ihre )?(?:Jahres|Ergebnis|Gewinn)?prognose|\blowers (?:full.year |annual )?guidance',t,re.I):
        return ('Prognoseänderung','Prognose gesenkt',name+' meldet eine Absenkung der eigenen Prognose.',
            'Der bisherige Planwert ist für die Bewertung zu überprüfen.','Der Rückgang kann auf einen Einmaleffekt zurückgehen.','Welche Kennzahl und welcher Zeitraum sind betroffen?',True)
    if re.search(r'\b(?:hebt|erhöht) (?:die |seine |ihre )?(?:Jahres|Ergebnis|Gewinn)?prognose|\braises (?:full.year |annual )?guidance',t,re.I):
        return ('Prognoseänderung','Prognose angehoben',name+' meldet eine Anhebung der eigenen Prognose.',
            'Höhere Erwartungen müssen sich noch im Mittelzufluss bestätigen.','Der Effekt kann vorübergehend sein.','Wie viel der Änderung beruht auf organischem Wachstum?',False)
    if re.search(r'(?:verkauf .+ abgeschlossen|sale of .+ completed)$',t,re.I):
        return ('Veräußerung','Verkauf vollzogen',name+' meldet den Vollzug einer Veräußerung.',
            'Einmalerlös und wegfallende laufende Erträge sind getrennt zu betrachten.',
            'Der Erlös kann für Schuldenabbau zur Verfügung stehen.','Wie hoch ist der Nettozufluss nach Kosten?',False)
    if re.search(r'\b(?:completes|closes) (?:the |its )?acquisition of |übernahme .+ abgeschlossen',t,re.I):
        return ('Übernahme','Übernahme abgeschlossen',name+' meldet den Vollzug einer Übernahme.',
            'Für den Ergebnisbeitrag sind Integrationskosten und Finanzierung entscheidend.',
            'Der Abschluss belegt noch keine realisierten Synergien.','Wie hoch sind Kaufpreis und Integrationskosten?',False)
    m=re.search(r'\b(?:awarded|wins|secures) (?:a )?\$([\d.]+) (million|billion) contract\b',t,re.I)
    if m:
        v=m[1].replace('.',',')+(' Mio.' if m[2].lower()=='million' else ' Mrd.')+' USD'
        return ('Auftrag','Auftrag über '+v,name+' meldet einen Auftrag über '+v+'.',
            'Die Umsatzverteilung hängt vom Lieferplan ab.','Der Vertragswert gibt keine Auskunft über die Marge.',
            'Welche Teile sind verbindlich und wann beginnt die Lieferung?',False)
    if expanded:return expanded
    if re.search(r'\b(?:reports|announces|delivers)\b.*\b(?:quarter|annual|full year)\b.*\bresults\b',t,re.I) and not re.search('preliminary|will|conference',t,re.I):
        return ('Quartalszahlen','Neue Geschäftszahlen',name+' hat Geschäftszahlen veröffentlicht.',
            'Ergebnis und operativer Mittelzufluss sollten mit dem Vorjahreszeitraum verglichen werden.',
            'Die Veröffentlichung allein belegt kein Wachstum.','Welche Einmaleffekte beeinflussen das Ergebnis?',False)
    m=re.search(r'declares (?:a )?\$(\d{1,3}(?:\.\d{1,4})?) quarterly (?:cash )?dividend',t,re.I)
    if m:
        v=m[1].replace('.',',')+' USD'
        return ('Ausschüttung',v+' Quartalsdividende',name+' kündigt eine Quartalsdividende von '+v+' an.',
            'Die Ausschüttung bindet Liquidität. Für die Tragfähigkeit ist der freie Cashflow maßgeblich.',
            'Die aktuelle Ausschüttung garantiert keine weiteren Zahlungen.','Wie hoch ist die Ausschüttungsquote?',False)

def rss(host,issuer,raw,status=None):
    if status is None:status={}
    if isinstance(raw,str):raw=raw.encode()
    if b'<!DOCTYPE' in raw.upper():raise ValueError('XML')
    feed=ET.fromstring(raw)
    items=feed.findall('.//item')
    if host=='https://www.apple.com/newsroom/rss-feed.rss':
        from email.utils import format_datetime
        for entry in feed.findall('{*}entry'):
            item=ET.Element('item')
            ET.SubElement(item,'title').text=entry.findtext('{*}title')
            ET.SubElement(item,'link').text=entry.findtext('{*}id')
            ET.SubElement(item,'pubDate').text=format_datetime(dt.datetime.fromisoformat(entry.findtext('{*}updated').replace('Z','+00:00')))
            items.append(item)
    if not items:raise ValueError('Leer')
    publisher='Google' if host=='https://blog.google/rss/' else issuer[0]
    if host.startswith(('de-','ch-')):
        publisher=feed.findtext('channel/title','').split(' - ',1)[-1].strip()
        if not publisher:raise ValueError('Absender')
    latest=None
    status.update(publisher=publisher,read=0,checked=0)
    for item in items:
        link=item.findtext('link','').strip()
        if not valid_link(host,link):continue
        try:day=parsedate_to_datetime(item.findtext('pubDate')).astimezone(ZONE).date()
        except (ValueError,TypeError,AttributeError):continue
        t=' '.join(item.findtext('title','').split())
        if not t or day>TODAY:continue
        latest=max(day,latest or day)
        status['read']+=1
        if recent(day):status.setdefault('_dates',{})[link]=day.isoformat()
        if host.startswith(('ci-','de-','ch-')) and status.get('index')!='DAX 40' and status.get('company'):
            import interims,releases
            releases.candidate(status,t,day,link,TODAY)
            interims.observe(status,t,item.findtext('description',''),day,link,TODAY)
        if not recent(day):continue
        status['checked']+=1
        lead=' '.join(item.findtext('description','').split())[:1200]
        event=classify(publisher,t,lead)
        if not event:continue
        kind,summary,fact,analysis,risk,gap,negative=event
        record=signal(*issuer,day,link,kind,summary,fact,summary,analysis,risk,gap,'Unternehmensmeldung via RSS',negative)
        record['region']=COUNTRY[host]
        record['sources'][0]['publisher']=publisher
        record['notes']='Automatische Auswertung der Unternehmensmeldung. Keine redaktionelle Einzelprüfung.'
        yield record
    if latest is None:raise ValueError('Keine gültige Meldung')
    status['latest']=latest.isoformat()
    status['stale']=(TODAY-latest).days>90


def register(key,raw,status):
    record=json.loads(raw)['data']
    if record['id']!=key[4:]:raise ValueError('LEI')
    attrs=record['attributes']
    entity=attrs['entity']
    stamp=dt.datetime.fromisoformat(attrs['registration']['lastUpdateDate'].replace('Z','+00:00')).astimezone(ZONE).date()
    if stamp>TODAY:raise ValueError('Datum')
    status.update(publisher='GLEIF · Register',latest=stamp.isoformat(),stale=(TODAY-stamp).days>90,read=1)
    events={'CHANGE_LEGAL_FORM':'Rechtsformwechsel','MERGERS_AND_ACQUISITIONS':'Fusion oder Übernahme','DEMERGER':'Aufspaltung','LIQUIDATION':'Liquidation','BANKRUPTCY':'Insolvenz','DISSOLUTION':'Auflösung','CHANGE_LEGAL_NAME':'Namensänderung'}
    for group in entity.get('eventGroups') or []:
        for ev in group['events']:
            if not ev.get('effectiveDate') or ev['status']!='COMPLETED':continue
            day=dt.datetime.fromisoformat(ev['effectiveDate'].replace('Z','+00:00')).astimezone(ZONE).date()
            if not recent(day):continue
            status['checked']+=1
            if ev['type'] not in events:continue
            name,sector=FEEDS[key]
            kind=events[ev['type']]
            fact=f'GLEIF verzeichnet für {name} das abgeschlossene Ereignis „{kind}“.'
            url='https://search.gleif.org/#/record/'+key[4:]
            row=signal(name,sector,day,url,kind,kind+' im Register',fact,fact,
                'Für die Zuordnung bestehender Verpflichtungen ist die rechtliche Kontinuität zu prüfen.',
                'Eine Registeränderung allein belegt keine operative Veränderung.',
                'Welche Verträge und Tochtergesellschaften sind konkret betroffen?','GLEIF · Register',kind in ('Insolvenz','Liquidation','Auflösung'))
            row['region']=COUNTRY[key]
            row['sources'][0]['publisher']='GLEIF'
            row['reasons']['evidence_strength']='Ein Registerbeleg ohne unabhängige Bestätigung.'
            yield row


def scan(source,previous,batch=None):
    key=source['id']
    url=endpoint(key)
    old=previous.get(key,{})
    result=dict(**source,url=url,ok=False,last=old.get('last'),latest=old.get('latest'),read=0,checked=0,new=0,duplicates=0)
    try:
        if isinstance(batch,Exception):raise batch
        raw=get(url) if batch is None else json.dumps({'data':batch[key[4:]]})
        if key.startswith('lei-'):records=list(register(key,raw,result))
        else:records=list(rss(key,FEEDS[key],raw,result))
        result.update(ok=True,last=NOW.isoformat(timespec='minutes'))
        return result,records
    except Exception as exc:
        result.update(error='HTTP '+str(exc.code) if hasattr(exc,'code') else type(exc).__name__,read=0,checked=0)
        print('::warning::',key,result['error'])
        return result,[]

def collect(previous):
    groups={}
    for s in SOURCES:
        groups.setdefault(urlsplit(endpoint(s['id'])).netloc,[]).append(s)
    def group_scan(group):
        out=[]
        if group[0]['id'].startswith('lei-'):
            for start in range(0,len(group),10):
                if start:time.sleep(.8)
                chunk=group[start:start+10]
                if not start or getattr(batch,'code',None) not in (403,429):
                    try:
                        ids=','.join(s['id'][4:] for s in chunk)
                        data=json.loads(get('https://api.gleif.org/api/v1/lei-records?filter%5Blei%5D='+ids))
                        batch={r['id']:r for r in data['data']}
                    except Exception as exc:batch=exc
                out.extend(scan(s,previous,batch) for s in chunk)
            return out
        for i,s in enumerate(group):
            if i:time.sleep(.65)
            if i and out[-1][0].get('error') in ('HTTP 429','HTTP 403','Host pausiert'):
                old=previous.get(s['id'],{})
                out.append((dict(**s,url=endpoint(s['id']),ok=False,error='Host pausiert',last=old.get('last'),latest=old.get('latest'),read=0,checked=0,new=0,duplicates=0),[]))
                continue
            out.append(scan(s,previous))
        return out
    with ThreadPoolExecutor(max_workers=6) as pool:
        return [v for group in pool.map(group_scan,groups.values()) for v in group]

def encode(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')

def update(html,results):
    start=html.index('const rows=')+len('const rows=')
    rows,size=json.JSONDecoder().raw_decode(html[start:])
    def identity(r,q):
        if q.get('publisher')=='GLEIF':return (q['url'],r['date'],r['signal_type'])
        return q['url'].split('#')[0]
    urls={identity(r,q) for r in rows for q in r['sources']}
    keys={(r['company'],r['date'],r['signal_type'],r['summary']) for r in rows}
    new=[]
    checks=[]
    for status,records in results:
        checks.append(status)
        for r in records:
            key=(r['company'],r['date'],r['signal_type'],r['summary'])
            url=identity(r,r['sources'][0])
            if url in urls or key in keys:
                status['duplicates']+=1
                continue
            urls.add(url)
            keys.add(key)
            status['new']+=1
            new.append(r)
    ok=sum(s['ok'] for s in checks)
    print('Quellen:',ok,'von',len(checks),'Neu:',len(new),'Geprüft:',sum(s['checked'] for s in checks))
    stamp=f'Quellencheck {NOW:%d.%m.%Y %H:%M} · {ok}/{len(checks)}'
    html=html[:start]+encode(new+rows)+html[start+size:]
    html=re.sub(r'<span class="edition">[^<]*</span>',lambda _: '<span class="edition">'+stamp+'</span>',html)
    report=dict(at=NOW.isoformat(timespec='minutes'),sources=checks)
    a=html.index('const monitor=')+len('const monitor=')
    _,size=json.JSONDecoder().raw_decode(html[a:])
    return html[:a]+encode(report)+html[a+size:],new

def main():
    page=Path('index.html')
    html=page.read_text()
    report,_=json.JSONDecoder().raw_decode(html.split('const monitor=',1)[1])
    previous={s['id']:s for s in report.get('sources',[])}
    import issuer, sys
    import extra,edgar,feeds,dax,financials,europe,releases
    radar=sys.modules[__name__]
    mapping=json.loads(Path('ciks.json').read_text())
    with ThreadPoolExecutor(4) as pool:
        international=pool.submit(financials.sync,previous,radar)
        directories=pool.submit(europe.refresh,{s['company']:s.get('quarter',{}) for s in previous.values()},radar)
        facts=pool.submit(dax.refresh,previous,radar)
        future=pool.submit(edgar.get_records,previous,TODAY,mapping)
        results=issuer.enrich(collect(previous),radar)
        extra.run(results,radar)
        feeds.run(results,radar,previous)
        dax.apply(results,previous,radar,facts.result())
        edgar.apply(results,radar,previous,mapping,future)
        releases.apply(results,previous,radar)
        financials.apply(results,previous,international.result(),directories.result(),radar)
    import comparison
    comparison.backfill(results,previous,radar)
    comparison.apply(results,previous,radar)
    events.filings(results,radar)
    html,new=update(html,results)
    if new:
        archive=Path('Berichte')/NOW.strftime('%Y-%m-%d-%H%M%S')
        archive.parent.mkdir(exist_ok=True)
        archive.with_suffix('.json').write_text(json.dumps({'signals':new},ensure_ascii=False,indent=2))
        archive.with_suffix('.md').write_text('# Automatische Meldungen '+TODAY.isoformat()+'\n'+''.join(
            f"\n## {r['company']} · {r['date']}\n\n{r['fact']} {r['conclusion']} {r['counterarguments'][0]}\n\n{r['data_gaps'][0]}\n\n"+' '.join(f"[Quelle {i}]({q['url']})" for i,q in enumerate(r['sources'],1))+'\n' for r in new))
    page.write_text(html)

if __name__=='__main__':main()
