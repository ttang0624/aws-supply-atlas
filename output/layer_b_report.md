# Layer B build report

- Firm ties: 151 rows, 107 outside firms (97 parent groups); grades {'A': 80, 'B': 69, 'C': 2}
- Link types: {'utility': 28, 'aws_product_supply_chain': 26, 'direct_supplier': 23, 'energy_offtake': 19, 'other': 15, 'equity_or_investment': 14, 'construction_contractor': 12, 'design_partner': 7, 'contract_manufacturer': 7}
- Layer A product nodes with at least one AWS-linked firm: 72 of 558
- AWS-linked firms that are also layer-A producers of the same node: 44 rows
- Sites: 75 rows; grades {'B': 46, 'A': 28, 'C': 1}; states 15

## Issues

- `AEP Ohio (Ohio Power Company)`: node `natural_gas` removed: Fuel for on-site fuel cells; the node is helium-bearing gas (a helium source) and fuel is outside the map's scope
- `NIPSCO Generation LLC (GenCo)`: node `natural_gas` removed: Power-plant fuel; the node is helium-bearing gas (a helium source) and fuel is outside the map's scope
- `Duke Energy Progress`: node `natural_gas` removed: Power-plant fuel; the node is helium-bearing gas (a helium source) and fuel is outside the map's scope
