# Methods: mapping the hyperscale / AI datacenter supply chain

*Layer A version of 2026-11-22; layer B (AWS-specific firm links and sites, section 9) and the interactive map (section 10) added 2026-12-06; corrections and final link check 2026-12-30.*

## 1. What the map is

A directed acyclic graph of **inputs → users**, running from mined and extracted materials to a hyperscale / AI datacenter campus.

| Level | Definition | Count |
|---|---|---|
| facility | The datacenter campus | 1 |
| system | Compute, networking, on-site power, cooling, building & construction, grid & generation | 6 |
| component | A product bought and installed in the facility | 35 |
| intermediate | A manufactured input to a component or to another intermediate | 439 |
| raw material | First traded form of a mined, extracted or basic material | 77 |

- **Size:** 558 nodes and 1,113 links. The longest chain has 17 nodes: feldspar → quartz → silicon metal → trichlorosilane → polysilicon → CZ ingot → wafer → IGBT → power semiconductors → power stage → VRM → board → battery backup unit → AI server → compute → facility.
- **Shared inputs:** a node has several users where the same input feeds several products. Copper, for example, has dozens of users.

### Scope decisions (agreed 2026-11-22)

1. **Grid and generation are included** as system 6, limited to assets built or contracted for datacenters.
2. **Supplier capital equipment** (fab tools, crystal pullers, enrichment centrifuges) is included as single nodes and not decomposed further.
3. **Operating inputs are excluded:** electricity as a flow, fuel, water, labor, software.
4. **No value weights yet.** Cost shares per node are a planned addition once the structure is final.
5. **US 10-digit tariff lines** are used to sharpen code fit.

### How deep the decomposition goes

Each branch was followed until it reached one of these:
- **(a)** a mined or extracted commodity, or a basic chemical with its own HS heading;
- **(b)** a point where no available source distinguishes further.

By-product dependencies are explicit links marked `BY-PRODUCT:` in notes. Examples: gallium from alumina refining; germanium and indium from zinc smelting; cobalt mostly from copper; rhenium from molybdenum; helium from natural gas.

## 2. How the network was built

1. **Draft (106 nodes)** written by an AI model (Claude) from general engineering knowledge. The draft links were treated as hypotheses.
2. **Five branch research passes**, run by AI research agents (Claude) following a written brief, deepened and sourced the draft: semiconductors; servers & networking; power; cooling & construction; grid & raw materials. Each produced nodes, graded links and producer firms. The brief is in `code/spec/research_brief.md`, and the raw branch outputs are in `data/raw/research/`.
3. **Reconciliation** (`code/build_layer_a.py`). Duplicate nodes were merged; conflicting codes across branches were kept and flagged as `CONFLICT`. Every change to the draft is recorded with a reason:
   - [`edge_overrides.csv`](../code/spec/edge_overrides.csv): links removed because they were superseded by a deeper sourced chain or unsupported, or re-pointed from lumped nodes.
   - [`node_overrides.csv`](../code/spec/node_overrides.csv): umbrella and lumped nodes retired. Examples are `nickel_cobalt` → nickel + cobalt, `gallium_germanium` → gallium + germanium + indium, and `xfmr_oil` → mineral oil + natural ester.
   - [`producer_overrides.csv`](../code/spec/producer_overrides.csv): producer rows re-pointed after splits.

   The draft got three links wrong, and these were corrected:
   - Polysilicon is made from quartzite-derived metallurgical silicon, not high-purity quartz.
   - Optical fiber glass is deposited from SiCl4/GeCl4 vapor, not melted from quartz.
   - HBM is an input to the advanced package, not an output of it.
4. **Validation**, run on every build:
   - Every HS code checked against the official UN HS 2022 list.
   - Every NAICS code checked against Census NAICS 2022.
   - Every US tariff line checked against 2025 US import lines.
   - Graph checked to be acyclic, with every node reaching the facility.
   - Cited URLs checked to resolve (`code/check_urls.py`): of 584 cited URLs, 572 load, 3 are dead (404) and 9 block scripts or time out. Rows resting on a dead link are downgraded to C. This checks that the page exists, not that it supports the claim.

## 3. Evidence grades

| Grade | Rule |
|---|---|
| **A** | Official source: government report (DOE, USGS, NREL, LBNL, IEA, USITC, EU JRC), technical standard (IEEE, IEC, ASHRAE, JEDEC, OCP), or company filing (10-K, 20-F, annual report) |
| **B** | Credible secondary source: trade press, manufacturer documentation and datasheets, peer-reviewed or industry technical literature |
| **C** | Inference from industry structure, labeled `ASSUMPTION`; or any source relying on Wikipedia, or on a dead link, which is **automatically downgraded to C at build** |
| taxonomy | Classification of a component into one of the six systems (by construction, not an empirical claim) |

Links by grade: A 495, B 318, C 294, taxonomy 6. Each link keeps its best source in the main columns and lists additional sources in `notes`. Where sources disagree, both are recorded with `CONFLICT:`: 7 links, 63 nodes and 15 producer rows carry conflicts. Nothing was resolved silently.

## 4. Product classifications

- **HS 2022, 6-digit.** These are the codes in which world trade is observed (BACI).
- **NAICS 2022, 6-digit.** These are the industries in which US production is observed (QCEW, CBP).
- **US HTS 8/10-digit lines** (`hts_us`). These are finer US tariff lines that isolate a product inside a broad HS6 heading. Examples are GPUs (8542.31.00.40), neon (2804.29.00.20) and memory modules (8473.30.11.40). 380 nodes have one.

### `code_fit`

| Value | Meaning |
|---|---|
| exact | The product is essentially the whole HS6 |
| approximate | The product is a substantial, identifiable share of the HS6 |
| poor | The product is a small or unknown share of the HS6, or has no product code at all (processes, new products) |
| none | No HS code at all (construction services) |

### Quantitative evidence for code fit

`hts_lines_share_of_hs6_us_imports_2025` is the share of the HS6 heading's 2025 US import value that falls in the node's own 10-digit lines. Examples:
- Neon is **0.8%** of HS 280429; helium dominates that heading.
- Optical DSPs are 0.4% of HS 854231.
- Transformer mineral oil had $6.9M of imports in its own lines, under 0.05% of its headings.

Code fit across the 551 non-system nodes:

| | exact | approximate | poor | none |
|---|---|---|---|---|
| all non-system nodes | 94 | 184 | 272 | 1 |
| AI-specific nodes (66) | 0 | 6 | **60 (91%)** | 0 |
| other nodes (485) | 94 | 178 | 212 (44%) | 1 |

### Concordance between codes

- **HS6 → NAICS:** trade-weighted from the Census 2025 HTS-10 → NAICS import concordance, weighted by 2025 US import values (`data/clean/hs6_naics_weights.parquet`). NAICS codes on nodes were assigned manually and can be checked against these weights.
- **NAICS 2022 → 2017:** Census concordance. This is needed because CBP 2023 is still coded in NAICS 2017.

## 5. Geography (where each input is made)

Four complementary measures appear in `geography.csv` (country) and `geography_us.csv` (US states and counties). Every row carries its year and source.

1. **Exports, as a proxy for production.** Source: CEPII BACI HS22 V202601, **2024**, top 10 exporters per HS6 with shares and HHI (0–10,000).
   - Caveat: exports are not production. Assembly hubs (Mexico for servers) and re-exports inflate shares.
   - BACI merges a few HS subheadings, e.g. all of 2710 → 271000; the merged code used is recorded.
   - BACI reports Taiwan as "Other Asia, nes" (S19); this is relabeled TWN.
2. **Mine, refinery and smelter production** for minerals. Source: USGS Mineral Commodity Summaries 2026, **2025 estimates**, mapped to nodes in `code/spec/usgs_map.csv`.
   - HHI is a lower bound, because USGS groups small producers as "Other countries".
   - This differs sharply from trade. For rare-earth metals, Vietnam is the top exporter (38% in 2024) while China mines 69%.
3. **Producer plant locations.** Source: `producers.csv`: 779 firm rows across 224 nodes, each with plant country and location where known, market share with basis and year where sourced, an evidence grade and a URL.
   - Free-text plant countries are normalized to standard names. Regions and non-answers ("global", "fabless") are kept in `plant_country_unparsed` and excluded from counts.
   - For poor-fit nodes this is the only valid country evidence, because the HS code mixes in unrelated products.
4. **US states and counties.** Sources: BLS QCEW **2025** annual averages (NAICS 2022, private ownership), with Census CBP **2023** as a cross-check.
   - QCEW establishment counts are published even where employment is suppressed, so they cover far more counties than CBP. CBP withholds counties with fewer than 3 establishments. For transformers (335311), QCEW shows 321 counties and CBP shows 10.
   - County lists combine the top 20 by establishments with the top 20 by employment. Without the second list, large single plants would be missed, e.g. Jones County, MS: 3 establishments, ~4,000 workers.
   - These figures describe the NAICS industry, not the specific product (see `code_fit`).

## 6. Files

| File | Content |
|---|---|
| `output/nodes.csv` | id, name, level, users (`parents`), HS 2022, NAICS 2022, US HTS lines, code_fit, ai_specific, US import evidence for fit, contributing branches, notes |
| `output/edges.csv` | source → target, relation, evidence grade, source URL/title/publisher/date, access date, notes |
| `output/producers.csv` | node, firm, HQ country, plant country (raw and standardized), location, market share/basis/year, grade, source |
| `output/geography.csv` | node × measure × country: rank, share, value, HHI, year, source |
| `output/geography_us.csv` | node × NAICS × state/county: establishments, share, employment, wages (2025), CBP 2023 cross-check |
| `output/diagrams/` | full network (SVG) and one diagram per system (SVG/PNG) |
| `output/build_report.md`, `output/gaps_detail.csv` | build log of every merge decision, and the machine-generated gap inventory |
| `data/raw/sources_manifest.csv` | every downloaded dataset: URL, version, access date, license, checksum |

## 7. Reproducing

```
python3 code/check_access.py          # keys and source reachability
python3 code/geo_baci.py              # BACI export shares + HHI (all HS6)
python3 code/census_concordance.py    # HTS-10 imports + HS6->NAICS weights
python3 code/geo_usgs.py              # USGS production shares + HHI
python3 code/geo_us_county.py output/nodes.csv   # QCEW + CBP for every NAICS in the map
python3 code/build_layer_a.py         # merge, validate, write output/*.csv
python3 code/list_gaps.py             # gap inventory
python3 code/render_network.py        # diagrams
python3 code/check_urls.py            # cited URLs resolve
```

The branch research files are the one non-scripted input. They were produced by AI research agents that searched for, opened and cited web pages and documents. They were spot-checked, not fully re-verified by a person. Re-running the scripts reproduces everything downstream of them.

The agents were told to open every page they cite. One reported relying on two helper agents for producer research without re-opening all of their pages.

## 8. Known limitations

- **Exports ≠ production** for manufactured goods. Assembly and re-export hubs inflate shares; minerals use USGS production instead.
- **HS6 is too coarse for most AI-specific inputs** (91% poor fit). Country shares from BACI for those nodes describe the whole heading, not the product. The producer plant data should be preferred for them.
- **The producer table is uneven.** It covers 224 of 551 nodes. Market shares come from heterogeneous sources and bases (revenue, capacity, units), and some are researcher calculations from source figures (labeled).
- **US data is industry-level (NAICS), not product-level.** Employment is suppressed in 84% of county cells.
- **AI-assisted research.** Grades were assigned by the research agents, with automatic downgrades at build. Check the cited source before relying on any single row.
- **Grade C is substantial** (294 links). 79 of these are Wikipedia-dependent and should be upgraded with primary sources.
- **Snapshot.** The structure reflects 2024–2026 technology. Liquid cooling, co-packaged optics, hybrid bonding and glass substrates are changing fast.

## 9. Layer B: AWS-specific firm links and sites

Layer B records only ties documented for AWS / Amazon specifically, kept separate from the generic producer table of layer A.

**Firm ties (`output/firms.csv`).** 151 ties, 107 outside firms in 97 parent groups (2 further rows describe AWS's own in-house designs and are included in the 151). Grades: A 80, B 69, C 2.

| Link type | Ties | Meaning |
|---|---|---|
| utility | 28 | Utility serving an AWS site under a supply agreement or tariff |
| aws_product_supply_chain | 26 | Supplies an AWS-designed product (Trainium, Graviton, Nitro): foundry, packaging, HBM |
| direct_supplier | 23 | Sells equipment or components to AWS / Amazon |
| energy_offtake | 19 | Power purchase or nuclear supply agreement |
| other | 15 | Explained in notes (e.g. site developers, consultants) |
| equity_or_investment | 14 | Amazon holds warrants or equity, usually vesting on purchases |
| construction_contractor | 12 | Builds AWS sites |
| design_partner | 7 | Co-designs AWS products |
| contract_manufacturer | 7 | Assembles AWS hardware |

Each tie names the product nodes it maps onto (72 of the 558 layer-A nodes have at least one). Two columns connect the layers:
- `firm_in_layer_a`: whether the firm is also a generic producer anywhere in layer A.
- `also_layer_a_producer_of_node`: the nodes for which the firm is both a generic producer and a documented AWS supplier.

`firm_canonical` and `parent_group` standardize names across sources (`code/spec/firm_aliases.csv`); the original spelling is kept in `firm`.

**Sources and how they were searched.**
1. Three research passes, with the brief in `code/spec/research_brief_layer_b.md`:
   - US sites;
   - compute, networking and storage;
   - power, cooling, construction and energy.
   The same grading rules apply as in layer A: Wikipedia and dead links are downgraded to C.
2. **SEC EDGAR full-text search** (`code/sec_fts.py`).
   - Scope: every 10-K, 10-Q, 20-F, 40-F, 8-K and S-1 filed 2024-01-01 to 2026-12-06 mentioning "Amazon Web Services", "Amazon accounted for", "AWS accounted for" or Amazon's warrant vehicle "Amazon.com NV Investment Holdings".
   - Filtered to supply-side filers by SIC code: mining, construction, manufacturing, utilities, wholesale durables. That left 216 filers; 3,297 sentences were extracted.
   - Most mentions were not supply ties: firms hosting software on AWS, competitors, consumer brands selling on Amazon's retail site, former AWS executives. The genuine datacenter supply relationships either confirmed ties already found by the research passes, or added new grade-A rows: Entergy Mississippi's three supply agreements, and Vistra's 1,200 MW Comanche Peak PPA (`data/raw/research/layerb_sec_firms.csv`).
3. **WRDS (Compustat customer segments, Capital IQ transcripts and key developments)** could not be used: the WRDS login was rejected during this phase. `code/wrds_aws_links.py` is ready to run when access returns (see gaps.md).

**Amazon's warrant deals.** Amazon often receives warrants from suppliers that vest as its purchases accumulate. US-listed suppliers disclose these in SEC filings, which makes them the most systematic grade-A evidence of AWS supply relationships. They also give a dollar scale. Examples:
- Qualcomm: vests on up to $60bn of purchases.
- Generac: up to $8B of backup generators.
- Astera Labs: up to $6.5bn.
- Applied Optoelectronics: $4bn.
- Also Marvell, Fabrinet, Jabil, Flex, STMicroelectronics, Credo and Cerebras.

**Sites (`output/aws_sites.csv`).** 75 US sites in 15 states:

| Status | Sites |
|---|---|
| under construction | 18 |
| operating | 15 |
| approved | 13 |
| proposed | 13 |
| announced | 10 |
| cancelled | 6 |

Grades: A 28, B 46, C 1. Sources: Amazon announcements, state economic-development releases, regulator orders (IURC, Ohio Power Siting Board, FERC), environmental permits (NC DEQ, PA DEP, Maryland air permits) and county tax-abatement records.
- `status_std` standardizes the free-text `status`.
- An investment figure that one announcement spreads over several counties or campuses is flagged `investment_shared` and counted once in `investment_count_once_usd`.
- Statewide and county announcements can overlap (e.g. Virginia's statewide plan vs county figures), so **no national total is reported**.
- The LBNL interconnection queue file contains no record naming Amazon. Large-load interconnection is mostly not in generator queues.

## 10. Interactive map

The deliverable is an interactive page, **AWS Buildout Supply Atlas** (`output/map/index.html`, data in `output/map/data.json`, built by `code/build_map_data.py`). It has five views:
- **Products:** browse or search all 558 nodes. Each has a profile with codes and fit, an inputs → product → users chain, where it is made, who makes it, AWS-linked firms, and the source of every link.
- **World:** choropleth and ranking by exports, USGS production or producer plants, with HHI and year.
- **US sites:** AWS sites over county shading of the selected product's industry (QCEW 2025).
- **AWS links:** the layer B ledger, filterable by type, grade and system.
- **Sources:** grades, method, datasets and access dates.

Base maps are Natural Earth (world-atlas 2.0.2) and US Census cartographic boundaries (us-atlas 3.0.1). BACI's UN trade codes are converted to ISO numeric for the map: 842→840 USA, 251→250 France, 579→578 Norway, 699→356 India, 757→756 Switzerland, 490→158 Taiwan.

Regenerate after any data change:
```bash
python3 code/build_layer_a.py && python3 code/build_layer_b.py && python3 code/build_map_data.py
```
