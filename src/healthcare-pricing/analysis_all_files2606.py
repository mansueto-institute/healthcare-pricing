import polars as pl 
import os

folder_path = "/Users/AnoushkaGehani/Desktop/Manseuto/hospital_files"
output_folder_path = "/Users/AnoushkaGehani/Desktop/Manseuto/hospital_files_analysed"

#create a for loop to iterate through all the files in the folder 

for filename in os.listdir(folder_path):
    if filename.endswith(".csv"):
        file_path = os.path.join(folder_path, filename)
        output_file_path = os.path.join(output_folder_path, f"analysed_{filename}")
        
        # Read the CSV file with Polars
        df = pl.read_csv(file_path, skiprows=2, on_bad_lines='skip')
        
        #create a list for the names in the description we want to fileter for 
        #description contains any of the keywords above, case-insensitively
        filter_keywords = ['APPENDECTOMY', 'CHOLECYSTECTOMY', 'HERNIA', 'COLONOSCOPY', 'GALLBLADDER', 'KNEE REPLACEMENT', 'HIP REPLACEMENT']
        # Filter the DataFrame for rows where 'description' contains any of the keywords
        df = df.filter(pl.col('description').str.contains('|'.join(filter_keywords), case=False, na=False))
        # If no rows match the filter, skip to the next file
        if df.is_empty():
            print(f"No matching rows found in {filename}. Skipping to the next file.")
            continue
        # Extracting unique values from the 'description' column
        
        #Extract Unique Codes and Metadata
        unique_descriptions = df['description'].unique()
        #Extracting unique values from the 'code|1' column
        #This will give us the unique codes associated with the filtered descriptions
        unique_codes = df['code|1'].unique()
        # Extracting unique values from the 'code|1|type' column
        code_type = df['code|1|type'].unique()

        #Match Codes with Descriptions and Additional Info
        #chcek duplicate code - Keeps only one row per unique combination of code, description, and code type.
        matched_codes_df = df[['code|1', 'description', 'code|1|type']].drop_duplicates()

        
        #Adds insurance plan names to the table using code|1 as the join key.
        matched_codes_df = matched_codes_df.join(
            df[['code|1', 'plan_name']].drop_duplicates(),
            on='code|1',
            how='left'
        )
        #Alerts you if some codes didn’t have a matching plan.
        if matched_codes_df['plan_name'].is_null().any():
            print(f"Warning: Some 'plan_name' values are missing in {filename}.")


        # Add standard_charge|negotiated_dollar and other relevant columns to the matched_codes_df DataFrame
        #joining on code|1
        matched_codes_df = matched_codes_df.join(
            df[['code|1', 'standard_charge|negotiated_dollar', 'billing_class', 'setting', 
                'drug_unit_of_measurement', 'drug_type_of_measurement', 'modifiers', 
                'standard_charge|gross', 'standard_charge|discounted_cash', 'payer_name', 
                'standard_charge|negotiated_percentage', 'standard_charge|negotiated_algorithm', 
                'estimated_amount', 'standard_charge|min', 
                'standard_charge|max', 'additional_generic_notes', 
                'additional_payer_notes']].drop_duplicates(),
            on='code|1',
            how='left'
        )
        
        #save the processed files to output flder
        matched_codes_df.write_csv(output_file_path)
        print(f"Data saved to {output_file_path}")


#
