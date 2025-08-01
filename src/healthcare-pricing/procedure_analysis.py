import polars as pl
from dotenv import load_dotenv
from typing import List, Tuple
import os

df = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/mcr_mcaid_payer_checked.parquet"
df = pl.scan_parquet(df)

def clean_file(dataframe: pl.LazyFrame) -> pl.DataFrame:
    """
    takes in a master hospital file and cleans adds two new price columns. 
    Final Rate_estimated writes in the estimated amount first if the negotiated 
    dollar does not exist for that row, otherwise it calculates the price based on negotiated percent. 
    Final Rate_percent instead calculates the price based on negotiated percent first, 
    then takes estimated amount if that doesn't exist

    dataframe [LazyDataFrame]: Master Data File

    returns final_prices [DataFrame]
    """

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

def clean_hospital_names(hospital_names: str, output_path: str) -> pl.LazyFrame:
    """
    hospital names [str]: Path to hospital name mapping file with [id, col] as the format where id is the old hospital name and col is the new hospital names
    output_path [str]: Path to where the updated hospital price transparency mastersheet will appear

    returns new_df [Lazyframe] of updated hospital price transparency mastersheet
    """
    h_names = pl.scan_csv(hospital_names)  # Use scan_csv instead of read_csv
    
    new_df = df.join(
        h_names, 
        left_on="hospital name", 
        right_on="id", 
        how="left"
    ).with_columns(
        pl.coalesce(["col", "hospital name"]).alias("hospital name 2.0")
    ).drop("col")
    
    new_df.sink_parquet(output_path)

    return new_df


def code_occurance_lst(dataframe: pl.LazyFrame, code: List[str], code_col_name: List[str]) -> pl.LazyFrame:
    """
    Takes in a masterlist of hospital price transparency data, a medical billing code, 
    and the code column where the code exists and counts the occurances of 
    different methodologies for that code

    dataframe [LazyDataFrame]: Master List
    code [list[str]]: Medical Billing Code (can be a list for grouping codes)
    code_col_name [str]: Name of column the code exists in

    returns a Lazyframe that counts the number of times a specific methodology occurs for a given medical billing code
    """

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


def create_hospital_insurance_table(dataframe: str,
                                    col_name: str, code: str, 
                                    price_col_name: str, 
                                    hospital_names: List[str], 
                                    median_of_median: bool = False) -> Tuple[pl.LazyFrame, float]:
    """
    Creates a table of the average cost for a procedure at a given hospital based on Payer Name (Insurance)

    dataframe [str]: Master List
    col_name [str]: Name of column where the code of interest exists
    code [str]: Medical billing code of interest
    price_col_name[str]: Name of column where negotiated dollar prices exist
    hospital_names [list[str]]: list of strings for hospitals of interest (must be exact matches)

    returns tuple[ table [Dataframe], median_all [float]], a table of average insurance prices across hospitals and the median of those prices
    """
    dataframe = pl.scan_parquet(dataframe)
    code_cols = (dataframe
        .select(["hospital name 2.0", col_name, "Payer Name", price_col_name, "Standard Charge|Discounted Cash_clean", "Standard Charge|Gross_clean"])
        .filter(
            pl.col(col_name) == code,
            pl.col(price_col_name) < 9_999_999,
            pl.col("hospital name 2.0").is_in(hospital_names),
            pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana", "Medicare"])
        )
    ) #filters dataframe for medical billing code of interest, hospitals of interest, and top 5 insurance companies (i.e Payers)

    cash = code_cols.group_by(
        ["hospital name 2.0"]
    ).agg(
        pl.col("Standard Charge|Discounted Cash_clean").drop_nulls().median()
    ) #gets median table for discounted cash
    cash = cash.drop_nulls().rename(
        {"Standard Charge|Discounted Cash_clean": price_col_name}
    ).with_columns(
        pl.lit("Discounted Cash").alias("Payer Name") #adds discounted cash as its own Payer Name type
    ) #renames discounted cash to Payer Name for concatenation

    payers = code_cols.group_by(
        ["hospital name 2.0", "Payer Name"]
    ).agg( 
        pl.col(price_col_name).drop_nulls().median()
    ) #creates dataframe for medians of each payer

    medians_df = pl.concat(
        [payers, cash.select(["hospital name 2.0", "Payer Name", price_col_name])]
    ) #combines the discounted cash and payer name dataframes into one

    if median_of_median: #takes the median of the Payers medians
        median_all = payers.select(price_col_name).median().collect()[price_col_name][0]
    else:
        median_all = code_cols.select(price_col_name).drop_nulls().median().collect()[price_col_name][0] #takes the median of all distinct plans

    return medians_df, median_all 

hos = df.select("hospital name 2.0").unique().collect().to_series().to_list()
temp = create_hospital_insurance_table("/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/mcr_mcaid_payer_checked.parquet", "cpt_code", "27447", "Final Rate_estimated", hos, True)

print(temp[1])

def filter_tq_data() -> pl.LazyFrame: 
    """
    filters turqoise dataframe to cities of interest as a Lazyframe
    """
    city_lst = [
        "Arlington Heights",
        "Aurora",
        "Berwyn",
        "Bolingbrook",
        "Chicago",
        "Crystal Lake",
        "Des Plaines",
        "Downers Grove",
        "Elgin",
        "Elk Grove Village",
        "Elmhurst",
        "Evanston",
        "Evergreen Park",
        "Forest Park",
        "Geneva",
        "Glendale Heights",
        "Glenview",
        "Harvard",
        "Harvey",
        "Hazel Crest",
        "Hinsdale",
        "Hoffman Estates",
        "Huntley",
        "Joliet",
        "La Grange",
        "Maywood",
        "Mchenry",
        "Melrose Park",
        "Naperville",
        "New Lenox",
        "Northlake",
        "Oak Lawn",
        "Oak Park",
        "Olympia Fields",
        "Palos Heights",
        "Park Ridge",
        "Skokie",
        "Streamwood",
        "Tinley Park",
        "Wheaton",
        "Winfield",
        "Woodstock"
    ]

    tq_chicagoland = tq_df.filter(pl.col("provider_city").is_in(city_lst)) #filters for chicagoland areas (~40 cities)
    return tq_chicagoland


def map_mcrs(strs_to_check: List[str]) -> pl.LazyFrame:
    """
    For some Payers, Medicare Advantage and Mediciad is in the Plan Name as opposed to the Payer so they failed to be correctly mapped. This function looks 
    for these plans and remaps them to the Medicare Advantage or Mediciad version of the Payer.

    strs_to_check [list[str]]: Strings of Medicare and Medicaid plan name variations to remap

    returns [Lazyframe], file with payers remapped
    """
    return df.with_columns(
        pl.when(pl.col("Plan Name").str.contains_any(strs_to_check, ascii_case_insensitive=True) & pl.col("Payer Name").str.contains_any(strs_to_check, ascii_case_insensitive=True).not_()) #chekcs if any of the strings are included in plan name
        .then(
            pl.col("Payer Name").str.split(" ").list.first() + " Medicaid" #splits payer name and concats Medicare Advantage to it
        )
        .otherwise(pl.col("Payer Name"))
        .alias("Payer Name")
    )

def cross_check_codes(code: str, code_col: str, price_col: str) -> Tuple[pl.DataFrame, pl.DataFrame]:
    """
    Checks the number of matches for a given code from our data to the turqouise health data

    code [str]: medical billing code of interest
    code_col [str]: name of column where medical billing code exists
    price_col [str]: name of column where the prices exist, either "Final Rate_estimated" or "Final Rate_percent"
    """
    df_cols = df.filter(pl.col(code_col) == code).select(price_col).drop_nulls().collect()

    tq_cols = (tq_df
        .filter(pl.col("billing_code") == code)
        .select(["provider_name", "gross_charge", "negotiated_dollar", "negotiated_percentage", "estimated_allowed_amount"]))
    
    tq_cols = tq_cols.with_columns(
        pl.when(pl.col("negotiated_dollar").is_null() & pl.col("estimated_allowed_amount").is_not_null())
        .then(pl.col("estimated_allowed_amount"))
        .otherwise("negotiated_dollar")
        .cast(pl.Float64)
        .alias("Final Rate_estimated")
    ).collect()

    matched = tq_cols.join(df_cols, on = "Final Rate_estimated", how = "semi")
    unmatched = tq_cols.join(df_cols, on = "Final Rate_estimated", how = "anti")

    return matched, unmatched

#very simply code to remap a few insurance companies that had incorrect mappings
"""
old = ["AETNA Medicare Advantage",
        "AETNA OUTPT GOV'T",
        "Aetna Professional",
        "BCBS Blue Choice",
        "BCBS BLUE CHOICE",
        "Blue Cross Blue Shield",
        "Blue Cross HMO",
        "BLUE Medicare Advantage",
        "Cigna Commercial",
        "Humana ",
        "HUMANA Medicare Advantage",
        "Medicare Medicare Advantage"
        ]
new = ["Aetna",
        "Aetna", 
        "Aetna", 
        "Blue Cross Blue Shield (BCBS)", 
        "Blue Cross Blue Shield (BCBS)", 
        "Blue Cross Blue Shield (BCBS)", 
        "Blue Cross Blue Shield (BCBS)",
        "Blue Medicare Advantage",
        "Cigna",
        "Humana",
        "Humana Medicare Advantage",
        "Medicare Advantage"
        ]

new_df = df.with_columns(pl.col("Payer Name").replace(old, new).alias("Payer Name"))
new_df.sink_parquet("/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/code_analysis/mcr_mcaid_payer_checked.parquet")
"""
