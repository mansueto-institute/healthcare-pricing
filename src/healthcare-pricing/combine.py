import os
import polars as pl
from fuzzywuzzy import process
import re
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

def clean(word):
    clean = re.sub(r"[^A-Za-z0-9 ]+", " ", word)  # replace any char not in A–Z, a–z, 0–9 or space with a space
    cleaned_words = set(clean.lower().split(" "))
    return cleaned_words 

def similar(word, header_col):
    words = clean(word)
    headers = clean(header_col)

    score = len(words & headers) / len(words | headers)
    return score

def find_best_match(word, headers):
    scores = []
    for header in headers:
        score = similar(word, header)
        if score == 1.0: #perfect match
            return header, 1.0
        else:
            scores.append(score)
        
    max_score = max(scores)
    return [headers[scores.index(max_score)], max_score]


def find_header_row(file_path):
    with open(file_path, encoding="latin1") as f:
        row_lengths = []
        for _ in range(5):
            line = f.readline()
            null_vals = line.split(",").count('')
            num_cols = len(line.split(",")) - null_vals
            row_lengths.append(num_cols)
    
    max_row = max(row_lengths)
    return row_lengths.index(max_row), max_row

def create_mapping(directory, mapping_file):

    for file in os.listdir(directory): #loops through directory of files
        if not file.lower().endswith('.csv'):
            continue  # Skip non-CSV files

        full_path = os.path.join(directory, file)

        header_idx, max_row = find_header_row(full_path) #finds header index
    
        if max_row >= 40:
            continue

        headers = pl.read_csv(full_path, skip_rows = header_idx, has_header=True, n_rows=0,encoding="latin1",
                              truncate_ragged_lines=True,infer_schema_length=0, ignore_errors=True).columns #list of column headers
        
        headers_set = set(headers)

        map = pl.read_csv(mapping_file, has_header = True) #mapping file data frame

        if header_idx + 1 not in map["row"].to_list():
            print(f"Add row number: {header_idx + 1} to file {file}")

        for col in map.columns[1:]:
            col_list = map[col].str.strip_chars().to_list()
            col_set = set(col_list)
            intersect = col_set.intersection(headers_set)

            if not intersect:
                match, match_score = find_best_match(col, headers)
                if match_score < 0.51: #likely no column exists in file
                    #print(f"col {col} doesn't exist in this file {file}")
                    continue
                else:
                    print(f"must add match:{match} to mapping column col:{col} from file {file}")

    print("mapping complete!")   

create_mapping("/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicago Hospital Transparency Data", "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicagoland Hospitals(Final Master List)-2.csv")
#print(find_best_match("Gross Charge Type: Standard", ["Standard Charge|Min", "Standard Charge|Gross"]))
#print(find_best_match("code|1|type", ["code|2|type"]))