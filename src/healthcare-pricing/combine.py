import os
import polars as pl
import re
from difflib import SequenceMatcher
import warnings
from dotenv import load_dotenv


warnings.filterwarnings("ignore", category=UserWarning) #this removes print warnings for uneven csv files

load_dotenv()
mapping_file = os.getenv("COL_MAPPING_FILE")
payer_mapping_file = os.getenv("PAYER_MAPPING_FILE")
dir = os.getenv("DIR")

ordered_ids = ["Description", "Category","Setting","Billing Class","Modifiers" , 
                     "code|1","code|1|type","code|2", "code|2|type", "code|3","code|3|type", "code|4", "code|4|type", 
                     "code|5", "code|5|type", "Drug Type", "Drug Unit", "Standard Charge|Gross", 
                     "Standard Charge|Min", "Standard Charge|Max", "Standard Charge|Discounted Cash","Charge|Discounted Cash", 
                     "Estimated Amount|Insurance", "Compared Rates", "Payer Name", "Plan Name", "Insurance|Negotiated Dollar", "Insurance|Negotiated Percent", "Insurance|Methodology", "Insurance|Negotiated Algorithmn", 
                     "Additional Payer Notes", "Additional Generic Notes"
]

f = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder/611899386_resilience-healthcare-west-suburban-medical-center-llc_standardcharges.csv"

"""
cleans and seperates a string into a list of words using regular expression for standardization

word[str]: word to be cleaned

returns cleaned words[set[str]]
"""
def clean(word, make_stems = True):
    if word is None: #returns empty string for NULL words
        return set()

    # Replace non-alphanumeric characters with space, lowercase, then split into words
    word = word.strip().lower()
    cleaned = re.findall(r"[A-Za-z0-9]+", word)
    stems = []

    if make_stems:
        stems = [t[:3] for t in cleaned if len(t) >= 4]

    return stems + cleaned



"""
determines how similar a word is to another using Jaccard's scoring method

word[str]: word to be compared
header_col[str]: other word to be compared against the first

returns score[float] the similarity score between the two strings
"""
def similar(word, header_col, drop_words_nums = True, make_stems = True):
    words = clean(word, make_stems) #cleans words first before comparison
    headers = clean(header_col, make_stems)

    if "code" in words and "code" in headers: #returns 0 score for codes with numbers that done match (i.e code|1 != code|2)
            for s in words:
                if s.isdigit():
                    if s not in headers:
                        return 0.0
                else:
                    drop_words_nums = False

    if drop_words_nums: #gets rid of numbers to increase score in some cases
        #translation_table = str.maketrans("", "", "0123456789")
        #words = " ".join(words).translate(translation_table)
        words = " ".join(words)
        words = re.findall(r"[A-Za-z]+", words)

    words = set(words)
    headers = set(headers)

    union = words | headers
    if not union:  #avoid divide by zero if both sets are empty
        return 0.0
    
    jaccard_score = len(words & headers) / len(words | headers) #divides the size of words and headers intersection by their union
        
    word_str = " ".join(sorted(words)).lower()
    header_str = " ".join(sorted(headers)).lower()

    char_ratio = SequenceMatcher(None, word_str, header_str).ratio()

    score = 0.7 * jaccard_score + 0.3 * char_ratio

    return score

"""
finds the best string match for a given word in a list of strings/words

word[str]: word that needs to be matched
headers[list[str]]: list of strings that word can be matched to

returns list[best_match [str], max_score [int]]
"""
def find_best_match(word, headers, match_header = False):
    scores = [] #tracks word scores
    for header in headers:
        if match_header:
            score = similar(word, header, drop_words_nums = False, make_stems = False)
        else:
            score = similar(word, header)
        if score == 1.0: #perfect match, return immediately 
            return [header, 1.0]
        else:
            scores.append(score)
        
    max_score = max(scores) 
    best_match = headers[scores.index(max_score)]

    return [best_match, max_score]


"""
uses a file path to scan the first five rows of a file and detect the
row which the header starts at

file_path [str]: path to the file to find header row on
headers [list[str]]: list of potential headers to be mapped to 

returns row index[int] and match score for the header and mapping_file[int]
"""
def find_header_row(file_path, headers):

    df = pl.read_csv(file_path, encoding="latin1", n_rows = 5, has_header= False, truncate_ragged_lines= True, 
                infer_schema= False, quote_char=None)
    row_lengths = [] #stores lengths of all rows
    for i in range(min(5, df.shape[0])): #iterates through first 5 rows
        row = list(df.row(i))
        score = 0
        for val in row:
            score += find_best_match(str(val), headers, match_header = True)[1]
        row_lengths.append(score)
    max_row = max(row_lengths) #gets the row with the maximum length

    return row_lengths.index(max_row), max_row

"""
iterates through a directory of files and adds the headers to a mapping file for 
standardization purposes

directory [set of files]: folder of unstandardized files
mapping_file [file]: file where unique column names will be stored and organized
check1 [bool]: optional, prints matches with a low score for user to determine if 
               they want to manually add the column name to the sheet
check2 [bool]: optional, prints column names from directory files that did not have a match

returns mapping file with new mappings
"""
def get_best_matches(id_names, mapping_df, value_list, max_val, check1=False):
    matched = set()
    new_rows = []
    value_set = set(value_list)
    
    # Collect existing matches
    existing_matches = {}
    for col in id_names:
        col_list = mapping_df.filter(pl.col("id") == col)["col"].to_list()
        existing_matches[col] = set(col_list)
        matched.update(col_list)
    
    # For each unmatched value, find its best ID match
    unmatched_values = value_set - matched
    
    for value in unmatched_values:
        best_id = None
        best_score = 0
        
        for col in id_names:
            # Skip if this value already matches this ID
            if value in existing_matches[col]:
                continue
                
            match, score = find_best_match(col, [value])
            if score > best_score and score > max_val:
                best_score = score
                best_id = col
        
        if best_id:
            new_rows.append({"id": best_id, "col": value})
            matched.add(value)
    
    return new_rows, matched

def create_headers_mapping(directory, mapping_file, check1 = False, check2 = False):
    hospital_map = pl.read_csv(mapping_file, has_header=True)

    id_names = hospital_map["id"].unique().to_list()

    new_rows = []

    for file in os.listdir(directory): #loops through directory of files
        name = file.lower()
        if not (name.endswith('.csv') or name.endswith('.parquet')):  # Skip non-CSV files or parquet files
            continue

        full_path = os.path.join(directory, file)

        header_idx, _ = find_header_row(full_path, id_names) #finds header index

        if file.lower().endswith('.csv'):
            headers = pl.read_csv(full_path, skip_rows = header_idx, has_header=True, n_rows=0,encoding="latin1",
                              truncate_ragged_lines=True,infer_schema_length=0, quote_char=None).columns #list of column headers
        else:
            headers = pl.read_parquet(full_path)
        
        if(len(headers)) >= 37:
            continue
                
        headers_set = set(headers)

        row_value = str(header_idx + 1)
        if row_value not in hospital_map.filter(pl.col("id") == "row").select("col").to_series().to_list():
            new_rows.append({"id": "row", "col": row_value})


        potential_matches, headers_matched = get_best_matches(id_names[1:], hospital_map, headers, 0.55, check1)
        new_rows.extend(potential_matches)
                
        to_be_matched = headers_set.difference(headers_matched)

        if check2 and to_be_matched:
            print(f"CHECK COLUMNS NOT MATCHED IN: {file}")
            print(f"header columns:\n{to_be_matched}\n")

    if new_rows:
        new_df = pl.DataFrame(new_rows)
        hospital_map = pl.concat([hospital_map, new_df], how="vertical").unique(subset=['col'], keep="first")

    #hospital_map.write_csv(mapping_file)
    print("mapping complete!") 
    return hospital_map 


def create_insurance_mapping(directory, insurance_mapping_file, type_check, check1 = False, check2 = False):

    insurance_map = pl.read_csv(insurance_mapping_file, has_header = True, encoding = "latin1", infer_schema_length=0).cast(pl.String)
    
    id_names = insurance_map["id"].unique().to_list()
    
    new_rows = []

    for file in os.listdir(directory):
        if not (file.endswith(".csv") or file.endswith(".parquet")):
            continue

        full_path = os.path.join(directory, file)

        standard_file = standardize_file(full_path, mapping_file, ordered_ids) #take this out later, purely for testing purposes
        
        insurance_list = standard_file.select(type_check).unique().to_series().to_list()
        insurance_set = set(insurance_list)

        matches, matched_set = get_best_matches(id_names, insurance_map, insurance_list, max_val=0.40, check1=check1)

        new_rows.extend(matches)

        to_be_matched = insurance_set.difference(matched_set)

        if check2 and to_be_matched:
            print(f"CHECK COLUMNS NOT MATCHED IN: {file}")
            print(f"header columns:\n{to_be_matched}\n")

    if new_rows:
        new_df = pl.DataFrame(new_rows)
        insurance_map = pl.concat([insurance_map, new_df], how="vertical").unique(subset=['col'], keep="first")

    insurance_map.write_csv(insurance_mapping_file)

    return insurance_map

def get_insurance_cols(mapping_file, hospital_file, field):
    insur_map = pl.read_csv(mapping_file, has_header = True)

    original_insur_ids = hospital_file.select(field).unique().to_series().to_list()
    insur_ids = insur_map.filter(pl.col("col").is_in(original_insur_ids))

    old = insur_ids.select("col").to_series().to_list()
    new = insur_ids.select("id").to_series().to_list()

    missing = missing = set(original_insur_ids) - set(old)
    if missing:
        print(f"ERROR: Missing Mapping Entries, please re-run insurance mapping code for field: {field}")
        return None

    return [old, new]

def standardize_insurance_names(payer_mapping, plan_mapping, standard_file):
    payer_ids = get_insurance_cols(payer_mapping, standard_file, "Payer Name")

    if standard_file["Plan Name"].is_null().all():
        plan_ids = get_insurance_cols(plan_mapping, standard_file, "Payer Name")
    else:
        plan_ids = get_insurance_cols(plan_mapping, standard_file, "Plan Name")
    
    if payer_ids == None or plan_ids == None:
        return

    standard_file = standard_file.with_columns(pl.col("Payer Name").replace(payer_ids[0], payer_ids[1]).alias("Payer Name"))
    standard_file = standard_file.with_columns(pl.col("Plan Name").replace(plan_ids[0], plan_ids[1]).alias("Plan Name"))

    return standard_file

"""
standardizes files based on a given mapping_file which includes all potential schemas the file may display

file[str]: path to file that needs standardization
mapping_file[file]: path to mapping file

returns df [dataframe] of the standardized version of the file
"""
def standardize_file(file, mapping_file, ordered_ids):

    hospital_map = pl.read_csv(mapping_file, has_header = True).unique()

    hospital_map = hospital_map.filter(pl.col("id") != "row")

    header_idx = find_header_row(file, ordered_ids)[0] #finds hospital header row

    if file.endswith(".parquet"):
        hospital_file = pl.read_parquet(file)
    else:
        try:
            hospital_file = pl.read_csv(file, skip_rows = header_idx, has_header=True,encoding="latin1",infer_schema_length=0) #list of column headers
        except pl.exceptions.ComputeError:
            hospital_file = pl.read_csv(file, skip_rows = header_idx, has_header=True,encoding="latin1",infer_schema_length=0, quote_char=None) #list of column headers


    hospital_file = hospital_file.with_columns(
        pl.lit(str(file).split("/")[-1].replace(".csv", "")).alias("hospital name")
    )

    visited = set()
    current_mapping = {} #key, val pairs of old column name to new column name
    for c in hospital_file.columns:
        new_col = hospital_map.filter(pl.col("col") == c).select("id")
        if not new_col.is_empty():
            col_val = new_col.item(0, 0)
            current_mapping[c] = col_val
            visited.add(col_val)

    hospital_file = hospital_file.rename(current_mapping) #rename takes in a key [old col], value [new col] pair and renames columns
    
    missing_ids = set(ordered_ids) - visited
    
    for c in missing_ids:
        if c is not None:
            hospital_file = hospital_file.with_columns(pl.lit(None, dtype = pl.String).alias(c))


    final_order = ["hospital name"] + ordered_ids

    hospital_file = hospital_file.select(final_order)
    
    return hospital_file

def join_files(directory, mapping_file):
    dfs = []
    for file in os.listdir(directory):
        if file.endswith(".csv") or file.endswith(".parquet"):

            full_path = os.path.join(directory, file)

            df = standardize_file(full_path, mapping_file, ordered_ids)

            dfs.append(df)
    
    return pl.concat(dfs, how="diagonal")



def create_mapping(directory, mapping_file, check1 = False, check2 = False):

    schema = {"row": pl.String}
    hospital_map = pl.read_csv(mapping_file, has_header=True, encoding="latin1", schema_overrides=schema)

    id_names = hospital_map["id"].unique().to_list()

    new_rows = []
    for file in os.listdir(directory): #loops through directory of files
        if not file.lower().endswith('.csv'):
            continue  # Skip non-CSV files

        full_path = os.path.join(directory, file)

        header_idx, _ = find_header_row(full_path, id_names) #finds header index

        headers = pl.read_csv(full_path, skip_rows = header_idx, has_header=True, n_rows=0,encoding="latin1",
                              truncate_ragged_lines=True,infer_schema_length=0, quote_char=None).columns #list of column headers

        if(len(headers)) >= 40:
            continue

        headers_set = set(headers)

        row_series = hospital_map.select(0).to_series().to_list()
        row_value = str(header_idx + 1)

        if row_value not in row_series: #if a potential header row index is not in the file, add it
            new_rows.append({"id": "row", "col": row_value})

        headers_matched = set() #used to check if all headers get matched

        for col in id_names[1:]: #goes all different id_names, excluding rows
            #filter for specific id_names
            col_list = hospital_map.filter(pl.col('id') == col)['col'] #finds items of matching ID in mapping_file
            col_list = col_list.to_list() 
            col_set = set(col_list)
            intersect = col_set.intersection(headers_set) #checks to see if there is an exact match
            headers_matched.update(intersect) 

            #need to check all of the code columns actually
            if not intersect: #if no exact match, look for best match
                match, match_score = find_best_match(col, headers, True)
                if 0.13 < match_score < 0.3 and check1:
                    print(f"potential match: \nMatch:{match} \nColumn: {col} \nScore: {match_score} \n")
                if match_score > 0.3: #if match score is high enough, automatically add the match to mapping_file
                    new_rows.append({"id": col, "col": match})
                    headers_matched.add(match)

        to_be_matched = headers_set.difference(headers_matched)

        if check2 and to_be_matched:
            print(f"CHECK COLUMNS NOT MATCHED IN: {file}")
            print(f"header columns:\n{to_be_matched}\n")

    if new_rows:
        new_df = pl.DataFrame(new_rows)
        hospital_map = pl.concat([hospital_map, new_df], how="vertical").unique(subset=['col'], keep="first")

    hospital_map.write_csv(mapping_file)
    print("mapping complete!") 
    return hospital_map


if __name__ == "__main__":

<<<<<<< HEAD
    #df = join_files("/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder", mapping_file)
    #df.write_csv("/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/joined.csv")
    #print(df)

    #df2 = df["Payer Name"].unique()
    #lst = df2.to_list()
    #lst = [val.lower() for val in lst]
    #print(lst)

    #test_dir = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder"
    df = create_insurance_mapping(dir, payer_mapping_file, "Payer Name", False, True)
    #df = create_headers_mapping(dir, mapping_file, False, True)
=======
    test_dir = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder"
    #df = create_insurance_mapping(dir, payer_mapping_file, "Payer Name", False, True)
    df = create_headers_mapping(test_dir, mapping_file, False, False)
>>>>>>> Kalysa
    
    print(df)

    #f = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder/223682760_riveredge_standardcharges.csv"

    #df = standardize_file(f, mapping_file, ordered_ids)
    #print(df)
    #df = standardize_insurance_names(payer_mapping_file, df)
    #print(df["Payer Name"])
