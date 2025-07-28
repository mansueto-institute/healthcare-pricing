import os
import glob
import polars as pl

def find_header_row(file_path, max_scan_rows=25):
    """
    Scan the top few rows of a CSV to find the header row containing 'description'.
    Returns the line number to start reading data from.
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        for i in range(max_scan_rows):
            if 'description' in f.readline().lower():
                return i
    return None

def process_file(file_path, output_dir):
    """
    Process a single CSV file:
    - Detects the correct header row
    - Loads data into Polars
    - Identifies identifier vs. value columns
    - Unpivots from wide to long format
    - Extracts insurance-related metadata
    - Re-pivots to a normalized wide format
    - Saves as a Parquet file
    """
    
    # 1. Find the header row (contains 'description')
    header_row = find_header_row(file_path)
    if header_row is None:
        print(f"Header not found in: {file_path}")
        return

    # 2. Read CSV with appropriate encoding and fallbacks for malformed lines
    try:
        df = pl.read_csv(
            file_path,
            skip_rows=header_row,
            has_header=True,
            encoding='latin1',
            infer_schema_length=0
        )
    except pl.exceptions.ComputeError:
        df = pl.read_csv(
            file_path,
            skip_rows=header_row,
            has_header=True,
            encoding='latin1',
            infer_schema_length=0,
            quote_char=None
        )

    # 3. Strip whitespace from column names
    df.columns = [c.strip() for c in df.columns]

    # 4. Determine identifier columns (id_vars) based on name patterns or numeric labels
    prefixes = [
        'description', 'code', 'billing_class', 'setting',
        'drug_unit_of_measurement', 'drug_type_of_measurement',
        'modifiers', 'standard_charge|gross', 'standard_charge|discounted_cash',
        'standard_charge|min', 'standard_charge|max'
    ]
    id_vars = [c for c in df.columns if any(p in c.lower().replace(' ', '') for p in prefixes)]

    # Add purely numeric column names (often procedure codes)
    for c in df.columns:
        try:
            int(c)
            id_vars.append(c)
        except ValueError:
            continue

    # 5. Value columns are everything else
    value_vars = [c for c in df.columns if c not in id_vars]
    if not value_vars:
        print(f"No pivotable columns in: {file_path}")
        return

    # 6. Save raw file as Parquet and load it lazily
    tmp_path = os.path.join(output_dir, 'tmp.parquet')
    df.write_parquet(tmp_path)
    lazy = pl.scan_parquet(tmp_path)

    # 7. Unpivot wide columns into long format: one row per field:value pair
    df_long = (
        lazy
        .unpivot(
            index=id_vars,
            on=value_vars,
            variable_name='field',
            value_name='value'
        )
        .drop_nulls(['value'])  # Remove null-valued entries
    )

    # 8. Parse the 'field' column to extract payer/insurance names and variable labels
    split_df = (
        df_long
        .select('field')
        .unique()
        .with_columns(
            pl.col('field')
              .str.extract(r'^[^|]+\|([^|]+)(?:\|.*)?$', 1)  # Extract middle component
              .alias('insurance_name'),
            pl.col('field')
              .str.replace(r'^[^|]+\|', '')  # Remove first prefix
              .alias('split_list')
        )
    )

    # 9. Join the metadata back to the long-format data
    df_long = df_long.join(split_df, on='field')
    id_vars_ext = id_vars + ['insurance_name']  # Add payer name to the identifiers

    # 10. Final safety check before pivoting back
    df_col = df_long.collect()
    print('Columns for pivot:', df_col.columns)
    print('Row count:', df_col.height)

    needed = set(id_vars_ext + ['value', 'split_list'])
    missing = needed - set(df_col.columns)
    if df_col.is_empty() or missing:
        reasons = []
        if df_col.is_empty():
            reasons.append('no rows to pivot')
        if missing:
            reasons.append(f'missing {missing}')
        print(f"⚠️ Skipping {file_path}: {', '.join(reasons)}")
        return

    # 11. Pivot back to a normalized wide format with insurance variable names
    df_wide = df_col.pivot(
        values='value',
        index=id_vars_ext,
        on='split_list',  # new column names
        aggregate_function='first'  # If duplicate combinations, keep the first
    )

    # 12. Save the processed Parquet file
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(
        output_dir,
        os.path.basename(file_path).replace('.csv', '_processed.parquet')
    )
    df_wide.write_parquet(out_path)
    print(f"✅ Processed: {file_path} → {out_path}")

def batch_process_directory(input_dir, output_dir):
    """
    Process all CSV files in a given directory using `process_file()`
    """
    files = glob.glob(os.path.join(input_dir, '*.csv'))
    for f in files:
        process_file(f, output_dir)

# === Run the batch processing ===
batch_process_directory(
    input_dir='/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Files_To_Pivot',
    output_dir='/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Pivoted_2706'
)
