"""Trade-weighted HS6 -> NAICS concordance and US 10-digit import lines.

Sources
- Census import concordance 2025 (HTS-10 -> NAICS), data/raw/bulk/census/impconcord25.xlsx
- Census International Trade API, US general imports by HS10, calendar year 2025 (GEN_VAL_YR at time=2025-12)

Outputs (data/clean/)
- us_hts10_imports_2025.parquet : hts10, description, naics, hs6, 2025 import value (USD)
- hs6_naics_weights.parquet     : hs6, naics, value, share of the HS6's 2025 US import value

Run from project root:  python3 code/census_concordance.py
"""
import os
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
RAW = ROOT / "data/raw/bulk/census"
OUT = ROOT / "data/clean"
YEAR = 2025


def fetch_imports():
    cache = RAW / f"imports_hs10_{YEAR}.csv"
    if not cache.exists():
        r = requests.get(
            "https://api.census.gov/data/timeseries/intltrade/imports/hs",
            params={"get": "I_COMMODITY,GEN_VAL_YR", "time": f"{YEAR}-12", "COMM_LVL": "HS10",
                    "key": os.environ["CENSUS_API_KEY"]},
            timeout=300,
        )
        r.raise_for_status()
        rows = r.json()
        pd.DataFrame(rows[1:], columns=rows[0]).to_csv(cache, index=False)
    d = pd.read_csv(cache, dtype=str)
    d = d.rename(columns={"I_COMMODITY": "hts10", "GEN_VAL_YR": "import_value_usd"})
    d["import_value_usd"] = d["import_value_usd"].astype(float)
    return d[["hts10", "import_value_usd"]].groupby("hts10", as_index=False).sum()


def main():
    conc = pd.read_excel(RAW / "impconcord25.xlsx", dtype=str)[["commodity", "descriptn", "naics"]]
    conc.columns = ["hts10", "description", "naics"]
    imp = fetch_imports()
    lines = conc.merge(imp, on="hts10", how="outer", indicator=True)
    unmatched = (lines["_merge"] == "right_only").sum()
    lines = lines[lines["_merge"] != "right_only"].drop(columns="_merge")
    lines["import_value_usd"] = lines["import_value_usd"].fillna(0.0)
    lines["hs6"] = lines["hts10"].str[:6]
    lines["year"] = YEAR
    lines.to_parquet(OUT / f"us_hts10_imports_{YEAR}.parquet", index=False)

    w = lines.groupby(["hs6", "naics"], as_index=False)["import_value_usd"].sum()
    w["share_of_hs6"] = w["import_value_usd"] / w.groupby("hs6")["import_value_usd"].transform("sum")
    w["n_hts10_lines"] = lines.groupby(["hs6", "naics"]).size().values
    w["year"] = YEAR
    w.to_parquet(OUT / "hs6_naics_weights.parquet", index=False)
    print(f"{len(lines)} HTS-10 lines ({unmatched} import codes not in concordance), "
          f"{lines.hs6.nunique()} HS6, total imports ${lines.import_value_usd.sum()/1e9:,.0f}bn")


if __name__ == "__main__":
    main()
