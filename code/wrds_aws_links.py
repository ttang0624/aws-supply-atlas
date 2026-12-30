"""Pull AWS/Amazon supplier evidence from WRDS (Columbia subscription).

1. Compustat customer segments (comp_segments_hist_daily.seg_customer): firms disclosing Amazon as a major customer
   (10-K segment note, ASC 280 >10% customers) -> data/clean/wrds_compustat_amazon_customers.csv
2. Capital IQ key developments (ciq_keydev.wrds_keydev) since 2023 whose headline names Amazon or AWS
   -> data/clean/wrds_ciq_keydev_amazon.csv
3. Capital IQ transcripts (ciq_transcripts) since 2024: earnings-call / conference components that mention AWS or
   Amazon Web Services, for companies outside software/internet -> data/clean/wrds_ciq_transcript_mentions.csv

Requires a working ~/.pgpass for WRDS (see setup). Run from project root:  python3 code/wrds_aws_links.py [step ...]
"""
import os
import sys
from pathlib import Path

import pandas as pd
import wrds
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
OUT = ROOT / "data/clean"


def compustat(db):
    q = """
    select c.gvkey, k.conm, k.sic, k.loc, c.srcdate, c.datadate, c.cnms, c.ctype, c.salecs, c.gareac, c.gareat
    from comp_segments_hist_daily.seg_customer c
    join comp.company k on k.gvkey = c.gvkey
    where c.cnms ~* 'amazon|\\mAWS\\M' and c.datadate >= '2018-01-01'
    order by k.conm, c.datadate"""
    d = db.raw_sql(q)
    d.to_csv(OUT / "wrds_compustat_amazon_customers.csv", index=False)
    print(f"Compustat: {len(d)} rows, {d.gvkey.nunique()} firms naming Amazon as a customer")


def keydev(db):
    q = """
    select k.keydevid, k.companyid, k.companyname, k.headline, k.announcedate, k.eventtype,
           left(k.situation, 600) as situation
    from ciq_keydev.wrds_keydev k
    where k.announcedate >= '2023-01-01'
      and (k.headline ~* '\\mamazon\\M|\\mAWS\\M|amazon web services')
      and k.companyname !~* '^amazon'"""
    d = db.raw_sql(q).drop_duplicates("keydevid")
    d.to_csv(OUT / "wrds_ciq_keydev_amazon.csv", index=False)
    print(f"CIQ key developments: {len(d)} events, {d.companyid.nunique()} companies")


def transcripts(db):
    # Restrict to transcripts since 2024 first (small set of ids), then text-search their components.
    q = """
    with t as (
      select d.transcriptid, d.companyid, d.companyname, d.mostimportantdateutc, d.keydeveventtypename
      from ciq_transcripts.wrds_transcript_detail d
      where d.mostimportantdateutc >= '2024-01-01'
        and d.companyname !~* '^amazon'
    )
    select t.companyid, t.companyname, t.mostimportantdateutc as call_date, t.keydeveventtypename as event_type,
           c.transcriptid, c.componentorder,
           substring(c.componenttext from greatest(1, position('AWS' in c.componenttext) - 400) for 900) as excerpt_aws,
           substring(c.componenttext from greatest(1, position('Amazon' in c.componenttext) - 400) for 900) as excerpt_amazon
    from t join ciq_transcripts.ciqtranscriptcomponent c on c.transcriptid = t.transcriptid
    where c.componenttext ~ '\\mAWS\\M|Amazon Web Services|Amazon''s data cent|Trainium|Graviton'"""
    d = db.raw_sql(q)
    d.to_csv(OUT / "wrds_ciq_transcript_mentions.csv", index=False)
    print(f"CIQ transcripts: {len(d)} components, {d.companyid.nunique()} companies")


def main():
    steps = sys.argv[1:] or ["compustat", "keydev", "transcripts"]
    db = wrds.Connection(wrds_username=os.environ["WRDS_USERNAME"], verbose=False)
    for s in steps:
        globals()[s](db)
    db.close()


if __name__ == "__main__":
    main()
