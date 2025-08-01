import os
import glob
import polars as pl
from dotenv import load_dotenv
from combine import find_header_row
from typing import List, Tuple, Dict

load_dotenv()
files_to_pivot = os.getenv("FILES_TO_PIVOT")
pivoted_files = os.getenv("PIVOTED")

ordered_ids = ["Description", "Category","Setting","Billing Class","Modifiers" , 
                     "code|1","code|1|type","code|2", "code|2|type", "code|3","code|3|type", "code|4", "code|4|type", 
                     "code|5", "code|5|type", "Drug Type", "Drug Unit", "Standard Charge|Gross", 
                     "Standard Charge|Min", "Standard Charge|Max", "Standard Charge|Discounted Cash", 
                     "Estimated Amount|Insurance", "Compared Rates", "Payer Name", "Plan Name", "Insurance|Negotiated Dollar", "Insurance|Negotiated Percent", "Insurance|Methodology", "Insurance|Negotiated Algorithmn", 
                     "Additional Payer Notes", "Additional Generic Notes"
]

def find_header_row(file_path, max_scan_rows=25):
    """
    Find the header row in a hospital file
    
    Inputs: 
    - file_path (str): the path to the hospital file we are parsing
    - maxs_scan_rows (int): the maximum number of rows to scan to find
      the header

    Returns: row index or None if not found within the top `max_scan_rows`.
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        for i in range(max_scan_rows):
            line = f.readline()
            # if the line contains 'description' that is the row with the 
            # schema
            if "description" in line.lower():
                return i
    return None


def process_file(file_path, output_dir):
    """
    Reads a hospital file, transforms it to long form, and ouputs it as 
    a parquet file. 

    - Detects and loads header row
    - Identifies ID vs value columns
    - Unpivots wide insurance fields into long format
    - Extracts and normalizes insurance name + field info
    - Pivots back into wide format
    - Splits insurance name into payer and plan
    - Outputs to Parquet

    Inputs: 

    - file_path (str): the path to the hospital file we are parsing
    - ouput_dir(str): the path to processed files 

    Returns: Polars df in long form
    
    """
    
    header_row = find_header_row(file_path)
    if header_row is None:
        print(f"Header not found in: {file_path}")
        return

    # Try loading the CSV using Latin1 encoding; fall back to no quote char if needed
    try:
        df = pl.read_csv(
            file_path,
            skip_rows=header_row,
            has_header=True,
            encoding="latin1",
            infer_schema_length=0
        )
    except pl.exceptions.ComputeError:
        df = pl.read_csv(
            file_path,
            skip_rows=header_row,
            has_header=True,
            encoding="latin1",
            infer_schema_length=0,
            quote_char=None
        )

    # Clean column names
    df.columns = [col.strip() for col in df.columns]

    # Identify "identifier variables" (columns that uniquely identify a row)
    id_vars = []
    for col in df.columns:
        for prefix in [
            "CDM", "CATEGORY", "description", "code", "billing_class", "setting",
            "drug_unit_of_measurement", "drug_type_of_measurement", "modifiers",
            "standard_charge|gross", "standard_charge|discounted_cash",
            "standard_charge|min", "standard_charge|max", "additional_generic_notes"
        ]:
            if prefix.lower() in col.lower().replace(" ", ""):
                id_vars.append(col)
                break

    # Also treat any purely numeric column names as identifiers (often code-related)
    for c in df.columns:
        try:
            int(c)
            id_vars.append(c)
        except ValueError:
            pass

    # The remaining columns are assumed to contain payer/insurance data
    value_vars = [col for col in df.columns if col not in id_vars]
    if not value_vars:
        print(f"No insurance columns found in: {file_path}")
        return

    # Write temporary Parquet and read lazily
    df.write_parquet("tmp.parquet")
    df = pl.scan_parquet("tmp.parquet")

    # --- UNPIVOT: wide → long ---
    df_long = df.unpivot(
        index=id_vars,
        on=value_vars,
        variable_name="field",
        value_name="value"
    ).drop_nulls(subset=["value"])

    # # --- DEBUG: View unexpected columns that don’t have a pipe (optional) ---
    # print(
    #     df_long
    #     .select("field")
    #     .unique()
    #     .filter(~pl.col("field").str.contains(r"\|"))
    #     .collect()
    # )

    # --- SPLIT FIELD into components ---
    # (Handles different formatting depending on presence of keywords like 'estimated' or 'additional')
    unique_fields = (
        df_long
        .select("field")
        .unique()
        .filter(pl.col("field").str.contains(r"\|"))
    )

    split_fields = unique_fields.with_columns(
        pl.col("field")
        .str.split("|")
        .alias("split_list")
    ).with_columns(
        pl.when(pl.col("field").str.contains("estimated") | pl.col("field").str.contains("additional"))
        .then(
            pl.when(pl.col("field").str.count_matches(r"\|") == 1)
            .then(pl.col("split_list").list.get(1).alias("insurance_name"))
            .otherwise(
                pl.col("split_list").list.get(1) + "|" + pl.col("split_list").list.get(2)
            )
        )
        .otherwise(
            pl.when(pl.col("field").str.count_matches(r"\|") == 2)
            .then(pl.col("split_list").list.get(1))
            .otherwise(
                pl.col("split_list").list.get(1) + "|" + pl.col("split_list").list.get(2)
            )
        )
    ).explode("split_list").filter(
        ~pl.col("insurance_name").str.contains(pl.col("split_list"), literal=True)
    ).group_by("field").agg(
        pl.col("insurance_name").first(),  # preserve first resolved name
        pl.col("split_list")
    ).with_columns(
        pl.col("split_list").list.eval(pl.element().str.strip_chars()).list.filter(pl.element() != "")
    ).with_columns(
        pl.col("split_list").list.join("|")  # re-join into string for final pivoting
    )

    # --- JOIN field metadata back into long data ---
    df_long = df_long.join(split_fields, on="field")
    id_vars.append("insurance_name")

    # --- PIVOT back to wide ---
    df_wide = df_long.collect().pivot(
        values='value',
        index=id_vars,
        on='split_list',
        aggregate_function='first'
    ).lazy()

    # --- SPLIT insurance_name into payer and plan ---
    df_wide = df_wide.with_columns(
        pl.col("insurance_name").str.split("|").list.get(0).alias("payer name"),
        pl.col("insurance_name").str.split("|").list.get(1).alias("plan name")
    )

    # --- EXPORT ---
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
    df_wide.sink_parquet(output_path)
    print(f"Processed: {file_path} → {output_path}")

    return df_wide

def batch_process_directory(input_dir, output_dir):
    """
    Run `process_file` on all .csv files in a directory,
    skipping any files that already have a processed Parquet output.
    """
    csv_files = glob.glob(os.path.join(input_dir, "*.csv"))
    for file_path in csv_files:
        print(file_path)
        output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
        if os.path.exists(output_path):
            print(f"File already processed: {output_path}")
            continue
        process_file(file_path, output_dir)


def print_header(file, diff_header = 0):
    """
    Prints the header file using a matching function from combine.py 
    file[str]: path to hospital price transparency file of interest 
    diff_header [int]: header row index for uniquely formatted files that require the header index to be inputted 
                   manually rather than automatically matched
    prints col_names [list[str]], a list of headers to input into simple pivot
    """

    if diff_header:
        header_idx = diff_header #inputs header row index manually
    else:
        header_idx, _ = find_header_row(file, ordered_ids) #extracts header row index automatically

    col_names = pl.read_csv(file, skip_rows = header_idx, encoding="latin1", n_rows = 0, has_header= True, truncate_ragged_lines= True, 
                infer_schema= False, quote_char=None).columns
    
    print(col_names) #prints the header for copy & pasting


def simple_pivot(file: str, cols_to_pivot: List[str], offset: int, new_col_names: List[str],
                  output: str, end_index: int = 0) -> pl.Dataframe:
    """
    Manual pivot function for files with abnormal formatting

    file [str]: path to hospital price transparency file
    cols_to_pivot: [list[str]]: names of the columns that need pivoting
    offset[int]: the number of columns in a payer group. For example the following would require an offset of 2:
                |Aetna_negotiated rate| Aetna_negotiated_percent| BCBS_negotiated rate| BCBS_negotiated_percent|
    new_col_names [List[str]]: List of standardized column names
    output [str]: output path
    end_index [int]: index where the end of the columns of interest are for files that 
    have additional notes sections, default to zero means the end index is still a payer column
    """
    header_idx, _ = find_header_row(file, ordered_ids)
    try:
        hospital_file = pl.read_csv(
            file, skip_rows=header_idx, has_header=True, encoding="latin1", infer_schema_length=0
        )  # list of column headers
    except pl.exceptions.ComputeError:
        hospital_file = pl.read_csv(
            file, skip_rows=header_idx, has_header=True, encoding="latin1", infer_schema_length=0, quote_char=None
        )  # list of column headers

    headers = hospital_file.columns #extracts header row
    start_idx = headers.index(cols_to_pivot[0]) #gets index of where pivoting begins

    offset_accum = 0 #start offset_accum at zero and increment by offset parameter
    pivoted_file = []

    cols_to_keep = headers[: start_idx] #extracts columns that don't need pivoting

    for offset_accum in range(0, len(cols_to_pivot) - len(headers[end_index:]), offset): #skips range of columns by offset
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
        temp_df = temp_df.rename(rename_map) #rename cols based on new map

        offset_accum += offset
        pivoted_file.append(temp_df)

    new_df = pl.concat(pivoted_file, how="vertical")    
    new_df.write_parquet(output)
    return new_df

# === RUN THE SCRIPT ===
batch_process_directory(
    input_dir= files_to_pivot,
    output_dir= pivoted_files
)

