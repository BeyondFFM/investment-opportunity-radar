"""Rules for dated issuer disclosures. Never retain the input text."""
import re
import datetime as dt

BLOCK = re.compile(r'\?|\b(?:no|not|never|kein\w*|nicht|ohne|denies|dementiert|may|could|might|would|consider\w*|plant|plans?|proposes?|expected|expects?|erwartet|rumou?rs?|gerücht\w*|analyst\w*|cancel\w*|terminated|abgesagt|zurückgezogen|preview|vorschau|invitation|einladung|conference|webcast|will|soll|possible|potential|droht|abgewendet|vermeidet|avoids?|withdraws?|ends|beendet|discussions|talks|prüft)\b',re.I)

RULES = [
 (r'(?:issues|announces) (?:a )?profit warning|(?:veröffentlicht|meldet) (?:eine )?gewinnwarnung|^gewinnwarnung|^profit warning|cuts (?:its )?(?:earnings |profit |revenue |full.year )?(?:guidance|outlook|forecast)|senkt (?:die )?(?:umsatzprognose|ausblick)',
  'Ergebniswarnung oder gesenkter Ausblick','meldet eine Warnung oder einen schwächeren Ausblick',
  'Sinkende Erwartungen können den Spielraum für Investitionen verringern.','Eine einmalige Belastung kann sich im Folgejahr auflösen.','Wie verändert sich der operative Cashflow?',True),
 (r'(?:raises|lifts|increases) (?:its )?(?:earnings |profit |revenue |full.year )?(?:outlook|forecast|guidance)|(?:hebt|erhöht) (?:den |die )?(?:ausblick|umsatzprognose)',
  'Prognoseanhebung','setzt den Ausblick höher an','Der höhere Planwert kann mehr Spielraum für Investitionen bedeuten.','Wechselkurse können den Ausblick vorübergehend verbessern.','Wie viel trägt das Absatzvolumen bei?',False),
 (r'(?:wins|secures|receives|is awarded) (?:a |an )?(?:new |major |large |multi.year |significant |framework )*(?:order|contract)|(?:erhält|gewinnt|sichert sich) (?:einen )?(?:neuen |weiteren )?(?:großauftrag|rahmenvertrag)',
  'Auftrag','meldet einen Auftragsgewinn','Der Auftrag kann die künftige Auslastung verbessern.','Abrufmengen können variieren.','Welche Mindestmenge ist zugesichert?',False),
 (r'(?:announce|launch|form|enter into|sign)s? (?:a |new |a new )?strategic (?:partnership|alliance)|(?:schließen|schließt|vereinbaren|vereinbart|starten|startet) (?:eine )?strategische (?:partnerschaft|allianz)',
  'Strategische Partnerschaft','meldet eine strategische Kooperation','Gemeinsamer Vertrieb kann die Kosten je Neukunde senken.','Die Abstimmung kann den Markteintritt verzögern.','Gibt es verbindliche Umsatzziele?',False),
 (r'(?:acquires|takes|purchases) (?:a |an )?(?:\d+(?:[.,]\d+)?% )?(?:minority |majority |strategic )?(?:equity )?stake in|(?:erwirbt|übernimmt) (?:eine |einen )?(?:minderheitsbeteiligung|mehrheitsbeteiligung|beteiligung|anteil) an|beteiligt sich an',
  'Beteiligung','meldet einen Beteiligungserwerb','Die Beteiligung bindet Kapital und eröffnet Zugang zu künftigen Ausschüttungen.','Begrenzte Stimmrechte können den Einfluss einschränken.','Welche Rechte und Verpflichtungen entstehen?',False),
 (r'(?:signs (?:a )?(?:definitive )?agreement|agrees) to acquire|unterzeichnet (?:einen )?vertrag zur übernahme',
  'Übernahmevereinbarung','meldet eine vereinbarte Übernahme','Mit dem Vollzug kann der Finanzierungsbedarf steigen.','Auflagen können den Abschluss verhindern.','Welche Genehmigungen fehlen noch?',False),
 (r'(?:launches|starts|authorizes|announces) (?:a |new |a new )?(?:share|stock) (?:repurchase|buyback) (?:program\w*|plan)|(?:startet|beschließt) (?:ein |neues |ein neues )?aktienrückkaufprogramm',
  'Rückkaufprogramm','meldet ein Rückkaufprogramm','Bei Umsetzung sinkt die verfügbare Liquidität.','Eine Ermächtigung verpflichtet nicht zum Kauf.','Welcher Anteil wird tatsächlich eingezogen?',False),
]

def detect(name,title,lead):
    if BLOCK.search(title):return
    for pattern,kind,action,analysis,risk,gap,down in RULES:
        if re.search(r'\b(?:'+pattern+r')\b',title,re.I):
            return kind,kind,name+' '+action+'.',analysis,risk,gap,down
    m=re.search(r'\b(raises|increases|hikes|cuts|reduces|suspends|erhöht|hebt|senkt|kürzt|streicht) (?:its |die |seine |ihre )?(?:quarterly |annual |cash )*dividend(?:e)?\b(?! yield)',title,re.I)
    if m:
        down=m[1].lower() in ('cuts','reduces','suspends','senkt','kürzt','streicht')
        label='Dividende gekürzt oder ausgesetzt' if down else 'Dividende erhöht'
        return ('Dividendenänderung',label,name+' meldet eine niedrigere oder ausgesetzte Dividende.' if down else name+' meldet eine höhere Dividende.',
                'Mehr Liquidität bleibt im Unternehmen.' if down else 'Die Ausschüttung beansprucht mehr Mittel je Aktie.',
                'Die Änderung kann eine Sonderzahlung betreffen.','Wie hoch ist die laufende Ausschüttung relativ zum freien Cashflow?',down)
    text=title+' '+lead
    if BLOCK.search(text) or re.search(r'organic|adjusted|bereinigt|constant currency|outlook|guidance|prognose|forecast|segment|margin|marge',text,re.I):return
    pattern=r'\b(revenue[s]?|net sales|net income|net profit|umsatz|konzerngewinn|nettogewinn) (?:is )?(grew|increased|rose|up|fell|declined|down|decreased|stieg|steigt|sank|sinkt|wuchs|wächst) (?:by |um )?(\d{1,3}(?:[.,]\d{1,2})?)\s*%\s*(?:year[ -]over[ -]year|yoy|gegenüber dem vorjahresquartal|im vorjahresvergleich|zum vorjahresquartal)\b'
    m=re.search(pattern,text,re.I)
    if m and len(re.findall(pattern,text,re.I))==1:
        metric='Umsatz' if m[1].lower() in ('revenue','revenues','net sales','umsatz') else 'Nettogewinn'
        down=m[2].lower() in ('fell','declined','down','decreased','sank','sinkt')
        return change(name,metric,float(m[3].replace(',','.'))*(-1 if down else 1))

def change(name,metric,pct):
    if abs(pct)<0.1:return
    summary=metric+' '+format(pct,'+.1f').replace('.',',')+' % zum Vorjahr'
    kind='Auffällige Vorjahresabweichung' if abs(pct)>=20 else 'Vorjahresvergleich'
    return (kind,summary,name+' meldet folgende Veränderung gegenüber der Vorjahresperiode. '+summary+'.',
            'Für die Ertragswirkung ist entscheidend, wie sich die Marge entwickelt.' if 'umsatz' in metric.lower() else 'Der Vergleich mit dem operativen Cashflow zeigt, ob die Ergebnisänderung zahlungswirksam ist.',
            'Ein ungewöhnlicher Vorjahreswert kann den Vergleich verzerren.','Wie hoch ist der Anteil von Einmaleffekten und Währungseinflüssen?',pct<0)

def filings(results,radar):
    for s,records in results:
        f=s.get('quarter',{})
        if not f.get('filing') or not f.get('provider','').startswith('SEC · '):continue
        day=dt.date.fromisoformat(f['filing'])
        if not radar.recent(day):continue
        changes=f.get('changes',[])
        if not changes:continue
        main=max(changes,key=lambda x:abs(x['pct']))
        event=change(s['company'],main['metric'],main['pct'])
        if not event:continue
        kind,summary,_,analysis,risk,gap,down=event
        fact='Quartal bis '+f['period']+' gegenüber dem Vorjahresquartal. '+' '.join(x['detail'] for x in changes)
        row=radar.signal(s['company'],s['industry'],day,f['url'],kind,summary,fact,fact,analysis,risk,gap,f['provider'],down)
        row['region']=s['country']
        records.insert(0,row)
