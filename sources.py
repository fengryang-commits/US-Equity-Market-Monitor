"""Official downloadable research series; no quotes scraped from webpages."""
import calendar
import csv
import datetime as dt
import io
import math
import subprocess
from bisect import bisect_right
from statistics import median

FRED="https://fred.stlouisfed.org/graph/fredgraph.csv?id="
TSP="https://www.tsp.gov/data/fund-price-history.csv"
TSP_FILE_MIRROR="https://www.tspfolio.com/media/md/prices/tsp-share-prices.csv"
SCE="https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx"
SHILLER="https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/downloads/0d0587e6-7cac-4f90-aca1-314aab25f4ae/ie_data.xls?ver=1796408277969"
TODAY=dt.date.today()

def binary(url):
    return subprocess.run(["curl","-fLsS","--max-time","20",url],check=True,capture_output=True).stdout

def month_end(date):
    return dt.date(date.year,date.month,calendar.monthrange(date.year,date.month)[1])

def fred(text,key,minimum=0):
    rows=csv.DictReader(io.StringIO(text))
    date_field=next(iter(rows.fieldnames or []),"")
    if date_field not in {"DATE","observation_date"} or key not in (rows.fieldnames or []):
        raise ValueError(f"{key} invalid CSV fields")
    out={}
    for row in rows:
        d=dt.date.fromisoformat(row[date_field])
        value=row[key].strip()
        if value in {".",""}:continue
        v=float(value)
        if math.isfinite(v) and d<=TODAY:
            out[d.isoformat()]=v
    if len(out)<minimum:raise ValueError(f"{key} incomplete series")
    return sorted(out.items())

def recessions(rows):
    out=[];left=None
    for date,v in rows:
        if v not in {0,1}:raise ValueError("USREC value invalid")
        if v==1 and left is None:left=date
        if v==0 and left is not None:
            out.append([left,date]);left=None
    if left is not None:
        out.append([left, (TODAY+dt.timedelta(days=1)).isoformat()])
    return out

def tsp(text):
    rd=csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    cols={k.strip().lower():k for k in (rd.fieldnames or [])}
    ck=next((cols[k] for k in ("c fund","c","c-fund","cfund") if k in cols),None)
    dk=cols.get("date")
    if not ck or not dk:raise ValueError("TSP CSV headings missing")
    by={}
    for r in rd:
        try:
            txt=r[dk].strip()
            try:d=dt.date.fromisoformat(txt)
            except ValueError:
                fmt="%m/%d/%Y" if len(txt.split("/")[-1])==4 else "%m/%d/%y"
                d=dt.datetime.strptime(txt,fmt).date()
            v=float(r[ck].strip().replace(",",""))
        except (TypeError,ValueError,AttributeError):
            continue
        if d>=dt.date(2003,6,2) and d<=TODAY and d.weekday()<5 and math.isfinite(v) and v>0:
            key=d.isoformat()
            if key in by and by[key]!=v:raise ValueError("Conflicting TSP values")
            by[key]=v
    pairs=sorted(by.items())
    if len(pairs)<5500 or pairs[0][0]>"2003-06-10":
        raise ValueError("TSP daily history incomplete")
    if (TODAY-dt.date.fromisoformat(pairs[-1][0])).days>20:raise ValueError("TSP mirror is stale")
    if any((dt.date.fromisoformat(b[0])-dt.date.fromisoformat(a[0])).days>10 for a,b in zip(pairs,pairs[1:])):
        raise ValueError("TSP history has an unexpected daily gap")
    return pairs

def market_rows(pairs,daily):
    peak=0.
    out=[]
    for i,(d,v) in enumerate(pairs):
        peak=max(peak,v)
        def avg(n):
            return round(sum(p[1] for p in pairs[i-n+1:i+1])/n,5) if i+1>=n else None
        out.append([d,round(v,5),avg(50) if daily else None,avg(200) if daily else None,round(100*(v/peak-1),4)])
    return out

def monthly_ivv(rows):
    result=[];value=100.
    first=dt.date.fromisoformat(rows[0]["month"]+"-01")
    result.append([(first-dt.timedelta(days=1)).isoformat(),value])
    for row in rows:
        date=month_end(dt.date.fromisoformat(row["month"]+"-01"))
        value*=1+row["ivv_pct"]/100
        result.append([date.isoformat(),round(value,7)])
    return result

def sentiment(content):
    import openpyxl
    w=openpyxl.load_workbook(io.BytesIO(content),read_only=True,data_only=True)
    out=[]
    for raw,v,*_ in w["Stock Prices"].values:
        if isinstance(raw,int) and isinstance(v,(int,float)) and 0<=v<=100:
            date=month_end(dt.date(raw//100,raw%100,1))
            if date<=TODAY:out.append([date.isoformat(),round(v,5)])
    if len(out)<100:raise ValueError("Incomplete NY Fed SCE history")
    return sorted(out)

def shiller(content):
    import xlrd
    book=xlrd.open_workbook(file_contents=content)
    sheet=book.sheet_by_name("Data")
    out={"cape":[],"earn":[],"monthly_sp":[]}
    for row in range(sheet.nrows):
        raw=sheet.cell_value(row,0)
        if not isinstance(raw,(float,int)):continue
        year=int(raw); month=round(100*(raw-year))
        if not (1900<=year<=TODAY.year and 1<=month<=12):continue
        date=month_end(dt.date(year,month,1))
        if date<dt.date(1996,1,1) or date>=TODAY:continue
        for key,col in (("cape",12),("earn",3),("monthly_sp",1)):
            x=sheet.cell_value(row,col)
            if isinstance(x,(int,float)) and math.isfinite(x) and x>0:
                out[key].append([date.isoformat(),round(x,5)])
    if len(out["cape"])<340:raise ValueError("Shiller series incomplete")
    return out

def events(market,vix,daily,start):
    dates=[x[0] for x in market]
    horizons=[21,63,126,252]
    def ret(i):
        if not daily or i<0:return [None]*4
        return [round(100*(market[i+h][1]/market[i][1]-1),4) if i+h<len(market) else None for h in horizons]
    def stats(indices):
        p=list(map(ret,indices))
        return [[len(a),median(a) if a else None] for a in ([row[j] for row in p if row[j] is not None] for j in range(4))]
    vix=dict(vix)
    def classify(rule):
        hits=0;episode=[];last=-10**8
        source=dates if daily else sorted(vix)
        for i,d in enumerate(source):
            if d<start:continue
            v=vix.get(d)
            ma=(100*(market[i][1]/market[i][3]-1) if daily and market[i][3] else None)
            deep=ma is not None and ma<=-6
            large=v is not None and v>=40
            on={"close40":large,"deep":deep,"both":large and deep}[rule]
            if not on:continue
            hits+=1
            if i-last>=63:episode.append([d,v,round(ma,3) if ma is not None else None,*ret(i if daily else -1)])
            last=i
        return {"hits":hits,"episodes":episode}
    a=bisect_right(dates,start)-1
    return {k:classify(k) for k in ("close40","deep","both")},stats(range(max(a,0),len(dates),63))
