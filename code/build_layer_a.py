"""Build layer A (product-level map) from the draft spec and the branch research files.

Inputs
- code/spec/bom_draft.csv                     facility / system scaffold and draft nodes
- data/raw/research/<branch>_nodes.csv        deepened nodes per branch
- data/raw/research/<branch>_edges.csv        graded evidence per edge
- data/raw/research/<branch>_producers.csv    producing firms and plant countries per node
- data/clean/*                                BACI, USGS, Census HTS-10, QCEW, CBP tables (see the geo_*.py scripts)

Outputs (output/)
- nodes.csv, edges.csv, producers.csv, geography.csv, geography_us.csv, build_report.md

Run from project root after the geo scripts:  python3 code/build_layer_a.py
"""
import json
import re
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "code/spec"
RES = ROOT / "data/raw/research"
CLEAN = ROOT / "data/clean"
OUT = ROOT / "output"
GRADE_RANK = {"A": 0, "B": 1, "C": 2}
TOP_N_COUNTRIES, TOP_N_STATES, TOP_N_COUNTIES = 10, 10, 20
report = []


def split(v):
    return [x.strip() for x in str(v).replace(",", ";").split(";") if x.strip() and str(v) != "nan"]


def digits(v):
    return re.sub(r"\D", "", v)


def hts_prefix(code, us):
    """Normalise an HTS line. Zero-padded placeholders such as 7208.00.0000 mean the whole heading or
    subheading: strip trailing zeros (not below 4 digits) until the prefix matches real lines. A 10-digit
    statistical suffix absent from 2025 data (e.g. added in the 2026 schedule) falls back to its 8-digit line."""
    d = digits(code)
    if len(d) == 10 and not us.hts10.str.startswith(d).any() and us.hts10.str.startswith(d[:8]).any():
        return d[:8]
    while len(d) > 4 and not us.hts10.str.startswith(d).any() and d.endswith("0"):
        d = d[:-1]
    return d


ALIASES = {"us": "United States", "usa": "United States", "u.s.": "United States", "united states of america": "United States",
           "uk": "United Kingdom", "korea": "South Korea", "republic of korea": "South Korea", "korea, republic of": "South Korea",
           "rep. of korea": "South Korea", "czech rep.": "Czechia", "czech republic": "Czechia", "hong kong": "China",
           "china (hong kong)": "China", "taiwan": "Taiwan", "drc": "DR Congo", "congo (kinshasa)": "DR Congo",
           "democratic republic of the congo": "DR Congo", "russia": "Russia", "russian federation": "Russia",
           "vietnam": "Vietnam", "viet nam": "Vietnam", "turkey": "Turkey", "turkiye": "Turkey", "uae": "United Arab Emirates",
           "united states": "United States", "south korea": "South Korea", "czech rep": "Czechia", "laos": "Laos",
           "lao people's dem. rep.": "Laos", "mainland china": "China", "prc": "China"}


def country_names():
    cc = pd.read_csv(ROOT / "data/raw/bulk/baci/extracted/country_codes_V202601.csv", dtype=str)
    names = {x.strip().lower(): x.strip() for x in cc.country_name.dropna()}
    # canonical spellings: aliases win over BACI's own labels (e.g. BACI 'USA', 'Rep. of Korea')
    names.update({k: v for k, v in ALIASES.items()})
    names.update({k: ALIASES[k] for k in list(names) if k in ALIASES})
    for k, v in list(names.items()):
        if v in ("USA",):
            names[k] = "United States"
        if v.lower() in ("rep. of korea", "korea, rep."):
            names[k] = "South Korea"
    return names


def std_countries(raw, names):
    """Return (';'-joined standard country names, unparsed remainder) for a free-text plant_country field."""
    if not raw:
        return "", ""
    toks = re.split(r"\s*(?:;|,|/|\band\b|\+)\s*", raw)
    keep, rest = [], []
    for t in toks:
        t0 = re.sub(r"\(.*?\)|\d+(\.\d+)?\s*%", "", t).strip(" .").lower()
        if t0 in names:
            keep.append(names[t0])
        elif t.strip():
            rest.append(t.strip())
    return ";".join(dict.fromkeys(keep)), "; ".join(rest)


def load(pattern):
    parts = []
    for f in sorted(RES.glob(pattern)):
        d = pd.read_csv(f, dtype=str).fillna("")
        d["branch"] = f.stem.rsplit("_", 1)[0]
        if "evidence_grade" in d:
            # Grading rule: Wikipedia is not a credible secondary source -> grade C, whatever the branch said
            wiki = d.get("source_url", "").str.contains("wikipedia", case=False) | d.get("notes", "").str.contains("wikipedia", case=False)
            d.loc[wiki & (d.evidence_grade != "C"), "notes"] += " | Downgraded to C at build: relies on Wikipedia"
            d.loc[wiki, "evidence_grade"] = "C"
            # Dead links (HTTP 404 in code/check_urls.py) cannot support an A/B claim
            uc = ROOT / "data/clean/url_check.csv"
            if uc.exists():
                dead = set(pd.read_csv(uc, dtype=str).query("status == '404'").url)
                m = d.source_url.isin(dead) & (d.evidence_grade != "C")
                d.loc[m, "notes"] += " | Downgraded to C at build: cited URL returned 404 (needs a replacement source)"
                d.loc[m, "evidence_grade"] = "C"
        parts.append(d)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


# ---------------------------------------------------------------- nodes
def merge_nodes():
    draft = pd.read_csv(SPEC / "bom_draft.csv", dtype=str).fillna("")
    draft["branch"] = "draft"
    draft["hts_us"] = ""
    res = load("*_nodes.csv")
    allrows = pd.concat([draft, res], ignore_index=True) if len(res) else draft
    out = []
    for nid, g in allrows.groupby("id", sort=False):
        r = g[g.branch != "draft"] if (g.branch != "draft").any() else g
        best = r.loc[r.apply(lambda x: (x != "").sum(), axis=1).idxmax()].copy()
        best["parents"] = ";".join(sorted({p for v in g["parents"] for p in split(v)}))
        notes = [best["notes"]] if best["notes"] else []
        for col in ("hs2022", "naics2022"):
            sets = sorted({tuple(sorted(split(v))) for v in r[col] if v})  # sorted: same text on every build
            if len(sets) > 1:
                notes.append(f"CONFLICT {col} between branches: " + " vs ".join("/".join(s) for s in sets))
                best[col] = ";".join(sorted({c for s in sets for c in s}))
        fits = {v for v in r["expected_fit"] if v}
        if len(fits) > 1:
            notes.append("CONFLICT code_fit between branches: " + " vs ".join(sorted(fits)))
        best["hts_us"] = ";".join(sorted({c for v in r["hts_us"] for c in split(v)}))
        best["branches"] = ";".join(sorted(set(g.branch) - {"draft"}))
        best["notes"] = " | ".join(n for n in notes if n)
        out.append(best)
    n = pd.DataFrame(out).rename(columns={"expected_fit": "code_fit"})
    # services and other nodes with no HS code at all: code_fit = "none" (not left blank)
    n.loc[(n.code_fit.isin(["", "n/a"])) & (n.hs2022 == "") & ~n.level.isin(["facility", "system"]), "code_fit"] = "none"
    n.loc[n.level.isin(["facility", "system"]), "code_fit"] = "not applicable"
    ids = set(n.id)
    for _, r in n.iterrows():
        bad = [p for p in split(r.parents) if p not in ids]
        if bad:
            report.append(f"- node `{r.id}`: unknown parent(s) {bad} (dropped)")
    n["parents"] = n.parents.apply(lambda v: ";".join(p for p in split(v) if p in ids))
    return n


def validate_codes(n):
    h6 = json.loads((ROOT / "data/raw/bulk/hs/comtrade_H6_reference.json").read_text())["results"]
    hs = {x["id"] for x in h6 if len(x["id"]) == 6 and x["id"].isdigit()}
    nx_raw = pd.read_excel(ROOT / "data/raw/bulk/naics/2-6_digit_2022_Codes.xlsx", dtype=str)
    nx_raw.columns = [c.strip() for c in nx_raw.columns]
    naics = set(nx_raw[[c for c in nx_raw.columns if "Code" in c][0]].dropna().str.strip())
    us = pd.read_parquet(CLEAN / "us_hts10_imports_2025.parquet")
    for _, r in n.iterrows():
        for c in split(r.hs2022):
            if c not in hs:
                report.append(f"- node `{r.id}`: HS `{c}` is not an HS 2022 subheading")
        for c in split(r.naics2022):
            if len(c) != 6 or c not in naics:
                report.append(f"- node `{r.id}`: NAICS `{c}` is not a 6-digit NAICS 2022 code")
        for c in split(r.hts_us):
            if len(digits(c)) == 10 and not us.hts10.str.startswith(digits(c)).any() and us.hts10.str.startswith(hts_prefix(c, us)).any():
                report.append(f"- node `{r.id}`: US HTS line `{c}` has no 2025 imports (likely a 2026 schedule line); "
                              f"fit evidence falls back to `{hts_prefix(c, us)}`")
            elif not us.hts10.str.startswith(hts_prefix(c, us)).any():
                if us.hts10.str.startswith(digits(c)[:8]).any():
                    report.append(f"- node `{r.id}`: US HTS line `{c}`: 8-digit parent exists but this 10-digit "
                                  f"line has no 2025 imports (likely a 2026 schedule line); fit evidence uses the 8-digit line")
                else:
                    report.append(f"- node `{r.id}`: US HTS line `{c}` not found in the 2025 import schedule")

    # Evidence for code_fit: what share of the node's HS6 US imports falls in the node-specific HTS lines
    hs6_tot = us.groupby("hs6").import_value_usd.sum()
    share, val = [], []
    for _, r in n.iterrows():
        pref = [hts_prefix(c, us) for c in split(r.hts_us)]
        pref = [p for p in pref if len(p) >= 8]  # only lines finer than HS6 say anything about fit
        if not pref:
            share.append(""), val.append("")
            continue
        sel = us[us.hts10.apply(lambda x: any(x.startswith(p) for p in pref))]
        denom = hs6_tot.reindex(sel.hs6.unique()).sum()
        v = sel.import_value_usd.sum()
        val.append(round(v)), share.append(round(v / denom, 3) if denom else "")
    n["us_imports_2025_hts_lines_usd"] = val
    n["hts_lines_share_of_hs6_us_imports_2025"] = share
    return n


# ---------------------------------------------------------------- edges
def build_edges(n):
    g = nx.DiGraph()
    level = n.set_index("id").level
    for _, r in n.iterrows():
        for p in split(r.parents):
            g.add_edge(r.id, p)
    ov = pd.read_csv(SPEC / "edge_overrides.csv", dtype=str).fillna("")
    ev = load("*_edges.csv")
    for _, o in ov.iterrows():
        if not g.has_edge(o.source_node, o.target_node):
            report.append(f"- override `{o.source_node}` -> `{o.target_node}` ({o.action}) matched no link")
            continue
        g.remove_edge(o.source_node, o.target_node)
        if o.action == "rewire":
            g.add_edge(o.new_source, o.target_node)
            if len(ev):
                m = (ev.source_node == o.source_node) & (ev.target_node == o.target_node)
                ev.loc[m, "notes"] += f" | Re-pointed from `{o.source_node}` (lumped node split): {o.reason}"
                ev.loc[m, "source_node"] = o.new_source
            report.append(f"- link `{o.source_node}` -> `{o.target_node}` re-pointed to `{o.new_source}`")
        else:
            report.append(f"- link `{o.source_node}` -> `{o.target_node}` removed: {o.reason[:100]}")
    removed = set(zip(ov[ov.action == "remove"].source_node, ov[ov.action == "remove"].target_node))
    if len(ev):
        ev = ev[[(a, b) not in removed for a, b in zip(ev.source_node, ev.target_node)]]
    # retired umbrella / lumped nodes: drop any links still attached (should be none after rewires)
    for _, o in pd.read_csv(SPEC / "node_overrides.csv", dtype=str).fillna("").iterrows():
        if o.node_id in g:
            left = list(g.in_edges(o.node_id)) + list(g.out_edges(o.node_id))
            if left:
                report.append(f"- retired node `{o.node_id}` still had links {left} (dropped)")
            g.remove_node(o.node_id)
    level = level[[i in g for i in level.index]]
    # A graded evidence row is itself a declaration of the link: add it when both nodes exist
    if len(ev):
        for _, x in ev.iterrows():
            if x.source_node in level.index and x.target_node in level.index and not g.has_edge(x.source_node, x.target_node):
                g.add_edge(x.source_node, x.target_node)
                report.append(f"- link `{x.source_node}` -> `{x.target_node}` added from {x.branch} evidence (not in node parents)")
    rows = []
    for u, v in g.edges():
        taxonomy = level.get(v) in ("system", "facility")
        e = ev[(ev.source_node == u) & (ev.target_node == v)] if len(ev) else pd.DataFrame()
        if len(e):
            e = e.assign(rk=e.evidence_grade.str.strip().str.upper().map(GRADE_RANK).fillna(9)).sort_values("rk")
            b = e.iloc[0]
            extra = [f"also {x.evidence_grade}: {x.source_url}" for _, x in e.iloc[1:].iterrows() if x.source_url]
            rows.append(dict(source_node=u, target_node=v, relation="input to", evidence_grade=b.evidence_grade.strip().upper(),
                             source_url=b.source_url, source_title=b.source_title, source_publisher=b.source_publisher,
                             source_date=b.source_date, access_date=b.access_date,
                             notes=" | ".join([x for x in [b.notes] + extra if x])))
        else:
            rows.append(dict(source_node=u, target_node=v,
                             relation="part of (taxonomy)" if taxonomy else "input to",
                             evidence_grade="taxonomy" if taxonomy else "UNGRADED",
                             source_url="", source_title="", source_publisher="", source_date="", access_date="",
                             notes="Classification of a component into a facility system (by construction)" if taxonomy
                             else "No evidence row returned for this edge"))
    # evidence rows for edges not declared in any node's parents
    if len(ev):
        known = set(g.edges())
        for _, x in ev.iterrows():
            if (x.source_node, x.target_node) not in known:
                report.append(f"- evidence row `{x.source_node}` -> `{x.target_node}` ({x.branch}) has no matching parent link (dropped)")
    e = pd.DataFrame(rows)
    if not nx.is_directed_acyclic_graph(g):
        report.append(f"- CYCLE in graph: {nx.find_cycle(g)}")
    return e


# ---------------------------------------------------------------- geography
def country_geography(n, prod):
    conc = pd.read_parquet(CLEAN / "baci_concentration.parquet")
    sh = pd.read_parquet(CLEAN / "baci_exporter_shares.parquet")
    latest = int(sh.year.max())
    sh, conc = sh[sh.year == latest], conc[conc.year == latest].set_index("hs6")
    rows = []
    for _, r in n.iterrows():
        for code in split(r.hs2022):
            k = code if code in conc.index else code[:4] + "00"
            if k not in conc.index:
                continue
            top = sh[sh.hs6 == k].nlargest(TOP_N_COUNTRIES, "share")
            for rank, (_, t) in enumerate(top.iterrows(), 1):
                rows.append(dict(node_id=r.id, node_name=r["name"], measure="exports (proxy for production)",
                                 product_or_series=f"HS {k}" + (f" (BACI aggregate of {code})" if k != code else ""),
                                 code_fit=r.code_fit, year=latest, rank=rank, country=t.exporter_iso3,
                                 country_name=t.exporter_name, share=round(t.share, 4),
                                 value=round(t.export_value_kusd * 1000), unit="USD",
                                 hhi=conc.loc[k, "hhi"], world_total=round(conc.loc[k, "world_exports_kusd"] * 1000),
                                 data_source="CEPII BACI HS22 V202601", notes=""))
    um = pd.read_csv(SPEC / "usgs_map.csv", dtype=str).fillna("")
    us_sh = pd.read_parquet(CLEAN / "usgs_production_shares.parquet")
    us_c = pd.read_parquet(CLEAN / "usgs_concentration.parquet")
    for _, m in um[um.node_id.isin(n.id) & (um.usgs_commodity != "")].iterrows():
        s = us_sh[(us_sh.commodity == m.usgs_commodity) & (us_sh.statistic == m.usgs_statistic)]
        if s.empty:
            report.append(f"- USGS series not found for `{m.node_id}`: {m.usgs_commodity} / {m.usgs_statistic}")
            continue
        y = s.year.astype(int).max()
        s = s[s.year.astype(int) == y]
        c = us_c[(us_c.commodity == m.usgs_commodity) & (us_c.statistic == m.usgs_statistic) & (us_c.year.astype(int) == y)].iloc[0]
        for rank, (_, t) in enumerate(s.nlargest(TOP_N_COUNTRIES, "share").iterrows(), 1):
            rows.append(dict(node_id=m.node_id, node_name=n.set_index("id").loc[m.node_id, "name"], measure=m.measure,
                             product_or_series=f"USGS {m.usgs_commodity}: {m.usgs_statistic}", code_fit="",
                             year=y, rank=rank, country="", country_name=t.country, share=round(t.share, 4),
                             value=t.value, unit=t.unit, hhi=c.hhi_lower_bound, world_total=t.world_total,
                             data_source="USGS Mineral Commodity Summaries 2026 (2025 = estimate)",
                             notes="HHI is a lower bound ('Other countries' aggregated). " + m.notes))
    # firm plant locations -> country presence per node (counts firms; shares only where sourced)
    if len(prod):
        p = prod[prod.node_id.isin(n.id) & (prod.plant_country_std != "")].copy()
        # one row may list several plant countries: count the firm in each
        p["plant_country"] = p.plant_country_std.str.split(";")
        p = p.explode("plant_country")
        for nid, g in p.groupby("node_id"):
            cnt = g.groupby("plant_country").firm.nunique().sort_values(ascending=False)
            for rank, (ctry, k) in enumerate(cnt.items(), 1):
                firms = "; ".join(sorted(g[g.plant_country == ctry].firm.unique()))
                rows.append(dict(node_id=nid, node_name=n.set_index("id").loc[nid, "name"],
                                 measure="producer plant locations (firm count)", product_or_series="producers.csv",
                                 code_fit="", year="", rank=rank, country="", country_name=ctry, share="", value=k,
                                 unit="firms with plants", hhi="", world_total="", data_source="producers.csv (graded sources)",
                                 notes=f"Firms: {firms}"))
    return pd.DataFrame(rows)


def us_geography(n):
    """Primary measure: QCEW 2025 establishment counts (published even where employment is suppressed).
    Employment and wages shown only where disclosed. CBP 2023 establishments added as a cross-check
    (CBP withholds counties with <3 establishments, so it covers far fewer counties)."""
    rows = []
    q = pd.read_parquet(CLEAN / "us_qcew_2025.parquet")
    q = q.assign(estabs=pd.to_numeric(q.annual_avg_estabs), emp=pd.to_numeric(q.annual_avg_emplvl))
    cbp = pd.read_parquet(CLEAN / "us_cbp_2023.parquet")
    cbp = cbp.assign(ESTAB=pd.to_numeric(cbp.ESTAB), fips=cbp.state + cbp.county)
    for _, r in n.iterrows():
        for code in split(r.naics2022):
            qq = q[q.naics2022 == code]
            if qq.empty:
                continue
            cb = cbp[cbp.naics2022 == code]
            for lvl, top_n in (("state", TOP_N_STATES), ("county", TOP_N_COUNTIES)):
                x = qq[qq.level == lvl].copy()
                total = x.estabs.sum()
                if lvl == "state":
                    cbx = cb.groupby("state").ESTAB.sum()
                    x["cbp"] = x.area_fips.str[:2].map(cbx)
                else:
                    x["cbp"] = x.area_fips.map(cb.groupby("fips").ESTAB.sum())  # sum over 2017 codes
                    x["cbp_emp"] = x.area_fips.map(cb.assign(EMP=pd.to_numeric(cb.EMP)).groupby("fips").EMP.sum())
                    x = x[~x.area_fips.str.endswith("999")]  # 'Unknown or undefined' county; kept in state totals
                # Establishment counts favour places with many small units; also keep the largest employers
                # (QCEW employment where disclosed, else CBP 2023 employment) so big single plants are not missed.
                if lvl == "county":
                    x["emp_any"] = x.emp.where(x.disclosure_code != "N").fillna(x.cbp_emp)
                    keep = set(x.nlargest(top_n, "estabs").index) | set(x.nlargest(top_n, "emp_any").index)
                    x = x.loc[sorted(keep, key=lambda i: -x.loc[i, "estabs"])]
                    ranked = x
                else:
                    ranked = x.nlargest(top_n, "estabs")
                for rank, (_, t) in enumerate(ranked.iterrows(), 1):
                    supp = t.disclosure_code == "N"
                    rows.append(dict(node_id=r.id, node_name=r["name"], naics2022=code, geo_level=lvl, rank=rank,
                                     area_fips=t.area_fips, area=t.area_title,
                                     qcew_estabs_2025=int(t.estabs), share_of_us_estabs=round(t.estabs / total, 4) if total else "",
                                     qcew_employment_2025="suppressed" if supp else int(t.emp),
                                     qcew_wages_2025_usd="suppressed" if supp else t.total_annual_wages,
                                     cbp_estab_2023="" if pd.isna(t.cbp) else int(t.cbp),
                                     cbp_employment_2023="" if lvl == "state" or pd.isna(t.get("cbp_emp")) else int(t.cbp_emp),
                                     notes="NAICS industry, not the specific product; see code_fit in nodes.csv"))
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(exist_ok=True)
    n = validate_codes(merge_nodes())
    e = build_edges(n)
    retired = pd.read_csv(SPEC / "node_overrides.csv", dtype=str).fillna("")
    n = n[~n.id.isin(retired.node_id)]
    prod = load("*_producers.csv")
    for _, o in pd.read_csv(SPEC / "producer_overrides.csv", dtype=str).iterrows():
        m = (prod.node_id == o.node_id) & prod.firm.str.contains(o.firm_contains, case=False)
        prod.loc[m, "notes"] += f" | node re-pointed from `{o.node_id}`: {o.reason}"
        prod.loc[m, "node_id"] = o.new_node_id
    if len(prod):
        names = country_names()
        parsed = prod.plant_country.apply(lambda v: std_countries(v, names))
        prod["plant_country_std"] = [a for a, _ in parsed]
        prod["plant_country_unparsed"] = [b for _, b in parsed]
        unp = prod[prod.plant_country_unparsed != ""].plant_country_unparsed.value_counts()
        if len(unp):
            report.append(f"- producer plant_country text not resolved to a country (kept in plant_country_unparsed, "
                          f"excluded from country counts): {dict(unp.head(25))}")
    if len(prod) and prod.node_id.isin(retired.node_id).any():
        report.append(f"- producer rows on retired nodes dropped: {prod[prod.node_id.isin(retired.node_id)].node_id.value_counts().to_dict()}")
        prod = prod[~prod.node_id.isin(retired.node_id)]
    n["parents"] = n.id.map(e.groupby("source_node").target_node.apply(lambda x: ";".join(sorted(x)))).fillna("")
    geo = country_geography(n, prod)
    geo_us = us_geography(n)

    cols = ["id", "name", "level", "parents", "hs2022", "naics2022", "hts_us", "code_fit", "ai_specific",
            "us_imports_2025_hts_lines_usd", "hts_lines_share_of_hs6_us_imports_2025", "branches", "notes"]
    n[cols].to_csv(OUT / "nodes.csv", index=False)
    e.to_csv(OUT / "edges.csv", index=False)
    if len(prod):
        prod.to_csv(OUT / "producers.csv", index=False)
    geo.to_csv(OUT / "geography.csv", index=False)
    geo_us.to_csv(OUT / "geography_us.csv", index=False)

    lv = n.level.value_counts().to_dict()
    gr = e.evidence_grade.value_counts().to_dict()
    no_geo = sorted(set(n[~n.level.isin(["facility", "system"])].id) - set(geo.node_id))
    summary = [f"# Layer A build report", "", f"- Nodes: {len(n)} {lv}", f"- Edges: {len(e)} by grade {gr}",
               f"- Producer rows: {len(prod)}", f"- Country geography rows: {len(geo)}; US rows: {len(geo_us)}",
               f"- Nodes with no country geography yet ({len(no_geo)}): {', '.join(no_geo)}", "", "## Issues", ""]
    (OUT / "build_report.md").write_text("\n".join(summary + (report or ["None."])) + "\n")
    print("\n".join(summary[2:7]))
    print(f"{len(report)} issues -> output/build_report.md")


if __name__ == "__main__":
    main()
