"""Full financial disclosures linked by issuer feeds, with explicit period checks."""
import re,datetime as dt
import archive,quarterly,tables

# Match only a published result, never an invitation or reporting calendar.
RULES={
'NCC':(r'quarter',r'(?:first|second|third|fourth) quarter 20\d\d, continuing operations .{0,180}?Net sales totaled SEK ([\d,]+) M','Nettoumsatz fortgeführter Aktivitäten','Mio. SEK'),
'Saab':(r'Q[1-4] results',r'Key highlights Q[1-4] 20\d\d .{0,590}?Sales amounted to SEK ([\d,]+) million','Umsatz','Mio. SEK'),
'Holmen':(r'Interim Report',r'Quarter Jan-\w+ Full year SEKm .{0,65}?Net sales (\d{1,2} \d{3}) ','Nettoumsatz','Mio. SEK'),
'Valmet':(r'Interim Review',r'Net sales .{0,60}?to EUR ([\d,]+) million','Nettoumsatz','Mio. EUR'),
'Swedbank':(r'interim report',r'Financial information Q[1-4] Q[1-4] .{0,55}?SEKm .{0,60}?Total income (\d{2} \d{3}) ','Gesamterträge','Mio. SEK'),
'EQT':(r'Q[1-4] Announcement',r'Total AUM was €([\d.]+)bn','Verwaltetes Vermögen','Mrd. EUR'),
'Loomis':(r'interim report',r'Revenue for the quarter was SEK ([\d,]+) million','Umsatz','Mio. SEK'),
'Getinge':(r'interim report',r'adjusted EBITA margin .{0,48}?to ([\d.]+)%','Bereinigte EBITA-Marge','%'),
'AstraZeneca':(r'quarter results',r'Revenue and EPS summary .{0,34}?Q[1-4] 20\d\d % Change \$m .{0,340}?Total Revenue [\d,]+ [–\d-]+ [–\d-]+ ([\d,]+) ','Gesamtumsatz','Mio. USD'),
'Sectra':(r'interim report',r'Second quarter: August[–-]October 20\d\d .{0,670}?Net sales .{0,30}?to SEK ([\d,]+) million','Nettoumsatz','Mio. SEK'),
'DNB':(r'results',r'DNB delivered profits after tax of NOK ([\d.]+) billion in the','Gewinn nach Steuern','Mrd. NOK'),
'Citycon':(r'results for Q',r'Citycon Group .{0,90}?Net rental income MEUR ([\d.]+) ','Nettomieteinnahmen','Mio. EUR'),
'Tomra':(r'[1-4]Q\d\d',r'Financial highlights .{0,190}?Revenues were ([\d.]+) MEUR','Umsatz','Mio. EUR'),
'Axfood':(r'growth|earnings|sales|market',r'quarter summary Net sales .{0,55}?to SEK ([\d,]+) m ','Nettoumsatz','Mio. SEK'),
'Balco':(r'focus|margins|market|sales|growth|efficiency',r'quarter: .{0,35}?Net sales amounted to SEK ([\d.]+) million','Nettoumsatz','Mio. SEK'),
'BioGaia':(r'interim management statement',r'quarter 20\d\d Net sales amounted to SEK ([\d.]+) million','Nettoumsatz','Mio. SEK'),
'Valiant':(r'Quartal',r'Konzerngewinn nach dem \w+ Quartal 20\d\d um (\d+,\d+) Prozent','Konzerngewinn · Veränderung','%')}

def parse(n,text,day):
    text=re.sub('[\u200b-\u200d\ufeff]','',text)
    _,pattern,label,unit=RULES[n]
    m=re.search(pattern,text,re.I)
    if not m:raise ValueError('Kennzahl')
    q=(day.month-1)//3 or 4
    y=day.year-(q==4)
    if n=='Sectra':
        end=f'{y}-10-31'
        span='3M'
    else:
        end=archive.period_end(n,y,q)
        span='Q'+str(q)+' '+str(y)
        words=['first','second','third','fourth']
        month=['mar','jun','sep','dec'][q-1]
        tag=rf'Q{q}\b|\b{q}Q{y%100}|\b{words[q-1]}[ -]quarter|quarter {q}\b|{month}[a-z]*[ ,]+{y}|{["ersten","zweiten","dritten","vierten"][q-1]} Quartal'
        if not re.search(tag,text[:5000],re.I):raise ValueError('Quartal')
        if n=='Valiant':span=str(q*3)+'M'
        if n=='EQT':span='Stichtag'
    if str(y) not in text[:5000] or not 1<=(day-dt.date.fromisoformat(end)).days<=85:raise ValueError('Datum')
    value=tables.number(m[1].replace(' ',''),n=='Valiant')
    return end,span,label,format(value,',f').translate(str.maketrans(',.','.,'))+' '+unit

def candidate(status,title,day,url,today):
    n=status['company']
    if n not in RULES or (today-day).days>200 or re.search('invit|calendar|schedule|webcast|will publish|presentation|preview',title,re.I):return
    if re.search(RULES[n][0],title,re.I) and day.isoformat()>status.get('_report',('',))[0]:
        status['_report']=(day.isoformat(),url)

def apply(results,previous,radar):
    import time
    for s,_ in results:
        item=s.pop('_report',None)
        if s['company']=='Valiant':
            import europe
            old=previous.get(s['id'],{}).get('quarter',{})
            site=europe.SITES['Valiant']
            today=radar.TODAY.isoformat()
            if old.get('directoryDay')==today and old.get('directory')==site and not old.get('sourceError') and item and item[1]==old.get('url'):continue
            f=s.setdefault('quarter',{})
            f.update(directory=site,directoryDay=today,sourceError=True)
            if not item or not s.get('ok') or not radar.valid_link(s['id'],item[1]):continue
        if not item:continue
        day,url=item
        old=previous.get(s['id'],{}).get('quarter',{})
        if s['company']!='Valiant' and (old.get('url')==url or old.get('releaseDay')==radar.TODAY.isoformat()):continue
        f=s.setdefault('quarter',{})
        f['releaseDay']=radar.TODAY.isoformat()
        try:
            time.sleep(1.3)
            text=quarterly.html_text(radar.get(url))
            end,span,label,value=parse(s['company'],text,dt.date.fromisoformat(day))
            if s['company']=='Valiant':
                if end<old.get('period',''):raise ValueError('Älterer Bericht')
                f.pop('sourceError',None)
            if end>=f.get('period',''):
                f.update(period=end,span=span,label=label,value=value,provider='Unternehmensmeldung',published=day,url=url,checked=radar.TODAY.isoformat())
                if end>=f.get('latest',''):
                    f.pop('latest',None)
                    f.pop('link',None)
        except Exception as exc:print('Vollbericht',s['company'],type(exc).__name__)
