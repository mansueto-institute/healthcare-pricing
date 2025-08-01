import polars as pl
import altair as alt
import math
from typing import List, Dict, Tuple, Union
from altair_saver import save
import os
from dotenv import load_dotenv

load_dotenv()
df = os.getenv("MASTER_FILE")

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