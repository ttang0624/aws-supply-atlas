"""Check that every URL cited in the research files resolves. Writes data/clean/url_check.csv.

Run from project root:  python3 code/check_urls.py
"""
import concurrent.futures as cf

from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
# Generic identifier: never send the user's contact details to arbitrary cited sites
UA = {"User-Agent": "datacenter-supply-chain-research/1.0 (url check)"}
OUT = ROOT / "data/clean/url_check.csv"


def check(url):
    try:
        r = requests.head(url, headers=UA, timeout=30, allow_redirects=True)
        if r.status_code in (403, 405, 400) or r.status_code >= 500:
            r = requests.get(url, headers=UA, timeout=30, allow_redirects=True, stream=True)
        return url, r.status_code
    except requests.RequestException as e:
        return url, type(e).__name__


def main():
    urls = set()
    for f in (ROOT / "data/raw/research").glob("*.csv"):
        d = pd.read_csv(f, dtype=str).fillna("")
        if "source_url" in d:
            urls |= {u.strip() for u in d.source_url if u.strip().startswith("http")}
    old = pd.read_csv(OUT, dtype=str) if OUT.exists() else pd.DataFrame(columns=["url", "status"])
    done = set(old.url)
    todo = sorted(urls - done)
    with cf.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(check, todo))
    out = pd.concat([old, pd.DataFrame(res, columns=["url", "status"])]).drop_duplicates("url", keep="last")
    out.to_csv(OUT, index=False)
    bad = out[out.url.isin(urls) & (out.status.astype(str) != "200")]
    print(f"{len(urls)} cited URLs, {len(bad)} not returning 200 (403 = site blocks scripts, needs a manual check)")
    print(bad.status.value_counts().to_string())


if __name__ == "__main__":
    main()
