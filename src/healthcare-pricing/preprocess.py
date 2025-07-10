import polars as pl
import os
from dotenv import load_dotenv

#hospital_files =  os.getenv("HOSP_CON")

hospital_files ="/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/healthcare_chicago_standardized_insurance_corrected.parquet"
# load data
df_hosp = pl.scan_parquet(hospital_files)

# 
amount_cols = ['Standard Charge|Gross', 'Standard Charge|Min', 
               'Standard Charge|Max', 'Standard Charge|Discounted Cash', 
               'Estimated Amount|Insurance','Insurance|Negotiated Dollar',
               'Insurance|Negotiated Percent']



# Recode missing to null
df_clean = df_hosp
for col in amount_cols: 
    df_clean = df_clean.with_columns(
        pl.when(
            pl.col(col) == "999999999"
        )
        .then(None)
        .otherwise(pl.col(col)))

# Ensure cols capturing numeric values are floats and stripped off
# non-numeric values       
df_clean = df_clean.with_columns([
pl.col(col)
.str.replace_all(r"[^0-9]", "")
.replace(" ", None)
.replace("", None)
.cast(pl.Float64)
.alias(col)
for col in amount_cols])


# generate new columns that capture CPT/HCPCS, MS-DRG, and APR-DRG codes
df_codes = df_clean.with_columns(
    pl.when(
        pl.col('code|1|type').str.to_lowercase().str.contains('cpt')
          | pl.col('code|1|type').str.to_lowercase().str.contains('hcpcs')
    ).then(
        pl.col('code|1')
    ).otherwise(
        pl.when(
            pl.col('code|2|type').str.to_lowercase().str.contains('cpt')
              | pl.col('code|2|type').str.to_lowercase().str.contains('hcpcs')
        ).then(
            pl.col('code|2')
        ).otherwise(
            pl.when(
                pl.col('code|3|type').str.to_lowercase().str.contains('cpt')
                  | pl.col('code|3|type').str.to_lowercase().str.contains('hcpcs')
            ).then(
                pl.col('code|3')
            ).otherwise(
                pl.when(
                    pl.col('code|4|type').str.to_lowercase().str.contains('cpt')
                      | pl.col('code|4|type').str.to_lowercase().str.contains('hcpcs')
                ).then(
                    pl.col('code|4')
                ).otherwise(
                    pl.when(
                        pl.col('code|5|type').str.to_lowercase().str.contains('cpt')
                          | pl.col('code|5|type').str.to_lowercase().str.contains('hcpcs')
                    ).then(
                        pl.col("code|5")
                    ).otherwise(
                        pl.lit(None)
                    )
                )
            )
        )
    ).alias("cpt_code")
)
df_codes = df_codes.with_columns(
    pl.when(
        pl.col('code|1|type').str.to_lowercase().str.contains('ms-drg')
    ).then(
        pl.col('code|1')
    ).otherwise(
        pl.when(
            pl.col('code|2|type').str.to_lowercase().str.contains('ms-drg')
        ).then(
            pl.col('code|2')
        ).otherwise(
            pl.when(
                pl.col('code|3|type').str.to_lowercase().str.contains('ms-drg')
            ).then(
                pl.col('code|3')
            ).otherwise(
                pl.when(
                    pl.col('code|4|type').str.to_lowercase().str.contains('ms-drg')
                ).then(
                    pl.col('code|4')
                ).otherwise(
                    pl.when(
                        pl.col('code|5|type').str.to_lowercase().str.contains('ms-drg')
                    ).then(
                        pl.col("code|5")
                    ).otherwise(
                        pl.lit(None)
                    )
                )
            )
        )
    ).alias("ms_drg_code")
)

df_codes = df_codes.with_columns(
    pl.when(
        pl.col('code|1|type').str.to_lowercase().str.contains('apr-drg')
    ).then(
        pl.col('code|1')
    ).otherwise(
        pl.when(
            pl.col('code|2|type').str.to_lowercase().str.contains('apr-drg')
        ).then(
            pl.col('code|2')
        ).otherwise(
            pl.when(
                pl.col('code|3|type').str.to_lowercase().str.contains('apr-drg')
            ).then(
                pl.col('code|3')
            ).otherwise(
                pl.when(
                    pl.col('code|4|type').str.to_lowercase().str.contains('apr-drg')
                ).then(
                    pl.col('code|4')
                ).otherwise(
                    pl.when(
                        pl.col('code|5|type').str.to_lowercase().str.contains('apr-drg')
                    ).then(
                        pl.col("code|5")
                    ).otherwise(
                        pl.lit(None)
                    )
                )
            )
        )
    ).alias("apr_drg_code")
)


output = "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/healthcare_cleaned_july10.parquet"
df_codes.sink_parquet(output, compression="gzip")