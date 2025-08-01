#Import Necessary Libraries
import json
import pandas as pd
import os
import sys

def load_json(path):
    """
    Function to load a JSON file from disk.
    Parameters:
        path (str): Full path to the JSON file.
    Returns:
        dict: Parsed JSON content.
    """
    with open(path, "r") as f:
        return json.load(f)


def extract_flat_records(json_data):
    """
    Function to flatten the hospital JSON structured pricing into a tabular format
    Parameters:
        json_data (dict): Parsed hospital JSON data.
    Returns:
        List of dict: Flattened records for standard and modifier charges.
    """
    records = []

    #Few JSONs have only the "Standard Charge Information", whereas others have information under "Modifier Information" too.
    #This code extract. 
    #Standard charge information
    for entry in json_data.get("standard_charge_information", []):
        description = entry.get("description", "")
        codes = {code["type"]: code["code"] for code in entry.get("code_information", [])}

        for charge in entry.get("standard_charges", []):
            base_record = {
                "description": description,
                "CDM_code": codes.get("CDM", ""),
                "RC_code": codes.get("RC", ""),
                "HCPCS_code": codes.get("HCPCS", ""),
                "setting": charge.get("setting"),
                "gross_charge": charge.get("gross_charge"),
                "discounted_cash": charge.get("discounted_cash"),
                "minimum": charge.get("minimum"),
                "maximum": charge.get("maximum"),
            }

            payers = charge.get("payers_information", [])
            if payers:
                for payer in payers:
                    record = base_record.copy()
                    record.update({
                        "payer_name": payer.get("payer_name"),
                        "plan_name": payer.get("plan_name"),
                        "standard_charge_dollar": payer.get("standard_charge_dollar"),
                        "standard_charge_percentage": payer.get("standard_charge_percentage"),
                        "standard_charge_algorithm": payer.get("standard_charge_algorithm"),
                        "estimated_amount": payer.get("estimated_amount"),
                        "methodology": payer.get("methodology"),
                        "additional_payer_notes": payer.get("additional_payer_notes"),
                        "modifier_code": ""
                    })
                    records.append(record)
            else:
                base_record.update({
                    "payer_name": "",
                    "plan_name": "",
                    "standard_charge_dollar": "",
                    "standard_charge_percentage": "",
                    "standard_charge_algorithm": "",
                    "estimated_amount": "",
                    "methodology": "",
                    "additional_payer_notes": "",
                    "modifier_code": ""
                })
                records.append(base_record)

    # Modifier information
    for modifier in json_data.get("modifier_information", []):
        mod_code = modifier.get("code", "")
        mod_desc = modifier.get("description", "")
        for payer in modifier.get("modifier_payer_information", []):
            records.append({
                "description": mod_desc,
                "CDM_code": "",
                "RC_code": "",
                "HCPCS_code": "",
                "setting": "",
                "gross_charge": "",
                "discounted_cash": "",
                "minimum": "",
                "maximum": "",
                "payer_name": payer.get("payer_name"),
                "plan_name": payer.get("plan_name"),
                "standard_charge_dollar": "",
                "standard_charge_percentage": "",
                "standard_charge_algorithm": "",
                "estimated_amount": "",
                "methodology": "",
                "additional_payer_notes": payer.get("description"),
                "modifier_code": mod_code
            })

    return records


def convert_json_to_csv(input_path, output_path=None):
    """
    Process a hospital standard charges JSON file and write to CSV.
    Parameters:
        input_path (str): Path to input JSON file.
        output_path (str): Optional. Path to save CSV. If None, uses same name with `.csv`.
    """
    json_data = load_json(input_path)
    records = extract_flat_records(json_data)
    df = pd.DataFrame(records)

    # Auto-generate CSV path if not provided 
    if output_path is None:
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        output_path = os.path.join(os.path.dirname(input_path), f"{base_name}_flattened.csv")

    df.to_csv(output_path, index=False)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(1)

    input_json = sys.argv[1]
    convert_json_to_csv(input_json)
