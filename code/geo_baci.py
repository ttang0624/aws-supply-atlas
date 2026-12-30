"""Country export structure for every HS 2022 6-digit product, from CEPII BACI.

Outputs (data/clean/):
  baci_exporter_shares.parquet : year, hs6, exporter iso3, export value (USD thousands), share of world exports
  baci_concentration.parquet   : year, hs6, world exports, n exporters, HHI (0-10,000), top-1/top-3 share, top-5 list

Notes
- BACI values are FOB, reconciled mirror flows, in thousands of current USD.
- Exports are a proxy for production location; re-exports and assembly hubs inflate shares (see methods.md).
- Run from project root:  python3 code/geo_baci.py
"""
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "data/raw/bulk/baci/BACI_HS22_V202601.zip"
OUT = ROOT / "data/clean"
YEARS = [2022, 2023, 2024]


def load_year(z, year):
    with z.open(f"BACI_HS22_Y{year}_V202601.csv") as f:
        d = pd.read_csv(f, dtype={"k": str}, usecols=["t", "i", "k", "v"])
    d["k"] = d["k"].str.zfill(6)
    return d.groupby(["t", "k", "i"], as_index=False)["v"].sum()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    z = zipfile.ZipFile(ZIP)
    with z.open("country_codes_V202601.csv") as f:
        cc = pd.read_csv(f, dtype=str)
    # BACI reports Taiwan as "Other Asia, nes" (code 490, iso3 S19), following UN Comtrade practice.
    # We relabel it TWN and keep the original label in exporter_name so the convention is traceable.
    cc.loc[cc["country_iso3"] == "S19", "country_name"] = "Taiwan (BACI: Other Asia, nes / S19)"
    cc.loc[cc["country_iso3"] == "S19", "country_iso3"] = "TWN"
    iso = cc.set_index(cc["country_code"].astype(int))["country_iso3"]
    name = cc.set_index(cc["country_code"].astype(int))["country_name"]

    shares = []
    for y in YEARS:
        d = load_year(z, y)
        d["share"] = d["v"] / d.groupby("k")["v"].transform("sum")
        shares.append(d)
        print(y, len(d), "exporter-product rows")
    s = pd.concat(shares).rename(columns={"t": "year", "k": "hs6", "i": "exporter_code", "v": "export_value_kusd"})
    s["exporter_iso3"] = s["exporter_code"].map(iso)
    s["exporter_name"] = s["exporter_code"].map(name)
    s.to_parquet(OUT / "baci_exporter_shares.parquet", index=False)

    s = s.sort_values(["year", "hs6", "share"], ascending=[True, True, False])
    g = s.groupby(["year", "hs6"])
    conc = pd.DataFrame({
        "world_exports_kusd": g["export_value_kusd"].sum(),
        "n_exporters": g.size(),
        "hhi": g["share"].apply(lambda x: ((x * 100) ** 2).sum()).round(0),
        "top1_share": g["share"].max(),
        "top3_share": g["share"].apply(lambda x: x.head(3).sum()),
        "top5": g.apply(lambda x: "; ".join(f"{c} {v:.1%}" for c, v in zip(x["exporter_iso3"].head(5), x["share"].head(5))),
                        include_groups=False),
    }).reset_index()
    conc.to_parquet(OUT / "baci_concentration.parquet", index=False)
    print(len(conc), "year-product rows written")


if __name__ == "__main__":
    main()
