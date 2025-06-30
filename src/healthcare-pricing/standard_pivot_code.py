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
    header_row = find_header_row(file_path)

    # Checking header is found
    if header_row is None:
        print(f"Header not found in: {file_path}")
        return

    try:
        df = pl.read_csv(file_path, skip_rows = header_row, has_header=True,encoding="latin1",infer_schema_length=0)
    
    except pl.exceptions.ComputeError:
       df = pl.read_csv(file_path, skip_rows = header_row, has_header=True,encoding="latin1",
                                infer_schema_length=0, 
                                quote_char=None)
    
    # Cleaning column names
    df.columns = [col.strip() for col in df.columns]


    #Identify id_vars using common known column parts
    id_vars = [col for col in df.columns if any(prefix.lower() in col.lower() for prefix in [
        "CDM","CATEGORY",
        'description', 'code', 'billing_class', 'setting',
        'drug_unit_of_measurement', 'drug_type_of_measurement',
        'modifiers', 'standard_charge | gross', 'standard_charge|discounted_cash',
        'standard_charge|min', 'standard_charge | max', 'additional_generic_notes'])]

    #these are the variables that will uniquely identify each row
    id_vars = []
    for col in df.columns:
        for prefix in [
        "CDM","CATEGORY",
        'description', 'code', 'billing_class', 'setting',
        'drug_unit_of_measurement', 'drug_type_of_measurement',
        'modifiers', 'standard_charge|gross', 'standard_charge|discounted_cash',
        'standard_charge|min', 'standard_charge|max', 'additional_generic_notes']:
            if prefix.lower() in col.lower().replace(" ", ""):
                id_vars.append(col)
                break
    for c in df.columns:
        try:
            int(c)
            id_vars.append(c)  # Add numeric columns as id_vars
        except ValueError:
            pass 

    # the variables that we will melt
    value_vars = [col for col in df.columns if col not in id_vars]
    if not value_vars:
        print(f"No insurance columns found in: {file_path}")
        return
    df.write_parquet("tmp.parquet")
    df = pl.scan_parquet("tmp.parquet")


    # pivot from wide to long
    df_long = df.unpivot(index = id_vars, on = value_vars, variable_name="field", 
                         value_name="value").drop_nulls(subset=["value"])

    
    # tagging whether field has insurance info or not --> useful to us
#     df_long = df_long.with_columns(
#     (pl.col("field").str.count_matches(r"\|") > 1).alias("useful_field")
# )
    # print(df_long.filter(~pl.col("useful_field")).select("field", "useful_field").unique().head(10).collect())

    
    #gives us unique field names that are useful
    unique_fields = (
    df_long
    .select("field")
    .unique().filter(
        pl.col("field").str.contains(r"\|")
    )
) 

    print(df_long
    .select("field")
    .unique().filter(
        ~pl.col("field").str.contains(r"\|")
    ).collect())


   #spliting fiels on  | to separare it into type of payment, insurance plan and name, and methodology used
    split_fields = unique_fields.with_columns(
    pl.col("field")
      .str.split("|")
      .alias("split_list")
    ).with_columns(
            pl.when(
                (pl.col("field").str.contains("estimated") | pl.col("field").str.contains("additional"))
            ).then(
                pl.when(pl.col("field").str.count_matches(r"\|") == 1).then(
                    pl.col("split_list").list.get(1).alias("insurance_name")
                ).otherwise(
                    pl.col("split_list").list.get(1).alias("insurance_name") + 
                    "|" +
                    pl.col("split_list").list.get(2).alias("insurance_name")
            )).otherwise(
                # no estimated or additional
                pl.when(pl.col("field").str.count_matches(r"\|") == 2).then(
                    pl.col("split_list").list.get(1).alias("insurance_name")
                ).otherwise(
                    pl.col("split_list").list.get(1).alias("insurance_name") + 
                    "|" +
                    pl.col("split_list").list.get(2).alias("insurance_name")
                )
            )
        ).explode("split_list").filter(
        ~pl.col("insurance_name").str.contains(pl.col("split_list"), literal=True)
    ).group_by("field").agg(
        pl.col("insurance_name").first(),
        pl.col("split_list")
    ).with_columns(
        pl.col("split_list")
        .list.eval(pl.element().str.strip_chars())
        .list.filter(pl.element() != "")
        .alias("split_list")
    ).with_columns(
        pl.col("split_list").list.join("|"))
    


    df_long = df_long.join(split_fields, on="field")
    #print(df_long)
    id_vars.append('insurance_name')
    # pivot back to wide
    df_wide = df_long.collect().pivot(
        values = 'value', 
        index = id_vars, 
        on = 'split_list',
        aggregate_function = 'first').lazy()
    

    # splitting insurance_name to payer and plan name
    df_wide = df_wide.with_columns(
    pl.col("insurance_name").str.split("|").list.get(0).alias("payer name"),
    pl.col("insurance_name").str.split("|").list.get(1).alias("plan name")
    )
  

    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
    df_wide.sink_parquet(output_path)
    print(f"✅ Processed: {file_path} → {output_path}")

    return df_wide

# def batch_process_directory(input_dir, output_dir):
#     csv_files = glob.glob(os.path.join(input_dir, "*.csv"))

#     os.makedirs(output_dir, exist_ok=True)
#     output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
#     df_wide.sink_parquet(output_path)
#     print(f"✅ Processed: {file_path} → {output_path}")

#     # os.makedirs(output_dir, exist_ok=True)
#     # output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
#     # df_wide.write_parquet(output_path)
#     # print(f"✅ Processed: {file_path} → {output_path}")

def batch_process_directory(input_dir, output_dir):
    csv_files = glob.glob(os.path.join(input_dir, "*.csv"))
    for file_path in csv_files:
        print(file_path)
        output_path = os.path.join(output_dir, os.path.basename(file_path).replace(".csv", "_processed.parquet"))
        if os.path.exists(output_path):
            print(f"File already processed: {output_path}")
            continue
        process_file(file_path, output_dir)

# === RUN THE SCRIPT ===
batch_process_directory(
    input_dir='data/Files_To_Pivot',
    output_dir='data/Pivoted_2706'
)
