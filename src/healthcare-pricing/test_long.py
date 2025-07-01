import polars as pl

# #df = pl.read_csv('/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Files_To_Pivot/992171028_SaintMaryOfNazarethHospital_StandardCharges.csv', skip_rows = 2, has_header=True,encoding="latin1",
#                                 infer_schema_length=0, 
#                                 quote_char=None)


df_long = pl.read_parquet('/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Long Files/376000511_University-of-Illinois-Hospital-and-Clinics_standardcharges_processed.parquet')
print(df_long.head())


# df_long = df_long.with_columns(
#     pl.col("insurance_name").str.split("|").list.get(0).alias("payer name"),
#     pl.col("insurance_name").str.split("|").list.get(1).alias("plan name")
#     )



# #print(df_long[['insurance_name', 'payer name', 'plan name']])

# lst  = list(df_long['insurance_name'].unique())

# for i in lst:
#     print(i)