# Proposal: Datacenter BOM decomposition and code-mapping approach

*Draft for review, 2026-11-22. No data has been collected yet. This document sets out the structure to collect against.*

| File | What it is |
|---|---|
| [`code/spec/bom_draft.csv`](../../code/spec/bom_draft.csv) | The draft tree: 106 nodes, 175 input→user edges, candidate HS 2022 / NAICS 2022 codes |
| [`bom_tree.png`](bom_tree.png) / [`.svg`](bom_tree.svg) | Rendered tree, colored by expected code fit (`code/render_bom.py`) |
| [`code_check.csv`](code_check.csv) | Every code assignment next to its official description (`code/validate_bom.py`) |

All 237 code assignments pass validation: HS codes against the official UN HS 2022 list (5,613 subheadings), NAICS codes against the Census NAICS 2022 list. The graph is a connected DAG.

---

## 1. Decomposition

### 1.1 Levels

| Level | Definition | Example |
|---|---|---|
| **facility** | A hyperscale / AI datacenter campus | — |
| **system** | A functional subsystem of the facility | Power & electrical distribution |
| **component** | A distinct product that is bought and installed in the facility | Substation transformer, AI server, chiller |
| **intermediate** | A manufactured input to a component (or to another intermediate) | GOES, GPU, HBM, IC substrate, copper foil |
| **raw material** | The first traded form of a mined, extracted or basic material | Copper ore, acid-grade fluorspar, helium |

Edges run **input → user**, so the graph is a DAG, not a tree. Shared inputs have several parents: refined copper feeds winding wire, copper foil, copper tube and boards. Counts per level: 6 systems, 29 components, 51 intermediates, 18 raw materials.

### 1.2 The six systems and their main branches

1. **Compute.** AI accelerator servers and general-purpose CPU servers → GPU/accelerator, CPU, HBM, DRAM, SSD, motherboard, PSU → leading-edge logic wafers, memory wafers, advanced packaging, IC substrates → silicon wafers, polysilicon, photoresists, wet chemicals, specialty gases, fab tools, ABF film, copper-clad laminate → quartz, fluorspar, helium, neon, Ga/Ge/In, tantalum, tin, gold.
2. **Networking.** Switches, optical transceivers, fiber cable, copper DAC/AEC → switch ASIC, lasers/photonic ICs, optical fiber → InP/GaAs substrates → Ga/In, quartz, helium.
3. **Power and electrical (on site).** Substation and MV transformers, switchgear, UPS, batteries, diesel gensets, PDU/busway, MV/LV cable → GOES, insulating oil, bushings, copper winding wire, breakers, power semiconductors, Li-ion and lead-acid cells, engines, alternators → iron ore, copper, lithium, graphite, nickel/cobalt, lead.
4. **Cooling.** Chillers, CRAH/CRAC, cooling towers, liquid-cooling CDUs → cold plates, compressors, pumps, fans, heat exchangers, refrigerants, copper tube → copper, aluminium, rare earths, fluorspar.
5. **Building and construction.** Structural steel, concrete, fire suppression, and construction services (NAICS only) → rebar, cement, aggregates → iron ore.
6. **Grid and generation.** Transmission/substations, gas turbines, solar PV, wind, grid batteries, nuclear (SMR) → polysilicon, aluminium, steel, rare earths.

### 1.3 Boundaries (proposed)

- **How deep it goes.** Decomposition stops when a node reaches (a) a commodity with its own HS heading (ore, concentrate, refined metal, basic chemical) or (b) a point where splitting further adds no product-level distinction. That puts the depth at 3–5 levels below the facility.
- **Capital equipment of suppliers.** Included **one level only**, and only where it is a recognized chokepoint: semiconductor fab tools (HS 848620). It is not decomposed further; ASML's optics, for example, are out of scope.
- **Operating inputs are excluded.** That means electricity as a flow, natural gas fuel, water, labor and software. Generation *assets* built or contracted for the facility are in (system 6). Operating flows will be noted in `methods.md` but not mapped.
- **Services.** Construction, electrical and mechanical installation get NAICS-only nodes with no HS code. These are among the largest cost items, and their absence from trade data is part of the classification-gap finding.
- **Structure, not quantities.** This is a qualitative BOM. It has no cost or tonnage weights per node (see decision 4).
- **Generic and AI-specific nodes together.** One graph covers both conventional cloud and AI training/inference halls. AI-specific nodes (HBM, CoWoS-type packaging, 800G+ optics, CDUs and cold plates) will get an `ai_specific` flag in `nodes.csv`.

---

## 2. Code-mapping approach

### 2.1 Classifications

- **HS 2022, 6-digit**, checked against the official UN list (Comtrade H6 reference). The trade data is BACI HS22 V202601 (2022–2024).
  - *Finding already:* BACI merges some subheadings. All of heading 2710 is reported as `271000`. So transformer oil (official `271019`) can only be observed at the 4-digit level in BACI. The validator records the BACI code that carries each HS code's trade.
- **NAICS 2022, 6-digit**, checked against the Census list.
  - *Correction already made:* NAICS 333999 no longer exists; it was merged into 333998.

### 2.2 How each node gets its codes

1. **Manual assignment from code text.** This is what is in the draft: read the HS 2022 and NAICS 2022 descriptions and pick the narrowest code(s) that contain the product.
2. **Cross-check with the Census concordance.** The Census import/export concordances (HTS-10 / Schedule B → NAICS) will be aggregated to HS6 with trade-value weights. That gives, for each HS6, the share of value going to each NAICS code. Where my manual NAICS disagrees with the concordance's dominant NAICS, the conflict gets flagged in `notes`, not silently resolved.
3. **Finer national tariff lines for "poor" nodes only.** Several countries split HS6 further, and where they do it can isolate the product. Examples: US HTS-10 for transformers and static converters, and Korean, Taiwanese and Japanese national lines for memory and processors. These will be used as evidence for `code_fit` and noted, but the global geography stays on HS6 (BACI).

### 2.3 `code_fit` rubric

| Value | Meaning |
|---|---|
| **exact** | The code's scope is essentially the node. The node is plausibly ≥ ~75% of the code's trade value, e.g. HS 850423 transformers >10 MVA. |
| **approximate** | The node is a substantial, identifiable share of the code, but the code also holds other products, e.g. 847150 servers among all processing units. |
| **poor** | The node is a small or unknown share of the code, or has no code at all: a process (advanced packaging) or a new product (CDUs). |

The draft fits are **expected fits from code text only**. They will be revised with evidence: national tariff-line splits, unit values, and concordance shares.

### 2.4 Expected fit in the draft (98 non-system nodes)

| Level | exact | approximate | poor |
|---|---|---|---|
| component | 3 | 18 | 8 |
| intermediate | 5 | 29 | 17 |
| raw material | 5 | 10 | 3 |
| **total** | **13** | **57** | **28** |

**Preliminary finding:** "poor" fit clusters in exactly the inputs that define an AI datacenter.
- GPU/accelerator, CPU, HBM, leading-edge logic wafers, advanced packaging, IC substrates, ABF film
- 800G+ transceivers and lasers
- Liquid-cooling CDUs and cold plates
- UPS (same code as every static converter)

The best-classified nodes are old, heavy electrical and material goods: large transformers, GOES, solar modules, copper, cement. In short, the classification system is precise where the technology is old and vague where the buildout is newest.

---

## 3. Geography method (layer A, after the tree is approved)

- **Country level.** Exporter shares and HHI (on shares in %, 0–10,000) from BACI for the latest year (2024), with 2022–2023 shown for stability.
- **Exports vs production.** Exports are not production: assembly hubs (Mexico and Taiwan for servers) and re-exporters inflate shares. So:
  - For minerals I will use **USGS Mineral Commodity Summaries** production shares instead (latest year).
  - For a few critical poor-fit nodes (leading-edge logic, HBM, ABF substrate) I will add industry-source capacity shares, graded B, as a separate column so the two measures never mix.
- **US sub-national.** Establishments and employment by NAICS × state/county from County Business Patterns (latest year), with wages from QCEW (2024/2025). Suppressed cells are recorded as suppressed, not as zeros.
- Every figure gets a year and a source.

## 4. Evidence grading for BOM edges

| Grade | Sources for BOM edges |
|---|---|
| **A** | Standards and official technical reports: ASHRAE TC 9.9 thermal guidelines, Uptime Institute Tier standard, LBNL *US Data Center Energy Usage Report* (2024), DOE grid / large-power-transformer supply-chain assessments, IEA *Energy and AI* (2025), NREL, USGS |
| **B** | Credible trade press and engineering literature, manufacturer product documentation, published teardowns |
| **C** | Inferred from industry structure, labeled as an assumption in `notes` |

Every edge in the draft is currently ungraded. Grading happens during collection, edge by edge, with URLs and access dates.

---

## 5. Decisions needed before collection

1. **Grid and generation in scope?** *Recommend yes*, as system 6, limited to assets dedicated to or contracted by datacenters. The alternative is to keep only the on-site substation.
2. **Fab capital equipment:** stop at one node, as proposed, or decompose lithography further? *Recommend stopping.*
3. **Operating inputs** (electricity, gas, water): leave out of the BOM as proposed? *Recommend yes.*
4. **Value weights:** add an approximate capex share per system and component? This would come from public cost breakdowns, graded B/C. *Recommend yes, but after the structure is final.*
5. **National tariff lines** (US HTS-10, KR/TW/JP) to sharpen the ~10 most important poor-fit nodes? *Recommend yes.* It is cheap and directly supports the classification-gap finding.
6. **Anything missing or too deep?** Candidates I left out: dielectric immersion fluids, raised floors and cable trays, security systems, glass substrates (an emerging packaging technology), on-site fuel cells.
