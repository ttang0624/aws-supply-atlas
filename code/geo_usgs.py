"""Country production shares and HHI for mineral commodities, from USGS Mineral Commodity Summaries 2026.

Input : data/raw/bulk/usgs/MCS2026_Commodities_Data.csv (MCS 2026 data release, doi:10.5066/P1WKQ63T)
Output: data/clean/usgs_production_shares.parquet  (commodity, statistic, year, country, value, share)
        data/clean/usgs_concentration.parquet      (commodity, statistic, year, world total, HHI, top-5)

Conventions
- Uses unrounded production statistics only (drops '...: rounded', reserves and capacity rows).
- Share denominator = USGS 'World total' where given, else the sum of all rows including 'Other countries'.
- HHI (0-10,000) sums named countries only; 'Other countries' is an aggregate of unknown composition, so the
  HHI is a lower bound. The share held by 'Other countries' is reported alongside it.
- 2025 values are USGS estimates.

Run from project root:  python3 code/geo_usgs.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/raw/bulk/usgs/MCS2026_Commodities_Data.csv"
OUT = ROOT / "data/clean"


def to_num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce")


def main():
    d = pd.read_csv(SRC, encoding="latin-1", low_memory=False)
    d = d[d["Section"].str.startswith("World", na=False)]
    det = d["Statistics_detail"].fillna("")
    # Keep production series. Some are labelled without the word (e.g. 'Raw steel', 'Silicon metal'); drop
    # rounded duplicates, reserves, capacity and narrative notes (long free-text strings).
    keep = (~det.str.contains("rounded|capacity|reserve", case=False) & (det.str.len() < 80) & (det != ""))
    d = d[keep].copy()
    d["value"] = to_num(d["Value"])
    d = d.dropna(subset=["value"])
    key = ["Commodity", "Statistics_detail", "Unit", "Year"]

    world = d[d["Country"].str.startswith("World total", na=False)].groupby(key)["value"].sum().rename("world_total")
    rows = d[~d["Country"].str.startswith("World total", na=False)]
    rows = rows.groupby(key + ["Country"], as_index=False)["value"].sum()
    rows = rows.merge(world, on=key, how="left")
    rows["world_total"] = rows["world_total"].fillna(rows.groupby(key)["value"].transform("sum"))
    rows["share"] = rows["value"] / rows["world_total"]
    rows.columns = ["commodity", "statistic", "unit", "year", "country", "value", "world_total", "share"]
    rows.to_parquet(OUT / "usgs_production_shares.parquet", index=False)

    named = rows[~rows["country"].str.startswith("Other", na=False)].sort_values("share", ascending=False)
    g = named.groupby(["commodity", "statistic", "unit", "year"])
    conc = pd.DataFrame({
        "world_total": g["world_total"].first(),
        "n_countries_named": g.size(),
        "hhi_lower_bound": g["share"].apply(lambda x: ((x * 100) ** 2).sum()).round(0),
        "top1_share": g["share"].max(),
        "top5": g.apply(lambda x: "; ".join(f"{c} {v:.1%}" for c, v in zip(x["country"].head(5), x["share"].head(5))),
                        include_groups=False),
    }).reset_index()
    other = rows[rows["country"].str.startswith("Other", na=False)].groupby(
        ["commodity", "statistic", "unit", "year"])["share"].sum().rename("other_countries_share")
    conc = conc.merge(other, on=["commodity", "statistic", "unit", "year"], how="left")
    conc.to_parquet(OUT / "usgs_concentration.parquet", index=False)
    print(f"{rows['commodity'].nunique()} commodities, {len(conc)} commodity-statistic-years")


if __name__ == "__main__":
    main()
