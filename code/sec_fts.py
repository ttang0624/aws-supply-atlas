"""SEC EDGAR full-text search for supplier filings that name Amazon / AWS.

Step 1 (search): EDGAR full-text search API (efts.sec.gov), filings dated 2024-01-01 onward, forms 10-K, 10-Q, 20-F,
        40-F, 8-K, S-1. Keeps filers in goods-producing, utility, construction and wholesale SIC ranges (the datacenter
        supply side); drops software, services, finance etc.
Step 2 (extract): downloads each kept filing document and extracts every sentence that mentions Amazon / AWS,
        so each link can be read in context and graded.

SEC requires a User-Agent with contact details (SEC_USER_AGENT in .env); it is sent ONLY to sec.gov hosts.
Fair-access limit: <= 10 requests/second (we use ~5).

Outputs: data/raw/sec/fts_hits.csv (all hits), data/raw/sec/docs/<adsh>_<file> (cached documents),
         data/clean/sec_amazon_mentions.csv (filer, form, date, sentence)
Run from project root:  python3 code/sec_fts.py
"""
import html
import os
import re
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
SEC_UA = {"User-Agent": os.environ["SEC_USER_AGENT"]}  # sec.gov only
RAW = ROOT / "data/raw/sec"
START, END = "2024-01-01", "2026-12-06"
FORMS = "10-K,10-Q,20-F,40-F,8-K,S-1"
QUERIES = ['"Amazon Web Services"', '"Amazon accounted for"', '"Amazon.com, Inc. accounted for"',
           '"AWS accounted for"', '"Amazon and" "accounted for" "net revenue"', '"warrant" "Amazon.com NV Investment Holdings"']


def keep_sic(sic):
    """Supply-side SIC ranges: mining 1000-1499, construction 1500-1799, manufacturing 2000-3999,
    electric/gas utilities 4900-4999, wholesale durable goods 5000-5099."""
    try:
        s = int(sic)
    except (TypeError, ValueError):
        return False
    return 1000 <= s <= 3999 or 4900 <= s <= 4999 or 5000 <= s <= 5099


def get(url, **kw):
    time.sleep(0.2)
    r = requests.get(url, headers=SEC_UA, timeout=60, **kw)
    r.raise_for_status()
    return r


def search():
    rows = []
    for q in QUERIES:
        frm = 0
        while True:
            j = get("https://efts.sec.gov/LATEST/search-index", params={
                "q": q, "forms": FORMS, "dateRange": "custom", "startdt": START, "enddt": END, "from": frm}).json()
            hits = j["hits"]["hits"]
            for h in hits:
                s = h["_source"]
                rows.append(dict(query=q, id=h["_id"], adsh=s.get("adsh"), form=s.get("form"), file_date=s.get("file_date"),
                                 filer=(s.get("display_names") or [""])[0], cik=(s.get("ciks") or [""])[0],
                                 sic=(s.get("sics") or [""])[0], location=(s.get("biz_locations") or [""])[0]))
            frm += len(hits)
            total = j["hits"]["total"]["value"]
            if not hits or frm >= min(total, 9900):
                break
        print(f"{q}: {total} hits")
    d = pd.DataFrame(rows)
    d.to_csv(RAW / "fts_hits.csv", index=False)
    return d


FAILED = []
SENT = re.compile(r"[^.]*\b(Amazon|AWS)\b[^.]*\.", re.I)


def extract(d):
    out = []
    docs = RAW / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    # one document per filing id; latest annual/quarterly filing per filer is enough context
    d = d.sort_values("file_date", ascending=False).drop_duplicates("id")
    for _, r in d.iterrows():
        adsh, fname = r.id.split(":", 1)
        f = docs / f"{adsh}_{fname}"
        if not f.exists():
            url = f"https://www.sec.gov/Archives/edgar/data/{int(r.cik)}/{adsh.replace('-', '')}/{fname}"
            try:
                f.write_bytes(get(url).content)
            except requests.RequestException:  # HTTP errors, timeouts, dropped connections: skip, logged below
                FAILED.append(url)
                continue
        text = html.unescape(re.sub(r"<[^>]+>", " ", f.read_text(errors="ignore")))
        text = re.sub(r"\s+", " ", text)
        for m in SENT.finditer(text):
            s = m.group(0).strip()
            if 30 < len(s) < 700:
                out.append(dict(filer=r.filer, cik=r.cik, sic=r.sic, form=r.form, file_date=r.file_date, adsh=adsh,
                                url=f"https://www.sec.gov/Archives/edgar/data/{int(r.cik)}/{adsh.replace('-', '')}/{fname}",
                                sentence=s))
    m = pd.DataFrame(out).drop_duplicates(["cik", "sentence"])
    m.to_csv(ROOT / "data/clean/sec_amazon_mentions.csv", index=False)
    return m


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    cache = RAW / "fts_hits.csv"
    d = pd.read_csv(cache, dtype=str) if cache.exists() else search()  # delete the cache to re-run the search
    d = d[d.sic.apply(keep_sic)]
    print(f"{d.cik.nunique()} supply-side filers, {d.id.nunique()} filing documents to read")
    m = extract(d)
    print(f"{len(m)} Amazon/AWS sentences from {m.cik.nunique()} filers; {len(FAILED)} documents failed to download")


if __name__ == "__main__":
    main()
