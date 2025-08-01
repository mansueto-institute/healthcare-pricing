import polars as pl
import altair as alt
import math
import seaborn as sns
from matplotlib import pyplot as plt
from typing import List, Tuple
import os
from dotenv import load_dotenv
from procedure_analysis import create_hospital_insurance_table
import pandas as pd # for plotly visualizations
import plotly.graph_objects as go 
import plotly.express as px
import plotly.io as pio


load_dotenv()
df = os.getenv("MASTER_FILE")
deliverables_folder = os.getenv("DELIVERABLE")

cpt_codes = { #list of 10 cpt  medical_code
    "Appendectomy": '44970', 
    "C-Section": '59510',
    "Hip Arthoplasty": '27130', 
    "Knee arthroplasty": '27447', 
    "Upper GI Endoscopy": '43235', 
    "Diagnostic Echocardiogram": '93306', 
    "PCI": '92920', 
    "Laminectomy": '63047', 
    "Hemodialysis": '90935', 
    "Colonoscopy": '45378', 
    "Ultrasound": '73130', 
    "X-Ray": '76770'
}

ms_drg_codes ={ #list of 10 ms-drg codes
    "Appendectomy": '342', 
    "C-Section": '788',
    "Hip Arthoplasty": '470', 
    "Knee arthroplasty": '470', 
    "Upper GI Endoscopy": '392', 
    "Diagnostic Echocardiogram": None,
    "PCI": '251', 
    "Laminectomy": '029', 
    "Hemodialysis": '682', 
    "X-Ray": None, 
    "Colonoscopy": None,
    "Ultrasound": None, 


}

apr_drg_codes = {
    "Appendectomy": ['233', '234'], 
    "C-Section": ['539', '540'],
    "Hip Arthoplasty": ['323', '324'], 
    "Knee arthroplasty": ['325', '326'], 
    "Upper GI Endoscopy": ['240','241','242', '243', '244', '245', '246', 
                           '247', '248', '249'], 
    "Diagnostic Echocardiogram": None, 
    "PCI": ['174', '175'], 
    "Laminectomy": ['310'], 
    "Hemodialysis": ['440', '441', '442', '443', '444', '445', '446', '447', 
                     '461', '462', '463', '465', '466' '468', '469', '470'], 
    "Colonoscopy": None, 
    "Ultrasound": None,
    "X-Ray": None
}

lst_codes = {
    "cpt_code": [cpt_codes, "CPT"],
    "ms_drg_code" : [ms_drg_codes, "MS-DRG"],
    "apr_drg_code" : [apr_drg_codes, "APR-DRG"]
}

all_cpt_codes = ['44970', '59510', '27130', '27447', '43235', '93306', '92920', 
                 '63047', '90935', '45378', '76805', '73630', 
                 '74177', '77067', '78306']

all_ms_codes = ['342', '788', '470', '392', '251', '029', '682' ]
#all_apr_codes = []

# top 10 hospitals based on the number of beds they have
top_10_hosps = ['University Of Chicago Hospitals', 'Advocate Christ Medical Center', 
                'Rush University Medical Center', 'Loyola University Medical Center', 'Advocate Lutheran General Hospital', 
                'Northwest Community Hospital', 'Palos Community Hospital', 'John H. Stroger, Jr. Hospital of Cook County', 
                'Ingalls Memorial Hospital', 'Mercyhealth Hospital & Medical Center - Harvard']

hos_to_rename = [ #hospital names are too long and require renaming to make graph displays better
    "AMITA Health Adventist Medical Center GlenOaks", "John H. Stroger, Jr. Hospital of Cook County", "OSF Little Company Of Mary Hospital", "Garfield Park Behavioral Hospital",
    "Advocate South Suburban Hospital","Streamwood Behavioral Healthcare System","Community First Medical Center","Chicago Behavioral Hospital","Mercyhealth Hospital & Medical Center - Harvard",
    "Rush University Medical Center","Advocate Lutheran General Hospital","Silver Oaks Behavioral Hospital","Ascension Mercy","Loretto Hospital","Glenbrook Hospital",
    "Ascension St Mary Chicago - Saint Mary Campus","Saint Anthony Hospital","Holy Cross Health","Ascension Saint Francis",
    "Insight Hospital & Medical Center","Skokie Hospital","Jackson Park Hospital & Medical Center","RML Specialty Hospital - Chicago",
    "Shriners Hospitals for Children — Chicago","West Suburban Medical Center","Northwestern Medicine McHenry Hospital","Elmhurst Memorial Hospital",
    "AMITA Health Adventist Medical Center Bolingbrook","Ascension St Alexius","Montrose Behavioral Health Hospital","Ascension Alexian Brothers Behavioral Health Hospital",
    "St. Bernard Hospital","Shirley Ryan Abilitylab","Advocate Trinity Hospital","Ascension Resurrection","Ascension Alexian Brothers",
    "Northwestern Medicine Central DuPage Hospital","Evanston Hospital","Ann & Robert H. Lurie Childrens Hos","Hartgrove Hospital","Mercyhealth Crystal Lake Hospital & Medical Center",
    "Roseland Community Hospital","AMITA Health Adventist Medical Center La Grange","Saint Mary of Nazareth Hospital","Advocate Sherman Hospital","Thorek Memorial Hospital Andersonville",
    "Franciscan Health Olympia Fields","Thorek Memorial Hospital","Loyola University Medical Center","Ascension Saint Joseph Chicago","Ascension Saint Joseph Elgin",
    "University of Illinois Hospital","Kindred Hospital Chicago - North","Advocate Illinois Masonic Medical Center","Rush Copley Memorial Hospital","Rush Oak Park Hospital",
    "Silver Cross Hospital","Palos Community Hospital","South Shore Hospital Corporation","Northwestern Medicine Delnor Hospital","Macneal Hospital","Schwab Rehabilitation Hospital",
    "Edward Hospital","Advocate Good Samaritan Hospital","Gottlieb Memorial Hospital","Swedish Hospital","Humboldt Park Health","Northwestern Memorial Hospital","La Rabida Children's Hospital",
    "Riveredge Hospital","University Of Chicago Hospitals","Marianjoy Rehab Hospital & Clinic","Weiss Memorial Hospital","Northwest Community Hospital","Mount Sinai Hospital","Advocate Christ Medical Center","Holy Family Hospital",
    "Ingalls Memorial Hospital","AMITA Health Adventist Medical Center Hinsdale","Linden Oaks Hospital"
]

abbv_hos_names = [ #abbreviated hospital names
    "GlenOaks","Cook County","OSF Mary","Garfield BH","South","Streamwood BH","Community First","Chicago BH","Harvard","Rush University","Lutheran","Silver BH","Mercy","Loretto","Glenbrook","St Mary",
    "St.Anthony","Holy Cross","St.Francis","Insight","Skokie","Jackson Park","RML Specialty","Shriners","West Suburban","NU McHenry","Elmhurst","Bolingbrook","St.Alexius",
    "Montrose BH","Alexian BH","St. Bernard","Shirley Ryan","Trinity","Resurrection","Alexian","NU DuPage","Evanston","Ann & Robert","Hartgrove","Crystal","Roseland","LaGrange",
    "Nazareth","Sherman","Thorek Andersonville","Franciscan","Thorek Memorial","Loyola","Chicago","Elgin","U of I","Kindred North","Illinois","Rush Copley","Rush Oak Park","Silver Cross","Palos","South Shore","NU Delnor",
    "Macneal","Schwab","Edward","Samaritan","Gottlieb","Swedish","Humboldt","NU Memorial","La Rabida","Riveredge","UChicago","Marianjoy","Weiss","Northwest",
    "Mount Sinai","Christ","Holy Family","Ingalls","Hinsdale","Linden Oaks"]

def output_file(dataframe: pl.DataFrame, folder_name: str, file_name: str) -> None:
    """
    writes a polars dataframe to an output folder

    dataframe [Dataframe]: Polars dataframe
    folder_name [str]: name of folder the dataframe will be exported into
    file_name [str]: name for the exported file (must have a file extension)
    """
    cwd = os.getcwd() #grabs current directory

    dir_path = os.path.join(cwd, folder_name)

    file_path = os.path.join(cwd, folder_name, file_name)

    if os.path.isdir(dir_path): #if directory exists, write it
        dataframe.write_csv(file_path)
    else: #if directory does not exist, create it, then write it
        os.mkdir(dir_path)
        dataframe.write_csv(file_path)

def output_chart(chart: alt.Chart | alt.FacetChart, folder_name: str, chart_name: str) -> None:
    """
    **MUST HAVE vl-convert INSTALLED**
    
    writes an altair chart to an output folder

    chart [alt.Chart | alt.FacetChart]: the chart to be exported
    folder_name [str]: name of folder the chart will be exported into
    chart_name [str]: name for the exported file (must have a file extension)
    """
    cwd = os.getcwd()

    dir_path = os.path.join(cwd, folder_name)

    file_path = os.path.join(cwd, folder_name, chart_name)

    if os.path.isdir(dir_path):
        chart.save(fp = file_path, engine="vl-convert", format = 'png')
    else:
        os.mkdir(dir_path)
        chart.save(fp = file_path, engine="vl-convert", format = 'png')

def create_code_frequency_table(dataframe: str, code_col: str, code_list: List[str] = []) -> pl.DataFrame:
    """
    creates a code frequency table for every code of interest or by default every code of a certain type based on the number of 
    hospitals that have at least one code of that type

    dataframe [Dataframe]: path to mastersheet of health price transparency files
    code_col [str]: column where medical billing codes of interest exist
    code_list: Optional list of specific codes to look at, otherwise looks at all codes in the masterfile of a given type

    returns Lazyframe[code_frequency_df] that lists every code of a specific type and the frequency of which it occurs throughout the filtered hospitals 
    """
    df = pl.scan_parquet(dataframe)

    df = df.select(["hospital name 2.0", code_col, "Payer Name"]).filter(
            (pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"]))
                & (pl.col(code_col).is_not_null()) #filters for top 5 insurance and that code_col isn't null
        ).unique(["hospital name 2.0", code_col])
    
    print(df.collect())

    hosp_count = df.select("hospital name 2.0").unique().collect().shape[0]

    print(hosp_count)

    if code_list != []:
        df = df.filter(pl.col(code_col).is_in(code_list))

    code_frequency_df = df.group_by(
        [code_col]
    ).agg(
        (pl.col("hospital name 2.0").count()/hosp_count)
    ).rename(
        {"hospital name 2.0": "frequency"}
    ).sort(
        by="frequency", descending=True
    ).collect()


    return code_frequency_df

def create_min_max_vis(file: str, code_col: str, medical_code: str, 
                       color_scheme: alt.Scale, hospital_list = [], quartile = [0.25, 0.75]) -> Tuple[alt.FacetChart, pl.DataFrame]:
    """
    takes in standardized hospital price transparency master file and a medical billing code and visualizes the interquartile range an insurer will pay each hospital

        file [str]: file path to standardized hospital price transparency file
        code_col [str]: column where medical billing code of interest exists
        code [str]: the medical billing code of interest
        hospital_list [str]: the list of hospitals to keep on chart, defaults to all
        quartile [List[float]]: A list of floats between 0.0 and 1.0 - list should be exactly two numbers between this range

    returns a Tuple[dumbell_chart, min_max_df] with a dumbell plot and a polars Dataframe with the interquartile values for each hospital and payer that exists within the data
    """
    df = pl.scan_parquet(file)

    #filters by medical billing code and top 5 insurance payers
    if hospital_list != []:
        df = (df.select(["hospital name 2.0", code_col, "Final Rate_estimated", "Payer Name", "Plan Name"])
            .filter(
                (pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"]) 
                & (pl.col(code_col) == medical_code) & (pl.col("hospital name 2.0").is_in(hospital_list))
                )
                )
            )
    else:
        df = (df.select(["hospital name 2.0", code_col, "Final Rate_estimated", "Payer Name", "Plan Name"])
            .filter(
                (pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"]) 
                    & (pl.col(code_col) == medical_code)
                )
            )
        )
        
        
    min_max_df = df.group_by(["hospital name 2.0", "Payer Name"]).agg([ #creates a dataframe that documents the min and max value an insurer pays each hospital
        (pl.col("Final Rate_estimated").quantile(quartile[0], interpolation='linear').alias("Min")), #lower quartile
        (pl.col("Final Rate_estimated").quantile(quartile[1], interpolation='linear').alias("Max")), #higher quartile
    ]).drop_nulls().with_columns(pl.col('hospital name 2.0').replace(hos_to_rename, abbv_hos_names).alias("Hospital")).collect()

    
    min_tick = min_max_df["Min"].min()
    max_tick = min_max_df["Max"].max()

    min_log_val = math.floor(math.log10(min_tick)) #first value of log scale
    max_log_val = math.ceil(math.log10(max_tick)) #last value in log scale

    custom_ticks = [] #ticks for log scale

    steps = max_log_val - min_log_val + 1

    for i in range(steps): #creates ticks for log scale
       custom_ticks.append(10**(min_log_val + i))

    base = (
        alt.Chart(min_max_df).encode(
            y=alt.Y('Payer:N', axis=alt.Axis(title=None, grid=True)), 
            color=alt.Color('Payer Name:N', title='Payer', scale=color_scheme),
            tooltip=['Hospital', 'Payer Name', 'Min', 'Max']
        )
        .properties(height=100)
    )
    
    min_points = base.mark_point(size=60, filled=True).encode( #creates min point values using log scale
        x=alt.X('Min:Q', title='Rate ($)', scale=alt.Scale(type="log", domain=[10 ** min_log_val, 10 ** max_log_val], base=10), axis=alt.Axis(values=custom_ticks)),
        y = alt.Y('Payer Name:N')
    )
    
    max_points = base.mark_point(size=60, filled=True).encode( #creates max point values using log scale
        x=alt.X('Max:Q', title='Rate ($)', scale=alt.Scale(type="log", domain=[10 ** min_log_val, 10 ** max_log_val], base=10), axis=alt.Axis(values=custom_ticks)),
        y = alt.Y('Payer Name:N')
    )
    
    lines = base.mark_rule(strokeWidth=2).encode( #creates dumbell lines using log scale
        x=alt.X('Min:Q', scale=alt.Scale(type="log", domain=[10 ** min_log_val, 10 ** max_log_val], base=10), axis=alt.Axis(values=custom_ticks)),
        x2='Max:Q',
        y = alt.Y("Payer Name", title=None, axis=alt.Axis(labels=False))
    )
    
    # Combine all elements
    dumbell_chart = (lines + min_points + max_points).properties(width=1300).facet(
        facet=alt.Facet('Hospital:N', header=alt.Header(labelOrient = 'left', labelAngle=0, labelAlign='left', labelPadding=10, labelBaseline='middle', labelFontSize=14, labelFontStyle='bold')),
        columns=1 
    ).resolve_scale(y='shared').configure().properties(
        title =alt.TitleParams(text=f"Range of Prices for {medical_code} Medical Billing Code Across Chicagoland Hospitals\n", anchor='middle'),
        padding=20,
        bounds ='flush', #removes facet grid outlines
        spacing={"row": 2, "column": 150},
    ).configure_view(
        stroke=None,
    )

    output_file(min_max_df, "10% to 90% Interquartile Tables", f"{medical_code} Medical Billing Code.csv")
    output_chart(dumbell_chart, "10% to 90% Interquartile Tables Visuals", f"{medical_code} Medical Billing Code.png")


    return dumbell_chart, min_max_df

"""
creates a table of median rates across each hospital for a specific insurance company for a given medical billing code type (CPT, MS-DRG, or APR-DRG)

dataframe [str]: file path to master hospital price transparency file 
code_col [str]: column where the code of interest

returns a polars LazyFrame[insur_df] table filtered out for top 5 insurance companies and medical billing codes of a specific type
"""
def create_insur_table(dataframe: str, code_col: str) -> pl.LazyFrame:
    df = pl.scan_parquet(dataframe)

    #filtered for needed columns and Blue Cross insurance only
    df = df.select(
        ["hospital name 2.0", code_col, "Standard Charge|Gross_clean", "Payer Name", "Plan Name", "Final Rate_estimated"]
    ).filter(
        (pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"])) & (pl.col("Final Rate_estimated").is_not_null()) & (pl.col(code_col).is_not_null())
    ) #removes null valies in final rate estimated and code_col

    insur_df = df.group_by(["hospital name 2.0", code_col, "Payer Name"]).agg(pl.col("Final Rate_estimated").median()) #calculates median rate between payer, rate, and medical billing code

    return insur_df #returns lazyframe


def create_insur_vis(dataframe: str, medical_code: str, payer_name: str, code_col: str, hospitals: List[str]) -> Tuple[alt.Chart, pl.DataFrame]:
    """
    creates a visualization of a specific insurance company's median rates across hospitals for a specific medical billing code

    dataframe [str]: Path to masterfile of hospital transparency data
    codes List[str]: medical billing code of interest
    payer_name [str]: specific insurer of interest
    code_col [str]: code column where medical billing code exists
    hospitals List[str]: List of hospital names to keep in filter

    returns Tuple[chart, table] a bar graph comparing medians of a specific insruance company across hospitals for a 
    specific medical billing code and a polars dataframe containing median rate data
    """

    table = (create_insur_table( #filters insurance table for specific payer and medical billing code
        dataframe, code_col
    ).filter(
        (pl.col(code_col) == medical_code) 
            & (pl.col("hospital name 2.0").is_in(hospitals)) 
                & (pl.col("Payer Name") == payer_name)
    )).group_by(
        ['hospital name 2.0', 'Payer Name']
    ).agg(
        pl.col("Final Rate_estimated").median()
    ).with_columns(
        pl.col("hospital name 2.0").replace(hos_to_rename, abbv_hos_names).alias("hospital name")
    ).collect()
    
     #filters payer median rate table for specific medical billing code
    if payer_name in ["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"]:
        colors = {
            "UnitedHealthCare (UHC)": '#CC2936',
            "Aetna": '#440381', 
            "Blue Cross Blue Shield (BCBS)": '#427AA1', 
            "Cigna": '#7BC130', 
            "Humana": "#FFB92D"
        }
    else:
        colors = {
            payer_name: 'blue'
        }

    chart = alt.Chart(table).mark_bar(color=colors[payer_name]).encode( #creates a bar chart to display price variation between code
        x = alt.X("hospital name:N", title = "Hospital Names", axis=alt.Axis(labelFontStyle='bold')),
        y = alt.Y("Final Rate_estimated:Q", title = "Rates"),
        tooltip=["hospital name", "Final Rate_estimated", "Payer Name"]
    ).properties(
        width=1000, height=450, title=f"{payer_name} Median Rates Variation Across Hospitals for {medical_code} Medical Billing Code"
    ).configure_axisX(
        labelAngle=60
    )

    output_file(table, "Individual Payer Median Rates Tables", f"{payer_name} {medical_code} Median Rate Across Hospitals.csv")

    output_chart(chart, "Individual Payer Median Rates Visualizations", f"{payer_name} {medical_code} Median Rate Across Hospitals.png")

    return chart, table


def all_plans_scatter_vis(dataframe: str, code_col: str, medical_code: str, hospitals: List[str], color_scheme: alt.Scale) -> Tuple[alt.Chart, pl.DataFrame]:
    """
    creates a scatterplot that shows the price of the plans of the top 5 payers across hospital

    dataframe [str]: path to master file of health transparency data
    code_col [str]: name of column where medical billing codes exist
    medical_code List[str]: list of medical billing codes of interests
    hospitals [str]: list of hospitals to keep in filter
    color_scheme [alt.Scale]: color scale for insurance payers
    """
    df = pl.scan_parquet(dataframe)

    filtered = df.select(["hospital name 2.0", code_col, "Payer Name", "Plan Name", "Final Rate_estimated"]).filter(
        ((pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"])) &
            (pl.col(code_col) == medical_code) & (pl.col("hospital name 2.0").is_in(hospitals))
        )
    ).collect().rename(
        {"Final Rate_estimated": "Rate"}
    ).with_columns(
        pl.col("hospital name 2.0").replace(hos_to_rename, abbv_hos_names).alias("Hospital")
    )

    min_tick = filtered["Rate"].min()
    max_tick = filtered["Rate"].max()

    min_log_val = math.floor(math.log10(min_tick))
    max_log_val = math.ceil(math.log10(max_tick))

    custom_ticks = []

    steps = max_log_val - min_log_val + 1

    for i in range(steps):
       custom_ticks.append(10**(min_log_val + i))

    scatter_plot = alt.Chart(filtered).mark_point(filled=True, size = 100).encode(
        x = alt.X("Rate:Q", title=None),
        y = alt.Y("Hospital:N", axis=alt.Axis(grid=True), scale=alt.Scale(paddingInner=0.7)),
        tooltip = ["Hospital", "Payer Name", "Plan Name", "Rate"],
        color=alt.Color("Payer Name:N", scale=color_scheme, legend=alt.Legend(orient='bottom'))
    ).properties(
        width = 1500,
        height = 500
    ).properties(
         title =alt.TitleParams(text=f"Range of Prices for All Payer Plans under {medical_code} Medical Billing Code in Chicagoland Hospitals\n", anchor='middle'),
    ).configure_view(
        stroke=None,
    )

    output_file(filtered, "All Plans Tables", f"{medical_code} Plan and Payer Rates Across Hospitals.csv")

    output_chart(scatter_plot, "All Plans Visuals", f"{medical_code} Plan and Payer Rates Across Hospitals.png")

    return scatter_plot, filtered

hos_ownership = {
    "Advocate": ['Advocate Christ Medical Center', #Advocate
                        'Advocate Good Samaritan Hospital', 
                        'Advocate Illinois Masonic Medical Center',
                        'Advocate Lutheran General Hospital', 
                        'Advocate Sherman Hospital', 
                        'Advocate South Suburban Hospital', 
                        'Advocate Trinity Hospital',
                    ],
    "Ascension": ['AMITA Health Adventist Medical Center Bolingbrook', #Acension Health
                        'AMITA Health Adventist Medical Center GlenOaks', 
                        'AMITA Health Adventist Medical Center Hinsdale', 
                        'AMITA Health Adventist Medical Center La Grange',
                        'Ascension Alexian Brothers', 
                        'Ascension Alexian Brothers Behavioral Health Hospital',
                    ],
    "Prime": [ #Prime Healthcare
                        'Ascension Mercy',
                        'Ascension Resurrection',
                        'Ascension Saint Francis', 
                        'Ascension Saint Joseph Chicago', 
                        'Ascension Saint Joseph Elgin',
                        'Ascension St Mary Chicago - Saint Mary Campus',
                        'Ascension St Alexius',
                        'Saint Mary of Nazareth Hospital',  
                    ],
    "NU Med": [ #Northwestern Medicine
                        'Northwestern Medicine Central DuPage Hospital', 
                        'Northwestern Medicine Delnor Hospital', 
                        'Northwestern Medicine McHenry Hospital', 
                        'Northwestern Memorial Hospital', 
                        'Marianjoy Rehab Hospital & Clinic',
                        'Palos Community Hospital',   
                    ],
    "Endeavor": [ #Endeavor Health
                        'Edward Hospital',
                        'Elmhurst Memorial Hospital',
                        'Evanston Hospital', #subsidary company (owned by Ns-Ee Holdings)
                        'Glenbrook Hospital', 
                        'Skokie Hospital', #subsidary company (owned by Ns-Ee Holdings)
                        'Swedish Hospital', #subsidary company (owned by Endeavor Health Evanston Hospital (?))
    ],
    "Franciscan": [ #Franciscan Alliance
                        'Franciscan Health Olympia Fields', 
    ],
    "Trinity": [ #Trinity Health
                        'Gottlieb Memorial Hospital', #owned by Loyola who is owned by Trinity (?)
                        'Holy Cross Health',
                        'Loyola University Medical Center', #subsidiary
                        'Macneal Hospital', 

    ],
    "UHS": [ #Universal Health Services
                        'Hartgrove Hospital', 
                        'Streamwood Behavioral Healthcare System', 

    ],
    "Lawrence": [ #Lawrence General Hospital
                        'Holy Family Hospital', 
    ],
    "Safety Net": [
                        "Humboldt Park Health",

    ],
    "UChicago": [ #Uchicago Medicine
                        'Ingalls Memorial Hospital',
                        'University Of Chicago Hospitals',  
    ],
    "ScionHealth": [
                        "Kindred Hospital Chicago - North",
    ],
    "ID Non-Prof": [
                        "La Rabida Children's Hospital", 
                        'Mount Sinai Hospital', 
                        'Saint Anthony Hospital', 
                        'Shirley Ryan Abilitylab', 
                        'Silver Cross Hospital', 
                        'South Shore Hospital Corporation',
                        'Ann & Robert H. Lurie Childrens Hos'
    ],
    "Edward-Elm": [ #Edward-Elmhurt Health
                        'Linden Oaks Hospital', 
    ],
    "RMC": [ #Renaissance
                        'Loretto Hospital', 
    ],
    "Mercy": [ #MercyHealth Systems
                        'Mercyhealth Crystal Lake Hospital & Medical Center', 
                        'Mercyhealth Hospital & Medical Center - Harvard', 
    ],
    "Cook C.": [ #Cook County Health
                        'John H. Stroger, Jr. Hospital of Cook County',
                        'Jackson Park Hospital & Medical Center', 
                        'RML Specialty Hospital - Chicago', 
                        'Roseland Community Hospital', 
                        'St. Bernard Hospital', 
    ],
    "Acadia": [ #Acadia Healthcare
                        'Montrose Behavioral Health Hospital', 
    ],
    "NorthShore": [ #NorthShore University
                        'Northwest Community Hospital', 
   
    ],
    "Third Order": [ #The Sisters of the Third Order of St. Francis
                        'OSF Little Company Of Mary Hospital', 

    ],
    "Psych Sol.": [ #Psychiatric Solutions Inc
                        'Riveredge Hospital', 
    ],
    "Rush": [ #Rush University
                        'Rush Copley Memorial Hospital', 
                        'Rush Oak Park Hospital', 
                        'Rush University Medical Center', 
    ],
    "Sinai": [ #Sinai Chicago
                        'Schwab Rehabilitation Hospital', 

    ],
    "Shriners": [ #Shriners International
                        'Shriners Hospitals for Children — Chicago', 

    ],
    "Thorek": [ #Thorek Memorial
                        'Thorek Memorial Hospital', 
                        'Thorek Memorial Hospital Andersonville', 
    ],
    "UI Health": [ 
                        'University of Illinois Hospital', 
    ],
    "Resilience": [ #"Resilience Healthcare
                        'Weiss Memorial Hospital', 
                        'West Suburban Medical Center',
    ],
    "Insight": [ #Insight Health Systems
                            'Insight Hospital & Medical Center', 
    ],
    "Other": [ #Independent
                            'Silver Oaks Behavioral Hospital', 
                            'Garfield Park Behavioral Hospital', 
                            'Community First Medical Center', 
    ]
}

reverse_hos_group = {
    hospital: group
    for group, hospitals in hos_ownership.items()
    for hospital in hospitals
}

def create_grouping_vis(dataframe: pl.DataFrame, hos_groups: dict[str], code_col: str, medical_code: str, hospitals: List[str] = []) -> pl.DataFrame:
    """
    Creates a graph of median negotiated rates and discounted cash that is grouped by hospital ownership groups

    dataframe [Dataframe]: hospital price transparency mastersheet
    hos_groups [Dict][str]: Mapping of hospitals to ownership group
    code_col [str]: Column where medical billing code(s) of interest exist
    codes [List[str]]: Medical billing codes of interest
    hospitals [List[str]]: List of hospitals to keep in filtering process

    returns Tuple[stacked_chart, stacked_df] an altair grouped bar chart and a polars dataframe that is input for the graph
    """
    df = pl.scan_parquet(dataframe)

    if hospitals != []:
        filtered = df.select( #filters for top 5 payers and a medical billing code type of interest
                ["hospital name 2.0", "Payer Name", "Final Rate_estimated", "Standard Charge|Discounted Cash_clean", code_col]
            ).filter(
                (pl.col("hospital name 2.0").is_in(hospitals))
                & (pl.col(code_col) == medical_code)
                & (pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"]))
            ).with_columns(
                pl.col("hospital name 2.0").replace(hos_groups).alias("Ownership Group")
            )
    else: #default to all hospitals
        filtered = df.select(
                ["hospital name 2.0", "Payer Name", "Final Rate_estimated", "Standard Charge|Discounted Cash_clean", code_col]
            ).filter(
                (pl.col(code_col) == medical_code)
                & (pl.col("Payer Name").is_in(["UnitedHealthCare (UHC)", "Aetna", "Blue Cross Blue Shield (BCBS)", "Cigna", "Humana"]))
            ).with_columns(
                pl.col("hospital name 2.0").replace(hos_groups).alias("Ownership Group")
            )
    
    disc_cash_group = filtered.group_by( #takes the discounted cash median
            ["hospital name 2.0", code_col, "Ownership Group"]
        ).agg(
            pl.col("Standard Charge|Discounted Cash_clean").median()
        ).drop_nulls().rename(
            {"hospital name 2.0": "hospital name", "Standard Charge|Discounted Cash_clean": "Price"}
        ).with_columns(
            pl.lit("Discounted Cash").alias("Price Type")
        ).collect()
    
    neg_rate_group = filtered.group_by( #takes the negotiated rate median
        ["hospital name 2.0", code_col, "Ownership Group"]
        ).agg(
            pl.col("Final Rate_estimated").median()
        ).drop_nulls().rename(
            {"hospital name 2.0": "hospital name", "Final Rate_estimated": "Price"}
        ).with_columns(
            pl.lit("Negotiated Rate").alias("Price Type")
        ).collect()
        
        #combine into one DataFrame
    stacked_df = pl.concat(
            [neg_rate_group, disc_cash_group]
        ).sort(
            ["hospital name", "Price"], descending=[False, True]
        ).with_columns(
            pl.col('hospital name').replace(hos_to_rename, abbv_hos_names)
        )
    

    stacked_chart = alt.Chart(stacked_df).mark_bar(size=15).encode(
        x=alt.X("hospital name:N",
                sort=alt.EncodingSortField(field="Ownership Group", order="ascending"),
                title=None,
                scale=alt.Scale(paddingInner=0.00, paddingOuter=0.0),
                axis=alt.Axis(labelAngle=-45, grid=False)),
        y=alt.Y("Price:Q", stack="zero", title="Price", axis=alt.Axis(grid=False)),
        xOffset="Price Type:N",
        color=alt.Color("Price Type:N", scale=alt.Scale(range=['#1f77b4', '#ff7f0e'])),
        tooltip=["hospital name:N", "Ownership Group:N", "Price Type:N", "Price:Q"]
    ).facet( #facet by ownership group
            facet=alt.Facet("Ownership Group:N", title=None, header=alt.Header(labelFontStyle='bold', labelFontSize=14)),
    ).resolve_scale(
        x='independent', #independent scales but consistent sizing
         y = 'shared' 
    ).properties(
        spacing={"row": 150, "column":35},
        title=alt.TitleParams(text = f"Price Comparison by Hospital for {medical_code} by Ownership Group", offset = 20, anchor ='middle', fontSize=17),
        bounds ='flush',
    ).configure_view(
        stroke=None,
    ).configure_axis(
        gridColor='lightgray'
    )

    output_file(stacked_df, "Hospital Ownership Group Tables", f"{medical_code} Median Negotiated and Discounted Rates By Group.csv")

    output_chart(stacked_chart, "Hospital Ownership Group Visuals", f"{medical_code} Median Negotiated and Discounted Rates By Group.png")
    
    return stacked_chart, stacked_df

def filter_data(df, top_10):


    # only selecting cols that we need
    df_filt = df.select(pl.col(['hospital name 2.0', 'Payer Name', 
                  'Standard Charge|Discounted Cash_clean', 
                  'Standard Charge|Gross_clean', 'Final Rate_estimated', 
                  'cpt_code', 'ms_drg_code', 'apr_drg_code', 'Plan Name', 'Modifiers']))
    
    # df_filt = df_filt.rename({"hospital name 2.0": "hospital_name"})

    # creating a binary var to capture whether discounted cash is less than the negotiated dollar
    df_filt = df_filt.with_columns(
    # if discounted cash is less then the negotiated dollar
    pl.when(
        (pl.col('Standard Charge|Discounted Cash_clean') < pl.col('Final Rate_estimated'))
        &  (pl.col('Final Rate_estimated').is_not_null()) &
         (pl.col('Standard Charge|Discounted Cash_clean').is_not_null()) )
    .then(True)
    .otherwise(False).alias('dc_is_less')
    
)
    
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
    
    df_filt = df_filt.filter(~pl.col('hospital name 2.0').is_in(unselected_hospitals))

    # filtering to top 10 

    if top_10:
        df_filt = df_filt.filter(pl.col('hospital name 2.0').is_in(top_10_hosps))

    # removing roseland from our analysis

    df_filt = df_filt.filter(pl.col('hospital name 2.0')!= 'Roseland Community Hospital')


    return df_filt



def high_variation(df, code_type, sort_on):
    """ 
    Finds the procedures with the highest variation in gross charge

    Input: 
    df = pl.DataFrame
    code_type(str): cpt code, ms-drg code, or apr-drg code 
    sort_on: the charge type variable on which to sort the results on

    Returns: pl.DataFrame of variation measure for each code

    """
    df_filt = filter_data(df)
    df_filt = df_filt.filter(pl.col(code_type).is_not_null())

    # we filter to only those codes that have a frequency of 0.1 or greater

    codes = create_code_frequency_table(df_filt, code_type).filter(pl.col('frequency') >= 0.1).select(code_type).collect().to_series().to_list()

    if code_type == 'cpt_code': 
        df_filt = df_filt.filter(pl.col('cpt_code').is_in(codes))

    elif code_type == 'ms_drg_code':
        df_filt = df_filt.filter(pl.col('ms_drg_code').is_in(codes))
    else:
        df_filt = df_filt.filter(pl.col('apr_drg_code').is_in(codes))


    medians = df_filt.group_by('hospital_name', code_type, 'Payer Name').agg([
    pl.col('Standard Charge|Discounted Cash_clean').median().alias('median_dc'),
    pl.col('Standard Charge|Gross_clean').median().alias('median_gross'),
    pl.col('Final Rate_estimated').median().alias("median_negotiated")
])

   # across all hopsitals across all plans 
    stats = medians.group_by(code_type).agg([
     (pl.col('median_dc').std() / pl.col('median_dc').mean()).alias('norm_dc'),
     (pl.col('median_gross').std() / pl.col('median_gross').mean()).alias('norm_gross'), 
     (pl.col('median_negotiated').std() / pl.col('median_negotiated').mean()).alias('norm_neg'), 
     pl.count().alias('n_obs')])
    

    if sort_on == 'Discounted Cash':
        sum_df = stats.sort('norm_dc', nulls_last=True, descending=True).collect()
    
    elif sort_on == "Negotiated Dollar": 
        sum_df = stats.sort('norm_neg', nulls_last=True, descending=True).collect()
    
    else: 
        sum_df = stats.sort('norm_gross', nulls_last=True, descending=True).collect()

    return sum_df


def vis_high_var(df, code_type, charge_type, rnk = 1):
    """
    Creates a swarm plot for each charge type to show variation. 
    Extracts the code which has the highest varation for a given charge type 

    Inputs:
    df: pl.DataFrame
    code_type(str): which code type (CPT, MS-DRG, and APR-DRG)
    charge_type(str): Gross Charge, Dicounted Cash, 
    Final Rate_estimated (captures the negotiated dollar)

    Returns: swarm plot
    
    """

    
    try:
        code = high_variation(df, code_type, charge_type).select(code_type).to_series().item(rnk - 1)
        print(code)
    except IndexError:
        print(f"No data available for rank {rnk} in {code_type} with charge type {charge_type}.")
        return None
    
    df_filt = filter_data(df)
    
    df_proc = df_filt.filter(pl.col(code_type) == code)
    
    median = df_proc.group_by('hospital_name', 'Payer Name').agg([
    pl.col('Standard Charge|Discounted Cash_clean').median().alias('Discounted Cash'),
    pl.col('Standard Charge|Gross_clean').median().alias('Gross Charge'),
    pl.col('Final Rate_estimated').median().alias("Negotiated Dollar")
]).collect()
    
    proc_long = median.unpivot(
        index = ['hospital_name'],
        on = ['Discounted Cash',
            'Gross Charge', 
            'Negotiated Dollar'], 
        variable_name= 'Charge Type', 
        value_name = 'Median Rate'
        
    )

    chart = \
    sns.swarmplot(data=proc_long, x="Median Rate", 
                  y="Charge Type", 
                  hue="Charge Type", 
                  legend=False, 
                  palette="deep")
    chart = chart.set_title(f'Distribution of Charges for {code} (using {code_type} Codes)')
    
    file_path = os.path.join(deliverables_folder, f'distribution_of_charges_{code_type}_{charge_type}_{rnk}_{code}.png')

    plt.savefig(file_path)
    
    return chart 



def rank_hosp(df, code_type, charge_col):
    """
    Ranks hospital and returns hospitals which have 
    the lowest and highest rate for a given charge type. 

    Inputs: 
    df: pl.DataFrame
    code_type(str):  which code type (CPT, MS-DRG, and APR-DRG)
    charge_col(str):the column associated with the charge type. 
    
    Returns: tuple with hospital charging highest median charge, lowest median
    charge
    """

    df_filt =filter_data(df)
    
    df_filt = df.filter(pl.col(code_type).is_not_null())

    if code_type == 'cpt_code': 
        df_filt = df_filt.filter(pl.col('cpt_code').is_in(all_cpt_codes))

    elif code_type == 'ms_drg_code':
        df_filt = df_filt.filter(pl.col('ms_drg_code').is_in(all_ms_codes))
    else:
        df_filt = df_filt.filter(pl.col('apr_drg_code').is_in(apr_drg_codes))
    
    hosp_ranks = (
    df_filt # 
    .group_by("hospital_name", code_type)
    .agg(pl.col(charge_col).median().alias("median_rate"))
    .drop_nulls()
    .unique()
    .with_columns(pl.col("median_rate").rank(method="average").over(code_type).alias("median_rate_rank"))
    .group_by("hospital_name")
    .agg(
        pl.col("median_rate_rank").median().alias("median_rate_median_rank"),
        pl.col("median_rate_rank").mean().alias("median_rate_mean_rank"),
    )
    .collect().sort('median_rate_median_rank', descending=True)
)
    
    hosp_high = hosp_ranks[0, 'hospital_name']
    hosp_low = hosp_ranks[-1, 'hospital_name']


    return (hosp_high, hosp_low)



def gen_viz(df, procedure):
    code_type_lst = ['cpt_code', 'ms_drg_code', 'apr_drg_code']
    charts = []
    for code in code_type_lst:
        codes = lst_codes[code][0][procedure]
        code_type = lst_codes[code][1]
        df_filtered, median = \
        create_hospital_insurance_table(df, code, codes,'Final Rate_estimated',
                                         top_10_hosps, True)
        df_filtered = df_filtered.collect()
        if not df_filtered.is_empty():
            df_chart = df_filtered.rename({"hospital name 2.0": "hospital_name"})
            
            chart = alt.Chart(df_chart).mark_circle(size=85).encode(
        x=alt.X('Final Rate_estimated:Q', axis=alt.Axis(title='Median Rate ($)', grid=False)),
        y=alt.Y('hospital_name:N', axis=alt.Axis(title='Hospital Name', grid=False)),
         color=alt.Color('Payer Name:N', scale=alt.Scale(scheme='category10'), legend=alt.Legend(
        title="Payer Name",
        orient="bottom"
    )
    ), 
        tooltip=[alt.Tooltip('Payer Name:N', title='Payer Name'),
                 alt.Tooltip('Final Rate_estimated:Q', title='Rate ($)', format='$,.0f')])
        
            hospitals = df_chart['hospital_name'].unique()
            rule_df = pl.DataFrame({'hospital_name': hospitals})
            rules = alt.Chart(rule_df).mark_rule(color='lightgray').encode(y='hospital_name:N')

            median_line = alt.Chart(pl.DataFrame({'median': [median]})).mark_rule(color='red', strokeWidth=2.5).encode(x='median:Q')
   
            final = rules + median_line + chart
            final = final.properties(title = f'Median Rates for {procedure} (using {code_type} Codes)', 
                            height=90)
            


            charts.append(final)

        stacked_chart = alt.vconcat(*charts)
        file_path = os.path.join(deliverables_folder, f'{procedure}.png')
        stacked_chart.save(file_path)
    
    return stacked_chart


load_dotenv()
df = os.getenv("MASTER_FILE")

# === Step 1: Define paths and filters ===
parquet_path = os.getenv("MASTER_FILE")

payers = ['UnitedHealthCare (UHC)', 'Aetna', 'Blue Cross Blue Shield (BCBS)', 'Cigna', 'Humana']

hos_to_keep = [
    'Advocate South Suburban Hospital', 'Rush University Medical Center',
    'Northwestern Medicine McHenry Hospital', 'Northwestern Medicine Central DuPage Hospital',
    'Rush Copley Memorial Hospital', 'Rush Oak Park Hospital',
    'Northwestern Medicine Delnor Hospital', 'Northwestern Memorial Hospital',
    'University Of Chicago Hospitals', 'Advocate Christ Medical Center',
    'Advocate Illinois Masonic Medical Center', 'Advocate Trinity Hospital',
    'Ingalls Memorial Hospital', 'Palos Community Hospital'
]

cpt_codes = {
    "Radiologic examination, foot": "73630",
    "CT Scan, abdomen and pelvis": "74177",
    "Ultrasound (Pregnancy)": "76805",
    "Screening mammography": "77067",
    "Bone and/or joint imaging": "78306",
    "Radiologic examination, chest": "71045"
}
target_cpt = list(cpt_codes.values())

invalid_vals = {0, -1, -2, -3, -4, -5, 99999, 999999, 9999999, 99999999, 999999999}

# === Step 2: Load data ===
df = pl.scan_parquet(parquet_path)

# === Step 3: Filter and compute discounted medians ===
discounted = df.filter(
    (pl.col("Payer Name").is_in(payers)) &
    (pl.col("hospital name 2.0").is_in(hos_to_keep)) &
    (pl.col("cpt_code").is_in(target_cpt)) &
    (~pl.col("Standard Charge|Discounted Cash_clean").is_in(invalid_vals))
).group_by(["hospital name 2.0", "cpt_code", "Payer Name"]).agg(
    pl.col("Standard Charge|Discounted Cash_clean").median().alias("median_discounted")
)

# === Step 4: Filter and compute estimated medians ===
estimated = df.filter(
    (pl.col("Payer Name").is_in(payers)) &
    (pl.col("hospital name 2.0").is_in(hos_to_keep)) &
    (pl.col("cpt_code").is_in(target_cpt)) &
    (~pl.col("Final Rate_estimated").is_in(invalid_vals))
).group_by(["hospital name 2.0", "cpt_code", "Payer Name"]).agg(
    pl.col("Final Rate_estimated").median().alias("median_estimated")
)

# === Step 5: Join discounted and estimated ===
merged_polars = discounted.join(
    estimated,
    on=["hospital name 2.0", "cpt_code", "Payer Name"],
    how="inner"
)

# === Step 6: Create CPT description map ===
desc_map = (
    df.filter(
        pl.col("Description").is_not_null() &
        pl.col("cpt_code").is_in(target_cpt)
    )
    .group_by("cpt_code")
    .agg(pl.col("Description").first().alias("desc"))
    .collect()
    .to_pandas()
    .set_index("cpt_code")["desc"]
    .to_dict()
)

# === Step 7: Final merged_df for plotting ===
merged_df = merged_polars.collect().to_pandas()
merged_df["procedure_desc"] = merged_df["cpt_code"].map(lambda x: f"{x}: {desc_map.get(x, 'Unknown')}")


"""
#VISUALIZATION: Discounted Prices
# This function creates a Plotly figure that visualizes discounted cash prices 
# across hospitals, faceted by CPT code. It uses circles for discounted prices. 
# The figure is designed to be interactive and visually appealing, with custom colors for each hospital and
# appropriate labels for clarity. The function returns a Plotly figure object that can be displayed or saved.
# It also includes a function to save the Plotly chart as an HTML file for easy sharing
"""
def plot_discounted_prices_plotly(
    merged_df: pd.DataFrame,
    hospital_col: str = "hospital name 2.0",
    cpt_col: str = "cpt_code",
    price_col: str = "median_discounted",
    desc_col: str = "procedure_desc") -> go.Figure:
    """
    Plot only discounted cash prices across hospitals, faceted by CPT code.

    Args:
        merged_df (pd.DataFrame): Data with discounted medians and CPTs.
        hospital_col (str): Column with hospital names.
        cpt_col (str): Column with CPT codes.
        price_col (str): Column with discounted cash prices.
        desc_col (str): Column with CPT code descriptions.

    Returns:
        plotly.graph_objects.Figure
    """
    # Sort CPTs for consistent facet order
    cpt_order = sorted(merged_df[cpt_col].unique().tolist())

    # Build figure
    fig = px.scatter(
        merged_df,
        x=price_col,
        y=hospital_col,
        facet_row=cpt_col,
        category_orders={cpt_col: cpt_order},
        color=hospital_col,
        orientation="h",
        hover_name=hospital_col,
        title="Discounted Cash Prices across Hospitals",
        labels={
            price_col: "Discounted Cash Price ($)",
            hospital_col: "Hospital",
            cpt_col: "CPT Code"
        },
        height=125 * len(cpt_order),
        width=1500
    )

    # Clean up repeated facet labels
    seen = set()
    for ann in fig.layout.annotations:
        if ann.text in seen:
            ann.text = ""
        else:
            seen.add(ann.text)

    # Style tweaks
    fig.update_yaxes(title=None, showticklabels=False)
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1], font=dict(size=11), textangle=0))
    fig.update_traces(marker=dict(size=9))
    fig.update_layout(
        font=dict(size=14),
        showlegend=True,
        title_x=0.5,
        margin=dict(l=20, r=50, t=80, b=40)
    )

    return fig

discounted_df = discounted.collect().to_pandas()
discounted_df["procedure_desc"] = discounted_df["cpt_code"].map(lambda x: f"{x}: {desc_map.get(x, 'Unknown')}")
fig = plot_discounted_prices_plotly(discounted_df)
#fig.show()


def save_plotly_chart(fig, folder_name: str, chart_name: str) -> None:
    import os

    # Create output directory if needed
    dir_path = os.path.join(os.getcwd(), folder_name)
    os.makedirs(dir_path, exist_ok=True)

    # Ensure the file ends with .html
    if not chart_name.endswith(".html"):
        chart_name += ".html"

    file_path = os.path.join(dir_path, chart_name)
    print(f"Saving HTML chart to: {file_path}")

    # Save as interactive HTML
    #fig.write_html(file_path, include_plotlyjs='cdn')


#save_plotly_chart(
    fig=fig,
    folder_name="/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/discounted prices visualizations",
    chart_name="discounted_prices_top10hospitals_common_procedures.html"


# === Save final discounted_df to CSV ===
csv_output_path = os.path.join(
    "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/deliverables",
    "discounted_prices_top10hospitals_common_procedures.csv"
)

discounted_df.to_csv(csv_output_path, index=False)
print(f"Saved CSV to: {csv_output_path}")




"""
#VISUALIZATION: Discounted vs Estimated Prices Plotly
# This function creates a Plotly figure that visualizes discounted cash prices vs. median estimated rates
# across hospitals, faceted by CPT code. It uses circles for discounted prices and diamonds for estimated prices.
# The figure is designed to be interactive and visually appealing, with custom colors for each hospital and
# appropriate labels for clarity. The function returns a Plotly figure object that can be displayed or saved.
# It is intended to be used after merging the discounted and estimated prices dataframes, and it
# requires the merged dataframe to contain columns for hospital names, CPT codes, discounted prices,
# estimated prices, and procedure descriptions.
# It also includes a function to save the Plotly chart as an HTML file for easy sharing
"""
def plot_discounted_vs_estimated_prices_plotly(
    merged_df: pd.DataFrame,
    hospital_col: str = "hospital name 2.0",
    cpt_col: str = "cpt_code",
    disc_col: str = "median_discounted",
    est_col: str = "median_estimated",
    desc_col: str = "procedure_desc"
) -> go.Figure:
    import plotly.express as px
    import plotly.graph_objects as go

    # Sort CPTs
    cpt_order = sorted(merged_df[cpt_col].unique().tolist())

    # Define a color map for hospitals
    hospitals = merged_df[hospital_col].unique().tolist()
    color_map = px.colors.qualitative.Set3  # Or Set1, Pastel, etc.
    hospital_colors = {h: color_map[i % len(color_map)] for i, h in enumerate(hospitals)}

    # Plot discounted cash prices as circles
    fig = px.scatter(
        merged_df,
        x=disc_col,
        y=hospital_col,
        facet_row=cpt_col,
        category_orders={cpt_col: cpt_order},
        color=hospital_col,
        color_discrete_map=hospital_colors,
        orientation="h",
        hover_name=hospital_col,
        title="Discounted Cash Prices vs. Median Estimated Rates (across Payers)",
        labels={
            disc_col: "Discounted Cash Price ($)",
            hospital_col: "Hospital",
            cpt_col: "CPT Code"
        },
        height=125 * len(cpt_order),
        width=1500
    )

    # Overlay estimated prices as diamonds
    for _, row in merged_df.iterrows():
        facet_row_num = cpt_order.index(row[cpt_col]) + 1
        fig.add_trace(
            go.Scatter(
                x=[row[est_col]],
                y=[row[hospital_col]],
                mode="markers",
                marker=dict(
                    symbol="diamond",
                    size=10,
                    color=hospital_colors[row[hospital_col]],
                    line=dict(color="black", width=0.5)
                ),
                name=row[hospital_col],
                hovertemplate=f"Hospital={row[hospital_col]}<br>{cpt_col}={row[cpt_col]}<br>Estimated=${row[est_col]:,.0f}",
                legendgroup=row[hospital_col],
                showlegend=False
            ),
            row=facet_row_num,
            col=1
        )

    # Cleanup
    seen = set()
    for ann in fig.layout.annotations:
        if ann.text in seen:
            ann.text = ""
        else:
            seen.add(ann.text)

    fig.update_yaxes(title=None, showticklabels=False)
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1], font=dict(size=11), textangle=0))
    fig.update_traces(marker=dict(size=9))
    fig.update_layout(
        font=dict(size=14),
        showlegend=True,
        title_x=0.5,
        margin=dict(l=20, r=50, t=80, b=40)
    )

    return fig
fig_combo = plot_discounted_vs_estimated_prices_plotly(merged_df)
fig_combo.show()
# Save the combined figure as an HTML file
save_plotly_chart(
    fig=fig_combo,
    folder_name="/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/deliverables/discounted prices visualizations",
    chart_name="discounted_vs_estimated_prices_top10hospitals_common_procedures.html"
)




####VISUALIZATION FOR ALL HOSPITALS
load_dotenv()
parquet_path = os.getenv("MASTER_FILE")

# Load selected columns using Polars LazyFrame
df_subset = (
    pl.scan_parquet(parquet_path)
    .select([
        "hospital name 2.0",
        "cpt_code",
        "Final Rate_estimated",
        "ms_drg_code",
        "apr_drg_code",
        "Payer Name",
        "Plan Name"
    ])
)
payers = [
    'UnitedHealthCare (UHC)',
    'Aetna',
    'Blue Cross Blue Shield (BCBS)',
    'Cigna',
    'Humana'
]

df_payfiltered = (
    df_subset
    .filter(pl.col("Payer Name").is_in(payers))
    .collect()
)

df_pandas = df_payfiltered.to_pandas()

cpt_codes = {
    "Appendectomy": ['44970'], 
    "C-Section": ['59510'],
    "Hip Arthoplasty": ['27130'], 
    "Knee arthroplasty": ['27447'], 
    "Upper GI Endoscopy": ['43235'], 
    "Diagnostic Echocardiogram": ['93306'], 
    "PCI": ['92920'], 
    "Laminectomy": ['63047'], 
    "Hemodialysis": ['90935'], 
    "Colonoscopy": ['45378'], 
    "Ultrasound": ['73130'], 
    "X-Ray": ['76770']
}

def plot_median_cpt_by_payer(
    df: pd.DataFrame,
    cpt_code: str,
    procedure_name: str = "Procedure"
) -> go.Figure:
    """
    Generate a Plotly scatter plot showing median estimated rates by payer for a specific CPT code.

    Parameters:
    -----------
    df : pd.DataFrame
        The input DataFrame containing hospital price transparency data.
    cpt_code : str
        The CPT code to filter the data by.
    procedure_name : str
        A human-readable name for the procedure (used in plot title).

    Returns:
    --------
    go.Figure
        A Plotly scatter plot with payer-specific median prices and the overall median indicated.
    """
    filtered = df[df["cpt_code"] == cpt_code].copy()

    grouped = (
        filtered.groupby(["hospital name 2.0", "Plan Name", "Payer Name"], as_index=False)
        .agg({"Final Rate_estimated": "median"})
        .rename(columns={"Final Rate_estimated": "median_price"})
    )

    overall_median = grouped["median_price"].median()

    fig = px.scatter(
        grouped,
        x="median_price",
        y="Payer Name",
        hover_name="hospital name 2.0",
        hover_data={
            "Plan Name": True,
            "median_price": True,
            "hospital name 2.0": False
        },
        color_discrete_sequence=["#1f77b4"],
        height=450,
        labels={"median_price": "Median Estimated Rate ($)"},
        title=f"<b>Median Estimated Rates for {procedure_name} (CPT {cpt_code})</b>",
    )

    fig.add_vline(
        x=overall_median,
        line_dash="solid",
        line_color="red",
        line_width=2
    )

    fig.add_annotation(
        x=overall_median,
        y=-0.5,
        text=f"Median ${int(overall_median):,}",
        showarrow=False,
        font=dict(color="black", size=12),
        xanchor="left"
    )

    fig.update_layout(
        xaxis_tickprefix="$",
        yaxis_title="Payer Name",
        margin=dict(l=120, r=40, t=60, b=40),
        hoverlabel=dict(bgcolor="white", font_size=12)
    )

    return fig

def save_plotly_chart(fig, folder_path: str, chart_name: str) -> None:
    """
    Save a Plotly chart as an interactive HTML file.

    Parameters:
    -----------
    fig : go.Figure
        The Plotly figure to save.
    folder_path : str
        The directory to save the HTML file to.
    chart_name : str
        The filename (with or without .html extension) to use.
    """
    os.makedirs(folder_path, exist_ok=True)
    if not chart_name.endswith(".html"):
        chart_name += ".html"
    file_path = os.path.join(folder_path, chart_name)
    print(f"Saving HTML chart to: {file_path}")
    pio.write_html(fig, file=file_path, full_html=True, auto_open=False)

# === Step 5: Generate and save plots for each CPT ===
html_output_dir = "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/discounted prices visualizations"

all_plot_data = []

for procedure, code_list in cpt_codes.items():
    cpt = code_list[0]
    fig = plot_median_cpt_by_payer(df=df_pandas, cpt_code=cpt, procedure_name=procedure)
    chart_filename = f"{procedure.replace(' ', '_')}_CPT_{cpt}.html"
    save_plotly_chart(fig, folder_path=html_output_dir, chart_name=chart_filename)

    # Store data used for this plot
    subset = df_pandas[df_pandas["cpt_code"] == cpt].copy()
    subset["Procedure"] = procedure
    all_plot_data.append(subset)

# === Step 6: Save all plotted data to CSV ===
discounted_df = pd.concat(all_plot_data, ignore_index=True)

csv_output_path = os.path.join(
    "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Medians_Top10Procedures_All_Hospitals(html)",
    ""
)

# Save the aggregated data
discounted_df.to_csv(csv_output_path, index=False)