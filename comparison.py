"""Non-SEC quarter comparisons. Persist facts, never documents."""
import datetime as dt
import re
from decimal import Decimal
import events, financials, tables

def money(value):
    m=re.fullmatch(r'([−–\d.,-]+) (?:(Mio\.|Mrd\.|Tsd\.) )?(€|[A-Z]{3})',value)
    if not m:return
    try:v=tables.number(m[1],True)
    except ValueError:return
    return v, (m[2] or ''),m[3].replace('€','EUR')

def single(f):
    return bool(re.fullmatch(r'(?:Q[1-4]|3M)(?: 20\d\d)?',f.get('span','')) and money(f.get('value','')))

def prior_date(end):
    return str(int(end[:4])-1)+end[4:]

def feed_pair(f,lead,pos):
    # Nordic results often use "SEK 123 (112) million". Match the
    # already identified current amount, never an unrelated number.
    import interims
    if not single(f):return
    m=interims.MONEY.search(lead,pos)
    if not m:return
    previous=re.search(r'\(('+interims.NUM+r')\)',m[0])
    if not previous:return
    raw=m[2].replace(',','').replace(' ','').replace('−','-').replace('–','-')
    if Decimal(raw)!=money(f['value'])[0]:return
    try:base=Decimal(previous[1].replace(',','').replace(' ','').replace('−','-').replace('–','-'))
    except Exception:return
    if base<=0:return
    f['checkBase']=format(base,',f').translate(str.maketrans(',.','.,'))+' '+f['value'].split(' ',1)[1]
    # Guard against sequential, budget or forecast comparatives.
    context=lead[max(0,pos-120):m.end()+90]
    if re.search(r'previous quarter|sequential|budget|target|forecast|quarter.on.quarter|qoq',context,re.I):return
    if not re.search(r'year.on.year|year.over.year|yoy|same (?:quarter|period) (?:last year|in|of)|corresponding (?:period|quarter)|prior.year|previous year|'+prior_date(f['period'])[:4],context,re.I):
        return
    f['baseline']=format(base,',f').translate(str.maketrans(',.','.,'))+' '+f['value'].split(' ',1)[1]

def publication(text,end,today):
    # Only explicit dates, no HTTP timestamps or dates from file names.
    dates=set()
    for m in re.finditer(r'\b(?:published(?: on)?|publication date|veröffentlicht am|veröffentlichungsdatum|date of publication)\s*:?\s*(\d{4}-\d\d-\d\d|\d{1,2}\.\d{1,2}\.20\d\d|\d{1,2} [A-Za-z]+ 20\d\d|[A-Za-z]+ \d{1,2}, 20\d\d)\b',text[:3500],re.I):
        for fmt in ('%Y-%m-%d','%d.%m.%Y','%d %B %Y','%B %d, %Y'):
            try:day=dt.datetime.strptime(m[1],fmt).date()
            except ValueError:continue
            if dt.date.fromisoformat(end)<day<=today:dates.add(day.isoformat())
    if len(dates)==1:return dates.pop()

def document(name,f,layout,today):
    if name in financials.CIK or not f.get('period'):return
    end=f['period']
    f.pop('published',None)
    f.pop('pair',None)
    day=publication(layout,end,today)
    if day:f['published']=day
    try:
        _,label,value,span,base=tables.extract(name,layout,today,end,paired=True)
    except (ValueError,KeyError):
        if not single(f):return
        # The issuer's own column headings identify year order.
        text=' '.join(layout.split())
        patterns={
            'BASF':r'Key Figures BASF Group Q([1-4]) (?:January.{1,14}? )?(20\d\d) (20\d\d) .{0,55}?Sales million € ([\d,]+) ([\d,]+) ',
            'Henkel':r'in million euros Sales .{0,30}?Q([1-4])/(20\d\d) Q\1/(20\d\d) .{0,24}?Henkel Group ([\d,]+) ([\d,]+) '}
        if name not in patterns:return
        m=re.search(patterns[name],text,re.I)
        if not m or abs(int(m[2])-int(m[3]))!=1 or f['span']!='Q'+m[1]+' '+max(m[2],m[3]):return
        current,other=(m[4],m[5]) if m[2]>m[3] else (m[5],m[4])
        try:
            if tables.number(current,False)!=money(f['value'])[0]:return
            base=format(tables.number(other,False),',f').replace(',','.')+' Mio. €'
        except ValueError:return
        label,value,span=f['label'],f['value'],f['span']
    f['pair']=dict(period=end,label=label,value=value,span=span,baseline=base,url=f['url'])

def previous_value(cur,history):
    if cur.get('baseline'):
        return dict(cur,period=prior_date(cur['period']),value=cur['baseline'])
    old=history.get(prior_date(cur['period']))
    if old and old['label']==cur['label'] and old['span'].split()[0]==cur['span'].split()[0] and old['url']!=cur['url']:return old

def apply(results,previous,radar):
    total=ready=0
    for s,records in results:
        dates=s.pop('_dates',{})
        name=s['company']
        if name in financials.CIK:continue
        total+=1
        old=previous.get(s['id'],{})
        hist=s['quarters']=dict(old.get('quarters',{}))
        f=s.get('quarter',{})
        archived=s.pop('_prior',None)
        if archived:hist[archived['period']]=archived
        if not f.get('period'):continue
        for kind in ('reports','news'):
            item=s.get(kind,{})
            if item.get('datedDocument')==f['url'] and item.get('published'):
                dates[f['url']]=item['published']
        if dates.get(f['url']):f['published']=dates[f['url']]
        pair=f.get('pair',{})
        cur=pair if pair.get('url')==f['url'] and pair.get('period')==f['period'] else f
        s['comparison']='Einzelquartal fehlt'
        if '%' in cur.get('value',''):s['comparison']='Kein absoluter Quartalswert'
        if cur.get('span')=='Stichtag':s['comparison']='Nur Stichtagswert'
        if not single(cur):continue
        end=cur['period']
        prior=previous_value(cur,hist)
        point={k:cur[k] for k in ('label','span','period','value','url')}
        if f.get('published'):point['published']=f['published']
        hist[end]=point
        for key in sorted(hist)[:-9]:del hist[key]
        s['comparison']='Vorjahreswert fehlt'
        if not prior:continue
        if cur.get('checkBase') and money(cur['checkBase'])!=money(prior['value']):
            s['comparison']='Abweichender Vergleichswert · Prüfung offen'
            continue
        now=money(cur['value'])
        base=money(prior['value'])
        if not base or base[1:]!=now[1:] or base[0]<=0:
            s['comparison']='Keine vergleichbare positive Basis'
            continue
        pct=round(float(100*(now[0]-base[0])/base[0]),1)
        ready+=1
        s['comparison']=cur['label']+' '+format(pct,'+.1f').replace('.',',')+' % zum Vorjahresquartal'
        s['comparisonBase']=cur['value']+' / '+prior['value']
        s['comparisonUrl']=prior['url']
        if not point.get('published'):
            s['comparisonDateMissing']=True
            continue
        day=dt.date.fromisoformat(point['published'])
        if not radar.recent(day) or not 1<=(day-dt.date.fromisoformat(end)).days<=130:continue
        event=events.change(name,cur['label'],pct)
        if not event:continue
        kind,summary,_,analysis,risk,gap,down=event
        if 'umsatz' not in cur['label'].lower() and 'ergebnis' not in cur['label'].lower() and 'gewinn' not in cur['label'].lower():
            analysis='Für die Einordnung ist entscheidend, ob sich die Veränderung auch im operativen Ergebnis zeigt.'
        fact=f"{name} · {cur['label']} im Quartal bis {end} bei {cur['value']}, im Vorjahresquartal bis {prior['period']} bei {prior['value']}."
        row=radar.signal(name,s['industry'],day,cur['url'],kind,summary,fact,fact,analysis,risk,gap,'Quartalsvergleich · Unternehmensbericht',down)
        row['region']=s['country']
        if prior['url']!=cur['url']:
            ref=dict(row['sources'][0],id='Q2',url=prior['url'],title='Vorjahresquartal',fact_note=prior['value'])
            ref.pop('date',None)
            if prior.get('published'):ref['date']=prior['published']
            row['sources'].append(ref)
            for ids in row['references'].values():ids.append('Q2')
            row['reasons']['evidence_strength']='Zwei Berichte desselben Emittenten, keine unabhängige Bestätigung.'
        records.insert(0,row)
    print('Quartalsvergleich außerhalb SEC',ready,'von',total)

def backfill(results,previous,radar):
    """Use the issuer's public date filter once per missing prior period."""
    import time, interims, releases, quarterly
    paused=False
    for s,_ in results:
        key=s['id']
        f=s.get('quarter',{})
        if not key.startswith('ci-') or s['company'] in financials.CIK or not single(f) or f.get('baseline'):continue
        old=previous.get(key,{})
        target=prior_date(f['period'])
        if target in old.get('quarters',{}):continue
        if old.get('archiveTarget')==target:
            s['archiveTarget']=target
            continue
        if paused or not s.get('ok'):continue
        end=dt.date.fromisoformat(target)
        url=radar.endpoint(key)+'&startDate='+str(end+dt.timedelta(days=1))+'&endDate='+str(end+dt.timedelta(days=91))
        try:
            time.sleep(1.3)
            raw=radar.get(url)
            if b'<!DOCTYPE' in raw.upper():raise ValueError('XML')
            items=radar.ET.fromstring(raw).findall('channel/item')
            found={}
            for item in items:
                link=item.findtext('link','').strip()
                if not radar.valid_link(key,link):continue
                day=radar.parsedate_to_datetime(item.findtext('pubDate')).astimezone(radar.ZONE).date()
                if not 1<=(day-end).days<=91:continue
                title=' '.join(item.findtext('title','').split())
                candidate={'company':s['company']}
                interims.observe(candidate,title,item.findtext('description',''),day,link,day)
                p=candidate.get('quarter',{})
                if not single(p) and s['company'] in releases.RULES:
                    releases.candidate(candidate,title,day,link,day)
                    if candidate.get('_report'):
                        time.sleep(1.3)
                        try:
                            period,span,label,value=releases.parse(s['company'],quarterly.html_text(radar.get(link)),day)
                        except ValueError:continue
                        p=dict(period=period,span=span,label=label,value=value,url=link)
                if not single(p) or p['period']!=target or p['label']!=f['label']:continue
                if p['span'].split()[0]!=f['span'].split()[0] or money(p['value'])[1:]!=money(f['value'])[1:]:continue
                point={k:p[k] for k in ('label','span','period','value','url')}
                point['published']=day.isoformat()
                found[point['value']]=point
            if len(found)==1:s['_prior']=next(iter(found.values()))
            s['archiveTarget']=target
        except Exception as exc:
            if getattr(exc,'code',None) in (403,429):paused=True
            print('Vorjahresarchiv',s['company'],type(exc).__name__)
