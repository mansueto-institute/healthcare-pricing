import json
import pandas as pd

#load
with open("marianjoy_cleaned.json", "r", encoding="utf-8") as f:
    data = json.load(f)

records = []

#iterate
for entry in data["standard_charge_information"]:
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
            "maximum": charge.get("maximum")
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
                    "additional_payer_notes": payer.get("additional_payer_notes")
                })
                records.append(record)
        else:
            records.append(base_record)

#convert 
df = pd.DataFrame(records)

#save
df.to_csv("marianjoy_standardcharges.csv", index=False)
