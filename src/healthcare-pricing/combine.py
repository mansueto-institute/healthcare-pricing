import os
import polars as pl
import re
from difflib import SequenceMatcher
import warnings
from dotenv import load_dotenv
import shutil
from typing import List, Tuple

warnings.filterwarnings("ignore", category=UserWarning) #this removes print warnings for uneven csv files

load_dotenv()
mapping_file = os.getenv("COL_MAPPING_FILE")
payer_mapping_file = os.getenv("PAYER_MAPPING_FILE")
plan_mapping_file = os.getenv("PLAN_MAPPING_FILE")
dir = os.getenv("DIR") #directory of all hospital price transparency files (must be in long format first)

ordered_ids = ["Description", "Category","Setting","Billing Class","Modifiers" , 
                     "code|1","code|1|type","code|2", "code|2|type", "code|3","code|3|type", "code|4", "code|4|type", 
                     "code|5", "code|5|type", "Drug Type", "Drug Unit", "Standard Charge|Gross", 
                     "Standard Charge|Min", "Standard Charge|Max", "Standard Charge|Discounted Cash", 
                     "Estimated Amount|Insurance", "Compared Rates", "Payer Name", "Plan Name", "Insurance|Negotiated Dollar", "Insurance|Negotiated Percent", "Insurance|Methodology", "Insurance|Negotiated Algorithmn", 
                     "Additional Payer Notes", "Additional Generic Notes"
] #order in which the IDS will appear in the final standardized file


def clean(word: str, make_stems: bool = True) -> List[str]:
    """
    cleans and seperates a string into a list of words using regular expression for standardization

    word[str]: word to be cleaned
    make_stems[bool]: creates stems for words, this ensures something like min and minimum get matched

    returns cleaned words[list[str]]
    """
    if word is None: #returns empty string for NULL words
        return set()

    # Replace non-alphanumeric characters with space, lowercase, then split into words
    word = word.strip().lower()
    cleaned = re.findall(r"[A-Za-z0-9]+", word)
    stems = []

    if make_stems:
        stems = [t[:3] for t in cleaned if len(t) >= 4]

    return stems + cleaned


def similar(word: str, header_col: str, drop_words_nums: bool = True, make_stems: bool = True) -> float:
    """
    determines how similar a word is to another using Jaccard's scoring method

    word[str]: word to be compared
    header_col[str]: other word to be compared against the first
    drop_word_nums [bool]: drops numbers in words where you don't want the numbers to contribute to scoring

    returns score[float] the similarity score between the two strings
    """
    words = clean(word, make_stems) #cleans words first before comparison
    headers = clean(header_col, make_stems)

    if "code" in words and "code" in headers: #returns 0 score for codes with numbers that don't match (i.e code|1 != code|2)
            for s in words:
                if s.isdigit():
                    if s not in headers:
                        return 0.0
                else:
                    drop_words_nums = False

    if drop_words_nums: #gets rid of numbers to increase score in some cases
        words = " ".join(words)
        words = re.findall(r"[A-Za-z]+", words)

    words = set(words) #convert to set for set operations
    headers = set(headers)

    union = words | headers
    if not union:  #avoid divide by zero if both sets are empty
        return 0.0
    
    jaccard_score = len(words & headers) / len(union) #divides the size of words and headers intersection by their union
        
    word_str = " ".join(sorted(words)).lower() #sort words since sets are unordered
    header_str = " ".join(sorted(headers)).lower()

    char_ratio = SequenceMatcher(None, word_str, header_str).ratio()

    score = 0.7 * jaccard_score + 0.3 * char_ratio

    return score


def find_best_match(word: str, headers: List[str], match_header: bool = False) -> List[str, int]:
    """
    finds the best string match for a given word in a list of strings/words

    word[str]: word that needs to be matched
    headers[list[str]]: list of strings that word can be matched to
    match header [bool]: set to True if you're matching column names rather than mapping some other value, 
                        otherwise numbers and stems will make the matching less accurate

    returns list[best_match [str], max_score [int]]
    """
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
    best_match = headers[scores.index(max_score)] #extracts the string of the best match

    return [best_match, max_score]


def find_header_row(file_path: str, headers: List[str]) -> Tuple[int, int]:
    """
    uses a file path to scan the first five rows of a file and detect the
    row which the header starts at

    file_path [str]: path to the file to find header row on
    headers [list[str]]: list of potential headers to be mapped to 

    returns row index[int] and match score for the header and mapping_file[int]
    """

    df = pl.read_csv(file_path, encoding="latin1", n_rows = 6, has_header= False, truncate_ragged_lines= True, 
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


def get_best_matches(new_col_names: List[str], mapping_df: str, old_col_names: List[str], min_score: float) -> Tuple[List[str], List[str]]:
    """
    iterates through a directory of files and adds the headers to a mapping file for 
    standardization purposes

    new_col_names [List[str]]: list of unique id names from mapping file
    mapping_df [str]: path to mapping file
    old_col_names [list[str]]: list of original headers to be matched
    min_score [float]: score that matches must meet to be automatically added to new rows (i.e added to the mapping file automatically)

    returns mapping Tuple[new_rows, unmatched], list of new row values to be auto added and a list of unmatched values to be manually added
    """
    new_rows = []
    value_set = set(old_col_names)
    unmatched = []

    existing_columns = set(mapping_df["col"].to_list()) #gets values in "col" of mapping file
    to_be_matched = value_set - existing_columns #removes matches

    for val in to_be_matched:
        match, score = find_best_match(val, new_col_names)
        if score >= min_score:
            new_rows.append({"id": match, "col": val})
        else:
            unmatched.append(val)


    return new_rows, unmatched

def clean_quote_chars(file: str) -> None:
    """
    takes in a file and returns a cleaned version of it by removing quote characters

    file [str]: file path of file that needs to be cleaned
    """
    shutil.copyfile(file, file+"copy")
    with open(file, "r") as f:
        lines = f.readlines()
        new_lines = []
        for line in lines:
            if (len(re.findall('"', line)) % 2) == 1:
                if len(re.findall('"', line)) == 1:
                    line = line.replace('"', "'")
                else:
                    print("problem")
            new_lines.append(line)

    with open(file, "w") as f:
        f.writelines(new_lines)


def create_headers_mapping(directory: str, mapping_file: str, check1: bool = False, check2: bool = False) -> pl.DataFrame:
    """
    creates a mapping of different header variations in a hopsital price transparency file

    directory [str]: path to a directory of hospital price transparency files
    mapping_file [str]: path to a mapping file that has the headers ['id','col]. Note that the first few rows must be filled with starter data, for example:
                        |id, col                 |
                        |code_1, code_1          |
                        |Description, Description|
    check1 [bool]: if true outputs a list of potential matches (low score) for unmatched headers
    check2 [bool]: if true outputs all the header columns that do not have an exact match in the mapping

    return [mapping_file], new mapping of the file
    """

    hospital_map = pl.read_csv(mapping_file, has_header=True).unique()

    id_names = hospital_map["id"].unique().to_list()
    id_names.remove("row")

    new_rows = []

    files_processed = 0
    for file in os.listdir(directory): #loops through directory of files
        print(file)
        name = file.lower()
        if not (name.endswith('.csv') or name.endswith('.parquet')):  # Skip non-CSV files or parquet files
            continue

        full_path = os.path.join(directory, file)

        header_idx, _ = find_header_row(full_path, id_names) #finds header index

        if file.lower().endswith('.csv'):
            headers = pl.read_csv(full_path, skip_rows = header_idx, has_header=True, n_rows=0,encoding="latin1",
                              truncate_ragged_lines=True,infer_schema_length=0, quote_char=None).columns #list of column headers
        else:
            headers = pl.read_parquet(full_path).columns        

        row_value = str(header_idx + 1)
        if row_value not in hospital_map.filter(pl.col("id") == "row").select("col").to_series().to_list():
            new_rows.append({"id": "row", "col": row_value})


        potential_matches, unmatched = get_best_matches(id_names, hospital_map, headers, 0.55, check1)
        new_rows.extend(potential_matches)
                
        if check2 and unmatched:
            print(f"CHECK COLUMNS NOT MATCHED IN: {file}")
            print(f"header columns:\n{unmatched}\n")
        
        files_processed += 1

    if new_rows:
        new_df = pl.DataFrame(new_rows)
        hospital_map = pl.concat([hospital_map, new_df], how="vertical").unique(subset=['col'], keep="first")

    #hospital_map.write_csv(mapping_file)
    print("mapping complete!") 
    print(f"files processed: {files_processed}")
    return hospital_map 


def create_insurance_mapping(directory: str, insurance_mapping_file: str, type_check: str, check1: bool = False, check2: bool = False) -> pl.DataFrame:
    """
    creates a mapping of different insurance name variations in a hopsital price transparency file

    directory [str]: path to a directory of hospital price transparency files
    insurance_mapping_file [str]: path to a mapping file that has the headers ['id','col]
    type_check [str]: the standardized id of interest, i.e "Payer Name" or "Plan Name"
    check1 [bool]: if true outputs a list of potential matches (low score) for unmatched headers
    check2 [bool]: if true outputs all the header columns that do not have an exact match in the mapping

    return [insurance_mapping_file], new mapping of the file
    """

    insurance_map = pl.read_csv(insurance_mapping_file).unique()
    
    id_names = insurance_map["id"].unique().to_list()
    
    new_rows = []

    for file in os.listdir(directory):
        if not (file.endswith(".csv") or file.endswith(".parquet")):
            continue

        full_path = os.path.join(directory, file)

        standard_file = standardize_file(full_path, mapping_file, ordered_ids) #take this out later, purely for testing purposes
        
        insurance_list = standard_file.select(type_check).unique().to_series().to_list()

        matches, unmatched = get_best_matches(id_names, insurance_map, insurance_list, max_val=0.50, check1=check1)

        new_rows.extend(matches)

        if check2 and unmatched and unmatched != [None]:
            print(f"CHECK COLUMNS NOT MATCHED IN: {file}")
            print(f"insurance names unmatched:\n{unmatched}\n")

    if new_rows:
        new_df = pl.DataFrame(new_rows)
        insurance_map = pl.concat([insurance_map, new_df], how="vertical").unique(subset=['col'], keep="first")

    insurance_map.write_csv(insurance_mapping_file)

    return insurance_map


def get_insurance_cols(mapping_file: str, hospital_file: str, field: str) -> List[List[str], List[str]]:
    """
    Gets the old insurance name variations and maps them to the new, standardized version of those names

    mapping_file[str]: path to insurance name variation mapping file
    hospital_file[str]: file to hospital file or master file of interest
    field: [str] the field name of the hospital file that contains insurance names (either "Payer Name" or "Plan Name")

    return [old [list[str]], new [list[str]]] a list of old and new insurance names
    """
    insur_map = pl.read_csv(mapping_file, has_header = True).unique()

    original_insur_ids = hospital_file.select(field).unique().to_series().to_list()
    insur_ids = insur_map.filter(pl.col("col").is_in(original_insur_ids))

    old = insur_ids.select("col").to_series().to_list()
    new = insur_ids.select("id").to_series().to_list()

    missing = set(original_insur_ids) - set(old)
    missing = set(original_insur_ids) - set(old)
    if missing:
        print(f"ERROR: Missing Mapping Entries, please re-run insurance mapping code for field: {field}")
        print(f"Missing entries: {missing}")

    return [old, new]


def standardize_file(file: str, mapping_file: str, ordered_ids: List[str]) -> pl.DataFrame:
    """
    standardizes files based on a given mapping_file which includes all potential schemas the file may display

    file[str]: path to file that needs standardization
    mapping_file[file]: path to mapping file
    ordered_ids [List[str]]: List of unique id values in their preferred order

    returns df [dataframe] of the standardized version of the file
    """

    hospital_map = pl.read_csv(mapping_file, has_header=True)

    hospital_map = hospital_map.filter(pl.col("id") != "row")

    header_idx = find_header_row(file, ordered_ids)[0]  # finds hospital header row

    if file.endswith(".parquet"):
        hospital_file = pl.read_parquet(file)
    else:
        try:
            hospital_file = pl.read_csv(
                file, skip_rows=header_idx, has_header=True, encoding="latin1", infer_schema_length=0, infer_schema = False
            )  # list of column headers
        except pl.exceptions.ComputeError:
            hospital_file = pl.read_csv(
                file, skip_rows=header_idx, has_header=True, encoding="latin1", infer_schema_length=0, quote_char=None, infer_schema = False
            )  # list of column headers


    hospital_file = hospital_file.with_columns(pl.lit(str(file).split("/")[-1].replace(".csv", "")).alias("hospital name"))

    # if code exists, fill in code_type for missing code_types

    visited = set()
    current_mapping = {}  # key, val pairs of old column name to new column name
    bad_cols = []
    for c in hospital_file.columns:
        new_col = hospital_map.filter(pl.col("col") == c).select("id")  # gets entire column that maps to that id
        if not new_col.is_empty():
            col_val = new_col.item(0, 0)

            if "code" in col_val:
                if re.search(r"\d", c) == None:
                    num = re.findall(r"\d", col_val)[0]
                    name = "code|" + num + "|type"
                    hospital_file = hospital_file.with_columns(pl.lit(str(c).split("_")[0]).alias(name))
                    visited.add(name)

            if col_val in visited:
                continue
            current_mapping[c] = col_val
            visited.add(col_val)

        else:
            bad_cols.append(c)

    bad_cols.remove("hospital name")
    if bad_cols != []:
        print(f"bad columns: {bad_cols}")

    hospital_file = hospital_file.rename(
        current_mapping
    )  # rename takes in a key [old col], value [new col] pair and renames columns

    missing_ids = set(ordered_ids) - visited

    for c in missing_ids:
        if c is not None:
            hospital_file = hospital_file.with_columns(pl.lit(None, dtype=pl.String).alias(c))

    final_order = ["hospital name"] + ordered_ids

    hospital_file = hospital_file.select(final_order)

    return hospital_file

def join_files(directory: str, mapping_file: str) -> pl.DataFrame:
    """
    Joins all long files together into one large standardized file. Note that all mappings must be complete for this join, otherwise 
    unmapped columns will be dropped and appear as null in the final file

    directory [str]: path to directory of long files
    mapping_file [str]: path to column mapping file
    """
    dfs = []
    for file in os.listdir(directory):
        if (file.endswith(".csv") or file.endswith(".parquet")) and ("archive" not in file):
            full_path = os.path.join(directory, file)

            df = standardize_file(full_path, mapping_file, ordered_ids)

            dfs.append(df)
    
    return pl.concat(dfs, how="diagonal")

def standardize_insurance_names(payer_mapping: str, master_file: str) -> pl.DataFrame:
    """
    Standardizes the different insurance name variations across hospital price transparency files

    payer_mapping [str]: path to the insurance name mapping
    master_file [str]: path to a master standardized hospital transparency sheet
    """

    standard_file = pl.read_parquet(master_file)

    payer_ids = get_insurance_cols(payer_mapping, standard_file, "Payer Name")
    
    if payer_ids is None:
        return

    standard_file = standard_file.with_columns(pl.col("Payer Name").str.strip_chars().replace(payer_ids[0], payer_ids[1]).alias("Payer Name"))

    return standard_file

if __name__ == "__main__":
    create_insurance_mapping(dir, plan_mapping_file,type_check = "Plan Name", check2=True)