import pandas as pd
import os
import glob

def find_header_row(file_path, required_columns, max_scan_rows=25):
    """Finds the header row that contains required columns."""
    with open(file_path, 'r', encoding='utf-8') as f:
        for i in range(max_scan_rows):
            line = f.readline()
            if "description" in line.lower():
                return i
    return None

def process_file(file_path, output_dir):
    required_cols = [
    'description',
    'code', 'code | 1', 'code|1|type',  
    'cdm', 'rc', 'hcpcs',               
    'billing_class',
    'category',                         
    'setting',
    'drug_unit_of_measurement',
    'drug_type_of_measurement',
    'modifiers',
    'standard_charge | gross',
    'standard_charge|discounted_cash',
    'standard_charge|min',
    'standard_charge | max', 'description',	'code|1',	'code|1|type',	'code|2',
    'code|2|type', 'code|3',	'code|3|type', 'code|4',	'code|4|type'	'modifiers ',	'setting ',	'standard_charge|gross',	'standard_charge|discounted_cash',
    'standard_charge|Blue_Cross|Commercial|negotiated_dollar',	'standard_charge|Blue_Cross|Commercial|negotiated_percentage'
]
    header_row = find_header_row(file_path, required_cols)
    print(header_row)

    if header_row is None:
        print(f"❌ Header not found in: {file_path}")
        return

    try:
        df = pd.read_csv(file_path, skiprows= (header_row), 
                         encoding = 'latin1', 
                         engine = 'python')
    except Exception as e:
        print(f"❌ Failed to read {file_path}: {e}")
        return

    df.columns = df.columns.str.strip()

    #Identify id_vars using common known column parts
    # id_vars = [col for col in df.columns if any(prefix in col.lower() for prefix in [
    #     'description', 'code', 'billing_class', 'setting',
    #     'drug_unit_of_measurement', 'drug_type_of_measurement',
    #     'modifiers', 'standard_charge | gross', 'standard_charge|discounted_cash',
    #     'standard_charge|min', 'standard_charge | max'])]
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
    
    print(id_vars)

    value_vars = [col for col in df.columns if col not in id_vars]
    if not value_vars:
        print(f"❌ No insurance columns found in: {file_path}")
        return

    df_long = pd.melt(df, id_vars=id_vars, value_vars=value_vars,
                      var_name="field", value_name="value").dropna(subset=["value"])
    
    print(df_long)

    # Filter for valid payer_fields
    df_long.loc[:,"useful_field"] = (df_long["field"].str.count(r"\|") > 1)

    unique_fields = pd.DataFrame(df_long.loc[df_long["useful_field"], "field"].unique())
    unique_fields.columns = ["field"]
    split_fields = unique_fields["field"].str.replace("|PPO", " PPO").str.split("|", expand=True)
    split_fields = pd.concat([split_fields, unique_fields], axis=1)

    split_fields.loc[:, "field"] = split_fields["field"].astype(pd.StringDtype)
    df_long.loc[:, "field"] = df_long["field"].astype(pd.StringDtype)
    print(df_long.info())
    
    df_long = df_long.join(split_fields, on="field", how="left")
    print(df_long)
    

    if df_long.empty:
        print(f"⚠️ Skipped: No valid payer_field structure in {file_path}")
        return

    split_cols = df_long["payer_field"].str.split("|", expand=True)

    if split_cols.shape[1] < 4:
        print(f"⚠️ Skipped: Split did not yield expected parts in {file_path}")
        return

    # Clean and assign parts
    split_cols = split_cols.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
    df_long["field_type"] = split_cols[0]
    df_long["payer_name"] = split_cols[1].str.extract(r"\[(.*?)\]")
    df_long["plan_name"] = split_cols[2].str.extract(r"\[(.*?)\]")
    df_long["field_name"] = split_cols[3]

    df_export = df_long[id_vars + ["payer_name", "plan_name", "field_name", "value"]]

    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_long.csv"))
    df_export.to_csv(output_path, index=False)
    print(f"✅ Processed: {file_path} → {output_path}")

def batch_process_directory(input_dir, output_dir):
    csv_files = glob.glob(os.path.join(input_dir, "*.csv"))
    for file_path in csv_files[:1]:
        print(file_path)
        process_file(file_path, output_dir)

# === RUN THE SCRIPT ===
batch_process_directory(
    input_dir='/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Files_To_Pivot',
    output_dir='/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/test_pivot'
)

