import os
import polars as pl

def list_col_names(directory, output_path):
    data = []

    for file in os.listdir(directory): #loops through directory of files
        if not file.lower().endswith('.csv'):
            continue  # Skip non-CSV files

        full_path = os.path.join(directory, file)

        headers = pl.read_csv(full_path, skip_rows=2, has_header=True, n_rows=0,encoding="latin1",
                              truncate_ragged_lines=True,infer_schema_length=0).columns

        #latin1 encoding ensures that every data point is read as a string
        file_stem = os.path.splitext(file)[0] #removes csv from file name

        data.append(pl.DataFrame({
            "hospital_name": file_stem,
            "col_names": [headers],
        }))

    ret =  pl.concat(data, how="vertical")
    ret.write_csv(output_path)
    return ret

list_col_names(" ", " ")
