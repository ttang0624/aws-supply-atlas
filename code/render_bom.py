"""Render the BOM input tree with graphviz.

Edges point from input to the node that uses it (input -> user), left to right
from raw materials to the facility. Fill color = code fit; shape = level.

Run from project root:  python3 code/render_bom.py [spec.csv] [out_stem]
"""
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "code/spec/bom_draft.csv"
out_stem = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output/proposal/bom_tree"

FIT = {"exact": "#b7e1b0", "approximate": "#fde5a6", "poor": "#f4b6b0", "n/a": "#e6e6e6"}
SHAPE = {"facility": "doubleoctagon", "system": "box3d", "component": "box",
         "intermediate": "box", "raw material": "ellipse"}
STYLE = {"intermediate": "filled,rounded"}


def esc(s):
    return str(s).replace('"', '\\"')


spec = pd.read_csv(spec_path, dtype=str).fillna("")
lines = ['digraph BOM {', 'rankdir=LR; newrank=true; nodesep=0.12; ranksep=1.1; splines=true;',
         'node [fontname="Helvetica", fontsize=10, style=filled, penwidth=0.6];',
         'edge [color="#8a8a8a80", arrowsize=0.5, penwidth=0.6];']
for _, r in spec.iterrows():
    codes = " / ".join(x for x in [r["hs2022"].replace(";", ", "), r["naics2022"].replace(";", ", ")] if x)
    label = esc(r["name"]) + (f"\\n{codes}" if codes else "")
    lines.append(f'"{r["id"]}" [label="{label}", shape={SHAPE[r["level"]]}, '
                 f'style="{STYLE.get(r["level"], "filled")}", fillcolor="{FIT.get(r["expected_fit"], "#ffffff")}"];')
systems = " ".join(f'"{i}"' for i in spec.loc[spec["level"] == "system", "id"])
lines.append(f"{{rank=same; {systems}}}")  # align the six systems in one column
for _, r in spec.iterrows():
    for p in [x for x in r["parents"].split(";") if x]:
        lines.append(f'"{r["id"]}" -> "{p}";')
lines.append('subgraph cluster_legend { label="Code fit"; fontname="Helvetica"; fontsize=10; style=rounded; color="#bbbbbb";')
for k, c in FIT.items():
    lines.append(f'"legend_{k}" [label="{k}", shape=box, fillcolor="{c}"];')
lines.append('}')
lines.append('}')

out_stem.parent.mkdir(parents=True, exist_ok=True)
dot_file = out_stem.with_suffix(".dot")
dot_file.write_text("\n".join(lines))
for fmt in ("svg", "png"):
    subprocess.run(["dot", f"-T{fmt}", "-Gdpi=110", str(dot_file), "-o", str(out_stem.with_suffix(f".{fmt}"))], check=True)
print("wrote", out_stem.with_suffix(".svg"), "and .png")
