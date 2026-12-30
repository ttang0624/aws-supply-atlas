"""Render the layer-A input network from output/nodes.csv and output/edges.csv (graphviz).

Writes output/diagrams/:
  full_network.svg          every node and link (zoomable; too dense for print)
  <system>.svg / .png       one diagram per facility system: the system and everything upstream of it
Encoding: fill = code_fit; shape = level; thick border = AI-specific; edge style = evidence grade
(solid A, dashed B, dotted C). Edges point from input to user, raw materials on the left.

Run from project root:  python3 code/render_network.py
"""
import subprocess
from pathlib import Path

import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/diagrams"
FIT = {"exact": "#b7e1b0", "approximate": "#fde5a6", "poor": "#f4b6b0", "none": "#d9c7ec", "not applicable": "#e6e6e6"}
SHAPE = {"facility": "doubleoctagon", "system": "box3d", "component": "box", "intermediate": "box", "raw material": "ellipse"}
EDGE = {"A": 'style=solid, color="#3d3d3d"', "B": 'style=dashed, color="#6b6b6b"',
        "C": 'style=dotted, color="#9a9a9a"', "taxonomy": 'style=solid, color="#c8c8c8"'}


def esc(s):
    return str(s).replace("\\", "\\\\").replace('"', '\\"')


def dot(nodes, edges, title):
    L = [f'digraph G {{ label="{esc(title)}"; labelloc=t; fontname="Helvetica"; fontsize=18;',
         'rankdir=LR; newrank=true; nodesep=0.08; ranksep=0.9; splines=true; overlap=false;',
         'node [fontname="Helvetica", fontsize=9, style=filled, penwidth=0.6, margin="0.06,0.03"];',
         'edge [arrowsize=0.45, penwidth=0.7];']
    for _, r in nodes.iterrows():
        hs = r.hs2022.replace(";", ", ")
        label = esc(r["name"]) + (f"\\nHS {hs}" if hs else "")
        style = "filled,rounded" if r.level == "intermediate" else "filled"
        pen = "2.4" if r.ai_specific == "yes" else "0.6"
        L.append(f'"{r.id}" [label="{label}", shape={SHAPE.get(r.level, "box")}, style="{style}", '
                 f'fillcolor="{FIT.get(r.code_fit, "#ffffff")}", penwidth={pen}];')
    for _, e in edges.iterrows():
        L.append(f'"{e.source_node}" -> "{e.target_node}" [{EDGE.get(e.evidence_grade, "color=red")}];')
    L.append('subgraph cluster_legend { label="Legend"; fontsize=10; style=rounded; color="#bbbbbb";')
    for k, c in FIT.items():
        L.append(f'"lg_{k}" [label="code fit: {k}", shape=box, fillcolor="{c}"];')
    L.append('"lg_ai" [label="AI-specific (thick border)", shape=box, fillcolor="white", penwidth=2.4];')
    L.append('"lg_a" [label="grade A", shape=plaintext, style=""]; "lg_b" [label="grade B", shape=plaintext, style=""];'
             '"lg_c" [label="grade C", shape=plaintext, style=""]; "lg_a2" [label="", shape=point]; '
             '"lg_b2" [label="", shape=point]; "lg_c2" [label="", shape=point];')
    L += [f'"lg_{k}" -> "lg_{k}2" [{EDGE[k.upper()]}];' for k in "abc"]
    L.append("} }")
    return "\n".join(L)


def render(text, stem, fmts=("svg", "png")):
    f = OUT / f"{stem}.dot"
    f.write_text(text)
    for fmt in fmts:
        subprocess.run(["dot", f"-T{fmt}", "-Gdpi=90", str(f), "-o", str(OUT / f"{stem}.{fmt}")], check=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    n = pd.read_csv(ROOT / "output/nodes.csv", dtype=str, keep_default_na=False)
    e = pd.read_csv(ROOT / "output/edges.csv", dtype=str, keep_default_na=False)
    g = nx.DiGraph()
    g.add_edges_from(zip(e.source_node, e.target_node))
    render(dot(n, e, "Hyperscale / AI datacenter: full input network (layer A)"), "full_network", ("svg",))
    for _, s in n[n.level == "system"].iterrows():
        keep = nx.ancestors(g, s.id) | {s.id}
        sub_n = n[n.id.isin(keep)]
        sub_e = e[e.source_node.isin(keep) & e.target_node.isin(keep)]
        render(dot(sub_n, sub_e, f"{s['name']}: {len(sub_n) - 1} upstream nodes"), s.id)
        print(f"{s.id}: {len(sub_n)} nodes, {len(sub_e)} links")


if __name__ == "__main__":
    main()
