#!/usr/bin/env python3
"""RSP vs IVV monthly fund total returns from SEC N-PORT. Python 3.10+; no packages.

python sec_breadth.py                   # offline, deterministic rebuild
python sec_breadth.py --check           # offline validation; no output writes
python sec_breadth.py --verify-xml      # optional, recheck EDGAR XML for each accession
python sec_breadth.py --append IVV 0000000000-00-000000 YYYY-MM-DD  # replace with real filing date and accession
Only use public EDGAR filings. For online checks set SEC_USER_AGENT per SEC fair access.
This is a fund proxy, not index-level data or a same-month trading signal.
"""
from pathlib import Path
import argparse, calendar, datetime as dt, json, math, os, re, time, urllib.request
from decimal import Decimal
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
RAW = HERE / "sec_filings.json"
OUTPUT = HERE / "sec_breadth.json"
FUNDS = {
    "IVV": (1100663, "S000004310", "C000012040", {3, 6, 9, 12}),
    "RSP": (1209466, "S000060812", "C000197628", {1, 4, 7, 10}),
}
DOC = "https://www.sec.gov/files/nport_readme.pdf#page=16"
BULK = "https://www.sec.gov/files/dera/data/form-n-port-data-sets/{}_nport.zip"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def address(ticker, accession):
    require(re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession), "invalid accession")
    return ("https://www.sec.gov/Archives/edgar/data/"
            + str(FUNDS[ticker][0]) + "/" + accession.replace("-", "") + "/primary_doc.xml")


def from_xml(ticker, accession, filed):
    # No screen data; the original XML contains report date, series ID and class-level returns.
    url = address(ticker, accession)
    agent = os.environ.get("SEC_USER_AGENT")
    require(agent, "Set SEC_USER_AGENT to your organization + contact address for EDGAR.")
    time.sleep(0.35)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=45) as resp:
        x = ET.fromstring(resp.read(10_000_000))
    cik, series, cls, _ = FUNDS[ticker]
    require(int(x.findtext(".//{*}regCik")) == cik and
            x.findtext(".//{*}genInfo/{*}seriesId") == series, "wrong SEC registrant/series")
    selected = [node for node in x.findall(".//{*}monthlyTotReturn") if node.get("classId") == cls]
    require(len(selected) == 1, "missing or duplicate fund share class")
    returns = [float(selected[0].get("rtn" + str(n))) for n in (1, 2, 3)]
    return dict(ticker=ticker, cik=cik, series_id=series, class_id=cls, accession=accession,
                report_date=x.findtext(".//{*}repPdDate"), filed=filed,
                form=x.findtext(".//{*}submissionType"), returns_pct=returns, xml_url=url, bulk=None)


def month(t):
    return f"{t // 12:04}-{t % 12 + 1:02}"


def build(filings):
    by_fund = {ticker: {} for ticker in FUNDS}
    used = set()
    for f in sorted(filings, key=lambda f: (f["filed"], f["accession"])):
        key, acc = f["ticker"], f["accession"]
        cik, series, cls, months = FUNDS[key]
        require((f["cik"], f["series_id"], f["class_id"]) == (cik, series, cls), acc + " identity")
        require(f["xml_url"] == address(key, acc) and acc not in used, acc + " source")
        used.add(acc)
        end = dt.date.fromisoformat(f["report_date"])
        filed = dt.date.fromisoformat(f["filed"])
        require(end < filed and end.day == calendar.monthrange(end.year, end.month)[1], acc + " dates")
        require(end.month in months, acc + " unexpected fiscal quarter; check frequency")
        require(f["form"] in ("NPORT-P", "NPORT-P/A") and len(f["returns_pct"]) == 3, acc + " format")
        require(not f["bulk"] or f["bulk"] == f"{filed.year}q{(filed.month-1)//3+1}", acc + " bulk quarter")
        # B.5.a, in chronological order: first, second, third month of the reported period.
        # Use SUBMISSION.REPORT_DATE / repPdDate, never the fiscal year end or filing date.
        final = end.year * 12 + end.month - 1
        for t, value in zip(range(final - 2, final + 1), f["returns_pct"]):
            require(math.isfinite(value) and value > -100, acc + " bad return")
            existing = by_fund[key].get(t)
            if existing:
                require(value == existing[0] and f["form"] == "NPORT-P/A",
                        f"{key} {month(t)} revised or duplicate: review before replacing")
                continue  # Identical amendment: earliest verifiable publication is retained.
            by_fund[key][t] = (value, f["filed"], acc)

    paired = sorted(set(by_fund["RSP"]).intersection(by_fund["IVV"]))
    require(len(paired) >= 3 and len(paired) == paired[-1] - paired[0] + 1, "missing common month")
    rows = []
    for i, t in enumerate(paired):
        window = paired[max(0, i - 2):i + 1]
        linked = [by_fund[k][j] for j in window for k in ("RSP", "IVV")]
        row = dict(month=month(t), rsp_pct=by_fund["RSP"][t][0], ivv_pct=by_fund["IVV"][t][0],
                   rsp_3m_pct=None, ivv_3m_pct=None, spread_3m_pp=None,
                   filed=max(r[1] for r in linked), accessions=sorted({r[2] for r in linked}))
        if len(window) == 3:
            def total(k):
                return (math.prod(1 + Decimal(str(by_fund[k][j][0]))/100 for j in window) - 1) * 100
            ew, cap = total("RSP"), total("IVV")
            row.update(rsp_3m_pct=round(float(ew), 6), ivv_3m_pct=round(float(cap), 6),
                       spread_3m_pp=round(float(ew - cap), 6))
        rows.append(row)
    return {"units": "ETF monthly total return %, rolling 3-calendar-month difference pp: RSP minus IVV",
            "filings": RAW.name, "documentation": DOC, "rows": rows}


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--verify-xml", action="store_true")
    mode.add_argument("--append", nargs=3, metavar=("TICKER", "ACCESSION", "FILED"))
    opt = parser.parse_args()
    src = json.loads(RAW.read_text(encoding="utf-8"))
    if opt.append:
        src.append(from_xml(*opt.append))
    out = build(src)
    if opt.verify_xml:
        for f in src:
            verify = from_xml(f["ticker"], f["accession"], f["filed"])
            require(all(verify[k] == f[k] for k in verify if k != "bulk"), f["accession"] + " XML mismatch")
        print("Verified XML returns, report dates and class IDs. Filing dates come from SEC submission metadata.")
    if opt.check or opt.verify_xml:
        require(json.loads(OUTPUT.read_text(encoding="utf-8")) == out, "generated output differs")
    else:
        if opt.append:
            write(RAW, src)
        write(OUTPUT, out)
    rows = out["rows"]
    print(len(src), "filings;", len(rows), "paired months;", len(rows)-2, "rolling observations")
    print("First rolling observation:", rows[2])
    print("Last:", rows[-1])


if __name__ == "__main__":
    main()

