"""Public issuer disclosures only. No article text or titles are stored."""
import datetime as dt
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ZONE = ZoneInfo('Europe/Berlin')
NOW = dt.datetime.now(ZONE)
TODAY = NOW.date()
FEEDS = {
    'ir.rdw.com': ('Redwire','Raumfahrt'),
    'ir.mara.com': ('MARA','Energie und Rechenzentren'),
    'ir.amprius.com': ('Amprius','Batterietechnik'),
    'investors.delltechnologies.com': ('Dell Technologies','Computertechnik'),
    'ir.amd.com': ('AMD', 'Halbleiter'),
    'www.intc.com': ('Intel', 'Halbleiter'),
    'investor.marvell.com': ('Marvell', 'Halbleiter'),
    'investors.nike.com': ('Nike', 'Sportartikel'),
    'nvidianews.nvidia.com': ('NVIDIA', 'Halbleiter')
}
def get(url):
    req = urllib.request.Request(url, headers={'User-Agent':'BeyondFFM InvestmentRadar contact https://github.com/BeyondFFM/investment-opportunity-radar/issues'})
    with urllib.request.urlopen(req,timeout=10) as response:
        return response.read(5000000)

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

def rss(host,issuer,raw):
    items=ET.fromstring(raw).findall('.//item')
    if not items: raise ValueError('Leerer Feed')
    for item in items:
        day=parsedate_to_datetime(item.findtext('pubDate')).astimezone(ZONE).date()
        if not recent(day): continue
        link=item.findtext('link','').strip()
        if urlsplit(link).netloc!=host or not link.startswith('https://'): continue
        title=' '.join(item.findtext('title','').split())
        if not title.lower().startswith(issuer[0].lower()): continue
        if re.search(r'^Redwire Selected to Provide Onboard Computer for ESA',title,re.I):
            yield signal(*issuer,day,link,'Lieferantenauswahl','Bordrechner für ESA-Mission',
               'Redwire wurde für die Lieferung eines Bordrechners für eine ESA-Mission ausgewählt.',
               'Redwire nennt die Auswahl als Zulieferer für eine Wartungsmission im Orbit.',
               'Der Einsatz kann als Referenz für weitere Raumfahrtprojekte dienen.',
               'Die Auswahl allein belegt weder einen Folgeauftrag noch die erwartete Marge.',
               'Wie groß sind Auftragswert und Lieferumfang?','Unternehmensmeldung')
        elif re.search(r'\b(?:awarded|wins|secures) (?:a )?\$[\d,.]+ (million|billion) contract\b',title,re.I):
            amount=re.search(r'\$([\d,.]+) (million|billion)',title,re.I)
            value=amount[1].replace(',','').replace('.',',')+(' Mio.' if amount[2].lower()=='million' else ' Mrd.')+' USD'
            yield signal(*issuer,day,link,'Auftrag','Auftrag über '+value,
               issuer[0]+' meldet einen Auftrag über '+value+'.','Genannter Vertragswert: '+value,
               'Ein Auftrag erhöht die Sichtbarkeit künftiger Erlöse. Die Umsatzverteilung hängt vom Lieferplan ab.',
               'Der Vertragswert gibt keinen Aufschluss über die realisierte Marge.',
               'Welche Teile sind verbindlich und wann beginnt die Lieferung?','Unternehmensmeldung')
        elif re.search(r'\b(?:reports|announces|delivers)\b.*\b(?:quarter|annual|full year)\b.*\bresults\b',title,re.I) and not re.search(r'conference|date|webcast|will|preliminary|to (?:announce|report)|schedule',title,re.I):
            yield signal(*issuer,day,link,'Quartalszahlen','Neue Geschäftszahlen',
                issuer[0]+' hat Geschäftszahlen veröffentlicht.','Veröffentlichung der Geschäftskennzahlen laut Investor-Relations-Mitteilung.',
                'Zur Bewertung sollten Ergebnis und operativer Mittelzufluss gemeinsam mit dem Vorjahreszeitraum verglichen werden.',
                'Eine Ergebnismeldung allein ist kein positives oder negatives Wachstumssignal.',
                'Wie stark verändern Einmaleffekte das ausgewiesene Ergebnis?','Unternehmensmeldung')
        elif re.search(r'\b(?:completes|closes) (?:the |its )?acquisition of ',title,re.I):
            yield signal(*issuer,day,link,'Übernahme','Übernahme abgeschlossen',
               issuer[0]+' meldet den Vollzug einer Übernahme.','Die Meldung bestätigt den Abschluss der Transaktion.',
               'Nach dem Vollzug werden Integrationskosten und Ergebnisbeiträge entscheidend.',
               'Der Abschluss belegt noch keine realisierten Synergien.','Wie hoch sind Kaufpreis und erwartete Integrationskosten?','Unternehmensmeldung')
        elif re.search(r'\bdeclares\b.{0,30}\bquarterly (?:cash )?dividend\b',title,re.I):
            match=re.search(r'\$(\d{1,3}(?:\.\d{1,4})?)\b(?![ ,]*[mb]illion)',title,re.I)
            if not match: continue
            amount=match[1].replace('.',',')
            yield signal(*issuer,day,link,'Ausschüttung',amount+' USD Quartalsdividende',
                issuer[0]+' kündigt eine Quartalsdividende von '+amount+' USD an.',
                'Betrag der Quartalsdividende in US-Dollar: '+amount,
                'Die Ausschüttung bindet Liquidität. Für die Tragfähigkeit ist der freie Cashflow maßgeblich.',
                'Die aktuelle Ausschüttung garantiert keine weiteren Zahlungen.','Wie hoch ist die Ausschüttungsquote?','Unternehmensmeldung')

def collect():
    results=[]
    ok=0
    for host,issuer in FEEDS.items():
        path='/releases.xml' if host.startswith('nvidia') else '/news-events/press-releases/rss'
        try:
            results.extend(list(rss(host,issuer,get('https://'+host+path))))
            ok+=1
        except Exception as exc:
            print('::warning::',host,str(exc)[:80])
    print('Unternehmensfeeds:',ok,'von',len(FEEDS))
    if not ok: raise RuntimeError('Keine Quelle erreichbar')
    return results,ok


def main():
    page=Path('index.html')
    html=page.read_text()
    start=html.index('const rows=')+len('const rows=')
    rows,size=json.JSONDecoder().raw_decode(html[start:])
    urls={q['url'] for r in rows for q in r['sources']}
    keys={(r['company'],r['date'],r['signal_type']) for r in rows}
    new=[]
    candidates,ok=collect()
    for r in candidates:
        key=(r['company'],r['date'],r['signal_type'])
        url=r['sources'][0]['url']
        if url in urls or key in keys: continue
        urls.add(url)
        keys.add(key)
        new.append(r)
    print('Neue Signale:',len(new))
    stamp=f'Quellencheck {NOW:%d.%m.%Y %H:%M} · {ok}/{len(FEEDS)} Feeds'
    html=re.sub(r'<span class="edition">[^<]*</span>',lambda _: '<span class="edition">'+stamp+'</span>',html)
    html=html.replace('Unternehmensmeldungen aus Dezember 2026','Automatisch erfasste Meldungen sind gekennzeichnet')
    if not new:
        page.write_text(html)
        return
    start=html.index('const rows=')+len('const rows=')
    encoded=json.dumps(new+rows,ensure_ascii=False).replace('<',r'\u003c')
    html=html[:start]+encoded+html[start+size:]
    html=html.replace('Unternehmensmeldungen aus Dezember 2026','Unternehmensmeldungen · Automatische Ergänzungen gekennzeichnet')
    archive=Path('Berichte')/NOW.strftime('%Y-%m-%d-%H%M%S')
    archive.parent.mkdir(exist_ok=True)
    archive.with_suffix('.json').write_text(json.dumps({'signals':new},ensure_ascii=False,indent=2))
    archive.with_suffix('.md').write_text('# Automatische Meldungen '+TODAY.isoformat()+'\n'+''.join(
        f"\n## {r['company']} · {r['date']}\n\n{r['fact']} {r['conclusion']} {r['counterarguments'][0]}\n\n[Quelle]({r['sources'][0]['url']})\n" for r in new))
    page.write_text(html)

if __name__=='__main__': main()
