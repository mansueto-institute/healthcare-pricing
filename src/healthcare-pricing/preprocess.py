#Import necessary libraries
import polars as pl
import os
from dotenv import load_dotenv

#Optionally load environment variables from a .env file (if used for file paths or credentials)
#load_dotenv()

#Define the path to the raw hospital pricing data
#This can be replaced with os.getenv("HOSP_CON") if using environment variable
hospital_files = "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/healthcare_chicago_standardized_insurance_corrected.parquet"

#Load the Parquet file lazily using Polars for efficient processing of large data
df_hosp = pl.scan_parquet(hospital_files)

#Define the list of monetary amount columns to clean
amount_cols = [
    'Standard Charge|Gross',
    'Standard Charge|Min', 
    'Standard Charge|Max', 
    'Standard Charge|Discounted Cash', 
    'Estimated Amount|Insurance',
    'Insurance|Negotiated Dollar',
    'Insurance|Negotiated Percent'
]

#Step 1: Recode placeholder values like "999999999" to null (None) for each amount column
df_clean = df_hosp
for col in amount_cols: 
    df_clean = df_clean.with_columns(
        pl.when(
            pl.col(col) == "999999999"
        )
        .then(None)
        .otherwise(pl.col(col))
    )

#Step 2: Clean and convert amount columns to float by:
# - Stripping non-numeric characters (e.g., $, commas)
# - Replacing blanks and spaces with nulls
# - Casting to Float64 for numerical operations
df_clean = df_clean.with_columns([
    pl.col(col)
    .str.replace_all(r"[^0-9]", "")  # Remove all non-digit characters
    .replace(" ", None)              # Replace single space with None
    .replace("", None)               # Replace empty string with None
    .cast(pl.Float64)                # Convert to float
    .alias(col)                      # Retain original column name
    for col in amount_cols
])

#Step 3: Extract CPT/HCPCS codes from any of the 5 possible `code|x|type` fields
#The code checks for CPT or HCPCS in each column in order and assigns the value of the matching `code|x`
df_codes = df_clean.with_columns(
    pl.when(
        pl.col('code|1|type').str.to_lowercase().str.contains('cpt')
        | pl.col('code|1|type').str.to_lowercase().str.contains('hcpcs')
    ).then(pl.col('code|1'))
    .otherwise(
        pl.when(
            pl.col('code|2|type').str.to_lowercase().str.contains('cpt')
            | pl.col('code|2|type').str.to_lowercase().str.contains('hcpcs')
        ).then(pl.col('code|2'))
        .otherwise(
            pl.when(
                pl.col('code|3|type').str.to_lowercase().str.contains('cpt')
                | pl.col('code|3|type').str.to_lowercase().str.contains('hcpcs')
            ).then(pl.col('code|3'))
            .otherwise(
                pl.when(
                    pl.col('code|4|type').str.to_lowercase().str.contains('cpt')
                    | pl.col('code|4|type').str.to_lowercase().str.contains('hcpcs')
                ).then(pl.col('code|4'))
                .otherwise(
                    pl.when(
                        pl.col('code|5|type').str.to_lowercase().str.contains('cpt')
                        | pl.col('code|5|type').str.to_lowercase().str.contains('hcpcs')
                    ).then(pl.col("code|5"))
                    .otherwise(pl.lit(None))  # If no CPT/HCPCS found, set as null
                )
            )
        )
    ).alias("cpt_code")
)

#Step 4: Extract MS-DRG codes similarly from any of the 5 `code|x|type` fields
df_codes = df_codes.with_columns(
    pl.when(pl.col('code|1|type').str.to_lowercase().str.contains('ms-drg')).then(pl.col('code|1'))
    .otherwise(
        pl.when(pl.col('code|2|type').str.to_lowercase().str.contains('ms-drg')).then(pl.col('code|2'))
        .otherwise(
            pl.when(pl.col('code|3|type').str.to_lowercase().str.contains('ms-drg')).then(pl.col('code|3'))
            .otherwise(
                pl.when(pl.col('code|4|type').str.to_lowercase().str.contains('ms-drg')).then(pl.col('code|4'))
                .otherwise(
                    pl.when(pl.col('code|5|type').str.to_lowercase().str.contains('ms-drg')).then(pl.col("code|5"))
                    .otherwise(pl.lit(None))
                )
            )
        )
    ).alias("ms_drg_code")
)

#Step 5: Extract APR-DRG codes using same pattern
df_codes = df_codes.with_columns(
    pl.when(pl.col('code|1|type').str.to_lowercase().str.contains('apr-drg')).then(pl.col('code|1'))
    .otherwise(
        pl.when(pl.col('code|2|type').str.to_lowercase().str.contains('apr-drg')).then(pl.col('code|2'))
        .otherwise(
            pl.when(pl.col('code|3|type').str.to_lowercase().str.contains('apr-drg')).then(pl.col('code|3'))
            .otherwise(
                pl.when(pl.col('code|4|type').str.to_lowercase().str.contains('apr-drg')).then(pl.col('code|4'))
                .otherwise(
                    pl.when(pl.col('code|5|type').str.to_lowercase().str.contains('apr-drg')).then(pl.col("code|5"))
                    .otherwise(pl.lit(None))
                )
            )
        )
    ).alias("apr_drg_code")
)

#Step 6: Save the cleaned and enriched DataFrame to a compressed Parquet file for downstream analysis
output = "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/healthcare_cleaned_july10.parquet"
df_codes.sink_parquet(output, compression="gzip")
