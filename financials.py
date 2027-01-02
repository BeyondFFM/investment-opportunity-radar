"""Public SEC filings via the CC0 Company Facts mirror. Never publish raw files."""
import json,re,datetime as dt,math,tempfile,urllib.request
from pathlib import Path
from collections import defaultdict
CIK=json.loads(Path(__file__).with_name('xbrl.json').read_text())
NAMES={v:k for k,v in CIK.items()}
REPO='japan-opendata/us-sec-edgar-company-facts-xbrl'
TAGS={'RevenueFromContractWithCustomerExcludingAssessedTax':'Umsatz','Revenues':'Umsatz',
      'Revenue':'Umsatz','SalesRevenueNet':'Nettoumsatz','NetIncomeLoss':'Nettoergebnis',
      'ProfitLoss':'Periodenergebnis','OperatingIncomeLoss':'Operatives Ergebnis'}

def select(rows,today):
    selected={}
    pairs=comparisons(rows,today)
    for cik,tag,unit,val,start,end,acc,fp,form,filed in rows:
        if cik not in NAMES or tag not in TAGS or unit not in ('USD','GBP','EUR','SEK'):continue
        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}',acc or ''):continue
        start,end,filed=(dt.date.fromisoformat(str(v)[:10]) for v in (start,end,filed))
        if not start<end<=filed<=today or (filed-end).days>130 or (today-end).days>460:continue
        if not math.isfinite(val) or abs(val)>1e13:continue
        days=(end-start).days+1
        if 80<=days<=101 and form in ('10-Q','6-K','10-K'):span='3M'
        elif 170<=days<=194 and form=='6-K':span='6M'
        elif 260<=days<=285 and form=='6-K':span='9M'
        elif 350<=days<=380 and form in ('10-K','20-F'):span='12M'
        else:continue
        rank=(end,span=='3M',filed,-list(TAGS).index(tag))
        if cik in selected and selected[cik][0]>=rank:continue
        value=f'{val/1000000:,.3f}'.rstrip('0').rstrip('.').translate(str.maketrans(',.','.,'))
        url=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace("-","")}/{acc}-index.html'
        selected[cik]=(rank,dict(period=end.isoformat(),span=span,label=TAGS[tag],value=value+' Mio. '+unit,
            checked=today.isoformat(),url=url,provider='SEC · '+form,filing=filed.isoformat()))
        if span=='3M':
            selected[cik][1]['changes']=[x[1] for x in pairs.get((cik,acc,end.isoformat()),{}).values()]
    return {NAMES[c]:v for c,(_,v) in selected.items()}

def scan(db,path,today):
    rows=db.execute("""SELECT DISTINCT cik,tag,unit,val,start_date,end_date,accn,fp,form,filed_date
        FROM read_parquet(?) WHERE cik IN (SELECT unnest(?)) AND tag IN (SELECT unnest(?))
        AND form IN ('10-Q','10-K','6-K','20-F') AND taxonomy IN ('us-gaap','ifrs-full')
        AND start_date IS NOT NULL AND end_date>=? AND filed_date<=?
        AND unit IN ('USD','EUR','GBP','SEK') AND val IS NOT NULL ORDER BY accn DESC""",
        [str(path),list(NAMES),list(TAGS),(today-dt.timedelta(days=460)).isoformat(),today.isoformat()]).fetchall()
    return select(rows,today)

def sync(previous,radar):
    import duckdb
    old=next((x.get('secPanel',{}) for x in previous.values() if x.get('company')=='Apple'),{})
    if old.get('day')==radar.TODAY.isoformat() and not old.get('error'):return {},old
    try:
        meta=json.loads(radar.get('https://huggingface.co/api/datasets/'+REPO))
        revision=meta['sha']
        if not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('Revision')
        state=dict(day=radar.TODAY.isoformat(),revision=revision)
        if old.get('revision')==revision:return {},state
        files=sorted(f['rfilename'] for f in meta['siblings'] if re.fullmatch(r'data/facts_part_\d{3}\.parquet',f['rfilename']))
        if not 1<=len(files)<=30:raise ValueError('Dateiliste')
        facts={}
        with tempfile.TemporaryDirectory() as folder,duckdb.connect(config={'threads':2,'memory_limit':'450MB','autoload_known_extensions':'false','autoinstall_known_extensions':'false'}) as db:
            path=Path(folder)/'facts.parquet'
            for name in files:
                url=f'https://huggingface.co/datasets/{REPO}/resolve/{revision}/{name}'
                with urllib.request.urlopen(url,timeout=50) as src:
                    data=src.read(48000000)
                if not data.startswith(b'PAR1') or not data.endswith(b'PAR1'):raise ValueError('Parquet')
                path.write_bytes(data)
                del data
                for company,item in scan(db,path,radar.TODAY).items():
                    if item['period']>=facts.get(company,{}).get('period',''):
                        facts[company]=item
        if len(facts)<65:raise ValueError('SEC-Abdeckung')
        print('SEC-Abschlüsse',len(facts))
        return facts,state
    except Exception as exc:
        print('SEC-Abschlüsse',type(exc).__name__,str(exc)[:75])
        return {},dict(old,error=True)

def apply(results,previous,sec,directories,radar):
    latest,state=sec
    for s,_ in results:
        if s['index']=='DAX 40':continue
        n=s['company']
        if n=='Apple':s['secPanel']=state
        f=dict(previous.get(s['id'],{}).get('quarter',{}))
        for x in (s.get('quarter',{}),latest.get(n,{}),directories.get(n,{})):
            if x.get('directoryDay'):
                f.pop('sourceError',None)
            for key in ('directory','directoryDay','releaseDay','sourceError','attemptDay','searched','offline'):
                if key in x:f[key]=x[key]
            if x.get('searched') and not x.get('offline'):f.pop('offline',None)
            if x.get('latest','')>max(f.get('period',''),f.get('latest','')):
                f.update(latest=x['latest'],link=x['link'])
            if x.get('period') and x['period']>=f.get('period',''):
                for key in ('changes','filing','published','baseline','checkBase','pair'):
                    f.pop(key,None)
                f.update(x)
                if f.get('latest','')<=f['period']:
                    f.pop('latest',None)
                    f.pop('link',None)
        if n in CIK:f['secError']=bool(state.get('error'))
        f['stale']=bool(f.get('period') and (radar.TODAY-dt.date.fromisoformat(f['period'])).days>185)
        s['quarter']=f

def comparisons(rows,today):
    """Match only unambiguous three-month pairs from one filing."""
    groups=defaultdict(lambda:defaultdict(set))
    for cik,tag,unit,val,start,end,acc,fp,form,filed in rows:
        if tag not in TAGS or not start or not end or not math.isfinite(val) or abs(val)>1e13:continue
        start,end,filed=[dt.date.fromisoformat(str(v)[:10]) for v in (start,end,filed)]
        if not 0<=(today-filed).days<7 or not 80<=(end-start).days+1<=101:continue
        groups[cik,acc,tag,unit][start,end].add(val)
    out=defaultdict(dict)
    for (cik,acc,tag,unit),periods in groups.items():
        for (start,end),values in periods.items():
            prior=[v for (a,b),v in periods.items() if 358<=(start-a).days<=372 and 358<=(end-b).days<=372 and abs(((end-start)-(b-a)).days)<=7]
            if len(values)!=1 or len(prior)!=1 or len(prior[0])!=1:continue
            val,base=next(iter(values)),next(iter(prior[0]))
            if base<=0 or val==base:continue
            pct=round(100*(val-base)/base,1)
            if not pct or abs(pct)>10000:continue
            label=TAGS[tag]
            group='sales' if 'umsatz' in label.lower() else 'income'
            def fmt(x):return format(x,',.2f').translate(str.maketrans(',.','.,'))
            detail=f'{label} {fmt(val)} statt {fmt(base)} {unit} ({pct:+.1f} %).'
            key=(cik,acc,end.isoformat())
            if group not in out[key] or list(TAGS).index(tag)<out[key][group][0]:
                out[key][group]=(list(TAGS).index(tag),dict(metric=label,pct=pct,detail=detail))
    return out
