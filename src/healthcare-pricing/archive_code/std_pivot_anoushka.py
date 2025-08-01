import os
import glob
import polars as pl


def find_header_row(file_path, max_scan_rows=25):
    """Locate the CSV header line containing 'description'."""
    with open(file_path, 'r', encoding='utf-8') as f:
        for i in range(max_scan_rows):
            if 'description' in f.readline().lower():
                return i
    return None


def process_file(file_path, output_dir):
    # 1. Determine header row
    header_row = find_header_row(file_path)
    if header_row is None:
        print(f"Header not found in: {file_path}")
        return

    # 2. Read CSV with fallback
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

    # 3. Normalize column names
    df.columns = [c.strip() for c in df.columns]

    # 4. Identify identifier columns (id_vars)
    prefixes = [
        'description', 'code', 'billing_class', 'setting',
        'drug_unit_of_measurement', 'drug_type_of_measurement',
        'modifiers', 'standard_charge|gross', 'standard_charge|discounted_cash',
        'standard_charge|min', 'standard_charge|max'
    ]
    id_vars = [c for c in df.columns if any(p in c.lower().replace(' ', '') for p in prefixes)]

    for c in df.columns:
        try:
            int(c)
            id_vars.append(c)  # Add numeric columns as id_vars
        except ValueError:
            pass

    # 5. The rest are value columns
    value_vars = [c for c in df.columns if c not in id_vars]
    if not value_vars:
        print(f"No pivotable columns in: {file_path}")
        return

    # 6. Cache to Parquet for lazy scan
    tmp_path = os.path.join(output_dir, 'tmp.parquet')
    df.write_parquet(tmp_path)
    lazy = pl.scan_parquet(tmp_path)

    # 7. Transform wide to long format
    df_long = (
        lazy
        .unpivot(
            index=id_vars,
            on=value_vars,
            variable_name='field',
            value_name='value'
        )
        .drop_nulls(['value'])
    )

    # 8. Extract insurance_name and split_list with regex
    split_df = (
        df_long
        .select('field')
        .unique()
        .with_columns(
            pl.col('field')
              .str.extract(r'^[^|]+\|([^|]+)(?:\|.*)?$', 1)
              .alias('insurance_name'),
            pl.col('field')
              .str.replace(r'^[^|]+\|', '')
              .alias('split_list')
        )
    )

    # 9. Join long data with split metadata
    df_long = df_long.join(split_df, on='field')
    id_vars_ext = id_vars + ['insurance_name']

    # 10. Collect and verify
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

    # 11. Pivot back to wide format using correct parameters
    df_wide = df_col.pivot(
        values='value',
        index=id_vars_ext,
        on='split_list',  # new column names from 'split_list'
        aggregate_function='first'  # pick the first value when duplicates
    )

    # 12. Write output file
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(
        output_dir,
        os.path.basename(file_path).replace('.csv', '_processed.parquet')
    )
    df_wide.write_parquet(out_path)
    print(f"✅ Processed: {file_path} → {out_path}")


def batch_process_directory(input_dir, output_dir):
    files = glob.glob(os.path.join(input_dir, '*.csv'))
    for f in files:
        process_file(f, output_dir)

# === Run the script ===
batch_process_directory(
    input_dir='/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Files_To_Pivot',
    output_dir='/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Pivoted_2706'
)