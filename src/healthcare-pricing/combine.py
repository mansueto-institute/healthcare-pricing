import os
import polars as pl
import re
import warnings
import csv

warnings.filterwarnings("ignore", category=UserWarning)

def clean(word):
    if word is None:
        return ""
    clean = re.sub(r"[^A-Za-z0-9 ]+", " ", word)  # replace any char not in A–Z, a–z, 0–9 or space with a space
    cleaned_words = set(clean.lower().strip().split(" "))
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
        
    max_score = max(scores) #this checks if code column numbers match, otherwise the score will be too high
    best_match = headers[scores.index(max_score)]
    if "code" in clean(word) and "code" in clean(best_match):
        if list(clean(word))[0] != list(clean(best_match))[0]:
            max_score = 0.0

    return [best_match, max_score]


"""
uses a file path to scan the first five rows of a file and detect the
row which the header starts at
"""
def find_header_row(file_path, mapping_file):
    schema = {"row": pl.String}
    map = pl.read_csv(mapping_file, encoding="latin1", has_header= True, truncate_ragged_lines= True, 
                infer_schema= False, schema_overrides=schema, ignore_errors= True).columns
    df = pl.read_csv(file_path, encoding="latin1", n_rows = 5, has_header= False, truncate_ragged_lines= True, 
                infer_schema= False, ignore_errors= True)
    row_lengths = [] #stores lengths of all rows
    for i in range(5): #iterates through first 5 rows
        row = list(df.row(i))
        score = 0
        for val in row:
            score += find_best_match(str(val), map[1:])[1]
        row_lengths.append(score)
    max_row = max(row_lengths) #gets the row with the maximum length

    return row_lengths.index(max_row), max_row

find_header_row("/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder/364195126-1598845828_presence-central-and-suburban-hospitals-network_standardcharges.csv", "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicagoland Hospitals(Final Master List)-2.csv"
)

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
def create_mapping(directory, mapping_file, check1 = False, check2 = False):
    map = pl.read_csv(mapping_file, has_header=True, encoding="utf8")

    new_mappings = {col: set() for col in map.columns} 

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

        row_series = map.select(0).to_series().to_list()
        row_value = str(header_idx + 1)

        if row_value not in row_series:
            new_mappings[map.columns[0]].add(header_idx + 1)

        headers_matched = set() #used to check if all headers get matched

        for col in map.columns[1:]:
            col_list = map[col].to_list()
            col_set = set(col_list)
            intersect = col_set.intersection(headers_set)

            headers_matched.update(intersect)

            #need to check all of the code columns actually
            if not intersect:
                match, match_score = find_best_match(col, headers)
                if 0.0 < match_score < 0.51 and check1:
                    print(f"potential match: \nMatch:{match} \nColumn: {col} \nScore: {match_score} \n")
                if match_score >= 0.51:
                    new_mappings[col].add(match)
                    headers_matched.add(match)
                
        to_be_matched = headers_set.difference(headers_matched)

        if check2 and to_be_matched:
            print(f"CHECK COLUMNS NOT MATCHED IN: {file}")
            print(f"header columns:\n{to_be_matched}\n")

    ret = []
    for col in new_mappings:
        df = pl.DataFrame({
            col: list(new_mappings[col])
        })
        ret.append(df)

    new_diag = pl.concat(ret, how="diagonal")
    map = pl.concat([map, new_diag], how="vertical")
    print(map)
        
    map.write_csv("/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicagoland Hospitals(Final Master List)-2.csv")
    print("mapping complete!")   

def pad_series(series_list, file_height):
    
    for idx, s in enumerate(series_list):
        padding = file_height - s.len()

        if padding:
            null_series = pl.repeat(None, padding, dtype = pl.String, eager=True) #creates a series of null values
            s.extend(null_series)                           
            series_list[idx] = s
    
    return series_list


def standardize_file(file, mapping_file):

    map = pl.read_csv(mapping_file, has_header = True, encoding = "latin1", 
        truncate_ragged_lines=True,infer_schema_length=0, ignore_errors=True) #mapping file data frame

    header_idx = find_header_row(file)[0]

    hospital_file = pl.read_csv(file, skip_rows = header_idx, has_header=True,encoding="latin1",
                truncate_ragged_lines=True,infer_schema_length=0, ignore_errors=True) #list of column headers
    
    master = []
    hospital_name = pl.Series("hospital name", [os.path.splitext(file)[0]] * hospital_file.height)
    master.append(hospital_name)

    for col in map.columns[1:]:
        col_exists_in_file = False
        for c in map.get_column(col):
            if c in hospital_file.columns:

                master.append(hospital_file.get_column(c).rename(col))
                col_exists_in_file = True
                break

        if not col_exists_in_file:
            master.append(pl.Series(col, [None] * hospital_file.height))

    padded_master = pad_series(master, hospital_file.height) #makes each series the same length
    df = pl.DataFrame(padded_master)

    return df

mapping_file = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicagoland Hospitals(Final Master List)-2.csv"
f = "/Users/lys/Documents/healthcare-pricing/healthcare-pricing/src/healthcare-pricing/test_folder/223682760_riveredge_standardcharges.csv"
directory = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicago Hospital Transparency Data"
#create_mapping(directory, mapping_file, False, False)