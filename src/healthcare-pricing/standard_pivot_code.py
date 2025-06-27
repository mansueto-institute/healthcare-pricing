import os
import glob
import polars as pl

def find_header_row(file_path, max_scan_rows=25):
    """Finds the header row that contains required columns."""
    with open(file_path, 'r', encoding='utf-8') as f:
        for i in range(max_scan_rows):
            line = f.readline()
            # matching based on 'description'
            if "description" in line.lower():
                return i
    return None

def process_file(file_path, output_dir):
#     required_cols = [
#     'description',
#     'code', 'code | 1', 'code|1|type',  
#     'cdm', 'rc', 'hcpcs',               
#     'billing_class',
#     'category',                         
#     'setting',
#     'drug_unit_of_measurement',
#     'drug_type_of_measurement',
#     'modifiers',
#     'standard_charge | gross',
#     'standard_charge|discounted_cash',
#     'standard_charge|min',
#     'standard_charge | max', 'description',	'code|1',	'code|1|type',	'code|2',
#     'code|2|type', 'code|3',	'code|3|type', 'code|4',	'code|4|type'	'modifiers ',	'setting ',	'standard_charge|gross',	'standard_charge|discounted_cash',
#     'standard_charge|Blue_Cross|Commercial|negotiated_dollar',	'standard_charge|Blue_Cross|Commercial|negotiated_percentage'
# ]
    header_row = find_header_row(file_path)

    # Checking header is found
    if header_row is None:
        print(f"Header not found in: {file_path}")
        return

    try:
        df = pl.read_csv(file_path, skip_rows = header_row, has_header=True,encoding="latin1",
                                truncate_ragged_lines=True,infer_schema_length=0)
    
    except Exception as e:
        print(f"Failed to read {file_path}: {e}")
        return
    
    # Cleaning column names
    df.columns = [col.strip() for col in df.columns]


    #Identify id_vars using common known column parts
    id_vars = [col for col in df.columns if any(prefix in col.lower() for prefix in [
        'description', 'code', 'billing_class', 'setting',
        'drug_unit_of_measurement', 'drug_type_of_measurement',
        'modifiers', 'standard_charge | gross', 'standard_charge|discounted_cash',
        'standard_charge|min', 'standard_charge | max'])]

    #these are the variables that will uniquely identify each row
    id_vars = []
    for col in df.columns:
        for prefix in [
        'description', 'code', 'billing_class', 'setting',
        'drug_unit_of_measurement', 'drug_type_of_measurement',
        'modifiers', 'standard_charge|gross', 'standard_charge|discounted_cash',
        'standard_charge|min', 'standard_charge|max']:
            if prefix in col.lower().replace(" ", ""):
                id_vars.append(col)
                break
    

    # the variables that we will melt
    value_vars = [col for col in df.columns if col not in id_vars]
    if not value_vars:
        print(f"No insurance columns found in: {file_path}")
        return
    print("--temp write 1")
    df.write_parquet("tmp.parquet")
    df = pl.scan_parquet("tmp.parquet")

    # pivot from wide to long
    df_long = df.unpivot(index = id_vars, on = value_vars, variable_name="field", 
                         value_name="value").drop_nulls(subset=["value"])

    # df_long = df.melt(id_vars=id_vars, value_vars=value_vars,
    #                   variable_name="field", value_name="value").drop_nulls(subset=["value"])
    

    # tagging whether field has insurance info or not --> useful to us
    df_long = df_long.with_columns(
    (pl.col("field").str.count_matches(r"\|") > 1).alias("useful_field")
)

    
    #gives us unique field names that are useful
    unique_fields = (
    df_long
    .filter(pl.col("useful_field"))
    .select("field")
    .unique()
)


   #spliting fiels on  | to separare it into type of payment, insurance plan and name, and methodology used
    # split_fields = unique_fields.with_columns(
    # pl.col("field")
    #   .str.replace("|PPO", " PPO",literal=True)
    #   .str.replace("|HMO", " HMO",literal=True)
    #   .str.split("|")
    #   .alias("split_list")
    # ).with_columns(
    #     pl.col("split_list").list.get(1).alias("insurance_name")
    # ).explode(
    #     "split_list").filter(pl.col("split_list") != pl.col("insurance_name")
    # ).group_by("field").agg(
    #     pl.col("insurance_name").first(),
    #     pl.col("split_list")
    # ).with_columns(
    #     pl.col("split_list")
    #     .list.eval(pl.element().str.strip_chars())
    #     .list.filter(pl.element() != "")
    #     .alias("split_list")
    # ).with_columns(
    #     pl.col("split_list").list.join("|"))

    split_fields = unique_fields.with_columns(
    pl.col("field")
      .str.replace("|PPO", " PPO",literal=True)
      .str.replace("|HMO", " HMO",literal=True)
      .str.split("|")
      .alias("split_list")
    ).with_columns(
        pl.col("split_list").list.get(1).alias("insurance_name")
    ).explode(
        "split_list").filter(pl.col("split_list") != pl.col("insurance_name")
    ).group_by("field").agg(
        pl.col("insurance_name").first(),
        pl.col("split_list")
    ).with_columns(
        pl.col("split_list")
        .list.eval(pl.element().str.strip_chars())
        .list.filter(pl.element() != "")
        .alias("split_list"))
    



    # ).with_columns(
    #     pl.col("split_list").list.join("|"))

    
    print(split_fields)







    #print(split_fields['split_list'].unique())
    df_long = df_long.join(split_fields, on="field")
    #print(df_long)
    id_vars.append('insurance_name')
    #print(id_vars)

    df_wide = df_long.collect().pivot(
        values = 'value', 
        index = id_vars, 
        on = 'split_list',
        aggregate_function = 'first').lazy()
    # print(df_wide.select(['description', 'Code|1', 'insurance_name',
    #                       'additional_payer_notes', 
    #                       'standard_charge|negotiated_dollar', 
    #                       'standard_charge|negotiated_percentage', 
    #                       'standard_charge|methodology',
    #                       'estimated_amount']))


#     split_fields = pd.concat([split_fields, unique_fields], axis=1)
#     print(split_fields)
#     df_long["field"] = df_long["field"].astype(pd.StringDtype())
#     split_fields["field"] = split_fields["field"].astype(pd.StringDtype())

#     print(df_long["field"].dtype)
#     print(split_fields["field"].dtype)
    
#     df_long_con = pd.merge(df_long, split_fields, on="field", how="left")
#     # print(df_long_con.columns.to_list())
    
    

#     if df_long_con.empty:
#         print(f"Skipped: No valid payer_field structure in {file_path}")
#         return

#     # split_cols = df_long["payer_field"].str.split("|", expand=True)

#     # if split_cols.shape[1] < 4:
#     #     print(f"⚠️ Skipped: Split did not yield expected parts in {file_path}")
#     #     return

#     df_long_con = df_long_con.rename(columns={'field': 'original_field', 
#                                               0: 'field_type', 
#                                               1: 'payer_plan_name', 
#                                               2: 'methodology'})
#     print(df_long_con['code|1|type'].unique())


#     # # Clean and assign parts
#     # split_cols = split_cols.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
#     # df_long["field_type"] = split_cols[0]
#     # df_long["payer_name"] = split_cols[1].str.extract(r"\[(.*?)\]")
#     # df_long["plan_name"] = split_cols[2].str.extract(r"\[(.*?)\]")
#     # df_long["field_name"] = split_cols[3]

#     # df_export = df_long[id_vars + ["payer_name", "plan_name", "field_name", "value"]]

<<<<<<< HEAD
    # os.makedirs(output_dir, exist_ok=True)
    # output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
    # df_wide.write_parquet(output_path)
    # print(f"✅ Processed: {file_path} → {output_path}")

def batch_process_directory(input_dir, output_dir):
    csv_files = glob.glob(os.path.join(input_dir, "*.csv"))
=======
<<<<<<< HEAD
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
    df_wide.sink_parquet(output_path)
    print(f"✅ Processed: {file_path} → {output_path}")

def batch_process_directory(input_dir, output_dir):
    csv_files = glob.glob(os.path.join(input_dir, "*.csv"))
    for file_path in csv_files:
        output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
        if "Northwestern" in file_path or os.path.exists(output_path):    
            print(f"Skipping file: {file_path}")
            continue
        print(file_path)
        process_file(file_path, output_dir)
=======
    # os.makedirs(output_dir, exist_ok=True)
    # output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
    # df_wide.write_parquet(output_path)
    # print(f"✅ Processed: {file_path} → {output_path}")

def batch_process_directory(input_dir, output_dir):
    csv_files = glob.glob(os.path.join(input_dir, "*.csv"))
>>>>>>> main
    process_file('/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Files_To_Pivot/992171028_SaintMaryOfNazarethHospital_StandardCharges.csv', output_dir)
    # for file_path in csv_files:
    #     print(file_path)
    #     process_file(file_path, output_dir)
<<<<<<< HEAD
=======
>>>>>>> sarah
>>>>>>> main

# === RUN THE SCRIPT ===
batch_process_directory(
    input_dir='data/Files_To_Pivot',
    output_dir='data/test_pivot'
)

