import polars as pl
from organize import categorize_files

hcpcs_cpt_df = categorize_files("Chicago Hospital Transparency Data", ["HCPCS", "CPT"])

hcpcs_cpt_df = (
    hcpcs_cpt_df
    .drop_nulls(["C"])
    .rename({"C": "code"})
)

deduped = hcpcs_cpt_df.unique(subset=["hospital_name", "code"], keep="first")

print(deduped)

