# Research brief, layer B: AWS-specific links

Project: research-grade map of the supply chain of Amazon's (AWS) datacenter buildout, for an economic-complexity
lab. Layer A (done) is the generic product-level map in `output/nodes.csv` (558 product nodes with ids, names, codes)
and `output/producers.csv` (generic producers of each product). **Layer B records only links credibly tied to AWS /
Amazon specifically** — not "X makes transformers", but "X supplies (or is documented to supply) AWS / an AWS
datacenter project / an AWS-specific product such as Trainium".

## Evidence grades (strict)
- **A** = official source: Amazon/AWS filing or press release (aboutamazon.com, press.aboutamazon.com, aws.amazon.com
  blog/news), the supplier's own SEC filing / annual report / press release / earnings-call transcript naming Amazon/AWS,
  a government record (state/county economic-development announcement, tax-abatement or permit filing, utility
  commission filing, FERC / interconnection queue record, court record).
- **B** = credible secondary source (Reuters, Bloomberg, WSJ, FT, The Information, DatacenterDynamics, Data Center
  Frontier, local newspapers reporting public meetings, SemiAnalysis, TrendForce, Counterpoint), or a strong documented inference.
- **C** = inferred from industry structure; label `ASSUMPTION` in notes. Use only when explicitly useful; never as fact.
- **Wikipedia does not count** (it will be downgraded to C). Cite the primary source it cites instead.
- You must have opened every page you cite. **Never invent or guess a URL, figure or date.**
- Record conflicting figures (e.g. investment amounts, MW) with `CONFLICT:` in notes; do not resolve silently.
- access_date = today's date (2026-12-06). Record the publication date of each source.

## Mapping onto product nodes
Use ids from `output/nodes.csv` in `product_node_ids` (semicolon-separated). If a firm supplies something with no
matching node, use the closest node and say so in notes, or `NEW:<short description>`.

## Output files (UTF-8 CSV; quote fields with commas). Write only your own files.
Firm ties -> `data/raw/research/layerb_<branch>_firms.csv` with header:
`firm,firm_country,product_node_ids,link_type,aws_product_or_site,relationship_detail,period,evidence_grade,source_url,source_title,source_publisher,source_date,access_date,notes`
  - `link_type` one of: direct_supplier (sells to AWS/Amazon) | aws_product_supply_chain (supplies an AWS-designed
    product, e.g. Trainium wafers, Graviton) | design_partner | contract_manufacturer | energy_offtake (PPA / nuclear /
    utility supply agreement) | utility | construction_contractor | equity_or_investment (Amazon invests in the firm) |
    other (explain).

Sites (sites branch only) -> `data/raw/research/layerb_sites.csv` with header:
`site_id,site_name,campus_or_project_name,city,county,state,country,county_fips,announced_investment_usd,investment_period,announcement_date,utility,power_supply_notes,capacity_mw,status,public_records,evidence_grade,source_url,source_title,source_publisher,source_date,access_date,notes`
  - `public_records` = tax-abatement / PILOT agreements, rezoning or permit filings, utility tariff or PSC filings,
    interconnection queue entries (cite URLs in notes).

## Final reply
Under 250 words: counts by grade and link_type, the strongest (grade A) findings, CONFLICTs, and what you could not verify.
