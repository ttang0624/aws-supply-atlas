# AWS Buildout Supply Atlas

**What does an AI datacenter take to build, where does each input come from, and who supplies it to Amazon?**

This project maps the supply chain of a hyperscale / AI datacenter, from the campus down to mined raw materials, and then marks where Amazon Web Services (AWS) has documented suppliers and sites. It was built as semester research for an economic complexity project, so the unit of analysis is the product and the place, not the company as an investment.

![Products with a documented AWS supplier](output/diagrams/layer_b_overlay.png)

## What is in it

| Layer | Contents |
|---|---|
| **A. Product map** (any AI datacenter) | 558 nodes and 1,113 input-to-user links, each graded by evidence. Products carry HS 2022, NAICS 2022 and US tariff codes, plus producing countries and firms where found |
| **B. AWS overlay** | 151 documented ties to 107 outside firms, and 75 US sites in 15 states (6 of them cancelled projects) |

## Main findings

1. **Trade codes miss what makes a datacenter an AI datacenter.** 60 of 66 AI-specific inputs (91%) fit their trade code poorly, against 44% of other inputs. Advanced chip packaging and liquid-cooling units have no code of their own.
2. **Visibility depends on where a product crosses the border.** In 2025 the US imported $1.5bn under its GPU tariff line but $164bn under the line that covers servers, which can carry GPUs inside.
3. **Raw materials are highly concentrated, and exports can mislead.** China produces about 99% of primary gallium and 69% of mined rare earths, yet Vietnam is the largest exporter of rare-earth metals.
4. **Amazon's supplier warrants are a systematic paper trail.** Several suppliers disclose in SEC filings that they gave Amazon warrants that vest as it buys more, including Qualcomm, Generac, Astera Labs and Marvell.

## Explore the map

```bash
python3 -m http.server 8000 --directory output/map
```

Then open <http://localhost:8000>. Browse any product to see its codes, inputs, producers and sources, or switch to the world and US site maps.

## Repository layout

| Path | Contents |
|---|---|
| `output/nodes.csv`, `edges.csv`, `producers.csv` | The product network, its evidence, and who makes each product |
| `output/geography.csv`, `geography_us.csv` | Producing countries with concentration (HHI); US states and counties |
| `output/firms.csv`, `aws_sites.csv` | AWS supplier ties and AWS sites |
| `output/map/`, `output/diagrams/` | Interactive map and network diagrams |
| [`output/methods.md`](output/methods.md) | Definitions, grading rules, code mapping, limitations |
| [`output/gaps.md`](output/gaps.md) | What could not be verified and what would close each gap |
| `code/`, `code/spec/` | Build scripts; hand-made mappings and logged corrections |
| `data/raw/research/` | Sourced research tables the build starts from |
| `data/raw/sources_manifest.csv` | Every dataset: URL, version, access date, checksum |

## Rebuild

Needs Python 3.11+ and [Graphviz](https://graphviz.org). No API keys are needed for this part:

```bash
pip install -r requirements.txt
mkdir -p data/raw/bulk/hs
curl -L -o data/raw/bulk/hs/comtrade_H6_reference.json https://comtradeapi.un.org/files/v1/app/reference/H6.json
python3 code/build_layer_a.py && python3 code/build_layer_b.py && python3 code/list_gaps.py
python3 code/build_map_data.py && python3 code/render_network.py && python3 code/render_overlay.py
```

To rebuild from the original downloads as well, copy `.env.example` to `.env`, add your own keys, fetch the BACI archive listed in the manifest, and follow section 7 of `methods.md`.

## Limitations

- **AI-assisted research.** The draft tree, source research and code were produced with Claude under human direction. Results were spot-checked, not fully verified. Check the cited source before relying on a single row.
- **Evidence varies.** Links are graded A (official, 495), B (credible secondary, 318) or C (assumption or weak source, 294). C is not fact.
- **Coverage is uneven.** Only 224 of 551 products have named producers, and many large equipment makers do not disclose Amazon as a customer. A missing tie does not mean there is no relationship.
- **No cost weights.** The map shows what goes into what, not how much of it.
- **Snapshot.** Sources were accessed in November and December 2026.

## Data credits

Trade: CEPII BACI (Gaulier & Zignago, 2010), Etalab 2.0 licence. Minerals: USGS Mineral Commodity Summaries 2026. US industry and imports: BLS QCEW, US Census Bureau. Filings: SEC EDGAR. Base maps: Natural Earth and US Census, via world-atlas and us-atlas. Source data stays under its providers' terms. No subscription data (WRDS, FactSet, Capital IQ, Panjiva) is included.

This is independent research, not affiliated with or endorsed by Amazon.
