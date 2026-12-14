"""Build the public Pages research dashboard from official CSV downloads only."""
import argparse
import concurrent.futures
import sources as src
import csv
import datetime as dt
import io
import json
import math
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
FED = "https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv"
FED_LEGACY = "https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/files/ebp_csv.csv"
TODAY = dt.date.today()

def treasury(period):
    if period == "2003-2024":
        return "https://home.treasury.gov/system/files/276/par-real-yield-curve-rates-2003-2024.csv"
    return ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
            f"daily-treasury-rates.csv/{period}/all?type=daily_treasury_real_yield_curve"
            f"&field_tdr_date_value={period}&page&_format=csv")

def fetch(*urls):
    error = None
    for url in urls * 2:
        try:
            return subprocess.run(["curl","-fLsS","--max-time","22",url], check=True, capture_output=True).stdout.decode("utf-8-sig")
        except (OSError, UnicodeDecodeError, subprocess.CalledProcessError) as exc:
            error = exc
    raise RuntimeError(f"Official CSV download failed: {urls[0]}") from error

def ebp(text):
    out = {}
    for row in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
        date = dt.date.fromisoformat(row["date"])
        value = float(row["ebp"])
        if date.day != 1 or date > TODAY or not math.isfinite(value) or date in out:
            raise ValueError("Invalid EBP observation")
        out[date] = round(value * 100, 4)
    dates = sorted(out)
    if len(dates) < 600 or dates[0] != dt.date(1973, 1, 1):
        raise ValueError("EBP history truncated")
    for a, b in zip(dates, dates[1:]):
        if (b.year-a.year)*12+b.month-a.month != 1:
            raise ValueError("EBP monthly date gap")
    if (TODAY-dates[-1]).days > 100:
        raise ValueError("EBP feed unexpectedly stale")
    return [[k.isoformat(), out[k]] for k in dates]

def real(text):
    rows = {}
    for row in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
        date_text = row["Date"]
        fmt = "%m/%d/%Y" if len(date_text.rsplit("/", 1)[-1]) == 4 else "%m/%d/%y"
        date = dt.datetime.strptime(date_text, fmt).date()
        if row["10 YR"] in ("", "N/A", None):
            continue
        value = float(row["10 YR"])
        if date <= TODAY and date.weekday() < 5 and math.isfinite(value):
            rows[date.isoformat()] = value
    if not rows:
        raise ValueError("No real yield data")
    return rows

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--public",action="store_true",help="Compatibility flag; all outputs are public-safe.")
    a.add_argument("--out",type=Path,default=ROOT/"public")
    a.add_argument("--fixture",type=Path,help="Use official CSVs copied locally for offline verification.")
    args=a.parse_args()
    periods=("2003-2024",*range(2025,TODAY.year+1))
    def load(name,*urls):
        return (args.fixture/name).read_text(encoding="utf-8-sig") if args.fixture else fetch(*urls)
    credit=ebp(load("ebp.csv",FED,FED_LEGACY))
    yields={}
    try:
        for p in periods:
            yields.update(real(load(f"real-{p}.csv",treasury(p))))
        if len(yields)<5000 or min(yields)[:4]!="2003" or (TODAY-dt.date.fromisoformat(max(yields))).days>20:
            raise ValueError("Unexpected historical Treasury coverage")
    except (RuntimeError, OSError, ValueError, KeyError) as exc:
        print("Optional Treasury history unavailable:",exc)
        yields={}
    breadth_path=ROOT/"data"/"sec_breadth.json"
    breadth=[]
    if breadth_path.exists():
        values=json.loads(breadth_path.read_text(encoding="utf-8"))["rows"]
        seen=set()
        last=""
        for row in values:
            date=dt.date.fromisoformat(row["month"]+"-01")
            filed=dt.date.fromisoformat(row["filed"])
            if date > TODAY or filed > TODAY or filed <= date or date.isoformat()<=last:
                raise ValueError("Invalid SEC breadth date")
            last=date.isoformat()
            if row["spread_3m_pp"] is None:
                continue
            value=float(row["spread_3m_pp"])
            if not math.isfinite(value) or row["month"] in seen:
                raise ValueError("Invalid SEC breadth observation")
            seen.add(row["month"])
            breadth.append([date.isoformat(),round(value,4),filed.isoformat(),row["rsp_3m_pct"],row["ivv_3m_pct"]])
        if len(breadth)<40:
            raise ValueError("SEC breadth snapshot too short")
    raw_breadth=values if breadth_path.exists() else []
    def binload(name,url):
        return (args.fixture/name).read_bytes() if args.fixture else src.binary(url)
    def extra(name, loader, default):
        try:return loader()
        except Exception as exc:
            print(name+" unavailable:",type(exc).__name__,str(exc)[:180])
            return default
    def daily_market():
        try:
            return src.tsp(binload("tsp.csv",src.TSP).decode("utf-8-sig")), "tsp"
        except Exception as exc:
            print("Official TSP file unavailable; checking its published CSV mirror:",type(exc).__name__)
            return src.tsp(binload("tsp-mirror.csv",src.TSP_FILE_MIRROR).decode("utf-8-sig")), "tsp-mirror"
    tasks={
        "vix":lambda:src.fred(load("vix.csv",src.FRED+"VIXCLS"),"VIXCLS",8000),
        "rec":lambda:src.recessions(src.fred(load("usrec.csv",src.FRED+"USREC"),"USREC",900)),
        "nfci":lambda:src.fred(load("nfci.csv",src.FRED+"NFCICREDIT"),"NFCICREDIT",2000),
        "sce":lambda:src.sentiment(binload("sce.xlsx",src.SCE)),
        "shiller":lambda:src.shiller(binload("shiller.xls",src.SHILLER)),
        "price":daily_market,
    }
    default={"vix":[],"rec":[],"nfci":[],"sce":[],"shiller":{},"price":([], "ivv")}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        jobs={k:pool.submit(extra,k,f,default[k]) for k,f in tasks.items()}
        got={k:f.result() for k,f in jobs.items()}
    if not got["vix"] or not got["rec"]:
        raise SystemExit("VIX or NBER data unavailable; keep the last verified Pages version")
    vix=got["vix"]
    if (TODAY-dt.date.fromisoformat(vix[-1][0])).days>20:
        raise SystemExit("VIX file stale; keep the last verified Pages version")
    prices,kind=got["price"]
    if not prices:
        raise SystemExit("Daily C Fund data unavailable; preserve previous Pages release")
    daily=True
    m=src.market_rows(prices,daily)
    start="1996-01-02"
    end=max(vix[-1][0],m[-1][0])
    events,bench=src.events(m,vix,daily,start)
    data={"market":m,"start":start,"end":end,"market_kind":kind,"daily":daily,"recessions":got["rec"],
          "series":{"vol":[p for p in vix if p[0]>=start],"ebp":credit,"real":sorted(yields.items()),
                    "breadth":breadth,"nfci":got["nfci"],"sce":got["sce"],**got["shiller"]},
          "events":events,"bench":bench,
          "generated":dt.datetime.now(dt.timezone.utc).isoformat()}
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    template=(ROOT/"template.html").read_text(encoding="utf-8")
    assert template.count("__HISTORY__")==1
    args.out.mkdir(parents=True,exist_ok=True)
    tmp=args.out/"index.tmp"
    tmp.write_text(template.replace("__HISTORY__",payload),encoding="utf-8")
    tmp.replace(args.out/"index.html")
    print("market",kind,len(m),m[0],m[-1])
    for name, series in data["series"].items():
        print(name,len(series),series[0] if series else "-",series[-1] if series else "-")

if __name__=="__main__":
    main()
