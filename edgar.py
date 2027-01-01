"""SEC Form 8-K metadata via ZipLime/sec-8k-events (Apache-2.0)."""
import datetime as dt
import json,re,tempfile,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading

REPO='ZipLime/sec-8k-events'
META='https://huggingface.co/api/datasets/'+REPO
BASE='https://huggingface.co/datasets/'+REPO+'/resolve/'
ITEMS={'1.01':'Wesentlicher Vertrag','1.02':'Vertragsbeendigung','2.01':'Unternehmenstransaktion','2.02':'Ergebnismeldung','2.03':'Finanzverbindlichkeit','2.05':'Restrukturierung','2.06':'Wertminderung','5.02':'Personal- oder Vergütungsänderung','5.07':'Abstimmung','7.01':'Kapitalmarktinformation','8.01':'Unternehmensmeldung'}

def download(revision,files,folder):
    stop=threading.Event()
    def load(name):
        if not re.fullmatch(r'data/filings/part-\d+\.parquet',name):raise ValueError(name)
        path=Path(folder)/Path(name).name
        if path.exists():return
        for n in range(2):
            if stop.is_set():return
            try:
                with urllib.request.urlopen(BASE+revision+'/'+name,timeout=45) as src:
                    data=src.read(16000000)
                    if not (data.startswith(b'PAR1') and data.endswith(b'PAR1')):raise ValueError('Format')
                    path.write_bytes(data)
                    return
            except Exception as e:
                if getattr(e,'code',0) in (403,429) or n:
                    stop.set()
                    raise
                time.sleep(2)
    with ThreadPoolExecutor(3) as pool:list(pool.map(load,files))

def extract(folder,ciks,today):
    import duckdb
    with duckdb.connect(config={'threads':2,'memory_limit':'512MB','autoload_known_extensions':'false','autoinstall_known_extensions':'false'}) as db:
        return db.execute("""SELECT DISTINCT CAST(cik AS BIGINT),company_name,filing_date,accession_no,items_raw
        FROM read_parquet(?) WHERE form='8-K' AND CAST(cik AS BIGINT) IN (SELECT unnest(?))
        AND filing_date BETWEEN ? AND ? ORDER BY filing_date DESC,accession_no DESC""",
        [str(Path(folder)/'part-*.parquet'),list(ciks),today-dt.timedelta(days=190),today]).fetchall()

def catalog():
    with urllib.request.urlopen(META,timeout=15) as src:meta=json.load(src)
    rev=meta['sha']
    files=[f['rfilename'] for f in meta['siblings'] if f['rfilename'].startswith('data/filings/') and f['rfilename'].endswith('.parquet')]
    if not re.fullmatch('[a-f0-9]{40}',rev) or not 1<=len(files)<=60:raise ValueError('Katalog')
    return rev,files

def reduce_rows(rows):
    selected={}
    for cik,name,day,acc,raw in rows:
        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}',acc):continue
        codes=set((raw or '').replace(' ','').split(','))
        item=next((k for k in ['2.02',*ITEMS] if k in codes),None)
        if item:selected.setdefault(cik,[]).append([day.isoformat(),acc,item])
    return selected

def get_records(previous,today,mapping):
    rev,files=catalog()
    cache={cik:previous[key]['filings'] for key,cik in mapping.items()
           if previous.get(key,{}).get('revision')==rev and previous[key].get('cik')==cik}
    if len(cache)==len(mapping):return rev,cache
    with tempfile.TemporaryDirectory() as folder:
        download(rev,files,folder)
        return rev,reduce_rows(extract(folder,mapping.values(),today))

def apply(results,radar,previous,mapping,future=None):
    try:
        rev,items=future.result() if future else get_records(previous,radar.TODAY,mapping)
    except Exception as exc:
        print('::warning::8-K',type(exc).__name__,str(exc)[:65])
        for s,_ in results:
            if s['id'] in mapping:s['archiveError']=True
        return
    for s,records in results:
        key=s['id']
        if key not in mapping:continue
        cik=mapping[key]
        rows=items.get(cik,[])
        s.update(cik=cik,revision=rev,filings=rows)
        used=set()
        for date,acc,code in rows:
            day=dt.date.fromisoformat(date)
            age=(radar.TODAY-day).days
            if age<0 or age>185:continue
            kind='reports' if code=='2.02' else 'news'
            url=f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-','')}/{acc}-index.htm"
            if kind not in used:
                old=s[kind]
                if not old.get('document') or old['date']<date:
                    s[kind]=dict(old,document=url,date=date,state='Fund',via='SEC 8-K · '+code,prior=old['state'])
                used.add(kind)
            if not radar.recent(day):continue
            s['checked']+=1
            if code not in ('1.01','2.01','2.02','2.06'):continue
            name,sector=radar.FEEDS[key]
            summary=ITEMS[code]
            note={'1.01':'Abschluss einer wesentlichen Vereinbarung','2.01':'Vollzug eines Erwerbs oder einer Veräußerung von Vermögenswerten','2.02':'Ergebnisse und Finanzlage','2.06':'Wesentliche Wertminderung'}[code]
            analysis,risk,gap={
              '1.01':('Der Vertrag kann künftige Zahlungsströme binden.','Auch Finanzierungen fallen unter diese Rubrik.','Welche Zahlungen und Laufzeiten sind verbindlich?'),
              '2.01':('Die Transaktion kann die Zusammensetzung des Geschäfts verändern.','Der Vollzug belegt keine Wertsteigerung.','Welche Vermögenswerte und Zahlungsströme sind betroffen?'),
              '2.02':('Für die Ergebnisqualität lohnt der Vergleich von Gewinn und operativem Cashflow.','Die Meldung allein belegt kein Wachstum.','Welche Sondereffekte haben das Ergebnis beeinflusst?'),
              '2.06':('Der Ansatz der betroffenen Vermögenswerte sinkt.','Eine Abschreibung muss keinen unmittelbaren Mittelabfluss bedeuten.','Welche zukünftigen Cashflows wurden korrigiert?')}[code]
            fact=f'{name} hat bei der SEC eine Meldung nach 8-K, Abschnitt {code}, eingereicht ({note}).'
            row=radar.signal(name,sector,day,url,summary,summary,fact,note,analysis,risk,gap,'SEC 8-K · '+code,code=='2.06')
            row['notes']='Automatische Einordnung nach SEC-Meldekategorie über ZipLime. Maßgeblich ist das Einreichungsdatum. Kein Volltext- oder Zahlenvergleich.'
            row['sources'][0]['publisher']=name+' · SEC EDGAR'
            records.append(row)
