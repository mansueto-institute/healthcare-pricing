import os
import polars as pl
from dotenv import load_dotenv
from combine import find_header_row

ordered_ids = ["Description", "Category","Setting","Billing Class","Modifiers" , 
                     "code|1","code|1|type","code|2", "code|2|type", "code|3","code|3|type", "code|4", "code|4|type", 
                     "code|5", "code|5|type", "Drug Type", "Drug Unit", "Standard Charge|Gross", 
                     "Standard Charge|Min", "Standard Charge|Max", "Standard Charge|Discounted Cash", 
                     "Estimated Amount|Insurance", "Compared Rates", "Payer Name", "Plan Name", "Insurance|Negotiated Dollar", "Insurance|Negotiated Percent", "Insurance|Methodology", "Insurance|Negotiated Algorithmn", 
                     "Additional Payer Notes", "Additional Generic Notes"
]

load_dotenv()
standardized_files = os.getenv("MASTER_FILE")

def check_rows(offset, row_max, col_names):
    df = pl.scan_parquet(standardized_files)
    df = df.slice(offset, row_max)
    df = df.select(col_names)
    print(df.collect())

def print_header(file, diff_header = 0):
    if diff_header:
        header_idx = diff_header
    else:
        header_idx, _ = find_header_row(file, ordered_ids)

    col_names = pl.read_csv(file, skip_rows = header_idx, encoding="latin1", n_rows = 0, has_header= True, truncate_ragged_lines= True, 
                infer_schema= False, quote_char=None).columns
    
    print(col_names)

def simple_pivot(file, cols_to_pivot, offset, new_col_names, output, end_index = 0):
    header_idx, _ = find_header_row(file, ordered_ids)
    try:
        hospital_file = pl.read_csv(
            file, skip_rows=header_idx, has_header=True, encoding="latin1", infer_schema_length=0
        )  # list of column headers
    except pl.exceptions.ComputeError:
        hospital_file = pl.read_csv(
            file, skip_rows=header_idx, has_header=True, encoding="latin1", infer_schema_length=0, quote_char=None
        )  # list of column headers

    headers = hospital_file.columns
    start_idx = headers.index(cols_to_pivot[0])

    offset_accum = 0
    pivoted_file = []

    cols_to_keep = headers[: start_idx]

    for offset_accum in range(0, len(cols_to_pivot) - len(headers[end_index:]), offset):
        pivoting_cols = headers[start_idx + offset_accum: start_idx + offset_accum + offset]

        payer = pivoting_cols[0]
        payer_name = pl.lit(payer).alias("payer_name") #add basic payer and plan name columns
        plan_name = pl.lit(payer).alias("plan_name")

        if end_index:
            end_headers = headers[end_index:]
            select_lst = [*cols_to_keep, payer_name, plan_name, *pivoting_cols, end_headers]
        else:
            select_lst = [*cols_to_keep, payer_name, plan_name, *pivoting_cols] #unpacks lists using * and adds expressions

        temp_df = hospital_file.select(select_lst)

        rename_map = dict(zip(pivoting_cols, new_col_names)) #create key, value pairs for renaming cols
        temp_df = temp_df.rename(rename_map)

        offset_accum += offset
        pivoted_file.append(temp_df)

    new_df = pl.concat(pivoted_file, how="vertical")    
    new_df.write_parquet(output)
    return new_df

if __name__ == "__main__":
    #check_rows(5000,5, ["hospital name", "code|1", "code|1|type", "code|2", "code|3", "code|4", "code|5"])

    """
    #Humbolt Park Variables:

    f = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder/Humboldt_Park_Health_Formatted.csv"
    lst = ['United Health Contract Rate', 'United Health Allowed Amount', 'Aetna Allowed Amount', 'Cigna Allowed Amount', 'Humana Allowed Amount', 'Self Pay Discounted Rate']
    output = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Long Files/Humbolt_Park.parquet"
    simple_pivot(f, lst, 2, ["Contract Rate", "Allowed Amount"], output)
    """

    """
    #Insight Variables:

    f = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicago Hospital Transparency Data/Insight_Standard_Charges.csv"
    lst = [ 'AETNA HOSP - Commerical other',
            "AETNA INPT GOV'T",
            "AETNA OUTPT GOV'T ",
            'Aetna Professional ',
            'ABHIL Medicaid HMO ',
            'ABHIL MDCD PROFESSIONAL', 
            'ABHIL MCARE DUAL ', 
            'ABHIL MCARE DUAL PROFESSIONAL ', 
            'Ascension Complete - Commerical other', 
            'Ascension Complete PRO', 
            'BCBSIL  PPO - Commerical PPO/Open Access', ''
            'BLUE CHOICE - Commerical PPO/Open Access', 
            'BLUE ADVANTAGE HMO ', 'BCBSIL - Medicaid HMO  ', 
            'BCBSIL MMAI - Medicare and Medicaid Dual ', 
            'COUNTYCARE- Medicaid HMO', 'CIGNA - Commercial Other', 
            'CLEARSPRINGS - Commercial Other', 'CLEARSPRINGS PROFESSIONAL ', 
            'HUMANA CCN - Commerical ', 
            'IBCCP - Commerical ',
            'Lawndale Christian H/C PROFESSIONAL ', 
            'MERIDIAN HOSPITAL', 
            'MERIDIAN PROFESSIONAL ', 
            'MOLINA MEDICAID PRODUCT ', 
            'MOLINA MEDICARE ADVANTAGE  ', 
            'MOLINA DUAL ', 
            'UNITED HEALTHCARE ', 
            'UNITED HEALTHCARE PROFESSIONAL', 
            'ZING Hospital ', 
            'ZING PROFESSIONAL']
    output = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Long Files/Insight_Standard.parquet"
    simple_pivot(f, lst, 1, ["Negotiated Price"], output)
    """

    """
    #LRCH Variables

    # f = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicago Hospital Transparency Data/LRCH_Price_transparency.csv"
    f2 = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder/LRCH_Price_transparency.csv"
    lst = ['CPT Code', 'CMS Req', 'Charge Amount', 'QTY', 'IL Medicaid', 'IL Medicaid Managed Care', 'BCBS PPO', 'BCBS HMO', 'Cigna', 'Aetna', 'United Health Care', 'Cash Price']
    output = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Long Files/LRCH.parquet"
    simple_pivot(f2, lst, 1, ['Negotiated price'], output, 14)
    """


    