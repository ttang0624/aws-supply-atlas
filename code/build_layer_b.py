"""Build layer B (AWS-specific overlay) on top of layer A.

Inputs
- data/raw/research/layerb_*_firms.csv   firm-level AWS ties (research branches + coordinator-coded SEC/WRDS evidence)
- data/raw/research/layerb_sites.csv     AWS datacenter sites
- output/nodes.csv, output/producers.csv layer A

Outputs (output/)
- firms.csv        one row per firm x tie (evidence-graded), with product nodes and a flag for whether the firm is
                   also a generic producer of that node in layer A
- aws_sites.csv    announced / operating AWS sites
- layer_b_report.md  validation log and summary
Grading rules as in layer A: Wikipedia-only rows are downgraded to C.

Run from project root:  python3 code/build_layer_b.py
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "data/raw/research"
OUT = ROOT / "output"
RD = dict(dtype=str, keep_default_na=False)
report = []


def split(v):
    return [x.strip() for x in str(v).split(";") if x.strip()]


def norm_firm(s):
    s = re.sub(r"\(.*?\)", "", s.lower())
    s = re.sub(r"\b(inc|corp|corporation|co|ltd|limited|plc|ag|sa|se|nv|llc|holdings?|group|technologies|technology|"
               r"company|international|electric|electronics)\b\.?", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def downgrade_wiki(d):
    wiki = d.source_url.str.contains("wikipedia", case=False) | d.notes.str.contains("wikipedia", case=False)
    d.loc[wiki & (d.evidence_grade != "C"), "notes"] += " | Downgraded to C at build: relies on Wikipedia"
    d.loc[wiki, "evidence_grade"] = "C"
    # Dead links (HTTP 404 in code/check_urls.py) cannot support an A/B claim
    uc = ROOT / "data/clean/url_check.csv"
    if uc.exists():
        dead = set(pd.read_csv(uc, dtype=str).query("status == '404'").url)
        m = d.source_url.isin(dead) & (d.evidence_grade != "C")
        d.loc[m, "notes"] += " | Downgraded to C at build: cited URL returned 404 (needs a replacement source)"
        d.loc[m, "evidence_grade"] = "C"
    return d


def apply_node_overrides(ties: pd.DataFrame) -> pd.DataFrame:
    """Return ties without the firm-to-node mappings listed as wrong in code/spec/firm_node_overrides.csv.

    Each removal is logged in the module-level report; the tie itself is kept with its other nodes.
    """
    for o in pd.read_csv(ROOT / "code/spec/firm_node_overrides.csv", **RD).itertuples():
        for i in ties.index[ties.firm == o.firm_as_written]:
            kept = [x for x in split(ties.at[i, "product_node_ids"]) if x != o.node_removed]
            if len(kept) < len(split(ties.at[i, "product_node_ids"])):
                ties.at[i, "product_node_ids"] = ";".join(kept)
                report.append(f"- `{o.firm_as_written}`: node `{o.node_removed}` removed: {o.reason}")
    return ties


def firms(nodes, prod):
    parts = []
    for f in sorted(RES.glob("layerb_*_firms.csv")):
        d = pd.read_csv(f, **RD)
        d["branch"] = f.stem.replace("layerb_", "").replace("_firms", "")
        parts.append(d)
    d = apply_node_overrides(downgrade_wiki(pd.concat(parts, ignore_index=True)))
    d["evidence_grade"] = d.evidence_grade.str.strip().str.upper()
    ids = set(nodes.id)
    bad = [(r.firm, x) for _, r in d.iterrows() for x in split(r.product_node_ids) if x not in ids and not x.startswith("NEW:")]
    for firm, x in bad:
        report.append(f"- `{firm}`: product node `{x}` not in layer A nodes")
    no_url = d[(d.evidence_grade.isin(["A", "B"])) & (d.source_url == "")]
    for _, r in no_url.iterrows():
        report.append(f"- `{r.firm}` ({r.branch}): grade {r.evidence_grade} without a URL -> downgraded to C")
    d.loc[no_url.index, "evidence_grade"] = "C"

    # Is the firm also a generic producer of the same node in layer A?
    pk = prod.assign(k=prod.firm.map(norm_firm))
    pset = set(zip(pk.k, pk.node_id))
    # Standard names and parent groups (code/spec/firm_aliases.csv); unlisted firms map to themselves
    al = pd.read_csv(ROOT / "code/spec/firm_aliases.csv", **RD).set_index("firm_as_written")
    d["firm_canonical"] = d.firm.map(al.firm_canonical).where(d.firm.isin(al.index), d.firm)
    d["parent_group"] = d.firm.map(al.parent_group).where(d.firm.isin(al.index), d.firm_canonical)
    d["firm_key"] = d.firm.map(norm_firm)
    d["also_layer_a_producer_of_node"] = [
        ";".join(x for x in split(r.product_node_ids) if (r.firm_key, x) in pset) for _, r in d.iterrows()]
    d["firm_in_layer_a"] = d.firm_key.isin(set(pk.k)).map({True: "yes", False: "no"})
    # duplicates across branches: same firm, same source -> keep one
    dup = d.duplicated(["firm_key", "source_url", "link_type", "aws_product_or_site"], keep="first") & (d.source_url != "")
    if dup.any():
        report.append(f"- {int(dup.sum())} duplicate firm/source/link_type rows dropped")
    d = d[~dup]
    cols = ["firm", "firm_canonical", "parent_group", "firm_country", "product_node_ids", "link_type", "aws_product_or_site", "relationship_detail", "period",
            "evidence_grade", "source_url", "source_title", "source_publisher", "source_date", "access_date",
            "firm_in_layer_a", "also_layer_a_producer_of_node", "branch", "notes"]
    return d[cols].sort_values(["evidence_grade", "firm"])


def sites():
    f = RES / "layerb_sites.csv"
    if not f.exists():
        return pd.DataFrame()
    s = downgrade_wiki(pd.read_csv(f, **RD))
    s["evidence_grade"] = s.evidence_grade.str.strip().str.upper()
    s["announced_investment_usd_num"] = pd.to_numeric(s.announced_investment_usd.str.replace(r"[,$\s]", "", regex=True),
                                                      errors="coerce")
    # One announced figure can cover several counties/campuses (marked SHARED by research). Keep it once.
    s["investment_shared"] = s.investment_period.str.contains("SHARED", case=False).map({True: "yes", False: "no"})
    grp = s.state + "|" + s.announced_investment_usd
    first = ~(s.investment_shared.eq("yes") & grp.duplicated())
    s["investment_count_once_usd"] = s.announced_investment_usd_num.where(first)
    # Standardised status (original wording kept in `status`)
    cats = ["cancelled", "operating", "under construction", "under development", "approved", "announced", "proposed"]
    s["status_std"] = s.status.str.lower().apply(lambda v: next((c for c in cats if v.startswith(c)), "other"))
    s.loc[s.status_std == "under development", "status_std"] = "under construction"
    return s


def main():
    nodes = pd.read_csv(OUT / "nodes.csv", **RD)
    prod = pd.read_csv(OUT / "producers.csv", **RD)
    fm = firms(nodes, prod)
    fm.to_csv(OUT / "firms.csv", index=False)
    st = sites()
    if len(st):
        st.to_csv(OUT / "aws_sites.csv", index=False)
    ext = fm[fm.parent_group != "Amazon"]  # AWS's own in-house designs are rows, but not supplier firms
    covered = {x for v in fm.product_node_ids for x in split(v) if not x.startswith("NEW:")}
    lines = ["# Layer B build report", "",
             f"- Firm ties: {len(fm)} rows, {ext.firm_canonical.nunique()} outside firms ({ext.parent_group.nunique()} parent groups); grades {fm.evidence_grade.value_counts().to_dict()}",
             f"- Link types: {fm.link_type.value_counts().to_dict()}",
             f"- Layer A product nodes with at least one AWS-linked firm: {len(covered)} of {len(nodes)}",
             f"- AWS-linked firms that are also layer-A producers of the same node: "
             f"{(fm.also_layer_a_producer_of_node != '').sum()} rows",
             f"- Sites: {len(st)} rows" + (f"; grades {st.evidence_grade.value_counts().to_dict()}; states "
                                           f"{st.state.nunique()}" if len(st) else ""),
             "", "## Issues", ""] + (report or ["None."])
    (OUT / "layer_b_report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[2:7]))
    print(f"{len(report)} issues -> output/layer_b_report.md")


if __name__ == "__main__":
    main()
