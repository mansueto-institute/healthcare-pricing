import os
import polars as pl


csv_path = "/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/hospital_code_tracker.csv"
main_file = pl.read_csv(csv_path)

"""""
directory [files] = folder of raw hospital files
code_type [string] = hospital billing code type
output_path [string] = the new file output path

return [file] --> returns the new csv file with each code in each hospital

takes in a directory of raw hospital files and travereses them based on the column header names
listed in main_file based on the code type
"""""
def categorize_files(directory, code_type):
    data = pl.DataFrame({
    "hospital_name": pl.Series([], dtype=pl.String),
    f"{code_type[0]}": pl.Series([], dtype=pl.String),
    })

    for file in os.listdir(directory): #loops through directory of files
        if not file.lower().endswith('.csv'):
            continue  # Skip non-CSV files

        full_path = os.path.join(directory, file)

        df = pl.read_csv(full_path, skip_rows=2, has_header=True, encoding="latin1", truncate_ragged_lines=True, infer_schema_length = 0)
        #latin1 encoding ensures that every data point is read as a string

        df = df.rename({col: col.strip() for col in df.columns})

        file_stem = os.path.splitext(file)[0] #removes csv from file name
        rows = main_file.filter(pl.col("file_name") == file_stem)

        match_found = False

        for row in rows.iter_rows():
            column_to_check = row[1]  # column name from tracker

            if column_to_check not in df.columns:
                continue

            code_type_idx = df.get_column_index(column_to_check) + 1 #index of code type column
            code_type_col_name = df.columns[code_type_idx] #name of code type colulmn

            #Filter rows where code_type_col_name matches desired type
            filtered = df.filter(pl.col(code_type_col_name).is_in(code_type)).select(column_to_check)

            if filtered.height > 0: #if the code type exists add add the codes of given code type
                match_found = True
                data= data.vstack(pl.DataFrame({
                    "hospital_name": [file_stem] * filtered.height,
                    f"{code_type[0]}": filtered[column_to_check].cast(pl.String).to_list(),
                }))

        if not match_found: #flag for it the code exists anywhere in the file, if it doesn't put one row set to null
            data = data.vstack(pl.DataFrame({
                "hospital_name": [file_stem],
                f"{code_type[0]}": [None],
        }))
    #data.write_csv(output_path)
    return data

def pivot_wider(directory, code_type, output_path):
    result = categorize_files(directory, code_type)

    # Mark which rows have valid codes
    result = result.with_columns(
        pl.col(code_type[0]).is_not_null().alias("has_code")
    )

    # Pivot to wide format: each code becomes a column
    test_wide = result.pivot(
        columns=code_type[0],
        index="hospital_name",
        values="has_code",
        aggregate_function=pl.element().any()
    ).fill_null(False)  # Fill missing values with False (code not present)
    
    test_wide.write_csv(output_path)
    return test_wide

output = '/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/hospitals_CPT_HCPCS.csv'
data_folder = "/Users/sarahhussain/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicago Hospital Transparency Data"
result = pivot_wider(data_folder, ['CPT', 'HCPCS'], output)
print(result)

