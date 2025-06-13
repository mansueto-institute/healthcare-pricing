import os
import polars as pl
import pandas as pd
print(os.getcwd())
csv_path = "hospital_code_tracker 2.csv"
main_file = pl.read_csv(csv_path)

def categorize_files(directory, code_type, output_path):
    data = pl.DataFrame({
    "hospital_name": pl.Series([], dtype=pl.String),
    f"{code_type}": pl.Series([], dtype=pl.String),
    })

    for file in os.listdir(directory):
        if not file.lower().endswith('.csv'):
            continue  # Skip non-CSV files

        full_path = os.path.join(directory, file)

        df = pl.read_csv(full_path, skip_rows=2, has_header=True, encoding="latin1", truncate_ragged_lines=True)

        file_stem = os.path.splitext(file)[0] #removes csv from file name
        rows = main_file.filter(pl.col("file_name") == file_stem)

        for row in rows.iter_rows():
            column_to_check = row[1]  # column name from tracker
            if column_to_check not in df.columns:
                continue

            code_type_idx = df.get_column_index(column_to_check) + 1
            code_type_col_name = df.columns[code_type_idx]

            # Filter rows where code_type_col_name matches desired type
            filtered = df.filter(pl.col(code_type_col_name) == code_type).select(column_to_check)

            if filtered.height > 0:
                new_rows = pl.DataFrame({
                    "hospital_name": [file_stem] * filtered.height,
                    f"{code_type}": filtered[column_to_check].cast(pl.String).to_list(),
                })
                data = data.vstack(new_rows)
    data.write_csv(output_path)
    return data




def pivot_wider(directory, code_type, output_path):
    result = categorize_files(directory, code_type, output_path)
    # add a column that takes T/F value for each type of code
    result = result.with_columns(
    pl.lit(True).alias("has_code")
)
    # pivot wider
    test_wide = result.pivot(code_type, 
                         index="hospital_name", 
                         values="has_code", 
                         aggregate_function=pl.element().any()).fill_null(False)
    
    return test_wide



output = '/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/test_SH.csv'
result = pivot_wider('test_folder', "RC", output)
print(result)