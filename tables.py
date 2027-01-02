"""Conservative bilingual parser for paired quarterly income statement columns."""
import re
from decimal import Decimal
import archive

UNIT=r'€ ?m\b|€ million|EUR m(?:illion)?|m EUR|millions of (?:euros|€)|Mio\.? (?:€|EUR|Euro)|in Millionen Euro|€ Mio\.?|million €|USD million|USD m|\$ million'
ROWS={'group revenues':'Konzernumsatz','revenue':'Umsatz','sales':'Umsatz','net sales':'Nettoumsatz',
      'revenues':'Umsatz','umsatzerlöse':'Umsatzerlöse','umsatz':'Umsatz','konzernumsatz':'Konzernumsatz',
      'net revenues':'Nettoerträge','nettoerlöse':'Nettoerlöse','insurance revenue':'Versicherungsumsatz',
      'versicherungsumsatz':'Versicherungsumsatz','operating profit':'Operatives Ergebnis',
      'operatives ergebnis':'Operatives Ergebnis','ebit':'EBIT','net income':'Nettoergebnis',
      'revenue in the rental segment':'Umsatz Vermietung','sales revenue':'Umsatzerlöse'}
PAIR=re.compile(r'(?<![\w–-])(Q[1-4]|[369]M|12M|[1-4](?:st|nd|rd|th) quarter|[1-4]\. Quartal|FY)[ /]+(20\d\d|\d\d)\s+\1[ /]+(20\d\d|\d\d)\b',re.I)

def number(x,german):
    sep,point=('.',',') if german else (',','.')
    if not re.fullmatch(r'[-−–]?(?:\d{1,3}(?:'+re.escape(sep)+r'\d{3})+|\d+)(?:'+re.escape(point)+r'\d{1,2})?',x):raise ValueError('Zahlenformat')
    return Decimal(x.replace(sep,'').replace(point,'.').replace('−','-').replace('–','-'))

def extract(name,layout,today,expected=None,paired=False):
    if paired and name not in archive.ALIASES:
        if name.casefold() not in ' '.join(layout.split()).casefold():raise ValueError('Firma')
    elif not archive.matches(name,' '.join(layout.split())):raise ValueError('Firma')
    text=' '.join(layout.split())
    if not paired and name=='Fresenius':
        hit=re.search(r'€ in millions Q([1-4]) / (20\d\d) Growth currency (?:Q1 [–-] [234] / \2 Growth currency\d? )?Revenue[\d,]* ([\d,]+) [-\d]+%',text)
        if hit:
            end=archive.period_end(name,int(hit[2]),int(hit[1]))
            if end<=today.isoformat() and (not expected or end==expected):
                return end,'Umsatz',format(number(hit[3],False),',f').replace(',','.')+' Mio. €','Q'+hit[1]+' '+hit[2]
    if not paired and name=='Siemens Energy':
        hit=re.search(r'Siemens Energy Annual Report (20\d\d).{0,900}?Profit before Special items Net income Special items \(in millions of €\) \(in millions of €\) [-\d.]+% [-\d,]+ ([-\d,]+) Order Backlog',text)
        if hit:
            end=hit[1]+'-09-30'
            if end<=today.isoformat() and (not expected or end==expected):
                return end,'Nettoergebnis',format(number(hit[2],False),',f').replace(',','.')+' Mio. €','12M '+hit[1]
    patterns={
        'Volkswagen':(r'JANUARY [–-] SEPTEMBER (20\d\d).{0,6500}?Group sales revenue [^€]{0,80}€(\d+\.\d+) \([\d.]+\) billion','Konzernumsatz','Mrd.'),
        'Münchener Rück':(r'\d+ November (20\d\d).{0,8500}?Insurance revenue from insurance contracts issued [^€]{0,35}€[\d,]+m \([\d,]+m\) in Q3 and to €([\d,]+)m \([\d,]+m\) in Q1[–-]3','Versicherungsumsatz','Mio.'),
        'MTU Aero Engines':(r'Key figures 9M/(20\d\d).{0,400}?\d,\d{3} (\d,\d{3}) Revenue \(adjusted\).{0,300}?9M/20\d\d 9M/\1.{0,150}?Revenue \(adjusted\).{0,100}?in € million','Bereinigter Umsatz','Mio.')}
    if not paired and name in patterns:
        pattern,label,unit=patterns[name]
        hit=re.search(pattern,text,re.I)
        if hit:
            end=hit[1]+'-09-30'
            if end<=today.isoformat() and (not expected or end==expected):
                value=format(number(hit[2],False),',f').translate(str.maketrans(',.','.,'))
                return end,label,value+' '+unit+' €','9M '+hit[1]
    lines=layout.splitlines()
    for i,line in enumerate(lines):
        cells=re.split(r'\s{2,}',line.strip())
        key=re.sub(r'\s*\((?:in )?(?:'+UNIT+r')\)$','',cells[0],flags=re.I).lower()
        if key not in ROWS:continue
        heads=lines[max(0,i-10):i]
        context=' '.join(' '.join(heads).split())
        # Two-line headers with a repeated period above the two year columns.
        stacked=re.search(r'(?:^| )(Q1[-–]Q?[234]|Q[1-4]|[369]M|12M) \1 (?:Veränderung|Change|% Change)[^\n]{0,100}?\n[^\d\n]{0,40}(20\d\d) (20\d\d)\b',
                          '\n'.join(' '.join(h.split()) for h in heads),re.I|re.M)
        if stacked:
            token=stacked[1].upper()
            if token.startswith(('Q1-','Q1–')):token=str(3*int(token[-1]))+'M'
            heads=heads+[f'{token} {stacked[2]} {token} {stacked[3]}']
        if name in ('Siemens Healthineers','GEA Group','Deutsche Börse','Deutsche Bank','Siemens'):
            patterns={
                'Siemens Healthineers':r'(Q[1-4]) \1 % Change \(in millions of €\) (20\d\d) (20\d\d)',
                'GEA Group':r'(Q[1-4]) \1 Change .{0,55}?\(EUR million\) (20\d\d) (20\d\d)',
                'Deutsche Börse':r'(Jul 1 - Sep 30) Jan 1 - Sep 30 in €m (20\d\d) (20\d\d)',
                'Deutsche Bank':r'Three months ended .{0,55}?(September 30,|March 31,|June 30,|December 31,).{0,100}?otherwise\) (20\d\d) (20\d\d)',
                'Siemens':r'(Q[1-4]) % Change .{0,210}?\(in millions of €\) FY (20\d\d) FY (20\d\d)'}
            specific=re.search(patterns[name],context)
            if specific:
                qtag={'Jul 1 - Sep 30':'Q3','September 30,':'Q3','March 31,':'Q1','June 30,':'Q2','December 31,':'Q4'}.get(specific[1],specific[1])
                heads=heads+[f'{qtag} {specific[2]} {qtag} {specific[3]}']
        header=next((x for x in reversed(heads) if PAIR.search(x)),None)
        if not header:continue
        m=PAIR.search(header)
        if re.search(r'\d',header[:m.start()]) or 'Q' in ''.join(heads[-6:]) and m[1]=='FY':continue
        unit=re.search(r'(?:'+UNIT+r')|€ million|\$ million',' '.join(heads+[line]),re.I)
        if not unit:continue
        token=m[1].upper()
        q=4 if token=='FY' else int(token[:-1])//3 if token.endswith('M') else int(re.search('[1-4]',token)[0])
        years=[2000+int(y[-2:]) for y in m.groups()[1:]]
        if abs(years[0]-years[1])!=1:continue
        end=archive.period_end(name,max(years),q)
        if end>today.isoformat() or (expected and end!=expected):continue
        vals=cells[1:]
        if vals and re.fullmatch(UNIT,vals[0],re.I):vals=vals[1:]
        if len(vals)<2:continue
        de=bool(re.search('mio|millionen|quartal',unit[0]+' '+token,re.I))
        try:pair=[number(v,de) for v in vals[:2]]
        except ValueError:continue
        value=pair[years.index(max(years))]
        currency='USD' if re.search('USD|\\$',unit[0],re.I) else '€'
        label=('Q'+str(q) if token!='FY' and not token.endswith('M') else str(3*q)+'M')+' '+str(max(years))
        formatted=format(value,',f').translate(str.maketrans(',.','.,'))+' Mio. '+currency
        if paired:
            if not label.startswith(('Q','3M')):continue
            prior=format(pair[years.index(min(years))],',f').translate(str.maketrans(',.','.,'))+' Mio. '+currency
            return end,ROWS[key],formatted,label,prior
        return end,ROWS[key],formatted,label
    raise ValueError('Keine eindeutige Tabellenzeile')
