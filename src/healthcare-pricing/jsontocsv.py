import json
import pandas as pd

file_path = "/mnt/data/362170866_ingalls-memorial-hospital_standardcharges.json"
with open(file_path, "r") as f:
    ingalls_data = json.load(f)

records = []

# --- 1. Handle standard_charge_information ---
for entry in ingalls_data.get("standard_charge_information", []):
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

# --- 2. Handle modifier_information ---
for modifier in ingalls_data.get("modifier_information", []):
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

combined_df = pd.DataFrame(records)
combined_csv_path = "/mnt/data/ingalls_standardcharges_combined.csv"
combined_df.to_csv(combined_csv_path, index=False)

import ace_tools as tools; tools.display_dataframe_to_user(name="Ingalls Standard Charges Combined", dataframe=combined_df)
combined_csv_path
