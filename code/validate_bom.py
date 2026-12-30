"""Validate the draft BOM spec against official code lists.

Checks: every HS6 code exists in official HS 2022 (UN Comtrade H6 list) and
records which BACI code carries its trade (BACI merges a few subheadings), every NAICS code
exists at 6 digits in NAICS 2022 (Census), every parent id exists, no cycles.
Writes output/proposal/code_check.csv with official descriptions next to each code.

Run from project root:  python3 code/validate_bom.py
"""
import sys
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "code/spec/bom_draft.csv"
HS_OFFICIAL = ROOT / "data/raw/bulk/hs/comtrade_H6_reference.json"  # UN Comtrade HS 2022 (H6)
BACI_LIST = ROOT / "data/raw/bulk/baci/extracted/product_codes_HS22_V202601.csv"
NAICS_LIST = ROOT / "data/raw/bulk/naics/2-6_digit_2022_Codes.xlsx"
OUT = ROOT / "output/proposal/code_check.csv"


def split(v):
    return [x.strip() for x in str(v).split(";") if x.strip() and str(v) != "nan"]


def main():
    spec = pd.read_csv(SPEC, dtype=str)
    import json
    h6 = json.loads(HS_OFFICIAL.read_text())["results"]
    hs = pd.Series({x["id"]: x["text"].split(" - ", 1)[-1] for x in h6 if len(x["id"]) == 6 and x["id"].isdigit()})
    baci = set(pd.read_csv(BACI_LIST, dtype=str)["code"])

    def baci_code(c):
        return c if c in baci else (c[:4] + "00" if c[:4] + "00" in baci else "NOT IN BACI")
    nx_raw = pd.read_excel(NAICS_LIST, dtype=str)
    nx_raw.columns = [c.strip() for c in nx_raw.columns]
    code_col = [c for c in nx_raw.columns if "Code" in c][0]
    title_col = [c for c in nx_raw.columns if "Title" in c][0]
    naics = (nx_raw[[code_col, title_col]].dropna()
             .assign(**{code_col: lambda d: d[code_col].str.strip()})
             .set_index(code_col)[title_col].str.strip().str.rstrip("T").str.strip())

    errors, rows = [], []
    ids = set(spec["id"])
    if len(ids) != len(spec):
        errors.append(f"duplicate ids: {spec['id'][spec['id'].duplicated()].tolist()}")
    g = nx.DiGraph()
    for _, r in spec.iterrows():
        g.add_node(r["id"])
        for p in split(r["parents"]):
            if p not in ids:
                errors.append(f"{r['id']}: unknown parent '{p}'")
            g.add_edge(r["id"], p)  # input -> user
        for c in split(r["hs2022"]):
            ok = c in hs.index
            if not ok:
                errors.append(f"{r['id']}: HS {c} not in HS 2022")
            rows.append((r["id"], r["name"], "HS2022", c, hs.get(c, "NOT FOUND"), r["expected_fit"], baci_code(c)))
        for c in split(r["naics2022"]):
            ok = len(c) == 6 and c in naics.index
            if not ok:
                errors.append(f"{r['id']}: NAICS {c} not a 6-digit NAICS 2022 code")
            rows.append((r["id"], r["name"], "NAICS2022", c, naics.get(c, "NOT FOUND"), r["expected_fit"], ""))
    if not nx.is_directed_acyclic_graph(g):
        errors.append(f"cycle: {nx.find_cycle(g)}")
    orphans = [n for n in g if n != "facility" and not nx.has_path(g, n, "facility")]
    if orphans:
        errors.append(f"not connected to facility: {orphans}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=["node_id", "node_name", "system", "code", "official_description", "expected_fit", "baci_code"]).to_csv(OUT, index=False)
    lv = spec["level"].value_counts().to_dict()
    print(f"{len(spec)} nodes {lv}; {g.number_of_edges()} edges; {len(rows)} code assignments")
    merged = [(a, b) for a, _, sy, b, _, _, bc in rows if sy == "HS2022" and bc != b]
    if merged:
        print("HS codes carried by a merged BACI code:", merged)
    print("\n".join(errors) if errors else "All codes valid, graph is a connected DAG.")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
