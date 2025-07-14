import polars as pl
from dotenv import load_dotenv
import os

load_dotenv()
master_file = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/healthcare_cleaned_prices.parquet"
df = pl.scan_parquet(master_file)

"""
takes in a master hospital file and cleans adds two new price columns. 
Final Rate_estimated writes in the estimated amount first if the negotiated 
dollar does not exist for that row, otherwise it calculates the price based on negotiated percent. 
Final Rate_percent instead calculates the price based on negotiated percent first, 
then takes estimated amount if that doesn't exist

dataframe [LazyDataFrame]: Master Data File

returns final_prices [DataFrame]
"""
def clean_file(dataframe):

    final_prices = dataframe.with_columns(
        pl.when(
            pl.col("Insurance|Negotiated Dollar_clean").is_null() & pl.col("Estimated Amount|Insurance_clean").is_not_null()
        )
        .then(
            pl.col("Estimated Amount|Insurance_clean")
        )
        .otherwise(
            pl.when(pl.col("Insurance|Negotiated Dollar_clean").is_null() & pl.col("Estimated Amount|Insurance_clean").is_null() & pl.col("Insurance|Negotiated Percent_clean").is_not_null())
            .then(
                pl.when(pl.col("Insurance|Negotiated Percent_clean") < 1.0)
                .then(pl.col("Insurance|Negotiated Percent_clean") * pl.col("Standard Charge|Gross_clean"))
                .otherwise((pl.col("Insurance|Negotiated Percent_clean")/100) * pl.col("Standard Charge|Gross_clean"))
            )
            .otherwise("Insurance|Negotiated Dollar_clean")
        ).alias("Final Rate_estimated")
    ).with_columns(
        pl.when(
            pl.col("Insurance|Negotiated Dollar_clean").is_null() & pl.col("Insurance|Negotiated Percent_clean").is_not_null()
        )
        .then(
            pl.when(pl.col("Insurance|Negotiated Percent_clean") < 1.0)
            .then(pl.col("Insurance|Negotiated Percent_clean") * pl.col("Standard Charge|Gross_clean"))
            .otherwise((pl.col("Insurance|Negotiated Percent_clean")/100) * pl.col("Standard Charge|Gross_clean"))
        )
        .otherwise(
            pl.when(pl.col("Insurance|Negotiated Dollar_clean").is_null() & pl.col("Estimated Amount|Insurance_clean").is_not_null() & pl.col("Insurance|Negotiated Percent_clean").is_null())
            .then(pl.col("Estimated Amount|Insurance_clean"))
            .otherwise("Insurance|Negotiated Dollar_clean")
            ).alias("Final Rate_percent")
    ).collect()

    return final_prices

"""
Takes in a masterlist of hospital price transparency data, a medical billing code, 
and the code column where the code exists and counts the occurances of 
different methodologies for that code

dataframe [LazyDataFrame]: Master List
code [list[str]]: Medical Billing Code (can be a list for grouping codes)
code_col_name [str]: Name of column the code exists in
"""
def code_occurance_lst(dataframe, code, code_col_name):

    temp_df = dataframe.select(
        [code_col_name, "Insurance|Methodology"]
    ).filter(
        pl.col(code_col_name).is_in(code)
    ).with_columns(
        pl.when(pl.col("Insurance|Methodology").is_not_null())
        .then(pl.col("Insurance|Methodology").str.to_lowercase().str.strip_chars())
        .otherwise(pl.col("Insurance|Methodology"))
        .alias("Methods")
    ).collect()


    num_occur = len(temp_df) #gets number of code occurances

    total_occur = pl.DataFrame({
        "Methods": "total codes",
        "len": num_occur
    })

    methods = temp_df.group_by("Methods").len()

    return pl.concat([methods,total_occur], how="vertical_relaxed")

"""
Creates a table of the average cost for a procedure at a given hospital based on Payer Name (Insurance)

dataframe [LazyDataFrame]: Master List
col_name [str]: Name of column where the code of interest exists
code [str]: Medical billing code of interest

returns table [Dataframe], a table of average insurance prices across hospitals 
"""
def create_hospital_insurance_table(dataframe, col_name, code, price_col_name):

    code_cols = dataframe.filter(
        pl.col(col_name) == code,
        pl.col(price_col_name) < 9_999_999
    ).collect()
    
    hospital_names = code_cols.select("hospital name").unique().to_series().to_list()

    table = []

    for hospital in hospital_names:

        hospital_code_cols = code_cols.filter(pl.col("hospital name") == hospital)

        UHC_price_lst = hospital_code_cols.filter(pl.col("Payer Name") == "UnitedHealthCare (UHC)").select(price_col_name).to_series().drop_nulls()
        Aetna_price_lst = hospital_code_cols.filter(pl.col("Payer Name") == "Aetna").select(price_col_name).to_series().drop_nulls()
        BCBS_price_lst = hospital_code_cols.filter(pl.col("Payer Name") == "Blue Cross Blue Shield (BCBS)").select(price_col_name).drop_nulls().to_series()
        Cigna_price_lst = hospital_code_cols.filter(pl.col("Payer Name") == "Cigna").select(price_col_name).drop_nulls().to_series()
        Humana_price_lst = hospital_code_cols.filter(pl.col("Payer Name") == "Humana").select(price_col_name).drop_nulls().to_series()


        if UHC_price_lst.is_null().all() and Aetna_price_lst.is_null().all() and BCBS_price_lst.is_null().all() and Cigna_price_lst.is_null().all() and Humana_price_lst.is_null().all():
            continue

        single_row = {
        f"hospital name_{code}": hospital,
        f"UHC Median Price_{code}": UHC_price_lst.median(),
        f"Aetna Median Price_{code}": Aetna_price_lst.median(),
        f"BCBS Median Price_{code}": BCBS_price_lst.median(),
        f"Cigna Median Price_{code}": Cigna_price_lst.median(),
        f"Humana Median Price_{code}": Humana_price_lst.median() 
        }

        table.append(single_row)

    return pl.DataFrame(table)


#code_lst = ["44970", "59510", "27130", "27447", "43235", "93306", "92920", "63047", "90935", "45378"]
code_lst = ["73130"]
tables = []
for code in code_lst:
    temp_df = create_hospital_insurance_table(df, "cpt_code", code, "Final Rate_percent")
    tables.append(temp_df)
code_insurance_data = pl.concat(tables, how = "horizontal")
code_insurance_data.write_csv("/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/code analysis/x-ray cpt codes.csv")

print(code_insurance_data)

