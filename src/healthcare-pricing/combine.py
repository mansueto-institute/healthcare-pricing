import os
import polars as pl

def list_col_names(directory, output_path):
    data = pl.DataFrame({
    "hospital_name": pl.Series([], dtype=pl.String),
    "col_names": pl.Series([], dtype=pl.String),
    })

    for file in os.listdir(directory): #loops through directory of files
        if not file.lower().endswith('.csv'):
            continue  # Skip non-CSV files

        full_path = os.path.join(directory, file)

        df = pl.read_csv(full_path, n_rows=4, has_header=True, encoding="latin1", truncate_ragged_lines=True, infer_schema_length = 0)
        #latin1 encoding ensures that every data point is read as a string
        file_stem = os.path.splitext(file)[0] #removes csv from file name
        col_headers = df.row(2)
        df_to_add = pl.DataFrame({
            "hospital_name": file_stem,
            "col_names": col_headers,
        })

        data.extend(df_to_add)

    data.write_csv(output_path)
    return data

list_col_names("healthcare-pricing/Chicago Hospital Transparency Data", r"C:\Users\blunt\Downloads\standardization_sheet.csv")
