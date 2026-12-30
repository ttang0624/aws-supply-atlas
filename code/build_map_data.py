"""Assemble the data file for the interactive map (output/map/data.json) from layer A and layer B outputs.

Run from project root after the layer A/B builds:  python3 code/build_map_data.py
"""
import csv
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
from build_layer_a import country_names  # noqa: E402  (same country normalisation as layer A)

O = ROOT / "output"
MAP = O / "map"
CLEAN = ROOT / "data/clean"
RD = dict(dtype=str, keep_default_na=False)
TOP_EXPORTERS = 30

# UN trade codes that differ from ISO 3166 numeric (used by the world map)
TRADE_TO_ISO = {842: 840, 251: 250, 579: 578, 699: 356, 757: 756, 490: 158}
EXTRA_NAMES = {"united states": 840, "south korea": 410, "dr congo": 180, "russia": 643, "taiwan": 158, "vietnam": 704,
               "czechia": 203, "laos": 418, "turkey": 792, "burma": 104, "myanmar": 104, "iran": 364, "bolivia": 68,
               "venezuela": 862, "tanzania": 834, "korea, north": 408, "north korea": 408, "syria": 760,
               "congo (brazzaville)": 178, "cote d'ivoire": 384, "côte d'ivoire": 384, "united kingdom": 826,
               "netherlands": 528, "uae": 784, "united arab emirates": 784, "slovakia": 703, "moldova": 498,
               "macedonia": 807, "north macedonia": 807, "kyrgyzstan": 417, "brunei": 96, "eswatini": 748,
               "china": 156, "india": 356, "france": 250, "norway": 578, "switzerland": 756}
unmatched = set()


def iso_lookup():
    cc = pd.read_csv(ROOT / "data/raw/bulk/baci/extracted/country_codes_V202601.csv", dtype=str)
    m = {r.country_name.strip().lower(): TRADE_TO_ISO.get(int(r.country_code), int(r.country_code)) for r in cc.itertuples()}
    m.update(EXTRA_NAMES)
    canon = country_names()  # free text -> canonical name
    return m, canon


def name_to_iso(name, m, canon):
    k = name.strip().lower()
    c = canon.get(k, name).strip().lower()
    v = m.get(c) or m.get(k)
    if v is None and name:
        unmatched.add(name)
    return v


def split(v):
    return [x.strip() for x in str(v).split(";") if x.strip()]


def main():
    MAP.mkdir(parents=True, exist_ok=True)
    m, canon = iso_lookup()
    n = pd.read_csv(O / "nodes.csv", **RD)
    e = pd.read_csv(O / "edges.csv", **RD)
    p = pd.read_csv(O / "producers.csv", **RD)
    f = pd.read_csv(O / "firms.csv", **RD)
    s = pd.read_csv(O / "aws_sites.csv", **RD) if (O / "aws_sites.csv").exists() else pd.DataFrame()

    g = nx.DiGraph()
    g.add_edges_from(zip(e.source_node, e.target_node))
    systems = n[n.level == "system"].id.tolist()
    sys_of = {x: [y for y in systems if y in nx.descendants(g, x) or y == x] for x in n.id}
    depth = {x: (nx.shortest_path_length(g, x, "facility") if nx.has_path(g, x, "facility") else 0) for x in n.id}

    nodes = [dict(id=r.id, name=r["name"], level=r.level, hs=r.hs2022, naics=r.naics2022, hts=r.hts_us, fit=r.code_fit,
                  ai=r.ai_specific == "yes", us_share=r.hts_lines_share_of_hs6_us_imports_2025,
                  us_val=r.us_imports_2025_hts_lines_usd, notes=r.notes[:600], sys=sys_of[r.id], depth=depth[r.id])
             for _, r in n.iterrows()]
    edges = [dict(s=r.source_node, t=r.target_node, g=r.evidence_grade, url=r.source_url, title=r.source_title[:160],
                  pub=r.source_publisher[:80], date=r.source_date, notes=r.notes[:320]) for _, r in e.iterrows()]
    prods = [dict(node=r.node_id, firm=r.firm, hq=r.firm_hq_country, plants=split(r.plant_country_std),
                  plant_raw=r.plant_country[:120], loc=r.plant_location[:160], share=r.market_share, basis=r.share_basis[:80],
                  year=r.share_year, g=r.evidence_grade, url=r.source_url, title=r.source_title[:140], notes=r.notes[:300])
             for _, r in p.iterrows()]

    # --- country geography per node
    geo = {}
    sh = pd.read_parquet(CLEAN / "baci_exporter_shares.parquet")
    yr = int(sh.year.max())
    sh = sh[sh.year == yr]
    conc = pd.read_parquet(CLEAN / "baci_concentration.parquet")
    conc = conc[conc.year == yr].set_index("hs6")
    by_hs = {k: v.nlargest(TOP_EXPORTERS, "share") for k, v in sh.groupby("hs6")}
    for _, r in n.iterrows():
        for code in split(r.hs2022):
            k = code if code in conc.index else code[:4] + "00"
            if k not in by_hs:
                continue
            rows = [[TRADE_TO_ISO.get(int(t.exporter_code), int(t.exporter_code)), t.exporter_name, round(t.share, 4),
                     round(t.export_value_kusd * 1000)] for t in by_hs[k].itertuples()]
            geo.setdefault(r.id, []).append(dict(
                kind="exports", label=f"Exports, HS {k}" + (f" (BACI aggregate of {code})" if k != code else ""),
                year=yr, hhi=int(conc.loc[k, "hhi"]), total=round(conc.loc[k, "world_exports_kusd"] * 1000), unit="USD",
                source="CEPII BACI HS22 V202601", rows=rows))
    gc = pd.read_csv(O / "geography.csv", **RD)
    for (nid, series), x in gc[~gc.measure.str.startswith("exports")].groupby(["node_id", "product_or_series"]):
        meas = x.measure.iloc[0]
        rows = [[name_to_iso(t.country_name, m, canon), t.country_name,
                 float(t.share) if t.share else None, float(t.value) if t.value else None] for t in x.itertuples()]
        if meas.startswith("producer"):
            geo.setdefault(nid, []).append(dict(kind="plants", label="Producer plant locations (firms with plants)",
                                                year=None, hhi=None, total=None, unit="firms", source="producers.csv", rows=rows))
        else:
            geo.setdefault(nid, []).append(dict(kind="production", label=f"{meas.capitalize()}: {series.replace('USGS ', '')}",
                                                year=int(x.year.iloc[0]), hhi=int(float(x.hhi.iloc[0])) if x.hhi.iloc[0] else None,
                                                total=float(x.world_total.iloc[0]) if x.world_total.iloc[0] else None,
                                                unit=x.unit.iloc[0], source=x.data_source.iloc[0], rows=rows))

    # --- US counties and states (QCEW 2025 establishment counts; employment where disclosed)
    q = pd.read_parquet(CLEAN / "us_qcew_2025.parquet")
    naics_in_map = {c for v in n.naics2022 for c in split(v)}
    q = q[q.naics2022.isin(naics_in_map)]
    us = {}
    for code, x in q.groupby("naics2022"):
        cty = x[(x.level == "county") & ~x.area_fips.str.endswith("999")]
        st = x[x.level == "state"]
        us[code] = dict(
            county=[[t.area_fips, int(t.annual_avg_estabs), None if t.disclosure_code == "N" else int(t.annual_avg_emplvl)]
                    for t in cty.itertuples() if int(t.annual_avg_estabs) > 0],
            state=[[t.area_fips[:2], int(t.annual_avg_estabs), None if t.disclosure_code == "N" else int(t.annual_avg_emplvl)]
                   for t in st.itertuples() if int(t.annual_avg_estabs) > 0])
    nx_raw = pd.read_excel(ROOT / "data/raw/bulk/naics/2-6_digit_2022_Codes.xlsx", dtype=str)
    nx_raw.columns = [c.strip() for c in nx_raw.columns]
    cc_, tc_ = [c for c in nx_raw.columns if "Code" in c][0], [c for c in nx_raw.columns if "Title" in c][0]
    titles = {str(a).strip(): str(b).strip().rstrip("T").strip() for a, b in zip(nx_raw[cc_], nx_raw[tc_])}
    naics_titles = {c: titles.get(c, "") for c in sorted(naics_in_map)}

    firms = [dict(firm=r.firm_canonical, parent=r.parent_group, country=r.firm_country, nodes=split(r.product_node_ids),
                  type=r.link_type, aws=r.aws_product_or_site[:160], detail=r.relationship_detail[:400], period=r.period,
                  g=r.evidence_grade, url=r.source_url, title=r.source_title[:160], pub=r.source_publisher[:80],
                  date=r.source_date, layer_a=r.also_layer_a_producer_of_node, notes=r.notes[:400]) for _, r in f.iterrows()]
    sites = []
    for _, r in s.iterrows():
        sites.append(dict(id=r.site_id, name=r.site_name, campus=r.campus_or_project_name, city=r.city, county=r.county,
                          state=r.state, fips=r.county_fips.zfill(5) if r.county_fips.strip().isdigit() else "",
                          inv=r.announced_investment_usd_num, inv_once=r.investment_count_once_usd,
                          shared=r.investment_shared == "yes", period=r.investment_period[:200], date=r.announcement_date,
                          utility=r.utility[:160], power=r.power_supply_notes[:400], mw=r.capacity_mw[:80],
                          status=r.status_std, status_raw=r.status[:160], records=r.public_records[:500], g=r.evidence_grade,
                          url=r.source_url, title=r.source_title[:160], pub=r.source_publisher[:80], sdate=r.source_date,
                          notes=r.notes[:500]))
    with open(ROOT / "data/raw/sources_manifest.csv") as fh:
        manifest = [dict(dataset=r["dataset"], version=r["version_or_vintage"], url=r["url"], access=r["access_date"])
                    for r in csv.DictReader(fh)]
    meta = dict(built=str(date.today()), counts=dict(nodes=len(nodes), edges=len(edges), producers=len(prods),
                firms=len(firms), firms_distinct=f[f.parent_group != "Amazon"].firm_canonical.nunique(), sites=len(sites)),
                grades=e.evidence_grade.value_counts().to_dict(), manifest=manifest)
    data = dict(meta=meta, systems=systems, nodes=nodes, edges=edges, producers=prods, geo=geo, us=us,
                naics_titles=naics_titles, firms=firms, sites=sites)
    out = MAP / "data.json"
    out.write_text(json.dumps(data, separators=(",", ":"), default=str))
    for t in ("countries-110m.json", "counties-albers-10m.json"):
        shutil.copy(ROOT / "data/raw/bulk/topo" / t, MAP / t)
    print(f"data.json {out.stat().st_size / 1e6:.1f} MB | nodes {len(nodes)} geo {len(geo)} us-naics {len(us)} "
          f"firms {len(firms)} sites {len(sites)}")
    if unmatched:
        print("Country names not matched to a map shape:", sorted(unmatched))


if __name__ == "__main__":
    main()
