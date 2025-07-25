import polars as pl
import os

#Set input and output directories
folder_path = "/Users/AnoushkaGehani/Desktop/Manseuto/hospital_files"
output_folder_path = "/Users/AnoushkaGehani/Desktop/Manseuto/hospital_files_analysed"

#Ensure output directory exists
os.makedirs(output_folder_path, exist_ok=True)

#Keywords to filter for in the 'description' column
filter_keywords = [
    'APPENDECTOMY', 'CHOLECYSTECTOMY', 'HERNIA',
    'COLONOSCOPY', 'GALLBLADDER', 'KNEE REPLACEMENT', 'HIP REPLACEMENT'
]

#Iterate over all CSV files in the folder
for filename in os.listdir(folder_path):
    if filename.endswith(".csv"):
        file_path = os.path.join(folder_path, filename)
        output_file_path = os.path.join(output_folder_path, f"analysed_{filename}")
        
        try:
            #Load the file, skipping the first two rows (common in original file data)
            df = pl.read_csv(file_path, skip_rows=2)
        except Exception as e:
            print(f"Error reading {filename}: {e}")
            continue

        #Filter rows where 'description' contains one of the keywords
        if "description" not in df.columns:
            print(f"'description' column missing in {filename}. Skipping.")
            continue

        df = df.filter(pl.col("description").str.contains('|'.join(filter_keywords), case=False, literal=False, na=False))

        if df.is_empty():
            print(f"No matching rows found in {filename}. Skipping.")
            continue

        #Extract relevant identifiers and join metadata
        matched_codes_df = df.select([
            "code|1", "description", "code|1|type"
        ]).unique()

        #Join with plan_name
        matched_codes_df = matched_codes_df.join(
            df.select(["code|1", "plan_name"]).unique(),
            on="code|1", how="left"
        )

        #Warn if plan_name is missing
        if matched_codes_df["plan_name"].is_null().any():
            print(f"Warning: Some plan_name values are missing in {filename}.")

        #Join with remaining price and classification fields
        additional_cols = [
            "standard_charge|negotiated_dollar", "billing_class", "setting", 
            "drug_unit_of_measurement", "drug_type_of_measurement", "modifiers", 
            "standard_charge|gross", "standard_charge|discounted_cash", "payer_name", 
            "standard_charge|negotiated_percentage", "standard_charge|negotiated_algorithm", 
            "estimated_amount", "standard_charge|min", "standard_charge|max", 
            "additional_generic_notes", "additional_payer_notes"
        ]

        available_cols = [col for col in additional_cols if col in df.columns]

        matched_codes_df = matched_codes_df.join(
            df.select(["code|1"] + available_cols).unique(),
            on="code|1", how="left"
        )

        #Write to output folder
        matched_codes_df.write_csv(output_file_path)
        print(f"✅ Processed and saved: {output_file_path}")
