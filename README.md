# **Chicagoland Health Price Transparency Data Analysis**

## **Project Purpose**
This project analyzes hospital price transparency data for the Chicagoland area, aiming to identify variations in payer-specific rates across hospitals. Using a curated dataset of 81 unique hospital price transparency files, we compare the median negotiated rates reported by the top five insurance companies—UnitedHealthcare, Aetna, Blue Cross Blue Shield (BCBS), Cigna, and Humana—across a set of 10 common procedures, identified using CPT codes.

By highlighting differences in pricing for the same procedures across hospitals and insurers, this analysis aims to support greater transparency, inform patient decision-making, and generate insights for policy and research on healthcare pricing variation in the region.

## **Building Our Dataset**
To build our dataset, we scraped, parsed, and standardized machine-readable hospital files—harmonizing formats across CSV, JSON, and Excel sources—to extract comparable payer‑specific pricing data. We used the Hospital Price Files Finder on hospitalpricingfiles.org, which aggregates publicly available price transparency files, and accessed individual hospital-specific price transparency pages to ensure comprehensive coverage.

## **Different Medical Billing Codes**
### CPT/HCPCS Codes:
CPT - Current Procedural Technology
HCPCS - Healthcare Common Procedure Coding System

These codes are five-digit numeric codes that report procedures, physician services, and diagnostic testing. Both codes include Level I and Level II codes. Level I codes identify procedures and are the same set of codes for both CPT and HCPCS. Level II CPT codes typically identify medical supplies and equipment. Level II HCPCS codes are primarily used for Medicare and Medicaid medical billing and begin with a single letter followed by four digits. 

### CPT/HCPCS Modifiers
Medical Billing code modifiers are used to provide additional information about a given medical procedure/service without changing the meaning of the code. Each modifier is two characters (letter or number) that are appended to a CPT/HCPCS code. For example, modifier 50 indicates that a procedure was performed on both sides of the body instead of one. While there is a modifiers column in many health price transparency files, they are often empty, and the modifiers then exist as part of a separate code column.

### MS-DRG Codes:
MS-DRG - Medicare Severity Diagnosis-Related Groups

These 3-digit codes are used to classify inpatient hospital cases into groups to determine how much Medicare will pay the hospital for treating a patient. MS-DRG codes are grouped based on patient diagnosis, procedures performed, age, sex, and discharge status. One MS-DRG code may include room charges, medications administered, and a procedure which is different from CPT/HCPCS codes that charge all of these services separately. 

### APR-DRG Codes:
APR-DRG - All Patient Refined Diagnosis-Related Groups

These codes are similar to MS-DRG codes in the sense that they group hospital cases into groups. The main difference is that APR-DRG codes are used by payers and hospitals as opposed to being used by Medicare. 

### CDM Codes:
CDM - Charge Description Master

These codes are standardized codes used to identify a hospital's services and their corresponding price. These CDM codes are unique to each hospital and serve as an internal mapping to other codes. 

### RC Codes:
RC - Revenue Codes

These codes are used to identify specific accommodation types of services. Each RC code is 3-4 digits and often describes charges for private rooms, radiology & lab services, or physical therapies. 

### NDC Codes:
NDC - National Drug Codes

These codes are used to identify drugs and consist of 11 digits that specify the labeler, product, and package code. 

## **Final Dataset Schema**
Note that all the numeric columns were cleaned to remove any 99999999999 values and cast the values from a string to a float. The original columns still exist in the dataset but are not used in any analysis.
* hospital name: raw hospital file name
* Description: description of a given procedure
* Category: describes very specific procedures such as cardiac catheterization 
* Setting: indicates if a procedure is inpatient or outpatient
* Billing Class: refers to the type of billing associated with a servic,e including "professional", "facility", or "both"
* Modifiers: modifications added to a procedure
* code|1-5: numeric or alphanumeric billing code
*code|1-5|type: indicated medical billing code type (CPT, HCPCS, MS-DRG, etc.)
* Drug Type: type of medication being provided 
* Drug Unit: how the drug is being measured
* Standard Charge|Gross: the price that a hospital uses when negotiating with insurance companies to come up with a negotiated rate. This price is often inflated and is rarely what an individual will be charged with, even if they don't have insurance
* Standard Charge|Min_clean: The lowest negotiated rate any insurance company pays the hospital for a given service
* Standard Charge|Max_clean: The highest negotiated rate any insurance company pays the hospital for a given service
* Standard Charge|Discounted Cash Clean: the reduced price a hospital offers to patients who pay for services in cash or with a cash equivalent
* Estimated Amount|Insurance_clean: the estimated negotiated rate based on past rates given to the hospital by an insurance provider or what the hospital expects to receive from that insurance provider
* Compared Rates: the way in which negotiated rates differ across different providers and insurance plans
* Payer Name: name of an insurance provider
* Plan Name: name of the specific plan name for a given insurance provider
* Insurance Negotiated Dollar_clean: the price an insurance provider pays a hospital for a given procedure, which is negotiated between the hospital and insurance provider
* Insurance Negotiated Percent_clean: the percent of billed charges that an insurance provider has agreed to pay for a specific service
* Insurance Methodology: the way in which the hospital is reimbursed by the insurance provider
* Insurance Negotiated Algorithm: represents how hospitals determine the negotiated price for a service based on contracts with insurance providers
* Additional Payer Notes: notes that are specific to each insurance provider
* Additional Generic Notes: notes that are specific to the hospital or service being provided
* cpt_code: column that includes only CPT/HCPCS codes
* ms_drg_code: column that includes only MS-DRG codes
* apr_drg_code: columns that only include APR-DRG codes
* Final Rate_estimated (What our data analysis uses): standardized rate column where if negotiated price doesn't exist, then the estimated amount is taken before calculating the dollar amount using gross charge and negotiated percent
* Final Rate_percent: standardized rate column where negotiated dollar is calculated using the gross charge if negotiated dollar is not present, otherwise, take the estimated amount
* hospital name 2.0: the standardized hospital names

## **File Processing**
Each price transparency file has a slightly different schema, which requires significant processing and standardization steps. Some files followed a wide format where different insurance companies (Payers) spanned across hundreds of columns. Other files followed a long format where Payers were condensed into one column, and a few files were condensed into JSONs. 
1. Convert any JSON files to Long Files using jsontocsv.py
2. Convert any wide files to Long using standard_pivot_code.py
        * run process_file() first
        * for any files that fail to convert in process_file() run print_header() and copy the columns that require pivoting into simple_pivot()
        * Note that both of these functions return polar dataframes,s o they must be manually written into a folder
3. Create a column mapping file to convert column names from the original healthcare transparency file to a standardized set of headers. The mapping file must be a CSV and be written using id and col as the two header columns. The base of the mapping file should include all standardized column names under 'id' and one variation of these column names under 'col'.  
        * Note: For the mapping functions to work effectively there must be an id for every column that is needed in the final standardized file
4. Using the mapping file just created, run create_headers_mapping() in combine.py
        * For any files that crash or run into errors are due to schema errors. In this case try running clean_quote_chars() in combine.py on the failing file and re-run the mapping with the cleaned file. If this does not work, manually editing the file may be required.
5. Manually add any column names that were not automatically matched. You can see potential matchings or simply print out the unmatched column names (recommended)
6. Once the mapping is complete run join_files() in combine.py on a directory containing files that are all in long format. This function will call standardize_file() which will standardize all the column names and concatenate the standardized files into one master sheet and save as a parquet file
7. In the same manner as before create a Payer Mapping file and a Plan Mapping file (optional as none of our code analysis requires this). Have the 'id' column be the standardized payer name and 'col' be the payer name in the original files
8. Manually add any payer names that were not automatically matched. You can use the same checks as the header_mapping function to print out unmatched Payer Names
9. Using this Payer Mapping file, run standardize_insurance_names() on the standardized and combined master sheet
10. Some files include Medicare Advantage and Medicaid plans in the Payer column. In this case, they can be mapped as seperate payers; however, many files only include this information in the plan column. To correct this locate the different variations of how Medicare and Medicaid are written in these plans and create a list of strings to be passed through map_mcrs() in procedure_analysis.py. For example some names may appear as "Aetna Medicare Advantage" and "Aetna MCR". To remove these pass the list of strings as ["Medicare", "MCR"]
11. Preprocess data in preprocess.py. This code will remove any '9999999999' values in price colums and create an '_clean' version of the column and cast these columns to floats.
11. Analyze and visualize final dataset. Analysis and visualizations of our dataset are in analysis_v2.ipynb, analysis_sarah_anoushka.ipynb, and analysis_kalysa.ipynb

## **Analysis Methodology**
To put estimate the price of any given procedure we standardized flat rates using the following order of preference:
1. Negotiated Dollar: Used directly
2. Estimated Allowed Amount: Used if negotiated dollar is not available
3. Percent of Billed Charges: Multiplies the standard gross charge by the negotiated percent if no other type is available. 

Next, we filter behavioral and children's hospitals out of our analysis. We further filter for the top five insurance providers (Cigna, Blue Cross Blue Shield, Aetna, Humana, and UnitedHealthCare). Most visualizations take the median of all the plans provided in the hospital for each of the five payers as thousands of insurance plans exist and are difficult to match accurately. Another reason for taking the median is slight price differences caused by CPT/HCPCS modifiers since it is difficult to distingish what modifiers are likely to be added to a given procedure. 

Available code for analysis may be broken up into the following categories:
1. Median Price Distributions: Any graphs that analyze median prices will display the distribution across all filtered hospitals and take the median of the negotiated dollar amount each payer reports in a given hospital
2. Plan Distributions: Any graphs that analyze plan distribution will show the interquartile range for all available plans in a hospital or plot all plans on an axis for a more informative display
3. Weighted Price Rankings: Any graphs that analyze prices by rankings will take frequently appearing codes across all inputed hospitals and output a ranking from most to least expensive hospitals
4. Discounted Cash Dsitributions: Any graphs that analyze discounted cash will take the median of the discounted cash for a given procedure at a given hospital. Some visualizations may also compare discounted cash to negotiated rates

All methods of analysis can be found in visualize.py.
