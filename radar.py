"""Public issuer disclosures only. No article text or titles are stored."""
import datetime as dt
import json
import re
import time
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
    'ir.amd.com': ('AMD', 'Halbleiter'),
    'www.intc.com': ('Intel', 'Halbleiter'),
    'investor.marvell.com': ('Marvell', 'Halbleiter'),
    'investors.nike.com': ('Nike', 'Sportartikel'),
    'nvidianews.nvidia.com': ('NVIDIA', 'Halbleiter')
}
# US-Geschäftsberichte und Pflichtmeldungen
ISSUERS = {
    320193: ('Apple','Technologie'), 789019: ('Microsoft','Software'),
    1045810: ('NVIDIA','Halbleiter'), 2488: ('AMD','Halbleiter'),
    50863: ('Intel','Halbleiter'), 1730168: ('Broadcom','Halbleiter'),
    1018724: ('Amazon','Handel'), 909832: ('Costco Wholesale','Einzelhandel'),
    320187: ('Nike','Sportartikel'), 1318605: ('Tesla','Automobil'),
    1652044: ('Alphabet','Technologie'), 1326801: ('Meta Platforms','Technologie'),
    200406: ('Johnson & Johnson','Gesundheit'), 59478: ('Eli Lilly','Pharma'),
    78003: ('Pfizer','Pharma'), 19617: ('JPMorgan Chase','Banken'),
    12927: ('Boeing','Luftfahrt'), 104169: ('Walmart','Einzelhandel'),
    34088: ('Exxon Mobil','Energie'), 93410: ('Chevron','Energie')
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

EVENTS = {
 '2.06': ('Wertminderung','eine wesentliche Wertminderung','Eine außerplanmäßige Abschreibung kann das Ergebnis mindern.','Der Buchverlust muss keinen gleich hohen Mittelabfluss auslösen.','Welche Vermögenswerte und Beträge sind betroffen?',True),
 '4.02': ('Rechnungslegung','die eingeschränkte Verlässlichkeit früherer Finanzangaben oder Prüfberichte','Historische Kennzahlen sollten vor einem Vergleich erneut geprüft werden.','Eine Korrektur muss das operative Geschäft nicht beeinträchtigen.','Welche Perioden und Ergebnisgrößen ändern sich?',True),
 '1.05': ('IT-Vorfall','einen wesentlichen Cybersicherheitsvorfall','Betriebsunterbrechungen können Zusatzkosten auslösen.','Versicherungsschutz kann die Nettobelastung begrenzen.','Wie hoch ist der bestätigte Schaden?',True),
 '2.01': ('Transaktionsabschluss','den Abschluss eines Erwerbs oder einer Veräußerung von Vermögenswerten','Der Konsolidierungskreis kann sich ändern. Vorjahreszahlen sind auf Vergleichbarkeit zu prüfen.','Ein Abschluss allein belegt keinen Wertzuwachs.','Wie verändern sich Kaufpreis, Finanzierung und Ergebnisbeitrag?',False),
 '2.03': ('Finanzierung','eine neue Finanzverpflichtung oder außerbilanzielle Verpflichtung','Neue Verpflichtungen können den künftigen Finanzierungsspielraum einschränken.','Eine Refinanzierung kann bestehende Schulden ersetzen.','Wie verändern sich Nettoverbindlichkeiten und Laufzeiten?',False),
 '2.05': ('Restrukturierung','Kosten im Zusammenhang mit der Aufgabe oder Veräußerung von Aktivitäten','Einmalige Kosten und mögliche laufende Einsparungen sind zeitlich zu trennen.','Ob sich die Maßnahmen amortisieren, ist offen.','Wann übersteigen Einsparungen die Aufwendungen?',False),
 '1.01': ('Vertragsmeldung','eine wesentliche verbindliche Vereinbarung','Die Vereinbarung kann künftige Zahlungsströme verändern. Ohne Konditionen bleibt die Richtung offen.','Auch Kreditverträge und Änderungen bestehender Vereinbarungen fallen in diese Kategorie.','Welche Mindestzahlungen und Laufzeiten gelten?',False)
}
def sec(cik, issuer, data):
    if int(data['cik'])!=cik: raise ValueError('CIK')
    r=data['filings']['recent']
    for i,form in enumerate(r['form']):
        day=dt.date.fromisoformat(r['filingDate'][i])
        if form!='8-K' or not recent(day): continue
        acc=r['accessionNumber'][i]
        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}',acc): continue
        url=f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace("-","")}/{acc}-index.htm'
        items={v.strip() for v in r['items'][i].split(',')}
        for code,(kind,event,analysis,risk,gap,neg) in EVENTS.items():
            if code not in items: continue
            yield signal(*issuer,day,url,kind,f'{kind} · SEC {code}',
                f'{issuer[0]} meldet {event} im Formular 8-K.',
                f'8-K vom {day:%d.%m.%Y}, Meldepunkt {code}, Kennung {acc}.',
                analysis,risk,gap,'SEC EDGAR · 8-K',neg)
            break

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
        if re.search(r'\b(?:completes|closes) (?:the |its )?acquisition of ',title,re.I):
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
    sec_ok=0
    for cik,issuer in ISSUERS.items():
        time.sleep(0.6)
        try:
            data=json.loads(get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json'))
            results.extend(list(sec(cik,issuer,data)))
            sec_ok+=1
        except Exception as exc:
            print('::warning::',cik,str(exc)[:80])
            if getattr(exc,'code',0) in (403,429): break
    print('Feeds:',ok,'SEC:',sec_ok)
    if not ok and not sec_ok: raise RuntimeError('Keine Quelle erreichbar')
    return results

def main():
    page=Path('index.html')
    html=page.read_text()
    start=html.index('const rows=')+len('const rows=')
    rows,size=json.JSONDecoder().raw_decode(html[start:])
    urls={q['url'] for r in rows for q in r['sources']}
    keys={(r['company'],r['date'],r['signal_type']) for r in rows}
    new=[]
    for r in collect():
        key=(r['company'],r['date'],r['signal_type'])
        url=r['sources'][0]['url']
        if url in urls or key in keys: continue
        urls.add(url)
        keys.add(key)
        new.append(r)
    print('Neue Signale:',len(new))
    if not new: return
    encoded=json.dumps(new+rows,ensure_ascii=False).replace('<',r'\u003c')
    html=html[:start]+encoded+html[start+size:]
    html=re.sub(r'<span class="edition">[^<]*</span>',f'<span class="edition">Stand {TODAY:%d.%m.%Y}</span>',html)
    html=html.replace('Unternehmensmeldungen aus Dezember 2026','Unternehmensmeldungen · Automatische Ergänzungen gekennzeichnet')
    archive=Path('Berichte')/NOW.strftime('%Y-%m-%d-%H%M%S')
    archive.parent.mkdir(exist_ok=True)
    archive.with_suffix('.json').write_text(json.dumps({'signals':new},ensure_ascii=False,indent=2))
    archive.with_suffix('.md').write_text('# Automatische Meldungen '+TODAY.isoformat()+'\n'+''.join(
        f"\n## {r['company']} · {r['date']}\n\n{r['fact']} {r['conclusion']} {r['counterarguments'][0]}\n\n[Quelle]({r['sources'][0]['url']})\n" for r in new))
    page.write_text(html)

if __name__=='__main__': main()
