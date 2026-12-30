"""Machine-generated gap inventory for layer A. Writes output/gaps_detail.csv (one row per gap item).

Gap types
- edge_grade_C        link supported only by inference or by Wikipedia (needs an A/B source)
- no_producers        component/intermediate node with no producer firm rows
- no_plant_country    producer rows with no resolvable plant country
- poor_fit_no_plants  poor-fit node whose only country evidence is a coarse HS code (no plant locations)
- no_country_data     node with no country geography of any kind
- us_data_missing     NAICS codes with no QCEW slice published

Run from project root after build_layer_a.py:  python3 code/list_gaps.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
O = ROOT / "output"


def main():
    rd = dict(dtype=str, keep_default_na=False)
    n, e, p, g = (pd.read_csv(O / f, **rd) for f in ("nodes.csv", "edges.csv", "producers.csv", "geography.csv"))
    name = n.set_index("id")["name"]
    rows = []
    for _, x in e[e.evidence_grade == "C"].iterrows():
        why = "relies on Wikipedia" if "Wikipedia" in x.notes else "assumption / inference"
        rows.append(("edge_grade_C", f"{x.source_node} -> {x.target_node}",
                     f"{name.get(x.source_node, '')} -> {name.get(x.target_node, '')}", why))
    inner = n[n.level.isin(["component", "intermediate"])]
    for _, x in inner[~inner.id.isin(p.node_id)].iterrows():
        rows.append(("no_producers", x.id, x["name"], f"code_fit={x.code_fit}"))
    for _, x in p[p.plant_country_std == ""].iterrows():
        rows.append(("no_plant_country", x.node_id, x.firm, x.plant_country or "blank"))
    with_plants = set(p[p.plant_country_std != ""].node_id)
    for _, x in n[(n.code_fit == "poor") & ~n.id.isin(with_plants)].iterrows():
        rows.append(("poor_fit_no_plants", x.id, x["name"], f"HS {x.hs2022 or 'none'}"))
    sub = n[~n.level.isin(["facility", "system"])]
    for _, x in sub[~sub.id.isin(g.node_id)].iterrows():
        rows.append(("no_country_data", x.id, x["name"], f"HS {x.hs2022 or 'none'}"))
    q = ROOT / "data/raw/bulk/qcew"
    for f in sorted(q.glob("2025_a_*.csv")):
        if f.stat().st_size == 0:
            rows.append(("us_data_missing", f.stem.split("_")[-1], "QCEW 2025 slice not published", ""))
    d = pd.DataFrame(rows, columns=["gap_type", "item", "description", "detail"])
    d.to_csv(O / "gaps_detail.csv", index=False)
    print(d.gap_type.value_counts().to_string())


if __name__ == "__main__":
    main()
