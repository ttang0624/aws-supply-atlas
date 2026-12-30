"""Check which data sources this project can reach.

Run from the project root:  python3 code/check_access.py
Reads keys from .env; never prints them. Each check makes one tiny request.
"""
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
TIMEOUT = 30


def env(name):
    v = os.getenv(name, "").strip()
    return v or None


def check_comtrade():
    key = env("COMTRADE_API_KEY")
    if not key:
        return "MISSING", "COMTRADE_API_KEY not set"
    # US exports of liquid-dielectric transformers >10 MVA (HS 850423), 2023
    r = requests.get(
        "https://comtradeapi.un.org/data/v1/get/C/A/HS",
        params={"reporterCode": 842, "period": 2023, "cmdCode": "850423", "flowCode": "X"},
        headers={"Ocp-Apim-Subscription-Key": key},
        timeout=TIMEOUT,
    )
    if r.ok and "data" in r.json():
        return "OK", f"{len(r.json()['data'])} rows returned"
    return "FAIL", f"HTTP {r.status_code}: {r.text[:120]}"


def check_census():
    key = env("CENSUS_API_KEY")
    if not key:
        return "MISSING", "CENSUS_API_KEY not set"
    # County Business Patterns: US establishments in NAICS 335311 (transformers)
    r = requests.get(
        "https://api.census.gov/data/2022/cbp",
        params={"get": "ESTAB,NAICS2017_LABEL", "for": "us:*", "NAICS2017": "335311", "key": key},
        timeout=TIMEOUT,
    )
    if r.ok and r.text.startswith("["):
        return "OK", f"CBP 2022: {r.json()[1][0]} establishments in NAICS 335311"
    return "FAIL", f"HTTP {r.status_code}: {r.text[:120]}"


def check_eia():
    key = env("EIA_API_KEY")
    if not key:
        return "MISSING", "EIA_API_KEY not set"
    r = requests.get("https://api.eia.gov/v2/electricity/", params={"api_key": key}, timeout=TIMEOUT)
    if r.ok and "response" in r.json():
        return "OK", "electricity route reachable"
    return "FAIL", f"HTTP {r.status_code}: {r.text[:120]}"


def check_bls_qcew():
    # QCEW open-data slices need no key
    r = requests.get("https://data.bls.gov/cew/data/api/2024/1/industry/335311.csv", timeout=TIMEOUT,
                     headers={"User-Agent": "datacenter-supply-chain-research/1.0"})
    if r.ok and "area_fips" in r.text[:200]:
        return "OK", f"{r.text.count(chr(10)) - 1} area rows for NAICS 335311, 2024Q1"
    return "FAIL", f"HTTP {r.status_code}"


def check_bls_api():
    key = env("BLS_API_KEY")
    if not key:
        return "MISSING", "BLS_API_KEY not set (optional)"
    r = requests.post(
        "https://api.bls.gov/publicAPI/v2/timeseries/data/",
        json={"seriesid": ["CES0000000001"], "registrationkey": key, "latest": True},
        timeout=TIMEOUT,
    )
    if r.ok and r.json().get("status") == "REQUEST_SUCCEEDED":
        return "OK", "time-series API accepted key"
    return "FAIL", f"{r.json().get('status')}: {r.json().get('message')}"


def check_sec():
    ua = env("SEC_USER_AGENT")
    if not ua or "@" not in ua:
        return "MISSING", "SEC_USER_AGENT not set (needs a contact email)"
    r = requests.get("https://data.sec.gov/submissions/CIK0001018724.json",
                     headers={"User-Agent": ua}, timeout=TIMEOUT)
    if r.ok:
        return "OK", f"Amazon submissions: {r.json().get('name')}"
    return "FAIL", f"HTTP {r.status_code}"


def check_wrds():
    user = env("WRDS_USERNAME")
    if not user:
        return "MISSING", "WRDS_USERNAME not set (optional)"
    try:
        import wrds  # noqa: F401
    except ImportError:
        return "FAIL", "username set but `wrds` package not installed (pip install wrds)"
    pgpass = Path.home() / ".pgpass"
    if not pgpass.exists() or "wrds" not in pgpass.read_text():
        return "FAIL", "no WRDS entry in ~/.pgpass - run the one-time login (see setup notes)"
    return "OK", "package installed and ~/.pgpass present (connection not tested)"


def check_public(name, url):
    try:
        r = requests.head(url, timeout=TIMEOUT, allow_redirects=True,
                          headers={"User-Agent": "Mozilla/5.0 research-script"})
        if r.status_code == 403:
            return "MANUAL", "site blocks scripts - download by hand into data/raw/bulk/"
        return ("OK", "reachable") if r.status_code < 400 else ("FAIL", f"HTTP {r.status_code}")
    except requests.RequestException as e:
        return "FAIL", type(e).__name__


CHECKS = [
    ("UN Comtrade API", check_comtrade),
    ("US Census API (trade + CBP)", check_census),
    ("EIA API", check_eia),
    ("BLS QCEW open data", check_bls_qcew),
    ("BLS time-series API", check_bls_api),
    ("SEC EDGAR", check_sec),
    ("WRDS", check_wrds),
    ("CEPII BACI site", lambda: check_public("BACI", "https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37")),
    ("Harvard Dataverse", lambda: check_public("Dataverse", "https://dataverse.harvard.edu/")),
    ("USGS Mineral Commodity Summaries", lambda: check_public("USGS", "https://www.usgs.gov/centers/national-minerals-information-center/mineral-commodity-summaries")),
    ("LBNL Queued Up", lambda: check_public("LBNL", "https://emp.lbl.gov/queues")),
    ("UN Stats HS concordances", lambda: check_public("UNSD", "https://unstats.un.org/unsd/classifications/Econ")),
]


def main():
    width = max(len(n) for n, _ in CHECKS)
    bad = 0
    for name, fn in CHECKS:
        try:
            status, msg = fn()
        except Exception as e:  # network errors etc.
            status, msg = "FAIL", f"{type(e).__name__}: {e}"[:140]
        bad += status == "FAIL"
        print(f"{name:<{width}}  {status:<7}  {msg}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
