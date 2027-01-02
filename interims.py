"""Issuer releases in existing feeds. Period and numeric evidence are separate."""
import re,datetime as dt,html
from decimal import Decimal
FIELDS={'net sales':'Nettoumsatz','total sales':'Umsatz','sales':'Umsatz','revenue':'Umsatz','revenues':'Umsatz',
'operating profit':'Operatives Ergebnis','operating result':'Operatives Ergebnis','order intake':'Auftragseingang',
'profit from property management':'Ergebnis Immobilienverwaltung','rental income':'Mieterträge',
'group profit':'Konzernergebnis','adjusted ebitda':'Bereinigtes EBITDA','comparable ebitda':'Vergleichbares EBITDA',
'comparable operating profit':'Vergleichbares operatives Ergebnis','ebitda':'EBITDA','income':'Erträge',
'net income':'Nettoergebnis','earnings per share':'Ergebnis je Aktie','operating net sales':'Operativer Nettoumsatz'}
NUM=r'[-−–]?(?:\d{1,3}(?:[, ]\d{3})+|\d+)(?:\.\d+)?'
MONEY=re.compile(r'\b(M?SEK|M?NOK|M?EUR|USD|DKK)\s*('+NUM+r')(?:\s*\([\d., –-]+\))?\s*(billion|million|bn|m|b)?\b',re.I)
FIELD=re.compile(r'\b('+'|'.join(sorted(FIELDS,key=len,reverse=True))+r')\b',re.I)
Q=r'\b(?:q([1-4])|([1-4])q|quarter ([1-4])|((?:first|second|third|fourth|1st|2nd|3rd|4th))[ -]quarter)\b'
EXCLUDE=r'invit|webcast|conference call|calendar|schedule|to (?:announce|release|publish)|will (?:announce|release|publish)|preview|trading update before|before the report|index q|intends to publish|silent period|profit warning|impact q|events during'

def period(title,lead,day,name):
    if re.search(EXCLUDE,title+' '+lead[:180],re.I):return
    if not re.search(Q+r'|interim report|business review|half.year report|year.end report|quartalsbericht|halbjahresbericht|quartalsmitteilung|neunmonatsbericht',title,re.I):return
    if name=='Sectra':return
    nearest=(day.month-1)//3 or 4
    year=day.year-(nearest==4)
    date=dt.date(year,3*nearest,[31,30,30,31][nearest-1])
    if not 1<=(day-date).days<=92:return
    top=title+' '+lead[:220]
    if str(year) not in top:return
    q=re.search(Q,title,re.I)
    months=re.search(r'\b(jan(?:uary)?|apr(?:il)?|jul(?:y)?|oct(?:ober)?)(?: 1)?\s*[-–—]\s*(?:\d+ )?(mar(?:ch)?|jun(?:e)?|sep(?:tember)?|dec(?:ember)?)\b',top,re.I)
    if q:
        token=next(x for x in q.groups() if x).lower()
        check=int(token[0]) if token[0].isdigit() else ['first','second','third','fourth'].index(token)+1
        if check!=(nearest if name!='Addtech' else (nearest-2)%4+1):return
    elif months:
        if ['mar','jun','sep','dec'].index(months[2][:3].lower())+1!=nearest:return
    elif not re.search(r'year.end report|half.year report',title,re.I):return
    return date.isoformat()

def metric(lead):
    for m in FIELD.finditer(lead):
        prefix=lead[max(0,m.start()-24):m.start()]
        if re.search(r'(?:adjusted|underlying|organic|excluding|increase in|from|of) $',prefix,re.I):continue
        region=lead[m.end():m.end()+112]
        money=MONEY.search(region)
        if not money:continue
        # A monetary delta before "to EUR ..." is not the reported total.
        if re.search(r'(?:\bby|\bor|\bof)\s*$',region[:money.start()],re.I) and re.search(r'increas|decreas|rose|fell|declin|grew|growth|change',region[:money.start()],re.I):
            total=MONEY.search(region,money.end())
            if not total or not re.fullmatch(r'[, ]*to +',region[money.end():total.start()],re.I):continue
            money=total
        mid=region[:money.start()]
        if len(mid)>76 or FIELD.search(mid) or re.search(r'[·•;!?]|\. |forecast|expect|compared|margin|from |approximately|exceed|more than|outlook|at least|backlog|guidance|target|before items',mid,re.I):continue
        code,raw,scale=money.groups()
        code=code.upper()
        scale=(scale or '').lower()
        if not scale and not code.startswith('M') and m[1].lower()!='earnings per share':continue
        val=Decimal(raw.replace(',','').replace(' ','').replace('−','-').replace('–','-'))
        unit=('Mrd. ' if scale.startswith('b') else 'Mio. ' if scale or code.startswith('M') else '')+code.lstrip('M')
        value=format(val,',f').translate(str.maketrans(',.','.,'))+' '+unit
        return FIELDS[m[1].lower()],value,m.start()

def observe(status,title,description,day,url,today):
    if (today-day).days>365:return
    lead=' '.join(html.unescape(re.sub('<[^>]*>',' ',description)).split())[:4500]
    end=period(title,lead,day,status['company'])
    if not end:return
    f=status.setdefault('quarter',{})
    if end<=f.get('period','') or end<f.get('latest',''):return
    f.update(latest=end,link=url)
    lead=re.sub(r'([\d,.]+) (?:MEUR|million euros)',r'EUR \1 million',lead,flags=re.I)
    hit=metric(lead)
    if not hit:return
    label,value,pos=hit
    # Where the release covers both quarter and YTD, accept only an explicit scope.
    context=title+' '+lead[:pos]
    tokens=list(re.finditer(Q+r'|jul(?:y)?\s*[-–]\s*(?:30 )?sep|apr(?:il)?\s*[-–]\s*jun|jan(?:uary)?(?: 1)?\s*[-–]\s*(?:\d+ )?(?:sep|jun|dec)|nine months|six months|first half|[69]M\b',context,re.I))
    if not tokens:return
    last=tokens[-1][0].lower()
    q=int(end[5:7])//3
    cumulative=last.startswith(('jan','nine','six','first half','9m','6m'))
    if status['company'] not in ('Corem','Fabege','Balder','Catena') and re.search(r'\b(?:january|jan)\s*[-–]\s*(?:september|sep|jun)',title,re.I) and not re.search(Q+r'|july|january|9M|6M|nine months',lead[:pos],re.I) and not re.search(Q,title,re.I):return
    f.update(period=end,span=str(q*3)+'M' if cumulative else ('3M' if status['company']=='Addtech' else 'Q'+str(q)+' '+end[:4]),label=label,value=value,
             url=url,provider='Unternehmensmeldung',checked=today.isoformat())
    import comparison
    f['published']=day.isoformat()
    f.pop('baseline',None)
    f.pop('checkBase',None)
    comparison.feed_pair(f,lead,pos)
    f.pop('latest',None)
    f.pop('link',None)
