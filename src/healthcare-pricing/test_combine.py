import os
import polars as pl
from polars.testing import assert_frame_equal
import tempfile
from combine import find_header_row
from combine import clean
from combine import similar
from combine import find_best_match
from combine import standardize_file

ordered_ids = ["Description", "Category","Setting","Billing Class","Modifiers" , 
                     "code|1","code|1|type","code|2", "code|2|type", "code|3","code|3|type", "code|4", "code|4|type", 
                     "code|5", "code|5|type", "Drug Type", "Drug Unit", "Standard Charge|Gross", 
                     "Standard Charge|Min", "Standard Charge|Max", "Standard Charge|Discounted Cash","Charge|Discounted Cash", 
                     "Estimated Amount|Insurance", "Compared Rates", "Payer Name", "Plan Name", "Insurance|Negotiated Dollar", "Insurance|Negotiated Percent", "Insurance|Methodology", "Insurance|Negotiated Algorithmn", 
                     "Additional Payer Notes", "Additional Generic Notes"
]

"""
directory = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicago Hospital Transparency Data"
mapping_file = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Chicagoland Hospitals(Final Master List)-2.csv"

for file in os.listdir(directory): #loops through directory of files
    if not file.lower().endswith('.csv'):
        continue  # Skip non-CSV files

    full_path = os.path.join(directory, file)

    mapping = pl.read_csv(mapping_file)

    ids = mapping["id"].unique().to_list()

    header_idx, max_row = find_header_row(full_path, ids)

    if max_row > 40:
        continue

    raw_header = (
        pl.read_csv(
            full_path,
            skip_rows=header_idx,   
            has_header=False,       
            n_rows=1,               
            encoding="latin1",
            truncate_ragged_lines=True,
            infer_schema_length=0,
        )
        .row(0)                   
    )

    print(f"{file}: {list(raw_header)}\n") #prints all header rows for manual checking since files are so different, also tests find_best_match
"""


def test_clean1():
    assert clean("CATEgory") == {'cat', 'category'}

def test_clean2():
    assert clean("code|1        ") == {'1', 'cod', 'code'}

def test_similar1():
    assert similar("code|1", "CODE|1") == 1.0

def test_similar2():
    assert similar("code|] 2", "CODE|||2") == 1.0

def test_match1():
    assert find_best_match("code|1", ["CODE|1", "something"] ) == ["CODE|1", 1.0]

def test_match2():
    assert find_best_match("code|] 2", ["foo", "CODE|2"]) == ["CODE|2", 1.0]

def test_match3():
    best_header, score = find_best_match("code|1", ["code|2"])
    assert best_header == "code|2"
    assert score == 0.0

def test_match4():
    best_header, score = find_best_match("description", ["desc", "description text", "payer_notes", "information", "etc"])
    assert best_header == "description text"
    assert 0 < score < 1.0

unstandardized_df = pl.DataFrame({
    "description": ["Test desc"],
    "Category": [None],
    "Setting": [None],
    "code|1": ["12345"],
    "code|1|type": ["HPCPS"],
    "code|2": ["011"],
    "code|2|type": ["MS-DRG"],
    "Billing Class": [None],
    "modifiers": [None],
    "drug_unit_of_measurement": [None],
    "Standard Charge|Gross": [200.0],
    "Standard Charge|Discounted Cash": [150.0],
    "Standard Charge|Min": [None],
    "Standard Charge|Max": [None],
    "Plan Name": [None],
    "Payer Name": [None],
    "Estimated Amount|Insurance": [None],
    "Additional Payer Notes": ["hello"],
    "Compared Rates": [None],
    "Additional Generic Notes": [None],
})

standardized_df = pl.DataFrame({'hospital name': ['test_hospital'],
    'Billing Class': [None], 
    'Compared Rates': [None], 
    'code|3': [None], 
    'Estimated Amount|Insurance': [None], 
    'Additional Payer Notes': ["hello"], 
    'code|5': [None], 
    'Charge|Discounted Cash': [None], 
    'code|1|type': ["HPCPS"], 
    'code|5|type': [None], 
    'Standard Charge|Max': [None], 
    'Insurance|Negotiated Dollar': [None],
    'Modifiers': [None], 
    'Drug Unit': [None], 
    'Insurance|Methodology': [None], 
    'Description': ["Test desc"], 
    'Additional Generic Notes': [None], 
    'code|4': [None], 
    'Category': [None], 
    'Standard Charge|Gross': ["200.0"], 
    'Plan Name': [None], 
    'code|2|type': ["MS-DRG"], 
    'code|2': ["011"], 
    'Drug Type': [None],
    'Insurance|Negotiated Algorithmn': [None], 
    'Standard Charge|Min': [None], 
    'code|3|type': [None], 
    'Setting': [None], 
    'Standard Charge|Discounted Cash': ["150.0"], 
    'code|4|type': [None],
    'code|1': ["12345"],
    'Payer Name': [None], 
    'Insurance|Negotiated Percent': [None],
})

def test_standardize1():
     with tempfile.TemporaryDirectory() as tmpdir:
        raw_path = os.path.join(tmpdir, "test_hospital.csv")
        unstandardized_df.write_csv(raw_path)

        mapping_file = "/Users/lys/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/Master Standardization Mapping List.csv"

        result = standardize_file(raw_path, mapping_file, ordered_ids)
        print(result["Standard Charge|Gross"])
        print(standardized_df["Standard Charge|Gross"])

        assert_frame_equal(result, standardized_df, check_column_order=False, check_dtypes=False)