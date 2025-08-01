import polars as pl
import os
import xlsxwriter
from dotenv import load_dotenv
load_dotenv()

hosp_file = os.getenv("MASTER_PROCESSED")
output_path = os.getenv('DELIVERABLE')

# consolidated list of codes
# for MS-DRG using the most frequently occuring code across all hospital
all_cpt_codes = ['44970', '59510', '27130', '27447', '43235', '93306', '92920', 
                 '63047', '90935', '45378', '76805', '73630', 
                 '74177', '77067', '78306']

all_ms_codes = ['342', '788', '470', '392', '251', '029', '682' ]

all_apr_codes = []


df = pl.scan_parquet(hosp_file)

def filter_data(df):
    """
    Filters master hopital file to relevant variables, 
    drops behavioral abd childrens' hospitals. 

    Input: 
    df: polars df 

    Returns: filtered polars df
    """

    # only selecting cols that we need
    df_filt = df.select(pl.col(['hospital name 2.0', 'Payer Name', 
                  'Standard Charge|Discounted Cash_clean', 
                  'Standard Charge|Gross_clean', 'Final Rate_estimated', 
                  'cpt_code', 'ms_drg_code', 'apr_drg_code', 'Plan Name', 'Modifiers']))
    
    df_filt = df_filt.rename({"hospital name 2.0": "hospital_name"})
    
    # filtering to include only the top 5 payers
    df_filt = df_filt.filter(pl.col('Payer Name').is_in(["UnitedHealthCare (UHC)", 
                                                         "Aetna", 
                                                         "Blue Cross Blue Shield (BCBS)", 
                                                         "Cigna", "Humana", 
                                                         "Medicare"]))
    # removing behavioral and childrens hospitals from our analysis
    unselected_hospitals = ['Garfield Park Behavioral Hospital', 
                        'Streamwood Behavioral Healthcare System', 
                        'Chicago Behavioral Hospital', 
                        'Silver Oaks Behavioral Hospital', 
                        'Montrose Behavioral Health Hospital', 
                        'Ascension Alexian Brothers Behavioral Health Hospital', 
                        'Ann & Robert H. Lurie Childrens Hos',
                        'Schwab Rehabilitation Hospital',
                        'La Rabida Children’s Hospital', 
                        'Marianjoy Rehab Hospital & Clinic']
    
    df_filt = df_filt.filter(~pl.col('hospital_name').is_in(unselected_hospitals))

    # removing roseland from our analysis
    df_filt = df_filt.filter(pl.col('hospital_name')!= 'Roseland Community Hospital')

    return df_filt




# call filter_data function
df_clean = filter_data(df)


# loop over the different code types to generate a seprarate
# excel workbook for each

code_types = ['cpt_code', 'ms_drg_code', 'apr_drg_code']

for type in code_types: 
    file_path = os.path.join(output_path, f"{type}.xlsx")
    workbook = xlsxwriter.Workbook(file_path)

    if type == 'cpt_code':
        all_codes = all_cpt_codes
    if type == 'ms_drg_code': 
        all_codes = all_ms_codes

    # for now skipping apr_drg codes 
    if type == 'apr_drg_code':
        continue

    for code in all_codes:
        worksheet = workbook.add_worksheet(code)
        df_filt = \
                df_clean.filter(pl.col(type) == code).group_by('hospital_name',
                                                        'Payer Name').agg(
                                                            [pl.col('Standard Charge|Discounted Cash_clean').median().alias('median_discounted_cash'),
                                                                pl.col('Standard Charge|Gross_clean').median().alias('median_gross_charge'), 
                                                                pl.col('Final Rate_estimated').median().alias("median_negotated_dollar")]).collect()
        

        
        # Write header
        for col_idx, col_name in enumerate(df_filt.columns):
            worksheet.write(0, col_idx, col_name)


        # Write data
        for row_idx, row in enumerate(df_filt.iter_rows(), start=1):
            for col_idx, value in enumerate(row):
                worksheet.write(row_idx, col_idx, value)
        
    workbook.close()
        


