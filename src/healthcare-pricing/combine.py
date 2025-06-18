import polars as pl
from organize import categorize_files

hcpcs_df = categorize_files("Chicago Hospital Transparency Data", ["HCPCS"])
cpt_df   = categorize_files("Chicago Hospital Transparency Data", ["CPT"])

hcpcs_df = (
    hcpcs_df
    .drop_nulls(["H"])
    .rename({"H": "code"})
)

cpt_df = (
    cpt_df
    .drop_nulls(["C"])
    .rename({"C": "code"})
)

combined = pl.concat([hcpcs_df, cpt_df])
deduped = combined.unique(subset=["hospital_name", "code"], keep="first")

print(deduped)

