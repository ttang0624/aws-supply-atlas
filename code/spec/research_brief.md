# Research brief: deepen and source one branch of the datacenter BOM

Project: a research-grade map of the supply chain of hyperscale / AI datacenters (Amazon/AWS buildout),
for an economic-complexity lab. This task is **layer A only: generic, product-level structure**. No firm-level AWS links.

The user's top priority: **be as granular as possible**. Trace each input down as far as evidence allows.

## Inputs
- Current draft tree: `code/spec/bom_draft.csv` (columns explained in its header). Edges run input -> user (`parents` = the nodes that use it).
- Official code lists for checking: HS 2022 in `data/raw/bulk/hs/comtrade_H6_reference.json` (key `results`, field `id`),
  NAICS 2022 in `data/raw/bulk/naics/2-6_digit_2022_Codes.xlsx`.

## Your job (for your assigned branch only)
1. **Deepen** every node in your branch: component -> sub-assemblies -> intermediate materials -> named chemicals/materials -> mined or extracted raw material.
   Stop only at (a) a mined/extracted commodity or basic chemical with its own HS code, or (b) when no source distinguishes further.
   Name specific materials (e.g. "XLPE insulation compound", "LiPF6 electrolyte salt", "kraft insulating paper / pressboard", "EUV photomask blanks", "CMP slurry (ceria/colloidal silica)").
   Include process-specific capital equipment one level only where it is a known chokepoint (do not decompose it).
2. **Source every edge** (input -> user). Grade:
   - **A** = official source: government report (DOE, LBNL, NREL, IEA, USGS, USITC, Census, EU JRC, national labs), technical standard (IEEE, IEC, ASHRAE, JEDEC, Uptime), or a company filing (10-K/20-F/annual report) that describes the product's composition.
   - **B** = credible secondary: trade press, manufacturer product documentation/datasheets, peer-reviewed or industry-association technical literature, or a strong documented inference.
   - **C** = inferred from industry structure. Label as an assumption in notes. Use sparingly.
   You must have actually opened the page you cite. **Never invent or guess a URL.** If you cannot open a source, grade C or leave the edge out.
   One good source can support several edges; cite it on each.
3. **Codes per node**: best HS 2022 6-digit code(s) (semicolon-separated), NAICS 2022 6-digit code(s), and where the US tariff schedule splits further, the US HTS 8/10-digit line(s) that isolate the product (from hts.usitc.gov). Give `expected_fit` = exact / approximate / poor (exact = product is most of the code's trade; approximate = substantial identifiable share; poor = small/unknown share or no code). Say in notes what else shares the code.
4. **Flag conflicts**: if sources disagree (composition, materials, which code), record both in notes with "CONFLICT:"; do not resolve silently.

## Ids
- Reuse existing ids from `bom_draft.csv` for nodes that already exist (including shared raw materials such as `cu_refined`, `aluminium`, `steel`, `iron_ore`, `fluorspar`, `quartz`, `polysilicon`, `helium`, `gallium_germanium`, `lithium`, `graphite`, `nickel_cobalt`, `rare_earths`).
- New ids: short lowercase snake_case, descriptive (e.g. `xlpe_compound`, `vacuum_interrupter`). The coordinator merges and de-duplicates.
- You may propose splitting an existing node (e.g. `nickel_cobalt` -> `nickel`, `cobalt`); say so in notes.

## Output (write exactly these two files; UTF-8 CSV, quote fields containing commas)
`data/raw/research/<branch>_nodes.csv` with header:
`id,name,level,parents,hs2022,naics2022,hts_us,expected_fit,ai_specific,notes`
  - include **all** nodes in your branch, existing (possibly with revised codes/notes) and new. `level` is one of component / intermediate / raw material.
`data/raw/research/<branch>_edges.csv` with header:
`source_node,target_node,evidence_grade,source_url,source_title,source_publisher,source_date,access_date,notes`
  - access_date = 2026-11-22. One row per edge (input -> user). Every A/B row needs a URL.

### Third output (added): who makes each node, and where
`data/raw/research/<branch>_producers.csv` with header:
`node_id,firm,firm_hq_country,plant_country,plant_location,market_share,share_basis,share_year,evidence_grade,source_url,source_title,access_date,notes`
  - For **every** component and intermediate node in your branch (and refined materials where firm-level makes sense),
    list the main producing firms: at least the top 3-5, aiming to cover most of world supply.
  - `plant_country` / `plant_location` = where the product is actually made (country; city/state/province if known;
    one row per firm-plant-country where a firm produces in several countries and it matters).
  - `market_share` as a fraction or range, with `share_basis` (revenue / capacity / units / tonnage) and `share_year`; blank if unknown.
  - Same grading rules (A = filings/government; B = credible secondary). Never invent shares or plants.
  - Prioritize nodes where trade codes fit poorly (expected_fit = poor): for those, firm plant locations are the only way to know the producing countries.
  - Do NOT add AWS/Amazon-specific supplier links here (a separate layer); if you happen to see a documented AWS/Amazon link, mention it in notes with its URL.

Validate your HS and NAICS codes against the official lists before finishing (a small Python check is fine; run python with `-I`).
Write only to your two output files. Do not edit any other project file.

## Final reply
Reply in under 250 words: node and edge counts, grade counts (A/B/C), the deepest chains you reached, the main
classification gaps found, any CONFLICTs, and what you could not source.
