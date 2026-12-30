"""Layer B overlay: which product nodes have firms with a documented AWS/Amazon tie.

Draws the sub-network of layer A made of (i) every node with at least one AWS-linked firm in output/firms.csv and
(ii) the nodes on their paths up to the facility. Each linked node lists its firms (grade A firms in bold).
Node fill = code fit (as in layer A); thick border = node has an AWS-linked firm.

Output: output/diagrams/layer_b_overlay.svg / .png
Run from project root:  python3 code/render_overlay.py
"""
import subprocess
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/diagrams"
FIT = {"exact": "#b7e1b0", "approximate": "#fde5a6", "poor": "#f4b6b0", "none": "#d9c7ec", "not applicable": "#e6e6e6"}
RD = dict(dtype=str, keep_default_na=False)


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def main():
    n = pd.read_csv(ROOT / "output/nodes.csv", **RD).set_index("id")
    e = pd.read_csv(ROOT / "output/edges.csv", **RD)
    f = pd.read_csv(ROOT / "output/firms.csv", **RD)
    g = nx.DiGraph()
    g.add_edges_from(zip(e.source_node, e.target_node))

    firms = {}
    for _, r in f.iterrows():
        for x in r.product_node_ids.split(";"):
            x = x.strip()
            if x in n.index:
                best = firms.setdefault(x, {})
                g0 = best.get(r.firm_canonical, "C")
                best[r.firm_canonical] = min(g0, r.evidence_grade)  # 'A' < 'B' < 'C'
    linked = set(firms)
    keep = set(linked)
    for x in linked:
        keep |= nx.descendants(g, x)
    sub = g.subgraph(keep)

    L = ['digraph G { label="Layer B overlay: product nodes with a documented AWS / Amazon supplier tie (bold = grade A)";',
         'labelloc=t; fontname="Helvetica"; fontsize=18; rankdir=LR; newrank=true; nodesep=0.1; ranksep=1.0;',
         'node [fontname="Helvetica", fontsize=9, style=filled, shape=box, margin="0.08,0.04"];',
         'edge [color="#9a9a9a", arrowsize=0.45];']
    for x in sorted(sub.nodes):
        r = n.loc[x]
        name = esc(r["name"])[:60]
        if x in firms:
            items = sorted(firms[x].items(), key=lambda t: (t[1], t[0]))
            shown = items[:10]
            lines = "<BR/>".join((f"<B>{esc(k)}</B>" if v == "A" else esc(k)) for k, v in shown)
            more = f"<BR/>+{len(items) - 10} more" if len(items) > 10 else ""
            label = f'<<B>{name}</B><BR/><FONT POINT-SIZE="8">{lines}{more}</FONT>>'
            L.append(f'"{x}" [label={label}, fillcolor="{FIT.get(r.code_fit, "#fff")}", penwidth=2.4];')
        else:
            L.append(f'"{x}" [label="{name}", fillcolor="{FIT.get(r.code_fit, "#fff")}", penwidth=0.5, fontcolor="#555555"];')
    for a, b in sorted(sub.edges):
        L.append(f'"{a}" -> "{b}";')
    L.append("}")
    OUT.mkdir(parents=True, exist_ok=True)
    d = OUT / "layer_b_overlay.dot"
    d.write_text("\n".join(L))
    for fmt in ("svg", "png"):
        subprocess.run(["dot", f"-T{fmt}", "-Gdpi=90", str(d), "-o", str(OUT / f"layer_b_overlay.{fmt}")], check=True)
    print(f"{len(linked)} linked nodes, {sub.number_of_nodes()} nodes drawn")


if __name__ == "__main__":
    main()
