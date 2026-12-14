"""Build a local snapshot or a publication-safe GitHub Pages bundle. Python 3.10+."""
import argparse, concurrent.futures, csv, datetime as dt, io, json, math, re, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
ET=ZoneInfo("America/New_York")
NOW=dt.datetime.now(ET)
TODAY=NOW.date().isoformat()
URL={
    "vix":"https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
    "hy":"https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2",
}
SYMBOLS={"spx":"%5EGSPC","rsp":"RSP","spy":"SPY","hyg":"HYG","lqd":"LQD"}
for k,s in SYMBOLS.items():
    URL[k]=f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=2y&interval=1d"
FILES={"vix":"vix.csv","hy":"hy.csv","spx":"spx.json","rsp":"rsp2.json","spy":"spy2.json","hyg":"hyg.json","lqd":"lqd.json","real":"treasury.csv"}
def treasury(year):
    return f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={year}&page&_format=csv"
def read(url):
    for attempt in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=14) as r:
                return r.read().decode("utf-8-sig")
        except Exception:
            if attempt: raise
def valid(d,v,kind):
    try:
        vi=float(v); day=dt.date.fromisoformat(d)
        # Never fold a still-open U.S. equity session into a daily-close chart.
        if day.isoformat()>TODAY or (kind in {*SYMBOLS,"vix"} and d==TODAY and NOW.hour<17):
            return False
        return math.isfinite(vi) and (vi>0 if kind in {*SYMBOLS,"vix","vixhi","hy"} else True)
    except (ValueError,TypeError):
        return False
def parse(k,s):
    if k in SYMBOLS:
        x=json.loads(s)["chart"]["result"][0]
        got=x["meta"]["symbol"]
        assert got==SYMBOLS[k].replace("%5E","^"),got
        dates=[dt.datetime.fromtimestamp(t,ET).date().isoformat() for t in x["timestamp"]]
        columns=x["indicators"]
        values=columns["quote"][0]["close"] if k=="spx" else columns["adjclose"][0]["adjclose"]
        assert len(dates)==len(values)
        rows=list(zip(dates,values))
    else:
        rd=csv.DictReader(io.StringIO(s))
        if k in ("vix","vixhi"):
            cols=("DATE","HIGH" if k=="vixhi" else "CLOSE");fmt="%m/%d/%Y"
        elif k=="real":
            cols=("Date","10 YR");fmt="%m/%d/%Y"
        else:
            cols=rd.fieldnames[:1]+["BAMLH0A0HYM2"];fmt="%Y-%m-%d"
        rows=[(dt.datetime.strptime(r[cols[0]],fmt).date().isoformat(),r[cols[1]]) for r in rd]
    out={d:round(float(v),6) for d,v in rows if valid(d,v,k)}
    if k in ("vix","vixhi","hy"):
        cutoff=f"{NOW.year-3}-01-01"
        out={d:v for d,v in out.items() if d>=cutoff}
    if len(out)< (2 if k=="real" else 10): raise ValueError(f"{k}: response too short")
    return dict(sorted(out.items()))
def ratios(a,b):
    return {d:round(a[d]/b[d],8) for d in sorted(a.keys()&b.keys()) if b[d]>0}
def out_html(data,dest):
    src=(P/"template.html").read_text(encoding="utf-8")
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    dest.mkdir(parents=True,exist_ok=True)
    tmp=dest/"index.tmp"
    tmp.write_text(src.replace("__DATA_PLACEHOLDER__",payload),encoding="utf-8");tmp.replace(dest/"index.html")
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--raw",type=Path,help="Use explicitly prepared local source files (no network).")
    a.add_argument("--public",action="store_true",help="Exclude third-party datasets from public output; allow local import in browser.")
    a.add_argument("--out",type=Path,default=P/"dist")
    args=a.parse_args()
    manual=json.loads((P/"manual.json").read_text()) if not args.public and (P/"manual.json").exists() else {}
    keys=["real"] if args.public else [*SYMBOLS,"vix","hy","real"]
    prev=args.out/"snapshot.json"
    old=json.loads(prev.read_text()) if prev.exists() and not args.public else {}
    def capture(k):
        try:
            if args.raw: raw=(args.raw/FILES[k]).read_text(encoding="utf-8-sig"); value=parse(k,raw)
            elif k=="real":
                value={}
                for year in (NOW.year-1,NOW.year):
                    try: value.update(parse(k,read(treasury(year))))
                    except Exception:
                        if year==NOW.year: raise
            else: raw=read(URL[k]);value=parse(k,raw)
            if k=="vix":return k,value,None,parse("vixhi",raw)
            return k,value,None,None
        except Exception as e:return k,{},type(e).__name__,None
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex: fetched=list(ex.map(capture,keys))
    vv,err={},{}
    for k,v,e,high in fetched:
        if v: vv[k]=v
        if e: err[k]=e
        if high: vv["vixhi"]=high
    if args.public and not vv.get("real"):raise SystemExit("No Treasury data; preserve previous Pages deployment")
    out=dict(old.get("series",{}))
    if "rsp" in vv and "spy" in vv:vv["breadth"]=ratios(vv["rsp"],vv["spy"])
    if "hyg" in vv and "lqd" in vv:vv["credit_proxy"]=ratios(vv["hyg"],vv["lqd"])
    for k in ["rsp","spy","hyg","lqd"]:vv.pop(k,None)
    for k in ("aaii","hy","pe"):
        tagged=dict(manual.get(k,[]))
        if k in vv: tagged.update(vv[k])
        if tagged: vv[k]=tagged
    for k,v in vv.items():
        previous=dict(out.get(k,[]))
        if previous and max(v)<max(previous):
            err[k]="Returned data older than saved snapshot"
            continue
        out[k]=sorted((previous|v).items())
    payload={"series":out,"eps":manual.get("eps_note",old.get("eps")),"errors":err,"mode":"public" if args.public else "personal","cut":dt.datetime.now(dt.timezone.utc).isoformat()}
    out_html(payload,args.out)
    if not args.public:
        (args.out/"snapshot.json").write_text(json.dumps(payload,ensure_ascii=False))
    print([(k,len(v),v[-1]) for k,v in out.items() if v]); print("Refresh gaps:",err)
if __name__=="__main__":main()
