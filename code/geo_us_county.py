"""US sub-national geography (state and county) for every NAICS code in the BOM.

Sources
- BLS QCEW, annual averages 2025, private ownership, NAICS 2022 (open-data CSV slices, no key)
- Census County Business Patterns 2023 (API; latest year; coded in NAICS 2017, so NAICS 2022 codes are
  crosswalked with the Census 2022->2017 concordance; a 2022 code that maps to several 2017 codes pulls all of them)

Outputs (data/clean/)
- us_qcew_2025.parquet : naics2022, level (state/county), area_fips, area, estabs, employment, wages, disclosure
- us_cbp_2023.parquet  : naics2022, naics2017, state, county fips, name, estab, emp, emp noise flag, annual payroll

Suppression: QCEW suppresses cells to protect confidentiality (disclosure_code 'N', values 0). These are kept and
flagged, never treated as zeros. CBP reports establishment counts even when employment is suppressed.

Usage (from project root):  python3 code/geo_us_county.py [nodes.csv]   (default: code/spec/bom_draft.csv)
"""
import io
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
RAW = ROOT / "data/raw/bulk"
OUT = ROOT / "data/clean"
QCEW_YEAR, CBP_YEAR = 2025, 2023
UA = {"User-Agent": "datacenter-supply-chain-research/1.0"}  # generic; contact email is only for SEC
MISSING_QCEW = []


def naics_list(spec):
    s = pd.read_csv(spec, dtype=str).fillna("")
    codes = {c.strip() for v in s["naics2022"] for c in v.split(";") if len(c.strip()) == 6}
    return sorted(codes)


def crosswalk():
    x = pd.read_excel(RAW / "naics/2022_to_2017_NAICS.xlsx", dtype=str, header=2)
    x = x.iloc[:, :3]
    x.columns = ["naics2022", "title2022", "naics2017"]
    x = x.dropna(subset=["naics2022", "naics2017"])
    return x.assign(naics2022=x.naics2022.str.strip(), naics2017=x.naics2017.str.strip())


def qcew(code, areas):
    cache = RAW / f"qcew/{QCEW_YEAR}_a_{code}.csv"
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        r = requests.get(f"https://data.bls.gov/cew/data/api/{QCEW_YEAR}/a/industry/{code}.csv", headers=UA, timeout=120)
        if r.status_code == 404:
            cache.write_text("")  # BLS publishes no slice for this code; recorded as a gap
        else:
            r.raise_for_status()
            cache.write_text(r.text)
        time.sleep(0.3)
    if cache.stat().st_size == 0:
        MISSING_QCEW.append(code)
        return pd.DataFrame()
    d = pd.read_csv(cache, dtype={"area_fips": str, "agglvl_code": str, "own_code": str, "disclosure_code": str})
    d = d[(d.own_code == "5") & d.agglvl_code.isin(["58", "78"])]
    d = d.assign(naics2022=code, level=d.agglvl_code.map({"58": "state", "78": "county"}), year=QCEW_YEAR)
    d = d.merge(areas, on="area_fips", how="left")
    return d[["naics2022", "year", "level", "area_fips", "area_title", "annual_avg_estabs", "annual_avg_emplvl",
              "total_annual_wages", "disclosure_code"]]


def cbp(code2017):
    cache = RAW / f"cbp/{CBP_YEAR}_{code2017}.csv"
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        r = requests.get(f"https://api.census.gov/data/{CBP_YEAR}/cbp",
                         params={"get": "NAME,ESTAB,EMP,EMP_N,PAYANN", "for": "county:*", "NAICS2017": code2017,
                                 "key": os.environ["CENSUS_API_KEY"]}, timeout=120)
        if r.status_code == 204 or not r.text.strip():
            cache.write_text("")
        else:
            r.raise_for_status()
            j = r.json()
            pd.DataFrame(j[1:], columns=j[0]).to_csv(cache, index=False)
    if cache.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(cache, dtype=str)


def main():
    spec = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "code/spec/bom_draft.csv"
    codes = naics_list(spec)
    areas_path = RAW / "qcew/area_titles.csv"
    if not areas_path.exists():
        areas_path.parent.mkdir(parents=True, exist_ok=True)
        areas_path.write_bytes(requests.get("https://data.bls.gov/cew/doc/titles/area/area_titles.csv", headers=UA, timeout=60).content)
    areas = pd.read_csv(areas_path, dtype=str).drop_duplicates("area_fips")  # file repeats some fips

    q = pd.concat([qcew(c, areas) for c in codes], ignore_index=True)
    q.to_parquet(OUT / f"us_qcew_{QCEW_YEAR}.parquet", index=False)

    xw = crosswalk()
    parts = []
    for c in codes:
        for c17 in sorted(set(xw.loc[xw.naics2022 == c, "naics2017"])) or [c]:
            d = cbp(c17)
            if len(d):
                parts.append(d.assign(naics2022=c, naics2017=c17, year=CBP_YEAR))
    b = pd.concat(parts, ignore_index=True).drop(columns=["NAICS2017"], errors="ignore")
    b.to_parquet(OUT / f"us_cbp_{CBP_YEAR}.parquet", index=False)
    supp = (q.disclosure_code == "N").mean()
    print(f"{len(codes)} NAICS codes | QCEW rows {len(q)} ({supp:.0%} suppressed) | CBP county rows {len(b)}")
    if MISSING_QCEW:
        print("No QCEW slice published for:", MISSING_QCEW)


if __name__ == "__main__":
    main()
