import polars as pl
from dotenv import load_dotenv
import os
import altair as alt
import numpy as np
import webbrowser


load_dotenv()
master_file = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/Chicagoland Hospitals Mastersheet_mcr checked.parquet"
turqouise_data = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/code_analysis/turqouise.py/combined_hospital_rates_W_COLUMNS.parquet"
tq_df = pl.scan_parquet(turqouise_data)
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

def clean_hospital_names(hospital_names, output_path):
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

#hospital_names = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/hospital_names.csv"
#output = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/code_analysis/test.parquet"
#df2 = clean_hospital_names(hospital_names, output)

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
price_col_name[str]: Name of column where negotiated dollar prices exist
hospital_names [list[str]]: list of strings for hospitals of interest (must be exact matches)

returns table [Dataframe], a table of average insurance prices across hospitals 
"""
def create_hospital_insurance_table(dataframe, col_name, code, price_col_name, hospital_names, median_of_median = False):

    code_cols = (dataframe
        .select(["hospital name 2.0", col_name, "Payer Name", price_col_name, "Standard Charge|Discounted Cash_clean"])
        .filter(
            pl.col(col_name).is_in(code),
            pl.col(price_col_name) < 9_999_999,
            pl.col("hospital name 2.0").is_in(hospital_names),
            pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana", "Medicare"])
        )
    )

    cash = code_cols.group_by(["hospital name 2.0"]).agg(pl.col("Standard Charge|Discounted Cash_clean").drop_nulls().median())
    cash = cash.drop_nulls().rename({"Standard Charge|Discounted Cash_clean": price_col_name}).with_columns(pl.lit("Discounted Cash").alias("Payer Name"))

    new = code_cols.group_by(["hospital name 2.0", "Payer Name"]).agg(pl.col(price_col_name).drop_nulls().median())

    medians_df = pl.concat([new, cash.select(["hospital name 2.0", "Payer Name", price_col_name])])

    if median_of_median:
        median_all = new.select(price_col_name).median().collect()[price_col_name][0]
    else:
        median_all = code_cols.select(price_col_name).drop_nulls().median().collect()[price_col_name][0]

    return medians_df, median_all

# names = df.select("hospital name 2.0").unique().collect().to_series().to_list()
# table = create_hospital_insurance_table(df,"cpt_code", ["27447"],"Final Rate_estimated", names)
# print(table[0].collect())

"""
code_lst = ["44970", "59510", "27130", "27447", "43235", "93306", "92920", "63047", "90935", "45378"]
for code in code_lst:
    temp_df = create_hospital_insurance_table(df, "cpt_code", code, "Final Rate_percent")
    temp_df.write_parquet(f"/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/code analysis/{code}.parquet")
"""

def visualize(file):
    data = pl.read_parquet(file)

    median_all = pl.concat([
        data["UHC Median Price"].drop_nulls(),
        data["Aetna Median Price"].drop_nulls(),
        data["Cigna Median Price"].drop_nulls(),
        data["BCBS Median Price"].drop_nulls(),
        data["Humana Median Price"].drop_nulls()]
    ).median()

    data = data.fill_null(0) #replaces null vals with 0

    temp_df = data.unpivot(index = ["hospital name"], on = ["UHC Median Price", "Aetna Median Price", "Cigna Median Price", "BCBS Median Price", "Humana Median Price"], variable_name="Payer", value_name="Price")


    chart = (
        alt.Chart(temp_df)
            .transform_calculate(
                Price= f"datum.Price - {median_all}"
            )
            .mark_bar(size=15)
            .encode(
                y=alt.Y("Payer:N", axis=alt.Axis(orient="left",title="Payer")),
                x='Price:Q',
                x2=alt.value(median_all),
                color = alt.condition(
                    alt.datum.Price > 0,
                    alt.value('green'),
                    alt.value('red')
                )
            )
            .facet(
                row=alt.Row('hospital name:N', header= alt.Header(labelAngle=0,labelAlign = 'center',labelOrient='top')),
            )
            .resolve_scale(x='shared')
    )
    out = "chart.html"
    chart.save(out)
    path = os.path.abspath(out)
    webbrowser.open("file://" + path)


def filter_tq_data():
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

def map_mcrs(strs_to_check):
    return df.with_columns(
        pl.when(pl.col("Plan Name").str.contains_any(strs_to_check)) #chekcs if any of the strings are included in plan name
        .then(
            pl.col("Payer Name").str.split(" ").list.first() + " Medicare Advantage" #splits payer name and concats Medicare Advantage to it
        )
        .otherwise(pl.col("Payer Name"))
        .alias("Payer Name")
    )

#temp_df = map_mcrs(["MCR", "MEDICARE", "ADVANTAGE"])
#temp_df.sink_parquet("/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicagoland Hospitals Mastersheet_mcr checked.parquet")

def cross_check_codes(code, code_col, price_col):
    df_cols = df.filter(pl.col(code_col) == code).select(price_col).drop_nulls().collect()

    print(len(df_cols))

    #come back and filter this again for hospital names in df_cols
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


